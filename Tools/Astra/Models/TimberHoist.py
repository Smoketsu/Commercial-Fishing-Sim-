import bpy
import bmesh
import math
import mathutils
import random

from mathutils import Vector

random.seed(17643)
rng = random.Random(17643)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

TRIANGLE_LIMIT = 11000
DOCK_Z = 0.650
HOIST_Z = 4.350
HOIST_FORWARD_OFFSET = 0.370
HAND_Y = -0.040
LOAD_Y = 0.023
HAND_RADIUS = 0.059
PIN_HEIGHT = 0.193

materials = []


# ---------------------------------------------------------------------------
# Object-coordinate baking materials
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.counter = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.output.location = (1950, 200)

        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.bsdf.location = (1570, 200)

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        coord = self.node("ShaderNodeTexCoord")
        coord.location = (-3200, 300)
        self.pos = coord.outputs["Object"]

        geo = self.node("ShaderNodeNewGeometry")
        geo.location = (-3200, -250)

        self.xyz = self.split(self.pos)
        self.normal = self.split(geo.outputs["True Normal"])

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        n.location = (
            -2850 + (i % 16) * 255,
            1350 - (i // 16) * 245
        )
        return n

    def put(self, socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)

        if b is not None:
            self.put(n.inputs[1], b)

        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def div(self, a, b):
        return self.op('DIVIDE', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def square(self, a):
        return self.mul(a, a)

    def length2(self, a, b):
        return self.op(
            'SQRT',
            self.add(self.square(a), self.square(b))
        )

    def saturate(self, a):
        return self.op('MULTIPLY', a, 1.0, True)

    def inverse(self, a):
        return self.sub(1.0, a)

    def mask(self, value, low, high):
        return self.saturate(
            self.mul(self.sub(value, low), 1.0 / (high - low))
        )

    def split(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], vector)
        return tuple(n.outputs[i] for i in range(3))

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")

        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)

        return n.outputs[0]

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def scaled(self, vector, scale):
        return self.vector('MULTIPLY', vector, scale)

    def noise(self, vector, scale=1.0, detail=4.0,
              roughness=0.65, distortion=0.0, color=False):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'

        self.put(n.inputs["Vector"], vector)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], roughness)
        self.put(n.inputs["Distortion"], distortion)

        return n.outputs["Color" if color else "Fac"]

    def ramp(self, value, stops):
        n = self.node("ShaderNodeValToRGB")
        ramp = n.color_ramp
        ramp.interpolation = 'EASE'

        ramp.elements.remove(ramp.elements[1])

        for i, (position, color) in enumerate(stops):
            element = (
                ramp.elements[0] if i == 0
                else ramp.elements.new(position)
            )
            element.position = position
            element.color = (*color, 1.0)

        self.put(n.inputs[0], value)
        return n.outputs["Color"]

    def mix(self, a, b, factor):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True

        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)

        return n.outputs[2]

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute")
        n.attribute_name = name
        n.attribute_type = 'GEOMETRY'
        return n.outputs["Fac"]

    def finish(self, color, metallic, roughness, height,
               distance=0.0008, strength=0.35):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        bump = self.node("ShaderNodeBump")
        bump.location = (1240, -250)

        self.put(bump.inputs["Height"], height)
        self.put(bump.inputs["Distance"], distance)
        self.put(bump.inputs["Strength"], strength)

        self.links.new(
            bump.outputs["Normal"],
            self.bsdf.inputs["Normal"]
        )

        return self.index


# ---------------------------------------------------------------------------
# Creosoted Douglas fir
# ---------------------------------------------------------------------------

def wood_material(name, kind):
    s = Surface(name, (0.087, 0.068, 0.049))

    x, y, z = s.xyz
    nx, ny, nz = s.normal
    ax = s.absolute(x)

    broad = s.noise(s.pos, 1.34, 5.0, 0.69, 0.26)
    local = s.noise(s.pos, 6.8, 4.0, 0.68, 0.35)
    irregular = s.noise(s.pos, 23.0, 3.6, 0.65, 0.19)
    fine = s.noise(s.pos, 165.0, 3.0, 0.68, 0.07)

    if kind == 'POST':
        q, r, t = x, y, z
        tint = (0.068, 0.048, 0.031)
        grain_scale = (77.0, 91.0, 1.6)

        knots = [
            (-2.268, -0.194, 1.347, 0.022, 0.049, -0.19),
            (-2.159, -0.192, 2.816, 0.016, 0.033, 0.24),
            (-2.281, 0.094, 3.668, 0.030, 0.069, -0.12),
            (-2.195, -0.194, 2.048, 0.027, 0.055, 0.17),
            (-2.316, -0.194, 1.689, 0.012, 0.026, -0.29),
            (-2.251, 0.095, 2.362, 0.021, 0.048, -0.15),
            (2.184, -0.095, 1.567, 0.018, 0.040, 0.13),
            (2.294, -0.095, 2.514, 0.030, 0.063, -0.26),
            (2.222, 0.193, 3.104, 0.019, 0.043, 0.16),
            (2.167, 0.194, 1.124, 0.013, 0.032, -0.17),
            (2.262, -0.095, 1.905, 0.023, 0.050, 0.22),
            (2.154, -0.095, 2.157, 0.014, 0.032, -0.14),
            (2.304, 0.193, 1.698, 0.024, 0.053, 0.21),
        ]

    elif kind == 'KNEE':
        q = s.add(s.mul(ax, 0.794), s.mul(z, 0.608))
        r = y
        t = s.sub(s.mul(ax, 0.608), s.mul(z, 0.794))

        tint = (0.098, 0.071, 0.043)
        grain_scale = (68.0, 84.0, 2.3)

        knots = [
            (3.915, -0.128, -2.098, 0.017, 0.048, 0.18),
            (3.943, 0.128, -2.308, 0.022, 0.057, -0.15),
            (3.919, -0.048, -2.424, 0.016, 0.040, 0.12),
        ]

    elif kind == 'HEADER':
        q, r, t = z, y, x
        tint = (0.086, 0.067, 0.048)
        grain_scale = (70.0, 77.0, 1.36)

        knots = [
            (4.647, -0.208, -2.014, 0.020, 0.047, 0.31),
            (4.766, -0.209, -0.866, 0.014, 0.027, -0.17),
            (4.663, -0.208, 0.238, 0.027, 0.067, 0.22),
            (4.735, -0.209, 1.942, 0.017, 0.044, -0.26),
            (4.624, 0.208, -1.685, 0.026, 0.054, -0.18),
            (4.778, 0.208, 0.642, 0.019, 0.038, 0.28),
            (4.698, 0.208, 2.477, 0.014, 0.036, -0.13),
            (4.789, -0.209, 1.052, 0.023, 0.061, 0.11),
        ]

    else:
        q, r, t = z, y, x
        tint = (0.064, 0.050, 0.035)
        grain_scale = (96.0, 83.0, 1.82)

        knots = [
            (1.823, -0.139, -1.471, 0.015, 0.041, -0.17),
            (1.855, -0.098, 0.281, 0.018, 0.045, 0.23),
            (1.812, 0.137, 1.362, 0.012, 0.033, -0.20),
            (1.863, -0.127, -0.786, 0.013, 0.036, 0.09),
            (1.822, -0.075, 1.272, 0.019, 0.049, -0.13),
            (1.866, 0.106, 0.113, 0.016, 0.035, 0.26),
        ]

    bend = 0.0
    knots_mask = 0.0
    bark = 0.0
    knot_height = 0.0

    for qc, rc, tc, width, length, slant in knots:
        dt = s.sub(t, tc)
        dq = s.sub(s.sub(q, qc), s.mul(dt, slant))
        dr = s.sub(r, rc)

        side_fade = s.inverse(s.mask(s.absolute(dr), 0.009, 0.065))

        d = s.length2(
            s.mul(dq, 1.0 / width),
            s.mul(dt, 1.0 / length)
        )

        d = s.add(d, s.mul(s.sub(irregular, 0.5), 0.27))

        influence = s.mul(
            s.inverse(s.mask(d, 0.15, 3.8)),
            side_fade
        )

        bend = s.sub(
            bend,
            s.mul(s.mul(dq, s.square(influence)), 1.04)
        )

        core = s.mul(
            s.inverse(s.mask(d, 0.38, 1.12)),
            side_fade
        )

        outline = s.mul(
            s.mask(d, 0.74, 0.90),
            s.inverse(s.mask(d, 0.96, 1.18))
        )

        outline = s.mul(outline, side_fade)
        outline = s.mul(outline, s.mask(irregular, 0.25, 0.60))

        knots_mask = s.maximum(knots_mask, core)
        bark = s.maximum(bark, outline)

        phase = s.add(s.mul(d, 18.0), s.mul(irregular, 4.3))
        rings = s.add(0.5, s.mul(s.op('SINE', phase), 0.5))

        knot_height = s.maximum(knot_height, s.mul(rings, core))

    grain_pos = s.combine(s.add(q, bend), r, t)

    warp = s.noise(
        s.scaled(grain_pos, (3.6, 3.9, 0.66)),
        1.0, 4.1, 0.61, 0.19, True
    )

    grain_pos = s.vector(
        'ADD', grain_pos,
        s.scaled(warp, (0.027, 0.023, 0.012))
    )

    grain = s.noise(
        s.scaled(grain_pos, grain_scale),
        1.0, 4.7, 0.65, 0.14
    )

    fibre = s.noise(
        s.scaled(grain_pos, (245.0, 280.0, 5.8)),
        1.0, 3.3, 0.63, 0.10
    )

    latewood = s.noise(
        s.scaled(grain_pos, (132.0, 155.0, 1.7)),
        1.0, 3.3, 0.61, 0.11
    )

    longitudinal = s.noise(
        s.scaled(grain_pos, (27.0, 33.0, 0.57)),
        1.0, 3.5, 0.66, 0.20
    )

    value = s.add(
        s.mul(grain, 0.44),
        s.add(
            s.mul(fibre, 0.16),
            s.add(s.mul(broad, 0.22), s.mul(longitudinal, 0.18))
        )
    )

    color = s.ramp(value, [
        (0.16, (0.009, 0.007, 0.005)),
        (0.32, (0.024, 0.017, 0.011)),
        (0.49, tint),
        (0.64, (0.148, 0.111, 0.074)),
        (0.81, (0.227, 0.180, 0.127)),
    ])

    silver = s.ramp(
        s.add(s.mul(grain, 0.63), s.mul(longitudinal, 0.37)),
        [
            (0.20, (0.027, 0.027, 0.025)),
            (0.43, (0.074, 0.073, 0.066)),
            (0.58, (0.129, 0.125, 0.112)),
            (0.80, (0.229, 0.221, 0.198)),
        ]
    )

    weather = s.mask(
        s.add(s.mul(local, 0.39), s.mul(broad, 0.61)),
        0.35, 0.69
    )

    amount = {
        'POST': 0.59,
        'HEADER': 0.77,
        'KNEE': 0.42,
        'RAIL': 0.61,
    }[kind]

    color = s.mix(color, silver, s.mul(weather, amount))

    dark_fibre = s.mask(latewood, 0.585, 0.738)

    color = s.mix(
        color, (0.018, 0.012, 0.008),
        s.mul(dark_fibre, 0.53)
    )

    knot_color = s.ramp(
        s.add(s.mul(irregular, 0.58), s.mul(knot_height, 0.42)),
        [
            (0.12, (0.020, 0.014, 0.009)),
            (0.44, (0.044, 0.029, 0.016)),
            (0.75, (0.092, 0.056, 0.028)),
        ]
    )

    color = s.mix(color, knot_color, s.mul(knots_mask, 0.92))
    color = s.mix(color, (0.013, 0.008, 0.004), s.mul(bark, 0.66))

    drips = s.noise(
        s.scaled(s.pos, (42.0, 51.0, 0.91)),
        1.0, 4.0, 0.62, 0.27
    )

    narrow = s.noise(
        s.scaled(s.pos, (161.0, 189.0, 2.2)),
        1.0, 3.0, 0.65, 0.12
    )

    tar = s.mask(
        s.add(s.mul(drips, 0.76), s.mul(narrow, 0.24)),
        0.552, 0.704
    )

    tar = s.mul(tar, s.mask(broad, 0.27, 0.64))

    color = s.mix(
        color, (0.007, 0.006, 0.004),
        s.mul(tar, 0.89)
    )

    hairline = s.noise(
        s.scaled(grain_pos, (175.0, 194.0, 0.96)),
        1.0, 2.0, 0.52, 0.04
    )

    hairline = s.mul(
        s.mask(hairline, 0.665, 0.759),
        s.mask(longitudinal, 0.42, 0.68)
    )

    color = s.mix(
        color, (0.011, 0.007, 0.004),
        s.mul(hairline, 0.79)
    )

    sun = s.mul(
        s.mask(nz, 0.48, 0.99),
        s.add(0.36, s.mul(local, 0.63))
    )

    raised = s.mul(
        s.mask(fibre, 0.47, 0.69),
        s.mask(grain, 0.39, 0.63)
    )

    bleached = s.mix(
        silver, (0.258, 0.241, 0.212),
        s.add(s.mul(weather, 0.30), s.mul(raised, 0.22))
    )

    color = s.mix(color, bleached, sun)

    dominant = s.maximum(
        s.absolute(nx),
        s.maximum(s.absolute(ny), s.absolute(nz))
    )

    bevel = s.inverse(s.mask(dominant, 0.74, 0.985))
    fray = s.mul(bevel, s.mask(local, 0.51, 0.69))

    color = s.mix(
        color, (0.166, 0.132, 0.091),
        s.mul(fray, 0.34)
    )

    color = s.mix(
        color, (0.019, 0.013, 0.009),
        s.mul(s.mul(bevel, s.inverse(weather)), 0.33)
    )

    if kind == 'HEADER':
        fittings = [
            (-2.38, 4.718, 0.165, 0.010),
            (-1.43, 4.708, 0.118, 0.007),
            (-0.48, 4.713, 0.145, 0.012),
            (0.47, 4.704, 0.098, 0.008),
            (1.41, 4.719, 0.174, 0.012),
            (2.36, 4.707, 0.134, 0.009),
            (-1.826, 4.695, 0.137, 0.009),
            (-1.734, 4.695, 0.122, 0.007),
            (1.734, 4.695, 0.147, 0.010),
            (1.826, 4.695, 0.109, 0.008),
        ]

    elif kind == 'POST':
        fittings = [
            (-2.23, 4.335, 0.392, 0.012),
            (2.23, 4.335, 0.280, 0.009),
            (-2.23, 1.840, 0.415, 0.014),
            (2.23, 1.840, 0.326, 0.010),
            (-2.23, 0.793, 0.160, 0.010),
            (2.23, 0.785, 0.153, 0.012),
        ]

    elif kind == 'KNEE':
        fittings = [
            (-1.544, 4.350, 0.141, 0.008),
            (1.544, 4.350, 0.125, 0.009),
            (-2.006, 3.760, 0.151, 0.010),
            (2.006, 3.760, 0.127, 0.007),
        ]

    else:
        fittings = [
            (-2.100, 1.876, 0.113, 0.008),
            (2.098, 1.862, 0.100, 0.008),
        ]

    rust = 0.0
    stain = 0.0

    for bx, bz, length, width in fittings:
        dz = s.sub(bz, z)
        drift = s.mul(s.sub(drips, 0.5), 0.023)
        dx = s.absolute(s.add(s.sub(x, bx), drift))

        taper = s.inverse(s.mask(dz, length * 0.22, length))
        below = s.mask(dz, -0.012, 0.018)
        spread = s.add(0.0023, s.mul(taper, width))

        streak = s.mask(s.sub(spread, dx), -0.003, 0.004)
        streak = s.mul(streak, s.mul(taper, below))
        rust = s.maximum(rust, streak)

        halo = s.length2(
            s.mul(dx, 13.0),
            s.mul(s.add(dz, 0.002), 16.0)
        )

        stain = s.maximum(
            stain, s.inverse(s.mask(halo, 0.22, 1.25))
        )

    rust = s.mul(rust, s.add(0.29, s.mul(narrow, 0.71)))

    color = s.mix(
        color, (0.066, 0.024, 0.009),
        s.mul(stain, 0.55)
    )

    color = s.mix(
        color, (0.149, 0.043, 0.010),
        s.mul(rust, 0.89)
    )

    chafe = 0.0

    if kind == 'POST':
        band_stain = 0.0

        for level in (0.85, 1.84, 4.335):
            dz = s.absolute(s.sub(z, level))

            band_stain = s.maximum(
                band_stain,
                s.inverse(s.mask(dz, 0.044, 0.129))
            )

        color = s.mix(
            color, (0.038, 0.020, 0.010),
            s.mul(
                s.mul(band_stain, s.mask(local, 0.24, 0.63)),
                0.74
            )
        )

        # Irregular chain abrasion on the inward faces of both posts.
        for px, py, pz, height, width in (
            (-2.090, -0.111, 2.335, 0.205, 0.048),
            (-2.090, -0.068, 2.632, 0.127, 0.035),
            (-2.090, -0.157, 2.146, 0.091, 0.023),
            (2.090, -0.027, 2.662, 0.218, 0.040),
            (2.090, -0.057, 2.891, 0.119, 0.030),
            (2.090, 0.012, 2.457, 0.088, 0.032),
        ):
            depth = s.inverse(
                s.mask(s.absolute(s.sub(x, px)), 0.007, 0.045)
            )

            distance = s.length2(
                s.mul(s.sub(y, py), 1.0 / width),
                s.mul(s.sub(z, pz), 1.0 / height)
            )

            spot = s.inverse(
                s.mask(
                    s.add(distance, s.mul(s.sub(irregular, 0.5), 0.9)),
                    0.38, 1.24
                )
            )

            chafe = s.maximum(chafe, s.mul(spot, depth))

        rub = s.noise(
            s.scaled(s.pos, (118.0, 153.0, 22.0)),
            1.0, 3.6, 0.64, 0.13
        )

        chafe = s.mul(chafe, s.mask(rub, 0.32, 0.60))

        wornwood = s.mix(
            (0.087, 0.064, 0.039),
            (0.207, 0.170, 0.118),
            grain
        )

        color = s.mix(color, wornwood, s.mul(chafe, 0.86))

        color = s.mix(
            color, (0.037, 0.025, 0.015),
            s.mul(s.mul(chafe, s.mask(fine, 0.54, 0.67)), 0.68)
        )

    if kind == 'HEADER':
        binding = s.inverse(
            s.mask(s.absolute(s.sub(ax, 2.615)), 0.049, 0.123)
        )

        binding = s.mul(binding, s.mask(local, 0.23, 0.64))

        color = s.mix(
            color, (0.040, 0.022, 0.011),
            s.mul(binding, 0.76)
        )

    wet_face = s.mask(ny, -0.77, 0.86)

    waterline = s.add(
        1.072, s.mul(s.sub(broad, 0.5), 0.34)
    )

    wet = s.mask(s.sub(waterline, z), -0.105, 0.168)
    wet = s.mul(wet, s.add(0.74, s.mul(wet_face, 0.26)))

    growth = s.noise(
        s.scaled(s.pos, (15.0, 18.0, 7.7)),
        1.0, 5.0, 0.73, 0.48
    )

    algae = s.mul(wet, s.mask(growth, 0.28, 0.61))

    green = s.ramp(growth, [
        (0.20, (0.004, 0.008, 0.004)),
        (0.48, (0.012, 0.024, 0.010)),
        (0.74, (0.045, 0.065, 0.021)),
    ])

    color = s.mix(
        color, (0.009, 0.011, 0.007),
        s.mul(wet, 0.79)
    )

    color = s.mix(color, green, s.mul(algae, 0.94))

    salt = s.mul(
        s.mask(fine, 0.615, 0.752),
        s.mask(irregular, 0.50, 0.70)
    )

    color = s.mix(
        color, (0.276, 0.267, 0.233),
        s.mul(salt, 0.39)
    )

    height = s.add(
        s.mul(grain, 0.39),
        s.add(s.mul(fibre, 0.33), s.mul(latewood, 0.28))
    )

    height = s.add(height, s.mul(knot_height, 0.075))
    height = s.sub(height, s.mul(bark, 0.15))
    height = s.sub(height, s.mul(hairline, 0.21))
    height = s.add(height, s.mul(fray, 0.08))
    height = s.add(height, s.mul(s.mul(raised, sun), 0.23))
    height = s.sub(height, s.mul(chafe, 0.10))

    roughness = s.add(0.58, s.mul(fibre, 0.29))

    roughness = s.sub(
        roughness,
        s.add(s.mul(tar, 0.27), s.mul(wet, 0.24))
    )

    roughness = s.sub(roughness, s.mul(chafe, 0.12))

    return s.finish(
        color, 0.0, roughness, height,
        0.00136, 0.46
    )


def end_grain_material():
    s = Surface("Fir | damp sawn heartwood", (0.091, 0.075, 0.056))

    x, y, z = s.xyz

    right = s.op('GREATER_THAN', x, 0.0)
    cy = s.add(-0.047, s.mul(right, 0.079))
    cz = s.add(4.678, s.mul(right, 0.063))

    dy = s.sub(y, cy)
    dz = s.sub(z, cz)

    coarse = s.noise(s.pos, 4.1, 3.7, 0.65, 0.12)
    irregular = s.noise(s.pos, 11.0, 3.0, 0.58, 0.08)
    pores = s.noise(s.pos, 208.0, 3.5, 0.69)
    dry = s.noise(s.pos, 41.0, 3.7, 0.64)

    radius = s.length2(
        s.add(dy, s.mul(dz, 0.035)),
        s.mul(dz, 1.042)
    )

    radius = s.add(
        radius, s.mul(s.sub(irregular, 0.5), 0.0022)
    )

    phase = s.add(
        s.mul(radius, 825.0),
        s.mul(s.op('SINE', s.mul(radius, 48.0)), 2.2)
    )

    phase = s.add(phase, s.mul(coarse, 1.7))

    wave = s.add(0.5, s.mul(s.op('SINE', phase), 0.5))
    latewood = s.mask(wave, 0.70, 0.985)

    value = s.add(
        s.mul(coarse, 0.40),
        s.add(s.mul(pores, 0.33), s.mul(dry, 0.27))
    )

    color = s.ramp(value, [
        (0.18, (0.022, 0.018, 0.013)),
        (0.39, (0.055, 0.047, 0.035)),
        (0.55, (0.098, 0.085, 0.067)),
        (0.73, (0.151, 0.138, 0.113)),
        (0.88, (0.194, 0.177, 0.150)),
    ])

    color = s.mix(
        color, (0.044, 0.037, 0.025),
        s.mul(latewood, 0.165)
    )

    pith = s.inverse(s.mask(radius, 0.002, 0.012))

    color = s.mix(
        color, (0.032, 0.022, 0.014),
        s.mul(pith, 0.62)
    )

    damp = s.mask(
        s.add(s.mul(coarse, 0.61), s.mul(irregular, 0.39)),
        0.42, 0.72
    )

    color = s.mix(
        color, (0.049, 0.047, 0.040),
        s.mul(damp, 0.49)
    )

    height = s.add(
        s.mul(pores, 0.75), s.mul(latewood, 0.09)
    )

    height = s.add(height, s.mul(dry, 0.16))

    return s.finish(color, 0.0, 0.76, height, 0.00062, 0.36)


def check_material():
    s = Surface("Fir | drying check interiors", (0.012, 0.008, 0.005))

    n = s.noise(
        s.scaled(s.pos, (65.0, 74.0, 20.0)),
        1.0, 4.0, 0.67
    )

    color = s.ramp(n, [
        (0.19, (0.003, 0.002, 0.001)),
        (0.51, (0.010, 0.007, 0.004)),
        (0.79, (0.032, 0.020, 0.011)),
    ])

    return s.finish(color, 0.0, 0.84, n, 0.00068, 0.35)


# ---------------------------------------------------------------------------
# Marine steel, oxide scale, worn enamel and forged iron
# ---------------------------------------------------------------------------

def metal_material(name, kind):
    preview = {
        'IRON': (0.046, 0.032, 0.023),
        'SHOE': (0.066, 0.037, 0.020),
        'BOLT': (0.107, 0.104, 0.093),
        'BLACK': (0.023, 0.026, 0.024),
        'PAINT': (0.292, 0.055, 0.012),
        'RIM': (0.149, 0.038, 0.012),
        'HOOK': (0.067, 0.044, 0.027),
        'POLISH': (0.189, 0.190, 0.169),
        'GREASE': (0.017, 0.018, 0.015),
    }[kind]

    s = Surface(name, preview)
    p = s.pos
    x, y, z = s.xyz
    ax = s.absolute(x)

    broad = s.noise(p, 5.2, 4.6, 0.68, 0.28)
    patch = s.noise(p, 16.4, 4.2, 0.70, 0.42)
    scale = s.noise(p, 49.0, 4.3, 0.69, 0.25)
    pits = s.noise(p, 163.0, 3.6, 0.73, 0.14)
    fine = s.noise(p, 405.0, 2.6, 0.64)

    runs = s.noise(
        s.scaled(p, (103.0, 97.0, 7.5)),
        1.0, 3.2, 0.66, 0.21
    )

    field = s.add(
        s.mul(broad, 0.47),
        s.add(s.mul(patch, 0.36), s.mul(scale, 0.17))
    )

    dark_scale = s.ramp(
        s.add(s.mul(patch, 0.60), s.mul(scale, 0.40)),
        [
            (0.16, (0.008, 0.006, 0.005)),
            (0.34, (0.020, 0.012, 0.008)),
            (0.50, (0.048, 0.024, 0.012)),
            (0.66, (0.090, 0.042, 0.017)),
            (0.84, (0.139, 0.058, 0.020)),
        ]
    )

    fresh_rust = s.ramp(scale, [
        (0.22, (0.057, 0.019, 0.006)),
        (0.47, (0.157, 0.047, 0.009)),
        (0.73, (0.282, 0.092, 0.019)),
        (0.89, (0.356, 0.142, 0.038)),
    ])

    black_paint = s.ramp(broad, [
        (0.18, (0.006, 0.008, 0.007)),
        (0.51, (0.019, 0.022, 0.020)),
        (0.83, (0.045, 0.046, 0.040)),
    ])

    steel = s.ramp(
        s.add(s.mul(pits, 0.54), s.mul(broad, 0.46)),
        [
            (0.16, (0.025, 0.029, 0.027)),
            (0.40, (0.071, 0.077, 0.071)),
            (0.63, (0.160, 0.168, 0.154)),
            (0.85, (0.298, 0.307, 0.285)),
        ]
    )

    edge = 0.0

    if kind in ('IRON', 'SHOE'):
        for level in (
            0.654, 0.686, 0.849, 1.788, 1.892,
            4.2835, 4.3865, 4.550, 4.869
        ):
            distance = s.absolute(s.sub(z, level))

            edge = s.maximum(
                edge, s.inverse(s.mask(distance, 0.002, 0.012))
            )

        for xpos in (2.563, 2.667, 2.078, 2.382):
            distance = s.absolute(s.sub(ax, xpos))

            edge = s.maximum(
                edge, s.inverse(s.mask(distance, 0.002, 0.011))
            )

    thresholds = {
        'IRON': (0.347, 0.535),
        'SHOE': (0.305, 0.480),
        'BOLT': (0.519, 0.673),
        'BLACK': (0.507, 0.680),
        'PAINT': (0.388, 0.558),
        'RIM': (0.365, 0.530),
        'HOOK': (0.365, 0.567),
        'POLISH': (0.616, 0.765),
        'GREASE': (0.582, 0.720),
    }

    rust = s.mask(
        s.add(field, s.mul(edge, 0.075)),
        *thresholds[kind]
    )

    exposure = s.add(s.mul(patch, 0.68), s.mul(pits, 0.32))

    fresh = s.mask(
        s.add(exposure, s.mul(edge, 0.132)), 0.608, 0.752
    )

    fresh = s.mul(fresh, s.mask(broad, 0.32, 0.64))

    oxide = s.mix(dark_scale, fresh_rust, s.mul(fresh, 0.91))

    if kind in ('IRON', 'SHOE', 'BLACK', 'GREASE'):
        substrate = s.mix(
            black_paint, steel,
            s.mul(s.mask(pits, 0.60, 0.76), 0.38)
        )
    else:
        substrate = steel

    color = s.mix(substrate, oxide, rust)
    metallic = s.sub(0.84, s.mul(rust, 0.77))

    rough = s.add(
        0.33, s.add(s.mul(scale, 0.18), s.mul(rust, 0.32))
    )

    missing = 0.0
    seam = 0.0

    if kind in ('PAINT', 'RIM'):
        coat = s.add(
            s.mul(broad, 0.43),
            s.add(s.mul(patch, 0.39), s.mul(scale, 0.18))
        )

        paint = s.ramp(coat, [
            (0.16, (0.081, 0.013, 0.004)),
            (0.34, (0.179, 0.029, 0.007)),
            (0.50, (0.310, 0.059, 0.013)),
            (0.65, (0.409, 0.105, 0.030)),
            (0.82, (0.508, 0.189, 0.072)),
        ])

        repaint = s.mask(
            s.noise(p, 19.0, 3.0, 0.63, 0.44),
            0.47, 0.57
        )

        paint = s.mix(
            paint, (0.244, 0.039, 0.008),
            s.mul(repaint, 0.36)
        )

        # Thin brown film where rust has bled through the enamel
        paint = s.mix(
            paint, (0.105, 0.034, 0.010),
            s.mul(s.mask(s.add(s.mul(patch, 0.55), s.mul(broad, 0.45)), 0.44, 0.62), 0.62)
        )

        dx = s.sub(ax, 1.78)
        dz = s.sub(z, HOIST_Z)
        radius = s.length2(dx, dz)

        rim = s.mask(radius, 0.073, 0.096)
        bolt_wear = 0.0

        for i in range(6):
            angle = PI / 6.0 + TAU * i / 6.0

            distance = s.length2(
                s.sub(dx, 0.063 * cos(angle)),
                s.sub(dz, 0.063 * sin(angle))
            )

            bolt_wear = s.maximum(
                bolt_wear,
                s.inverse(s.mask(distance, 0.006, 0.016))
            )

        scratches = s.maximum(
            s.mask(
                s.noise(
                    s.scaled(p, (241.0, 277.0, 43.0)),
                    1.0, 2.8, 0.62, 0.13
                ),
                0.641, 0.758
            ),
            s.mul(
                s.mask(
                    s.noise(
                        s.scaled(p, (39.0, 340.0, 295.0)),
                        1.0, 2.1, 0.52, 0.08
                    ),
                    0.66, 0.77
                ),
                0.73
            )
        )

        damage = s.add(
            s.mul(scale, 0.46),
            s.add(s.mul(patch, 0.33), s.mul(pits, 0.21))
        )

        damage = s.add(damage, s.mul(rim, 0.108))
        damage = s.add(damage, s.mul(bolt_wear, 0.121))
        damage = s.add(damage, s.mul(scratches, 0.139))

        if kind == 'RIM':
            missing = s.mask(damage, 0.476, 0.602)
        else:
            missing = s.mask(damage, 0.478, 0.548)

        primer = s.ramp(pits, [
            (0.18, (0.037, 0.039, 0.037)),
            (0.49, (0.093, 0.097, 0.091)),
            (0.80, (0.176, 0.172, 0.153)),
        ])

        undercoat = s.mix(
            primer, oxide, s.mask(damage, 0.468, 0.560)
        )

        color = s.mix(paint, undercoat, missing)
        metallic = s.mul(metallic, s.mul(missing, 0.72))

        rough = s.add(
            0.567, s.add(s.mul(patch, 0.16), s.mul(missing, 0.08))
        )

        right = s.op('GREATER_THAN', x, 0.0)
        center_y = s.add(-0.410, s.mul(right, 0.080))

        front = s.mask(s.sub(center_y, y), 0.048, 0.073)

        seam = s.inverse(
            s.mask(
                s.absolute(s.sub(radius, 0.0758)),
                0.00045, 0.0021
            )
        )

        seam = s.mul(seam, front)

        color = s.mix(
            color, (0.031, 0.021, 0.012),
            s.mul(seam, 0.74)
        )

        color = s.mix(
            color, (0.061, 0.023, 0.007),
            s.mul(bolt_wear, 0.46)
        )

        lateral = s.absolute(s.sub(s.absolute(dx), HAND_RADIUS))
        hand_outlet = s.inverse(s.mask(lateral, 0.007, 0.036))

        load_outlet = s.mul(
            s.inverse(s.mask(s.absolute(dx), 0.012, 0.034)),
            s.inverse(s.mask(s.sub(center_y, y), 0.0, 0.035))
        )

        outlet = s.maximum(hand_outlet, load_outlet)

        grease = s.mul(
            s.mask(s.sub(4.344, z), -0.003, 0.071),
            s.maximum(outlet, 0.38)
        )

        grease = s.mul(
            grease,
            s.add(0.42, s.mul(s.mask(patch, 0.22, 0.58), 0.58))
        )

        color = s.mix(
            color, (0.009, 0.008, 0.005),
            s.mul(grease, 0.94)
        )

        rough = s.sub(rough, s.mul(grease, 0.23))

    elif kind == 'GREASE':
        grease = s.mask(
            s.add(s.mul(broad, 0.54), s.mul(patch, 0.46)),
            0.24, 0.62
        )

        color = s.mix(
            color, (0.009, 0.009, 0.006),
            s.mul(grease, 0.90)
        )

        rough = s.add(0.27, s.mul(pits, 0.20))
        metallic = s.add(0.24, s.mul(pits, 0.43))

    elif kind == 'HOOK':
        dark_steel = s.mix(
            (0.035, 0.034, 0.029),
            (0.115, 0.105, 0.087),
            scale
        )

        color = s.mix(dark_steel, oxide, rust)
        rough = s.add(0.47, s.mul(pits, 0.28))
        metallic = s.sub(0.78, s.mul(rust, 0.60))

    elif kind == 'POLISH':
        rubbed = s.ramp(
            s.add(s.mul(pits, 0.6), s.mul(scale, 0.4)),
            [
                (0.19, (0.074, 0.078, 0.070)),
                (0.50, (0.190, 0.195, 0.177)),
                (0.82, (0.343, 0.350, 0.319)),
            ]
        )

        color = s.mix(rubbed, oxide, s.mul(rust, 0.27))
        metallic = s.sub(0.94, s.mul(rust, 0.22))
        rough = s.add(0.235, s.mul(fine, 0.20))

    bleed = s.mul(
        s.mask(runs, 0.58, 0.745),
        s.mask(broad, 0.42, 0.67)
    )

    color = s.mix(
        color, (0.077, 0.024, 0.008),
        s.mul(bleed, 0.36)
    )

    salt = s.mul(
        s.mask(pits, 0.645, 0.76),
        s.mask(patch, 0.49, 0.69)
    )

    color = s.mix(
        color, (0.284, 0.276, 0.248),
        s.mul(salt, 0.42)
    )

    wet = s.mask(s.noise(p, 8.1, 3.7, 0.69), 0.36, 0.66)
    rough = s.sub(rough, s.mul(wet, 0.105))

    height = s.add(
        s.mul(scale, 0.38),
        s.add(s.mul(pits, 0.44), s.mul(fine, 0.18))
    )

    height = s.add(height, s.mul(rust, 0.11))
    height = s.sub(height, s.mul(missing, 0.19))
    height = s.sub(height, s.mul(seam, 0.25))

    return s.finish(color, metallic, rough, height, 0.00063, 0.40)


def chain_material():
    s = Surface(
        "Chain | salt-weathered brown-grey steel",
        (0.075, 0.062, 0.047)
    )

    p = s.pos
    x, y, z = s.xyz

    contact = s.attribute("bearing")
    variation = s.attribute("link_age")

    broad = s.noise(p, 11.7, 4.0, 0.68, 0.26)
    patch = s.noise(p, 53.0, 4.0, 0.68, 0.28)
    pits = s.noise(p, 245.0, 3.7, 0.71, 0.13)
    micro = s.noise(p, 540.0, 2.2, 0.62)

    steel = s.ramp(
        s.add(
            s.mul(broad, 0.32),
            s.add(s.mul(patch, 0.38), s.mul(variation, 0.30))
        ),
        [
            (0.13, (0.026, 0.025, 0.022)),
            (0.36, (0.049, 0.046, 0.039)),
            (0.52, (0.080, 0.074, 0.063)),
            (0.70, (0.126, 0.119, 0.103)),
            (0.88, (0.157, 0.152, 0.139)),
        ]
    )

    oxide = s.ramp(
        s.add(s.mul(patch, 0.64), s.mul(pits, 0.36)),
        [
            (0.17, (0.019, 0.011, 0.006)),
            (0.40, (0.046, 0.024, 0.012)),
            (0.61, (0.091, 0.044, 0.020)),
            (0.82, (0.151, 0.062, 0.021)),
        ]
    )

    corrosion = s.add(
        s.mul(broad, 0.28),
        s.add(s.mul(patch, 0.46), s.mul(pits, 0.26))
    )

    corrosion = s.add(corrosion, s.mul(contact, 0.157))
    corrosion = s.add(corrosion, s.mul(variation, 0.048))
    rust = s.mask(corrosion, 0.453, 0.687)

    color = s.mix(steel, oxide, s.mul(rust, 0.88))

    grease = s.mul(
        s.mask(broad, 0.51, 0.70),
        s.add(0.26, s.mul(contact, 0.74))
    )

    grease = s.maximum(
        grease,
        s.mul(
            s.mask(z, 4.13, 4.32),
            s.mask(patch, 0.32, 0.61)
        )
    )

    color = s.mix(
        color, (0.013, 0.012, 0.009),
        s.mul(grease, 0.67)
    )

    metallic = s.sub(0.69, s.mul(rust, 0.51))

    rough = s.add(
        0.575,
        s.add(s.mul(pits, 0.123), s.mul(rust, 0.095))
    )

    rough = s.sub(rough, s.mul(grease, 0.062))
    rough = s.maximum(0.55, s.minimum(0.80, rough))

    height = s.add(
        s.mul(pits, 0.59),
        s.add(s.mul(micro, 0.28), s.mul(rust, 0.13))
    )

    return s.finish(color, metallic, rough, height, 0.00023, 0.29)


WOOD_POST = wood_material("Fir | creosoted uprights", 'POST')
WOOD_HEADER = wood_material("Fir | exposed header", 'HEADER')
WOOD_KNEE = wood_material("Fir | shoulder-cut knees", 'KNEE')
WOOD_RAIL = wood_material("Fir | lower tie rail", 'RAIL')
WOOD_END = end_grain_material()
CHECK = check_material()

IRON = metal_material("Iron | black paint and dark oxide scale", 'IRON')
SHOE = metal_material("Iron | wet post sockets", 'SHOE')
BOLT = metal_material("Steel | carriage bolts and anchors", 'BOLT')
BLACK = metal_material("Steel | blackened plates and swivel", 'BLACK')
PAINT = metal_material("Hoist | faded orange-red enamel", 'PAINT')
RIM = metal_material("Hoist | chipped rolled edges", 'RIM')
HOOK = metal_material("Steel | oxidized forged fittings", 'HOOK')
POLISH = metal_material("Steel | burnished hook bowl", 'POLISH')
GREASE = metal_material("Hoist | greased chain pockets", 'GREASE')
LINK = chain_material()


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []
face_details = []
face_smoothing = []

bearing_values = []
link_age_values = []
custom_vertex_normals = {}

triangles = 0


def vertex(p, contact=0.0, age=0.0, normal=None):
    index = len(verts)
    verts.append(tuple(p))
    bearing_values.append(float(contact))
    link_age_values.append(float(age))

    if normal is not None:
        custom_vertex_normals[index] = tuple(Vector(normal).normalized())

    return index


def face(indices, material, detail=1.0, smooth=False):
    global triangles

    ids = tuple(indices)

    if len(ids) < 3 or len(set(ids)) != len(ids):
        raise RuntimeError("Invalid polygon in TimberHoist")

    faces.append(ids)
    face_materials.append(material)
    face_details.append(float(detail))
    face_smoothing.append(bool(smooth))

    triangles += len(ids) - 2


def connect(a, b, material, detail=1.0, smooth=False):
    if len(a) != len(b):
        raise RuntimeError("Mismatched cross sections")

    for i in range(len(a)):
        j = (i + 1) % len(a)
        m = material[i] if isinstance(material, (tuple, list)) else material

        face((a[i], a[j], b[j], b[i]), m, detail, smooth)


def loft(rings, material, detail=1.0, smooth=False,
         bands=None, caps=None):
    for i in range(len(rings) - 1):
        m = bands[i] if bands is not None else material
        connect(rings[i], rings[i + 1], m, detail, smooth)

    c0, c1 = caps if caps is not None else (material, material)

    face(reversed(rings[0]), c0, detail)
    face(rings[-1], c1, detail)


def basis(axis):
    w = Vector(axis).normalized()
    ref = Z if abs(w.z) < 0.91 else Y
    u = ref.cross(w).normalized()

    return u, w.cross(u).normalized(), w


def turned(center, axis, profile, sides, material, detail,
           phase=0.0, smooth=True, bands=None, caps=None):
    p = Vector(center)
    u, v, w = basis(axis)
    rings = []

    for distance, radius in profile:
        ring = []

        for i in range(sides):
            a = phase + TAU * i / sides

            ring.append(vertex(
                p + w * distance
                + u * (cos(a) * radius)
                + v * (sin(a) * radius)
            ))

        rings.append(ring)

    loft(rings, material, detail, smooth, bands, caps)


def clipped_rect(hx, hy, c):
    c = min(c, hx * 0.8, hy * 0.8)

    return [
        (-hx + c, -hy),
        (hx - c, -hy),
        (hx, -hy + c),
        (hx, hy - c),
        (hx - c, hy),
        (-hx + c, hy),
        (-hx, hy - c),
        (-hx, -hy + c),
    ]


def plate(center, u, v, w, profiles, material, detail):
    p = Vector(center)
    rings = []

    for distance, hx, hy, c in profiles:
        rings.append([
            vertex(p + w * distance + u * a + v * b)
            for a, b in clipped_rect(hx, hy, c)
        ])

    loft(rings, material, detail)


def prism(center, u, v, w, outline, back, front,
          material, detail, front_scale=1.0):
    c = Vector(center)

    rings = [
        [
            vertex(c + u * a + v * b + w * back)
            for a, b in outline
        ],
        [
            vertex(
                c + u * (a * front_scale)
                + v * (b * front_scale) + w * front
            )
            for a, b in outline
        ]
    ]

    loft(rings, material, detail)


def stud(center, axis, radius, height, material,
         detail, sides=4, phase=0.0):
    p = Vector(center)
    u, v, w = basis(axis)

    base = []

    for i in range(sides):
        a = phase + TAU * i / sides

        base.append(vertex(
            p - w * 0.002
            + u * (cos(a) * radius)
            + v * (sin(a) * radius)
        ))

    tip = vertex(p + w * height)

    face(reversed(base), material, detail * 0.5)

    for i in range(sides):
        face(
            (base[i], base[(i + 1) % sides], tip),
            material, detail, True
        )


def tube_rings(points, radii, normal, sides, phase=0.0):
    pts = [Vector(p) for p in points]
    plane = Vector(normal).normalized()
    rings = []

    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = (
                (p - pts[i - 1]).normalized()
                + (pts[i + 1] - p).normalized()
            ).normalized()

        radial = plane.cross(tangent).normalized()
        binormal = tangent.cross(radial).normalized()

        radius = radii[i] if isinstance(radii, (list, tuple)) else radii

        if isinstance(radius, (tuple, list)):
            ra, rb = radius
        else:
            ra = rb = radius

        ring = []

        for j in range(sides):
            a = phase + TAU * j / sides

            ring.append(vertex(
                p + radial * (cos(a) * ra)
                + binormal * (sin(a) * rb)
            ))

        rings.append(ring)

    return rings


# ---------------------------------------------------------------------------
# Timber with tapered, wandering geometric checks
# ---------------------------------------------------------------------------

def timber(start, end, width, depth, u_axis, material,
           stations, cracks, bevel, detail, header=False):
    p0 = Vector(start)
    p1 = Vector(end)

    axis = (p1 - p0).normalized()
    length = (p1 - p0).length

    u = Vector(u_axis)
    u = (u - axis * axis.dot(u)).normalized()
    v = axis.cross(u).normalized()

    rings = []
    ring_points = []
    end_inserts = [{}, {}]

    for i, fraction in enumerate(stations):
        at_end = i == 0 or i == len(stations) - 1
        shrink = rng.uniform(0.002, 0.0052) if at_end else 0.0

        hx = width * 0.5 - shrink + rng.uniform(-0.0015, 0.0015)
        hy = depth * 0.5 - shrink + rng.uniform(-0.0014, 0.0014)

        center = p0 + axis * (length * fraction)

        if not at_end:
            center += u * rng.uniform(-0.0026, 0.0026)
            center += v * rng.uniform(-0.0021, 0.0021)

        corners = [
            bevel * rng.uniform(0.56, 1.58) for _ in range(4)
        ]

        if at_end:
            corners[rng.randrange(4)] *= 1.46

        coords = [
            (-hx + corners[0], -hy),
            (hx - corners[1], -hy),
            (hx, -hy + corners[1]),
            (hx, hy - corners[2]),
            (hx - corners[2], hy),
            (-hx + corners[3], hy),
            (-hx, hy - corners[3]),
            (-hx, -hy + corners[0]),
        ]

        roll = rng.uniform(-0.0076, 0.0076)
        ru = u * cos(roll) + v * sin(roll)
        rv = v * cos(roll) - u * sin(roll)

        points = [
            center + ru * a + rv * b for a, b in coords
        ]

        ring_points.append(points)
        rings.append([vertex(p) for p in points])

    crack_map = {}

    for spec in cracks:
        bay, edge = spec[:2]

        if (bay, edge) in crack_map:
            raise RuntimeError("Overlapping timber crack definitions")

        crack_map[(bay, edge)] = spec[2:]

    for bay in range(len(rings) - 1):
        for edge in range(8):
            j = (edge + 1) % 8

            a = rings[bay][edge]
            b = rings[bay][j]
            c = rings[bay + 1][j]
            d = rings[bay + 1][edge]

            midz = (
                ring_points[bay][edge].z
                + ring_points[bay + 1][edge].z
            ) * 0.5

            weight = detail if midz < 3.15 else (
                0.50 if midz < 3.76 else 0.30
            )

            spec = crack_map.get((bay, edge))

            if spec is None:
                face((a, b, c, d), material, weight)
                continue

            location, start_f, end_f, opening, cut_depth, end_index = spec

            reverse = end_index == 1
            near_i, far_i = (
                (bay + 1, bay) if reverse else (bay, bay + 1)
            )

            A = rings[near_i][edge]
            B = rings[near_i][j]
            C = rings[far_i][j]
            D = rings[far_i][edge]

            pa = ring_points[near_i][edge]
            pb = ring_points[near_i][j]
            pc = ring_points[far_i][j]
            pd = ring_points[far_i][edge]

            def surface_point(t, q):
                return pa.lerp(pd, t).lerp(pb.lerp(pc, t), q)

            def emit(ids, mat):
                face(reversed(ids) if reverse else ids, mat, weight)

            if end_index is None:
                steps = (0.0, 0.17, 0.39, 0.61, 0.84, 1.0)
                widths = (0.0, 0.39, 0.88, 1.0, 0.38, 0.0)
            else:
                steps = (0.0, 0.22, 0.49, 0.76, 1.0)
                widths = (0.47, 0.83, 1.0, 0.42, 0.0)

            drift = rng.uniform(-0.008, 0.008)
            phase = rng.uniform(0.0, TAU)
            amplitude = rng.uniform(0.0014, 0.0036)

            left = []
            right = []
            roots = []

            for k, fraction in enumerate(steps):
                axial = start_f + (end_f - start_f) * fraction

                tangent = (
                    pb.lerp(pc, axial) - pa.lerp(pd, axial)
                ).normalized()

                into = axis.cross(tangent).normalized()

                offset = (
                    drift * fraction
                    + amplitude * sin(phase + fraction * 5.3)
                    + rng.uniform(-0.00085, 0.00085)
                )

                center = surface_point(axial, location) + tangent * offset

                if widths[k] == 0.0:
                    tip = vertex(center)
                    left.append(tip)
                    right.append(tip)
                    roots.append(tip)
                    continue

                width_here = opening * widths[k]

                if k not in (0, len(steps) - 1):
                    width_here *= rng.uniform(0.88, 1.0)

                l = vertex(center - tangent * (width_here * 0.5))
                r = vertex(center + tangent * (width_here * 0.5))

                if k == 0 and header and end_index is not None:
                    heart_position = Vector((
                        center.x,
                        0.032 if end_index else -0.047,
                        4.741 if end_index else 4.678,
                    ))

                    radial = heart_position - center
                    radial -= axis * radial.dot(axis)
                    root_position = center + radial * 0.934

                else:
                    root_position = (
                        center
                        + into * (cut_depth * (0.30 + 0.70 * widths[k]))
                        + tangent * rng.uniform(-0.0006, 0.0006)
                    )

                root = vertex(root_position)

                left.append(l)
                right.append(r)
                roots.append(root)

            if end_index is None:
                emit((A, B, left[0]), material)
            else:
                end_inserts[end_index][edge] = [
                    left[0], roots[0], right[0]
                ]

            emit((D, left[-1], C), material)

            middle = (len(steps) - 1) // 2

            for k in range(len(steps) - 1):
                l0, l1 = left[k], left[k + 1]
                r0, r1 = right[k], right[k + 1]
                g0, g1 = roots[k], roots[k + 1]

                left_corner = A if k < middle else D
                right_corner = B if k < middle else C

                emit((left_corner, l0, l1), material)
                emit((right_corner, r1, r0), material)

                if l0 == r0:
                    emit((l0, g1, l1), CHECK)
                    emit((r0, r1, g1), CHECK)

                elif l1 == r1:
                    emit((l0, g0, l1), CHECK)
                    emit((g0, r0, r1), CHECK)

                else:
                    emit((l0, g0, g1, l1), CHECK)
                    emit((g0, r0, r1, g1), CHECK)

            emit((A, left[middle], D), material)
            emit((B, C, right[middle]), material)

    for end_index, ri in ((0, 0), (1, len(rings) - 1)):
        perimeter = []

        for edge in range(8):
            perimeter.append(rings[ri][edge])
            perimeter.extend(end_inserts[end_index].get(edge, []))

        position = p0 if end_index == 0 else p1

        if header:
            heart = vertex((
                position.x,
                0.032 if end_index else -0.047,
                4.741 if end_index else 4.678,
            ))

            for i in range(len(perimeter)):
                j = (i + 1) % len(perimeter)
                ids = (heart, perimeter[i], perimeter[j])

                face(
                    ids if end_index else reversed(ids),
                    WOOD_END, 0.50
                )

        else:
            face(
                reversed(perimeter) if not end_index else perimeter,
                material, 0.30 if position.z > 3.6 else 0.44
            )


# Each crack resides on a single continuous timber face.
# Widths are measured at the widest part of the opening.

timber(
    (-2.795, 0.0, 4.710),
    (2.795, 0.0, 4.710),
    0.420, 0.310, Y, WOOD_HEADER,
    (0.0, 0.245, 0.767, 1.0),
    [
        (0, 6, 0.237, 0.0, 0.80, 0.0077, 0.026, 0),
        (0, 0, 0.736, 0.0, 0.36, 0.0059, 0.021, 0),
        (0, 4, 0.338, 0.0, 0.54, 0.0065, 0.024, 0),
        (1, 6, 0.685, 0.11, 0.468, 0.0066, 0.023, None),
        (1, 2, 0.307, 0.56, 0.882, 0.0051, 0.021, None),
        (1, 0, 0.472, 0.27, 0.533, 0.0048, 0.019, None),
        (2, 2, 0.646, 0.0, 0.80, 0.0074, 0.026, 1),
        (2, 4, 0.182, 0.0, 0.36, 0.0049, 0.020, 1),
        (2, 6, 0.710, 0.0, 0.87, 0.0069, 0.023, 1),
    ],
    0.0143, 0.30, True
)

for sign in (-1, 1):
    px = sign * 2.23
    py = sign * 0.05

    if sign < 0:
        cracks = [
            (0, 0, 0.226, 0.102, 0.605, 0.0076, 0.025, None),
            (0, 2, 0.684, 0.254, 0.823, 0.0066, 0.024, None),
            (0, 6, 0.362, 0.101, 0.392, 0.0048, 0.017, None),
            (0, 4, 0.781, 0.564, 0.928, 0.0052, 0.021, None),
            (1, 0, 0.709, 0.142, 0.536, 0.0064, 0.021, None),
            (1, 2, 0.275, 0.364, 0.831, 0.0058, 0.023, None),
            (1, 4, 0.385, 0.0, 0.382, 0.0060, 0.024, 1),
        ]
    else:
        cracks = [
            (0, 0, 0.754, 0.135, 0.625, 0.0072, 0.027, None),
            (0, 6, 0.321, 0.382, 0.897, 0.0062, 0.023, None),
            (0, 2, 0.686, 0.102, 0.385, 0.0050, 0.018, None),
            (0, 4, 0.258, 0.485, 0.910, 0.0065, 0.022, None),
            (1, 0, 0.331, 0.104, 0.643, 0.0070, 0.025, None),
            (1, 6, 0.681, 0.272, 0.694, 0.0055, 0.019, None),
            (1, 2, 0.390, 0.0, 0.319, 0.0058, 0.021, 1),
        ]

    timber(
        (px, py, 0.670),
        (px, py, 4.568),
        0.280, 0.290, X, WOOD_POST,
        (0.0, 0.486 if sign < 0 else 0.544, 1.0),
        cracks,
        0.0125, 1.0
    )

timber(
    (-2.230, -0.050, 1.840),
    (2.230, 0.050, 1.840),
    0.210, 0.140, Y, WOOD_RAIL,
    (0.0, 0.462, 1.0),
    [
        (0, 6, 0.339, 0.082, 0.533, 0.0054, 0.017, None),
        (1, 2, 0.673, 0.406, 0.832, 0.0050, 0.018, None),
        (1, 6, 0.656, 0.123, 0.365, 0.0042, 0.015, None),
    ],
    0.0090, 1.0
)


# ---------------------------------------------------------------------------
# Solid shoulder-cut diagonal timbers
# ---------------------------------------------------------------------------

def solid_knee(sign):
    cy = sign * 0.040

    outline = [
        (1.337, 4.568),
        (1.474, 4.568),
        (2.116, 3.753),
        (2.116, 3.538),
    ]

    def inset(poly, distance):
        out = []

        area = sum(
            poly[i][0] * poly[(i + 1) % len(poly)][1]
            - poly[(i + 1) % len(poly)][0] * poly[i][1]
            for i in range(len(poly))
        )

        orientation = 1.0 if area > 0.0 else -1.0

        for i in range(len(poly)):
            a = Vector(poly[(i - 1) % len(poly)])
            b = Vector(poly[i])
            c = Vector(poly[(i + 1) % len(poly)])

            e0 = (b - a).normalized()
            e1 = (c - b).normalized()

            n0 = Vector((-e0.y, e0.x)) * orientation
            n1 = Vector((-e1.y, e1.x)) * orientation
            dn = n0 + n1

            out.append(
                b + dn * (distance / max(0.28, dn.dot(n0)))
            )

        return out

    inner = inset(outline, 0.0075)
    rings = []

    for yd, poly in (
        (-0.088, inner),
        (-0.080, outline),
        (0.080, outline),
        (0.088, inner),
    ):
        rings.append([
            vertex((sign * pt[0], cy + yd, pt[1]))
            for pt in poly
        ])

    face(reversed(rings[0]), WOOD_KNEE, 0.40)
    face(rings[-1], WOOD_KNEE, 0.33)

    connect(rings[0], rings[1], WOOD_KNEE, 0.38)
    connect(rings[1], rings[2], WOOD_KNEE, 0.30)
    connect(rings[2], rings[3], WOOD_KNEE, 0.34)


for sign in (-1, 1):
    solid_knee(sign)


# ---------------------------------------------------------------------------
# Dock shoes, folded straps, through bolts and binding irons
# ---------------------------------------------------------------------------

def carriage_bolt(position, direction, size, detail,
                  washer_material=IRON, high=False):
    p = Vector(position)
    u, v, w = basis(direction)

    tilt = rng.uniform(-0.062, 0.062)
    ru = u * cos(tilt) + v * sin(tilt)
    rv = v * cos(tilt) - u * sin(tilt)

    front = w.y < 0.0

    if high:
        half = size * 0.5
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

        outer = [
            vertex(
                p - w * 0.0035
                + ru * (a * half) + rv * (b * half)
            )
            for a, b in corners
        ]

        head = [
            vertex(
                p + w * 0.0090
                + ru * (a * size * 0.204)
                + rv * (b * size * 0.204)
            )
            for a, b in corners
        ]

        face(reversed(outer), washer_material, 0.18)
        connect(outer, head, washer_material, detail)

        if front:
            tip = vertex(p + w * (0.0090 + size * 0.135))

            for i in range(4):
                face(
                    (head[i], head[(i + 1) % 4], tip),
                    BOLT, detail, True
                )
        else:
            face(head, BOLT, detail)

        return

    profiles = (
        [(-0.007, 1.0), (0.0064, 0.944)]
        if front else [(-0.0055, 1.0)]
    )

    square = []

    for depth, factor in profiles:
        r = size * factor * 0.5

        square.append([
            vertex(
                p + w * depth + ru * (a * r) + rv * (b * r)
            )
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ])

    face(reversed(square[0]), washer_material, detail * 0.5)

    if front:
        connect(square[0], square[1], washer_material, detail)

    segments = 6 if front else 5
    radius = size * 0.295
    phase = -3.0 * PI / 4.0

    head = [
        vertex(
            p + w * 0.0075
            + ru * (radius * cos(phase + TAU * i / segments))
            + rv * (radius * sin(phase + TAU * i / segments))
        )
        for i in range(segments)
    ]

    outer = square[-1]
    i = 0
    j = 0

    while i < 4 or j < segments:
        next_o = (i + 1) / 4.0 if i < 4 else 2.0
        next_h = (j + 1) / segments if j < segments else 2.0

        if abs(next_o - next_h) < 1.0e-7:
            face((
                outer[i % 4], outer[(i + 1) % 4],
                head[(j + 1) % segments], head[j % segments]
            ), washer_material, detail)

            i += 1
            j += 1

        elif next_o < next_h:
            face((
                outer[i % 4], outer[(i + 1) % 4],
                head[j % segments]
            ), washer_material, detail)

            i += 1

        else:
            face((
                outer[i % 4], head[(j + 1) % segments],
                head[j % segments]
            ), washer_material, detail)

            j += 1

    apex = vertex(p + w * (0.0075 + radius * 0.62))

    for i in range(segments):
        face((
            head[i], head[(i + 1) % segments], apex
        ), BOLT, detail, True)


def cranked_strap(sign):
    sy = -sign
    bx = 2.36 if sign > 0 else -2.38
    px = sign * 2.23

    stations = [
        (bx, 0.2070, 4.796, 0.2220, 4.796, 0.046),
        (bx, 0.2070, 4.558, 0.2220, 4.544, 0.046),
        (px + sign * 0.042, 0.1390, 4.558,
         0.1390, 4.544, 0.045),
        (px, 0.0920, 4.558, 0.1070, 4.544, 0.045),
        (px, 0.0920, 4.365, 0.1070, 4.365, 0.045),
    ]

    rings = []

    for cx, yi, zi, yo, zo, half in stations:
        rings.append([
            vertex((cx - half, sy * yi, zi)),
            vertex((cx + half, sy * yi, zi)),
            vertex((cx + half, sy * yo, zo)),
            vertex((cx - half, sy * yo, zo)),
        ])

    loft(rings, IRON, 0.30)


for sign in (-1, 1):
    px = sign * 2.23
    py = sign * 0.05
    origin = Vector((px, py, 0.0))

    plate(origin, X, Y, Z, [
        (0.650, 0.209, 0.209, 0.023),
        (0.687, 0.206, 0.206, 0.019),
    ], SHOE, 0.90)

    plate(origin, X, Y, Z, [
        (0.680, 0.164, 0.170, 0.020),
        (0.850, 0.151, 0.157, 0.012),
    ], SHOE, 1.0)

    for sx in (-1, 1):
        for sy in (-1, 1):
            anchor = Vector((
                px + sx * 0.174, py + sy * 0.174, 0.0
            ))

            turned(anchor, Z, [
                (0.683, 0.0240),
                (0.716, 0.0205),
            ], 5, BOLT, 0.92, rng.uniform(0.0, 0.8), False)

    for sy in (-1, 1):
        carriage_bolt(
            (px, py + sy * 0.159, 0.775),
            Y * sy, 0.069, 0.96, SHOE
        )

    for level, height in ((1.840, 0.104), (4.335, 0.103)):
        weight = 1.0 if level < 3.0 else 0.30

        plate(origin, X, Y, Z, [
            (level - height * 0.5, 0.1535, 0.1590, 0.015),
            (level + height * 0.5, 0.1515, 0.1575, 0.014),
        ], IRON, weight)

        for sy in (-1, 1):
            carriage_bolt(
                (px, py + sy * 0.158, level),
                Y * sy, 0.072, weight, SHOE,
                high=level > 3.0
            )

    bx = sign * (2.615 + rng.uniform(-0.009, 0.009))

    plate(Vector((bx, 0.0, 4.710)), Y, Z, X, [
        (-0.052, 0.2210, 0.1652, 0.019),
        (0.052, 0.2200, 0.1645, 0.018),
    ], IRON, 0.28)

    cranked_strap(sign)

    for kx, kz in ((1.544, 4.350), (2.006, 3.760)):
        for sy in (-1, 1):
            carriage_bolt(
                (sign * kx, sign * 0.040 + sy * 0.088, kz),
                Y * sy, 0.059, 0.40, IRON, high=True
            )

for bx in (-2.38, -1.43, -0.48, 0.47, 1.41, 2.36):
    for sy in (-1, 1):
        saddle = (
            (bx == 2.36 and sy == -1)
            or (bx == -2.38 and sy == 1)
        )

        depth = 0.2200 if saddle else 0.2085

        carriage_bolt(
            (bx, sy * depth, 4.710),
            Y * sy, 0.085, 0.30, IRON, high=True
        )


structure_triangles = triangles


# ---------------------------------------------------------------------------
# Hoist positions and mechanisms
# ---------------------------------------------------------------------------

HOISTS = [
    {
        "sign": -1,
        "cx": -1.780,
        "cy": -0.040 - HOIST_FORWARD_OFFSET,
        "bottom": 2.150,
    },
    {
        "sign": 1,
        "cx": 1.780,
        "cy": 0.040 - HOIST_FORWARD_OFFSET,
        "bottom": 2.470,
    },
]


def latch(start, end, width, depth, material, detail):
    a = Vector(start)
    b = Vector(end)

    axis = (b - a).normalized()
    normal = Y.cross(axis).normalized()

    rings = []

    for p, factor in ((a, 1.0), (b, 0.63)):
        rings.append([
            vertex(p - Y * (width * factor) - normal * depth),
            vertex(p + Y * (width * factor) - normal * depth),
            vertex(p + normal * depth),
        ])

    loft(rings, material, detail)


# ---------------------------------------------------------------------------
# Front projecting forged suspension brackets
# ---------------------------------------------------------------------------

def suspension_bracket(cx, cy):
    outer = [
        (cy + 0.024, 4.489),
        (-0.198, 4.586),
        (-0.198, 4.746),
        (cy - 0.024, 4.609),
        (cy - 0.050, 4.565),
        (cy - 0.043, 4.502),
    ]

    inner = [
        (cy + 0.014, 4.510),
        (cy + 0.033, 4.535),
        (cy + 0.020, 4.574),
        (cy - 0.014, 4.578),
        (cy - 0.032, 4.548),
        (cy - 0.020, 4.513),
    ]

    outside = []
    inside = []

    for side in (-1, 1):
        xx = cx + 0.0125 * side

        outside.append([
            vertex((xx, yy, zz))
            for yy, zz in outer
        ])

        inside.append([
            vertex((xx, yy, zz))
            for yy, zz in inner
        ])

    connect(outside[0], outside[1], IRON, 0.32)
    connect(inside[1], inside[0], HOOK, 0.39, True)

    for side in (0, 1):
        for i in range(6):
            j = (i + 1) % 6

            ids = (
                outside[side][i], outside[side][j],
                inside[side][j], inside[side][i]
            )

            face(ids if side else reversed(ids), IRON, 0.34)

    prism(
        (cx, -0.211, 4.659), X, Z, -Y,
        [
            (-0.069, -0.090),
            (0.069, -0.090),
            (0.069, 0.090),
            (-0.069, 0.090),
        ],
        -0.009, 0.012, IRON, 0.30, 0.972
    )

    for sx in (-1, 1):
        stud(
            (cx + sx * 0.046, -0.223, 4.695),
            -Y, 0.0145, 0.0110,
            BOLT, 0.33, 4, PI / 4.0 + sx * 0.12
        )


def upper_hook(cx, cy, sign):
    mirror = -1.0 if sign > 0 else 1.0

    profile = [
        (0.000, 4.428, 0.0130),
        (0.000, 4.454, 0.0130),
        (-0.012, 4.466, 0.0130),
        (-0.026, 4.480, 0.0125),
        (-0.029, 4.497, 0.0122),
        (-0.019, 4.514, 0.0120),
        (-0.002, 4.522, 0.0119),
        (0.015, 4.519, 0.0105),
        (0.027, 4.506, 0.0087),
        (0.029, 4.490, 0.0065),
        (0.024, 4.478, 0.0038),
    ]

    points = [
        (cx + mirror * dx, cy, zz)
        for dx, zz, radius in profile
    ]

    rings = tube_rings(
        points,
        [radius for dx, zz, radius in profile],
        Y, 5, PI / 5.0
    )

    loft(rings, HOOK, 0.42, True)

    turned(
        (cx, cy, 0.0), Z,
        [
            (4.423, 0.0210),
            (4.444, 0.0215),
            (4.450, 0.0150),
        ],
        8, BLACK, 0.46, PI / 8.0,
        True, [BLACK, HOOK]
    )

    latch(
        (cx - mirror * 0.009, cy - 0.001, 4.461),
        (cx + mirror * 0.025, cy - 0.001, 4.481),
        0.0050, 0.0028, BOLT, 0.43
    )


# ---------------------------------------------------------------------------
# Flanged gear case, pressed guard and exposed pocket wheel
# ---------------------------------------------------------------------------

def cast_hoist(cx, cy, sign):
    c = Vector((cx, cy, HOIST_Z))
    sides = 24

    def point(i, distance, radius):
        a = TAU * i / sides

        return (
            c - Y * distance
            + X * (radius * cos(a))
            + Z * (radius * sin(a))
        )

    def ring(distance, radius):
        return [
            vertex(point(i, distance, radius))
            for i in range(sides)
        ]

    # The round, mostly cylindrical case has a shallow rear flange,
    # a narrow drive barrel and a folded front cover.

    rear_face = ring(-0.0800, 0.0800)
    rear_flange = ring(-0.0690, 0.0950)
    rear_shoulder = ring(-0.0540, 0.0950)
    barrel_start = ring(-0.0475, 0.0780)
    barrel_end = ring(0.0210, 0.0795)

    guard_edge = ring(0.0570, 0.0980)
    guard_roll = ring(0.0750, 0.0970)
    lip_outer = ring(0.0820, 0.0890)
    lip_inner = ring(0.0820, 0.0780)
    cover_face = ring(0.0775, 0.0755)

    face(reversed(rear_face), PAINT, 0.35)

    connect(rear_face, rear_flange, PAINT, 0.43, True)
    connect(rear_flange, rear_shoulder, RIM, 0.45, True)
    connect(rear_shoulder, barrel_start, BLACK, 0.45, True)
    connect(barrel_start, barrel_end, PAINT, 0.48, True)

    # Expose the toothed hand-chain wheel through the lower sector of
    # the guard. The recessed wheel is part of a closed stepped shell.

    start = 12
    stop = 24

    wheel_back = []
    wheel_front = []

    for i in range(start, stop + 1):
        radius = 0.0550 if i % 2 else 0.0665

        wheel_back.append(vertex(
            point(i, 0.0230, radius)
        ))

        wheel_front.append(vertex(
            point(i, 0.0545, radius)
        ))

    for i in range(sides):
        j = (i + 1) % sides

        if start <= i < stop:
            k = i - start

            face((
                barrel_end[i], barrel_end[j],
                wheel_back[k + 1], wheel_back[k]
            ), BLACK, 0.52)

            face((
                wheel_back[k], wheel_back[k + 1],
                wheel_front[k + 1], wheel_front[k]
            ), GREASE if i % 2 else HOOK, 0.60)

            face((
                wheel_front[k], wheel_front[k + 1],
                guard_edge[j], guard_edge[i]
            ), BLACK, 0.55)

        else:
            face((
                barrel_end[i], barrel_end[j],
                guard_edge[j], guard_edge[i]
            ), RIM, 0.50, True)

    face((
        barrel_end[start], wheel_back[0],
        wheel_front[0], guard_edge[start]
    ), RIM, 0.48)

    face((
        guard_edge[0], wheel_front[-1],
        wheel_back[-1], barrel_end[0]
    ), RIM, 0.48)

    connect(guard_edge, guard_roll, PAINT, 0.56, True)
    connect(guard_roll, lip_outer, RIM, 0.58, True)
    connect(lip_outer, lip_inner, RIM, 0.60, False)
    connect(lip_inner, cover_face, RIM, 0.60, True)

    # Unbroken flat centre reserved for the game's applied plate.
    face(cover_face, PAINT, 1.0)

    for index in range(6):
        angle = PI / 6.0 + index * PI / 3.0

        position = (
            c + X * (cos(angle) * 0.063)
            + Z * (sin(angle) * 0.063)
        )

        turned(
            position, -Y,
            [(0.0755, 0.0074), (0.0805, 0.0068)],
            6, BOLT, 0.61,
            angle + rng.uniform(-0.34, 0.34), False
        )

    for index in range(3):
        angle = PI / 6.0 + index * TAU / 3.0

        position = (
            c + X * (cos(angle) * 0.065)
            + Z * (sin(angle) * 0.065)
            + Y * 0.080
        )

        stud(position, Y, 0.0070, 0.0050,
             BOLT, 0.35, 4, angle)

    # Cast guide cheeks at the load-chain outlet.

    for side in (-1, 1):
        prism(
            c + X * (side * 0.0155),
            Y, Z, X,
            [
                (0.005, -0.061),
                (0.042, -0.061),
                (0.040, -0.085),
                (0.013, -0.090),
                (0.004, -0.079),
            ],
            -0.0045, 0.0045,
            BLACK, 0.56
        )


# ---------------------------------------------------------------------------
# Load swivels, cheek plates and forged hooks
# ---------------------------------------------------------------------------

def lower_swivel(cx, cy, bottom, sign):
    center = Vector((cx, cy + LOAD_Y, bottom))

    turned(
        center, Z,
        [
            (0.1290, 0.0180),
            (0.1370, 0.0230),
            (0.1540, 0.0230),
        ],
        8, BLACK, 1.0, PI / 8.0,
        True, [HOOK, BLACK], (HOOK, BLACK)
    )

    cheek_outline = [
        (-0.0150, 0.1440),
        (0.0150, 0.1440),
        (0.0185, 0.1900),
        (0.0115, 0.2055),
        (-0.0115, 0.2055),
        (-0.0185, 0.1900),
    ]

    for side in (-1, 1):
        prism(
            center + X * (side * 0.0110),
            Y, Z, X,
            cheek_outline,
            -0.0046, 0.0046,
            BLACK, 1.0
        )

    turned(
        center + Z * PIN_HEIGHT, X,
        [
            (-0.0190, 0.0050),
            (0.0190, 0.0050),
        ],
        6, BOLT, 1.0, PI / 6.0,
        True, None, (BOLT, BOLT)
    )

    mirror = 1.0 if sign < 0 else -1.0

    # The extended shank passes into the swivel collar.
    # Fourteen curved spans carry an eight-sided forged section.

    profile = [
        (0.0000, 0.1440, 0.0128, 0.0124),
        (0.0000, 0.1190, 0.0130, 0.0124),
        (-0.0035, 0.0990, 0.0136, 0.0127),
        (-0.0170, 0.0830, 0.0143, 0.0130),
        (-0.0290, 0.0700, 0.0148, 0.0134),
        (-0.0355, 0.0555, 0.0154, 0.0138),
        (-0.0358, 0.0410, 0.0157, 0.0140),
        (-0.0300, 0.0285, 0.0157, 0.0140),
        (-0.0195, 0.0194, 0.0156, 0.0138),
        (-0.0050, 0.0155, 0.0153, 0.0134),
        (0.0103, 0.0169, 0.0139, 0.0125),
        (0.0228, 0.0241, 0.0119, 0.0109),
        (0.0302, 0.0358, 0.0096, 0.0090),
        (0.0315, 0.0491, 0.0069, 0.0066),
        (0.0260, 0.0630, 0.0032, 0.0035),
    ]

    hook_y = center.y - 0.0018

    points = [
        Vector((cx + mirror * dx, hook_y, bottom + dz))
        for dx, dz, ra, rb in profile
    ]

    rings = tube_rings(
        points,
        [(ra, rb) for dx, dz, ra, rb in profile],
        Y, 8, PI / 8.0
    )

    bowl_center = Vector((cx, hook_y, bottom + 0.052))

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]

        for j in range(8):
            k = (j + 1) % 8

            v0 = Vector(verts[a[j]])
            v1 = Vector(verts[a[k]])

            mid = (v0 + v1) * 0.5
            radial = (mid - points[i]).normalized()
            toward_bowl = (bowl_center - points[i]).normalized()

            material = HOOK

            if 5 <= i <= 11 and radial.dot(toward_bowl) > 0.55:
                material = POLISH

            face(
                (a[j], a[k], b[k], b[j]),
                material, 1.0, True
            )

    face(reversed(rings[0]), HOOK, 0.55)
    face(rings[-1], HOOK, 1.0)

    latch(
        (cx - mirror * 0.006, hook_y, bottom + 0.097),
        (cx + mirror * 0.026, hook_y, bottom + 0.061),
        0.0057, 0.0030, BOLT, 1.0
    )

    turned(
        (cx - mirror * 0.006, hook_y, bottom + 0.097),
        Y,
        [(-0.0140, 0.0033), (0.0140, 0.0033)],
        5, BOLT, 1.0, 0.17, True
    )


for h in HOISTS:
    suspension_bracket(h["cx"], h["cy"])
    upper_hook(h["cx"], h["cy"], h["sign"])
    cast_hoist(h["cx"], h["cy"], h["sign"])
    lower_swivel(
        h["cx"], h["cy"], h["bottom"], h["sign"]
    )


hardware_triangles = triangles - structure_triangles


# ---------------------------------------------------------------------------
# Dimensioned individual short-link chains
# ---------------------------------------------------------------------------

LOAD_LENGTH = 0.040
LOAD_WIDTH = 0.027
LOAD_WIRE = 0.008
LOAD_PITCH = LOAD_LENGTH - 2.0 * LOAD_WIRE

HAND_LENGTH = 0.032
HAND_WIDTH = 0.020
HAND_WIRE = 0.005
HAND_PITCH = HAND_LENGTH - 2.0 * HAND_WIRE

BIGHT_LINKS = 8

chain_random = random.Random(48261)
chain_start_triangles = triangles
link_count = 0

# A link is an independently closed toroidal shell.
# The close links have rounded outer shoulders and clipped inner corners.
# Distant links retain the same outside dimensions, eye, pitch and wire
# depth using a reduced cross section. Analytic corner normals preserve
# the change in curvature around the wire.


def chain_link(center, long_axis, short_axis, hand, quality, detail):
    global link_count

    c = Vector(center)
    along = Vector(long_axis).normalized()

    across = Vector(short_axis)
    across = (across - along * across.dot(along)).normalized()

    normal = across.cross(along).normalized()

    if hand:
        length = HAND_LENGTH
        width = HAND_WIDTH
        wire = HAND_WIRE
    else:
        length = LOAD_LENGTH
        width = LOAD_WIDTH
        wire = LOAD_WIRE

    h = length * 0.5
    w = width * 0.5
    r = wire * 0.5

    inner_w = w - wire
    inner_h = h - wire
    straight = h - w

    age = chain_random.uniform(0.14, 0.87)

    def outward(lateral, axial):
        cap_z = max(-straight, min(straight, axial))

        radial = across * lateral + along * (axial - cap_z)

        if radial.length_squared < 1.0e-14:
            radial = across.copy()

        return radial.normalized()

    def contour(profile, depth, outer):
        result = []

        for lateral, axial in profile:
            radial = outward(lateral, axial)

            if outer:
                n = radial
                contact = max(
                    0.0,
                    (abs(axial) - straight) /
                    max(0.0001, h - straight)
                ) * 0.58
            else:
                side = 1.0 if depth > 0.0 else -1.0
                n = (normal * side - radial * 0.51).normalized()

                contact = max(
                    0.0,
                    (abs(axial) - straight * 0.43) /
                    max(0.0001, inner_h - straight * 0.43)
                )

            result.append(vertex(
                c + across * lateral + along * axial + normal * depth,
                min(1.0, contact), age, n
            ))

        return result

    # Eight outer stations approximate the two semicircular crowns.
    # Every outside contour reaches the specified bounding dimensions.

    if quality >= 1:
        shoulder_z = straight + w * 0.26
        crown_x = w * 0.415

        outer_profile = [
            (-crown_x, -h),
            (crown_x, -h),
            (w, -shoulder_z),
            (w, shoulder_z),
            (crown_x, h),
            (-crown_x, h),
            (-w, shoulder_z),
            (-w, -shoulder_z),
        ]
    else:
        shoulder_z = straight + w * 0.39

        outer_profile = [
            (0.0, -h),
            (w, -shoulder_z),
            (w, shoulder_z),
            (0.0, h),
            (-w, shoulder_z),
            (-w, -shoulder_z),
        ]

    outer = contour(outer_profile, 0.0, True)

    if quality >= 2:
        crown_in = min(inner_w * 0.83, r * 1.055)
        shoulder_in = inner_h - min(inner_w * 0.45, r * 0.53)

        inner_profile = [
            (-crown_in, -inner_h),
            (crown_in, -inner_h),
            (inner_w, -shoulder_in),
            (inner_w, shoulder_in),
            (crown_in, inner_h),
            (-crown_in, inner_h),
            (-inner_w, shoulder_in),
            (-inner_w, -shoulder_in),
        ]

    else:
        inner_profile = [
            (inner_w, -inner_h),
            (inner_w, inner_h),
            (-inner_w, inner_h),
            (-inner_w, -inner_h),
        ]

    front = contour(inner_profile, r, False)
    back = contour(inner_profile, -r, False)

    if quality >= 2:
        connect(outer, front, LINK, detail, True)
        connect(back, outer, LINK, detail, True)

    elif quality == 1:
        def annulus8(inner, flip):
            polygons = [
                (outer[0], outer[1], inner[0], inner[3]),
                (outer[1], outer[2], inner[0]),
                (outer[2], outer[3], inner[1], inner[0]),
                (outer[3], outer[4], inner[1]),
                (outer[4], outer[5], inner[2], inner[1]),
                (outer[5], outer[6], inner[2]),
                (outer[6], outer[7], inner[3], inner[2]),
                (outer[7], outer[0], inner[3]),
            ]

            for ids in polygons:
                face(reversed(ids) if flip else ids,
                     LINK, detail, True)

        annulus8(front, False)
        annulus8(back, True)

    else:
        def annulus6(inner, flip):
            polygons = [
                (outer[0], outer[1], inner[0]),
                (outer[1], outer[2], inner[1], inner[0]),
                (outer[2], outer[3], inner[1]),
                (outer[3], outer[4], inner[2], inner[1]),
                (outer[4], outer[5], inner[3], inner[2]),
                (outer[5], outer[0], inner[0], inner[3]),
            ]

            for ids in polygons:
                face(reversed(ids) if flip else ids,
                     LINK, detail, True)

        annulus6(front, False)
        annulus6(back, True)

    connect(front, back, LINK, detail, True)
    link_count += 1


def chain_detail(z):
    if z < 3.08:
        return 1.0
    if z < 3.72:
        return 0.50
    return 0.30


# ---------------------------------------------------------------------------
# Allocate the actual remaining triangles to interlocking links
# ---------------------------------------------------------------------------

# A fixed-pitch load fall terminates inside the guide.
# No link is stretched to span a leftover distance.

for h in HOISTS:
    h["load_start"] = h["bottom"] + PIN_HEIGHT - (
        LOAD_PITCH * 0.5 - 0.0050
    )

    guide_target = HOIST_Z - 0.074

    h["load_count"] = int(math.ceil(
        (guide_target - h["load_start"]) / LOAD_PITCH
    ))

    h["load_quality"] = [0] * h["load_count"]
    h["bight_quality"] = [0] * BIGHT_LINKS
    h["hand_count"] = 0

minimum_load_cost = sum(h["load_count"] for h in HOISTS) * 28
minimum_bight_cost = len(HOISTS) * BIGHT_LINKS * 28

remaining = (
    TRIANGLE_LIMIT - triangles
    - minimum_load_cost - minimum_bight_cost
)

if remaining < 4 * 28 * 5:
    raise RuntimeError("Insufficient room for the operating chain loops")

# First protect the closest half metre of both load falls.
# The eight-corner outer contour costs four additional triangles.

for level in range(21):
    for h in HOISTS:
        if level < h["load_count"] and remaining >= 4:
            h["load_quality"][level] = 1
            remaining -= 4

for h in HOISTS:
    for i in range(BIGHT_LINKS):
        if remaining >= 4:
            h["bight_quality"][i] = 1
            remaining -= 4

# Reserve the unobstructed lowest load links for the rounded inner eyes.

for level in range(5):
    for h in HOISTS:
        if remaining >= 16:
            h["load_quality"][level] = 2
            remaining -= 16

# Each increment adds one real link to both sides of a hand-chain loop.
# The two loops may differ by one pitch.

while remaining >= 56:
    changed = False

    for h in HOISTS:
        if remaining < 56:
            break

        if h["hand_count"] < 72:
            h["hand_count"] += 1
            remaining -= 56
            changed = True

    if not changed:
        break

for h in HOISTS:
    h["leg_quality"] = [
        [0] * h["hand_count"],
        [0] * h["hand_count"],
    ]

# Spend any small remainder on the links closest to the viewer.

for level in range(5, 21):
    for h in HOISTS:
        if remaining >= 16:
            h["load_quality"][level] = 2
            remaining -= 16

for level in range(max(h["hand_count"] for h in HOISTS)):
    for h in HOISTS:
        for leg in (0, 1):
            if level < h["hand_count"] and remaining >= 4:
                h["leg_quality"][leg][level] = 1
                remaining -= 4

for level in range(21, max(h["load_count"] for h in HOISTS)):
    for h in HOISTS:
        if level < h["load_count"] and remaining >= 4:
            h["load_quality"][level] = 1
            remaining -= 4


# ---------------------------------------------------------------------------
# Load-chain falls
# ---------------------------------------------------------------------------

def load_chain(h):
    cx = h["cx"]
    cy = h["cy"] + LOAD_Y

    z0 = h["load_start"]

    for i in range(h["load_count"]):
        center = Vector((
            cx,
            cy,
            z0 + (i + 0.5) * LOAD_PITCH
        ))

        # The first eye accepts the transverse swivel pin.
        # The two alternating planes are carried by the same slowly
        # varying chain orientation.

        twist = (
            0.145
            * sin(i * 0.103 + h["sign"] * 0.53)
            * min(1.0, i / 8.0)
        )

        u = Y * cos(twist) - X * sin(twist)
        v = X * cos(twist) + Y * sin(twist)

        short_axis = u if i % 2 == 0 else v

        chain_link(
            center,
            Z,
            short_axis,
            False,
            h["load_quality"][i],
            chain_detail(center.z)
        )


# ---------------------------------------------------------------------------
# Hand-chain loops with semicircular hanging bights
# ---------------------------------------------------------------------------

def hand_chain(h):
    cx = h["cx"]
    cy = h["cy"] + HAND_Y
    count = h["hand_count"]

    if count < 1:
        raise RuntimeError("Missing hand chain")

    # An eight-link half circle has a radius determined by its chord.
    # Its straight legs converge very gently below the wheel outlets.

    radius = HAND_PITCH / (2.0 * sin(PI / (2.0 * BIGHT_LINKS)))

    top_z = HOIST_Z - 0.0230
    lateral_difference = HAND_RADIUS - radius

    leg_length = count * HAND_PITCH

    vertical = math.sqrt(
        leg_length * leg_length
        - lateral_difference * lateral_difference
    )

    return_z = top_z - vertical

    h["return_z"] = return_z
    h["bight_radius"] = radius

    left = Vector((cx - radius, cy, return_z))
    right = Vector((cx + radius, cy, return_z))

    joints = []

    for i in range(BIGHT_LINKS + 1):
        angle = PI + PI * i / BIGHT_LINKS

        joints.append(Vector((
            cx + radius * cos(angle),
            cy,
            return_z + radius * sin(angle)
        )))

    for i in range(BIGHT_LINKS):
        a = joints[i]
        b = joints[i + 1]
        direction = (b - a).normalized()

        across_plane = Y.cross(direction).normalized()
        short_axis = across_plane if i % 2 == 0 else Y

        chain_link(
            (a + b) * 0.5,
            direction,
            short_axis,
            True,
            h["bight_quality"][i],
            0.56
        )

    for leg, side in enumerate((-1, 1)):
        start = left if side < 0 else right

        end = Vector((
            cx + side * HAND_RADIUS,
            cy,
            top_z
        ))

        direction = (end - start).normalized()
        broad = Y.cross(direction).normalized()

        for i in range(count):
            center = start + direction * (
                HAND_PITCH * (i + 0.5)
            )

            if side < 0:
                short_axis = Y if i % 2 == 0 else broad
            else:
                short_axis = broad if i % 2 == 0 else Y

            chain_link(
                center,
                direction,
                short_axis,
                True,
                h["leg_quality"][leg][i],
                chain_detail(center.z)
            )


for h in HOISTS:
    load_chain(h)
    hand_chain(h)


chain_triangles = triangles - chain_start_triangles

expected_links = sum(
    h["load_count"] + 2 * h["hand_count"] + BIGHT_LINKS
    for h in HOISTS
)

if link_count != expected_links:
    raise RuntimeError("Incomplete chain assembly")

if triangles > TRIANGLE_LIMIT:
    raise RuntimeError(
        "Triangle budget exceeded: %d" % triangles
    )


# ---------------------------------------------------------------------------
# Assemble one static mesh and preserve baking attributes
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("TimberHoist")
mesh.from_pydata(verts, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smoothing[i]

detail_attr = mesh.attributes.new(
    name="detail",
    type='FLOAT',
    domain='FACE'
)

for i, value in enumerate(face_details):
    detail_attr.data[i].value = value

bearing_attr = mesh.attributes.new(
    name="bearing",
    type='FLOAT',
    domain='POINT'
)

for i, value in enumerate(bearing_values):
    bearing_attr.data[i].value = value

age_attr = mesh.attributes.new(
    name="link_age",
    type='FLOAT',
    domain='POINT'
)

for i, value in enumerate(link_age_values):
    age_attr.data[i].value = value


# ---------------------------------------------------------------------------
# Verify manifold closure and orient each disconnected shell independently
# ---------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        raise RuntimeError(
            "Open or non-manifold component in TimberHoist"
        )

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

visited = set()
shell_count = 0

for seed_face in bm.faces:
    if seed_face in visited:
        continue

    component = []
    stack = [seed_face]
    visited.add(seed_face)

    while stack:
        f = stack.pop()
        component.append(f)

        for edge in f.edges:
            for neighbor in edge.link_faces:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]

        for j in range(1, len(points) - 1):
            volume6 += points[0].dot(
                points[j].cross(points[j + 1])
            )

    if abs(volume6) < 1.0e-14:
        raise RuntimeError("Zero-volume shell in TimberHoist")

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

    shell_count += 1

bm.normal_update()

for edge in bm.edges:
    f0, f1 = edge.link_faces

    edge.smooth = bool(f0.smooth and f1.smooth)

    if not edge.smooth:
        continue

    pair = {f0.material_index, f1.material_index}
    cosine = f0.normal.dot(f1.normal)

    if pair == {LINK}:
        edge.smooth = True

    elif pair.issubset({PAINT, RIM, BLACK, GREASE}):
        if cosine < 0.42:
            edge.smooth = False

    elif pair.issubset({HOOK, POLISH, BOLT}):
        if cosine < -0.10:
            edge.smooth = False

bm.to_mesh(mesh)
bm.free()

mesh.update()

# Supply round wire normals on the reduced-section chain links.
# A zero vector preserves Blender's automatically calculated normal
# everywhere else, including the timber and the flat cover faces.

if custom_vertex_normals:
    custom_loop_normals = []

    for loop in mesh.loops:
        custom_loop_normals.append(
            custom_vertex_normals.get(
                loop.vertex_index, (0.0, 0.0, 0.0)
            )
        )

    mesh.normals_split_custom_set(custom_loop_normals)
    mesh.update()

mesh.calc_loop_triangles()

final_triangles = len(mesh.loop_triangles)

if final_triangles > TRIANGLE_LIMIT:
    raise RuntimeError(
        "Final triangulated mesh exceeds 11000 triangles: %d"
        % final_triangles
    )

if final_triangles != triangles:
    raise RuntimeError(
        "Unexpected tessellation count: %d / %d"
        % (final_triangles, triangles)
    )

attribute = mesh.attributes.get("detail")

if (
    attribute is None
    or attribute.domain != 'FACE'
    or attribute.data_type != 'FLOAT'
):
    raise RuntimeError("Missing face-domain detail attribute")

if len(mesh.uv_layers) != 0:
    raise RuntimeError("Unexpected UV layer")

lowest_z = min(v.co.z for v in mesh.vertices)

if abs(lowest_z - DOCK_Z) > 0.00001:
    raise RuntimeError("Incorrect dock elevation")

obj = bpy.data.objects.new("TimberHoist", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = final_triangles
obj["triangle_limit"] = TRIANGLE_LIMIT
obj["structure_triangles"] = structure_triangles
obj["hoist_hardware_triangles"] = hardware_triangles
obj["chain_triangles"] = chain_triangles
obj["individual_chain_links"] = link_count
obj["closed_shell_count"] = shell_count

obj["load_chain_count"] = 2
obj["operating_chain_loops"] = 2

obj["load_link_length_m"] = LOAD_LENGTH
obj["load_link_width_m"] = LOAD_WIDTH
obj["load_wire_diameter_m"] = LOAD_WIRE
obj["load_link_pitch_m"] = LOAD_PITCH

obj["hand_link_length_m"] = HAND_LENGTH
obj["hand_link_width_m"] = HAND_WIDTH
obj["hand_wire_diameter_m"] = HAND_WIRE
obj["hand_link_pitch_m"] = HAND_PITCH

obj["left_load_links"] = HOISTS[0]["load_count"]
obj["right_load_links"] = HOISTS[1]["load_count"]

obj["left_hand_links"] = (
    2 * HOISTS[0]["hand_count"] + BIGHT_LINKS
)

obj["right_hand_links"] = (
    2 * HOISTS[1]["hand_count"] + BIGHT_LINKS
)

obj["left_hand_loop_low_z"] = (
    HOISTS[0]["return_z"] - HOISTS[0]["bight_radius"]
)

obj["right_hand_loop_low_z"] = (
    HOISTS[1]["return_z"] - HOISTS[1]["bight_radius"]
)

obj["texture_resolution"] = 2048
obj["dock_surface_z"] = DOCK_Z
obj["hoist_forward_offset"] = HOIST_FORWARD_OFFSET

# From where she is looked at: low corner, high corner, how closely
EYES = [((-3.79, -6.38, 1.2), (3.79, -0.78, 2.7), 1), ((-8.79, -0.38, 1.2), (-3.19, 0.38, 2.7), 1), ((-3.79, 0.78, 1.2), (3.79, 6.38, 2.7), 1), ((3.19, -0.38, 1.2), (8.79, 0.38, 2.7), 1), ((-4.79, -2.38, 6.5), (4.79, 2.38, 8), 0.7)]
