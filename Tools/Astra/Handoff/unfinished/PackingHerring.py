import bpy
import bmesh
import math
import random
from mathutils import Vector

# PackingHerring
# Atlantic herring, 260 mm overall.
# Anatomical construction coordinates are in millimetres.

random.seed(763198)
rng = random.Random(763198)

pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x, width):
    return math.exp(-((x / width) ** 2))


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
            return ((table[1][column] - table[0][column]) /
                    (table[1][0] - table[0][0]))

        if j == len(table) - 1:
            return ((table[j][column] - table[j - 1][column]) /
                    (table[j][0] - table[j - 1][0]))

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
# Shader construction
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

    def connect(self, source, destination):
        if isinstance(source, bpy.types.NodeSocket):
            self.links.new(source, destination)
        elif isinstance(source, (int, float)) and destination.type == 'RGBA':
            destination.default_value = (source, source, source, 1.0)
        else:
            destination.default_value = source

    def arrange(self, node, *sources):
        depth = 0
        for source in sources:
            if isinstance(source, bpy.types.NodeSocket):
                depth = max(depth, self.depth.get(source.node.name, 0) + 1)
        row = self.rows.get(depth, 0)
        self.rows[depth] = row + 1
        node.location = (depth * 220, -row * 245)
        self.depth[node.name] = depth
        return node

    def attr(self, name):
        n = self.nodes.new("ShaderNodeAttribute")
        n.attribute_name = name
        n.label = name
        self.arrange(n)
        return n.outputs["Vector"]

    def split(self, v):
        n = self.nodes.new("ShaderNodeSeparateXYZ")
        self.connect(v, n.inputs[0])
        self.arrange(n, v)
        return tuple(n.outputs[i] for i in range(3))

    def vector(self, x, y, z):
        n = self.nodes.new("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.connect(value, n.inputs[i])
        self.arrange(n, x, y, z)
        return n.outputs[0]

    def math(self, operation, a, b=None, c=None, saturate=False):
        n = self.nodes.new("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = saturate
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        if c is not None:
            self.connect(c, n.inputs[2])
        self.arrange(n, a, b, c)
        return n.outputs[0]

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

    def inv(self, a):
        return self.sub(1.0, a)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def floor(self, a):
        return self.math("FLOOR", a)

    def fract(self, a):
        return self.math("FRACT", a)

    def remap(self, a, low, high):
        return self.mad(a, 1.0 / (high - low),
                        -low / (high - low), True)

    def distance2(self, x, y):
        return self.add(self.mul(x, x), self.mul(y, y))

    def noise(self, coordinates, scale, detail=3.0,
              roughness=0.55, distortion=0.0):
        n = self.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.connect(coordinates, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = distortion
        self.arrange(n, coordinates)
        return n.outputs["Fac"]

    def white(self, coordinates):
        n = self.nodes.new("ShaderNodeTexWhiteNoise")
        n.noise_dimensions = '3D'
        self.connect(coordinates, n.inputs["Vector"])
        self.arrange(n, coordinates)
        return n.outputs["Value"]

    def ramp(self, value, stops, interpolation='EASE'):
        n = self.nodes.new("ShaderNodeValToRGB")
        ramp = n.color_ramp
        ramp.interpolation = interpolation

        def color(c):
            if isinstance(c, (int, float)):
                return (c, c, c, 1.0)
            return (c[0], c[1], c[2], 1.0)

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = color(stops[0][1])
        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = color(stops[-1][1])

        for position, c in stops[1:-1]:
            e = ramp.elements.new(position)
            e.color = color(c)

        self.connect(value, n.inputs[0])
        self.arrange(n, value)
        return n.outputs[0]

    def mix(self, factor, a, b, mode='MIX'):
        n = self.nodes.new("ShaderNodeMixRGB")
        n.blend_type = mode
        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[1])
        self.connect(b, n.inputs[2])
        self.arrange(n, factor, a, b)
        return n.outputs[0]

    def tint(self, color, value):
        return self.mix(1.0, color, value, 'MULTIPLY')

    def bump(self, height, distance, strength):
        n = self.nodes.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self.connect(height, n.inputs["Height"])
        self.arrange(n, height)
        return n.outputs["Normal"]

    def finish(self, color, metal, roughness, normal, preview):
        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(metal, self.bsdf.inputs["Metallic"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])
        if normal is not None:
            self.connect(normal, self.bsdf.inputs["Normal"])

        depth = max(self.depth.values(), default=0) + 1
        self.bsdf.location = (depth * 220, 0)
        self.output.location = ((depth + 2) * 220, 0)
        self.material.diffuse_color = (*preview, 1.0)
        return self.material


def silver_palette(s, pigment):
    return s.ramp(pigment, [
        (0.000, (0.006, 0.021, 0.037)),
        (0.065, (0.009, 0.042, 0.066)),
        (0.145, (0.017, 0.083, 0.107)),
        (0.215, (0.034, 0.151, 0.166)),
        (0.285, (0.116, 0.261, 0.294)),
        (0.355, (0.298, 0.455, 0.495)),
        (0.435, (0.505, 0.614, 0.646)),
        (0.520, (0.670, 0.684, 0.697)),
        (0.605, (0.753, 0.687, 0.681)),
        (0.705, (0.757, 0.773, 0.768)),
        (0.855, (0.831, 0.851, 0.827)),
        (1.000, (0.776, 0.798, 0.771)),
    ])


def make_skin():
    s = Shader("PackingHerring | Silver scales and wet skin")

    pos = s.attr("AnatomicalPosition")
    x, y, z = s.split(pos)
    length, lateral, arc = s.split(s.attr("SkinField"))
    crease, pearl, scales = s.split(s.attr("SkinRelief"))

    broad = s.noise(pos, 0.064, 3.6, 0.57, 0.19)
    middle = s.noise(pos, 0.188, 3.1, 0.55, 0.18)
    fine = s.noise(pos, 2.35, 2.3, 0.55)
    slime = s.noise(pos, 0.62, 3.6, 0.55, 0.32)

    pigment = s.add(
        lateral,
        s.add(s.mad(broad, 0.118, -0.059),
              s.mad(middle, 0.043, -0.0215))
    )

    silver = silver_palette(s, pigment)

    flank = s.mul(
        s.remap(lateral, 0.16, 0.43),
        s.inv(s.remap(lateral, 0.72, 0.99))
    )

    nacre = s.ramp(broad, [
        (0.12, (0.759, 0.891, 0.991)),
        (0.33, (0.826, 0.953, 0.991)),
        (0.48, (0.959, 0.985, 0.994)),
        (0.61, (1.000, 0.888, 0.885)),
        (0.74, (0.998, 0.833, 0.829)),
        (0.92, (0.940, 0.936, 0.864)),
    ])

    silver = s.mix(
        s.mad(flank, 0.48, 0.14),
        silver, nacre, 'MULTIPLY'
    )

    silver = s.tint(silver, s.mad(broad, 0.156, 0.922))
    silver = s.tint(silver, s.mad(middle, 0.084, 0.958))

    # Interlocking cycloid scales with irregular spacing, lifted rims,
    # subtle per-scale reflectance and scattered empty scale pockets.
    warp_a = s.noise(pos, 0.102, 2.7, 0.56)
    warp_b = s.noise(pos, 0.145, 2.2, 0.54)

    u = s.add(
        s.mul(length, 0.286),
        s.mad(warp_a, 0.415, -0.2075)
    )
    v = s.add(
        s.mul(arc, 0.196),
        s.mad(warp_b, 0.345, -0.1725)
    )

    def scale_layer(offset):
        row = s.add(v, offset)
        d = s.absolute(s.mad(s.fract(row), 2.0, -1.0))
        arc_shape = s.mul(s.mul(d, d), 0.485)
        phase = s.add(s.add(u, offset), arc_shape)
        f = s.fract(phase)

        cell = s.vector(
            s.floor(phase),
            s.floor(row),
            31.52 + 17.0 * offset
        )
        variation = s.white(cell)

        envelope = s.inv(s.remap(d, 0.48, 0.985))
        rim_envelope = s.inv(s.remap(d, 0.62, 1.0))

        relief = s.ramp(f, [
            (0.000, 0.035),
            (0.072, 0.075),
            (0.215, 0.135),
            (0.540, 0.245),
            (0.745, 0.420),
            (0.875, 0.725),
            (0.948, 0.975),
            (0.980, 0.770),
            (1.000, 0.035),
        ])

        rim = s.ramp(f, [
            (0.000, 0.100),
            (0.052, 0.040),
            (0.145, 0.285),
            (0.330, 0.470),
            (0.640, 0.520),
            (0.805, 0.705),
            (0.923, 0.960),
            (0.977, 0.775),
            (1.000, 0.100),
        ])

        missing = s.remap(variation, 0.9870, 0.9955)
        pocket = s.mul(
            missing,
            s.mul(
                s.inv(s.remap(d, 0.38, 0.93)),
                s.mul(
                    s.remap(f, 0.025, 0.18),
                    s.inv(s.remap(f, 0.77, 0.985))
                )
            )
        )

        height = s.mul(
            rim_envelope,
            s.mul(relief, s.inv(missing))
        )
        sheen = s.mul(
            envelope,
            s.mad(variation, 0.206, -0.103)
        )
        edge = s.mul(rim_envelope, s.sub(rim, 0.50))
        return height, pocket, sheen, edge

    h0, p0, g0, e0 = scale_layer(0.0)
    h1, p1, g1, e1 = scale_layer(0.5)

    scale_mask = s.mul(scales, s.mad(flank, 0.28, 0.72))
    relief = s.mul(s.add(h0, h1), scale_mask)
    pocket = s.mul(scales, s.maximum(p0, p1))
    sheen = s.mul(scales, s.add(g0, g1))
    edges = s.mul(scale_mask, s.add(e0, e1))

    silver = s.tint(
        silver,
        s.add(s.add(1.0, sheen), s.mul(edges, 0.195))
    )

    exposed = s.tint(silver, (0.705, 0.818, 0.873, 1.0))
    silver = s.mix(s.mul(pocket, 0.88), silver, exposed)

    # Cartilaginous head, silver cheek and the large opercular plate.
    head = s.inv(s.remap(length, 43.0, 59.0))

    skull = s.ramp(pigment, [
        (0.000, (0.009, 0.024, 0.036)),
        (0.120, (0.018, 0.057, 0.074)),
        (0.245, (0.042, 0.125, 0.132)),
        (0.365, (0.137, 0.244, 0.247)),
        (0.465, (0.312, 0.402, 0.403)),
        (0.575, (0.501, 0.554, 0.520)),
        (0.710, (0.672, 0.695, 0.651)),
        (0.875, (0.766, 0.777, 0.739)),
        (1.000, (0.709, 0.750, 0.716)),
    ])

    plate = s.ramp(middle, [
        (0.08, (0.572, 0.703, 0.721)),
        (0.33, (0.687, 0.766, 0.759)),
        (0.52, (0.829, 0.830, 0.753)),
        (0.72, (0.856, 0.784, 0.698)),
        (0.94, (0.732, 0.789, 0.748)),
    ])

    skull = s.tint(skull, s.mad(broad, 0.25, 0.875))
    skull = s.mix(s.mul(pearl, 0.64), skull, plate)
    silver = s.mix(head, silver, skull)

    # Soft preopercular depression behind the orbit.
    cheek_x = s.mul(s.add(x, 1.55), 0.098)
    cheek_y = s.mul(s.sub(y, 23.6), 0.081)
    cheek_r = s.math("SQRT", s.distance2(cheek_x, cheek_y))
    cheek_band = s.inv(
        s.remap(s.absolute(s.sub(cheek_r, 1.0)), 0.012, 0.175)
    )
    cheek_band = s.mul(cheek_band, s.remap(y, 23.8, 31.1))
    cheek_band = s.mul(
        cheek_band,
        s.inv(s.remap(y, 36.0, 41.0))
    )
    silver = s.tint(silver, s.mad(cheek_band, -0.115, 1.0))

    # Two very small recessed olfactory openings ahead of the eye.
    nares_a = s.distance2(
        s.mul(s.add(x, 5.30), 1.68),
        s.mul(s.sub(y, 10.65), 0.91)
    )
    nares_b = s.distance2(
        s.mul(s.add(x, 5.66), 2.20),
        s.mul(s.sub(y, 12.40), 1.53)
    )
    nostril = s.inv(s.remap(s.minimum(nares_a, nares_b), 0.09, 1.15))
    silver = s.tint(silver, s.mad(nostril, -0.49, 1.0))

    shadow = s.ramp(crease, [
        (0.000, 1.000),
        (0.160, 0.885),
        (0.390, 0.631),
        (0.650, 0.318),
        (0.860, 0.116),
        (1.000, 0.045),
    ])

    silver = s.tint(silver, shadow)
    silver = s.mix(
        s.mul(crease, 0.21),
        silver, (0.024, 0.026, 0.023, 1.0)
    )

    metallic = s.add(0.492, s.mul(flank, 0.224))
    metallic = s.add(metallic, s.mul(pearl, 0.126))
    metallic = s.add(metallic, s.mul(sheen, 0.57))
    metallic = s.sub(metallic, s.mul(crease, 0.345))
    metallic = s.sub(metallic, s.mul(pocket, 0.290))
    metallic = s.add(metallic, s.mad(middle, 0.075, -0.0375))

    roughness = s.mad(broad, 0.092, 0.145)
    roughness = s.add(roughness, s.mad(slime, 0.071, -0.0355))
    roughness = s.sub(roughness, s.mul(edges, 0.043))
    roughness = s.sub(roughness, s.mul(sheen, 0.105))
    roughness = s.add(roughness, s.mul(pocket, 0.105))
    roughness = s.add(roughness, s.mul(crease, 0.084))

    height = s.sub(relief, s.mul(pocket, 0.66))
    height = s.add(height, s.mul(fine, 0.064))
    height = s.add(height, s.mul(slime, 0.087))
    height = s.sub(height, s.mul(cheek_band, 0.25))
    height = s.sub(height, s.mul(nostril, 0.88))

    normal = s.bump(height, 0.000128, 0.62)

    return s.finish(
        silver, metallic, roughness, normal,
        (0.414, 0.540, 0.562)
    )


def make_eye():
    s = Shader("PackingHerring | Wet cornea and argent iris")

    pos = s.attr("AnatomicalPosition")
    x, y, side = s.split(s.attr("SkinField"))

    radius = s.math("SQRT", s.distance2(x, y))
    safe = s.maximum(radius, 0.020)

    radial = s.vector(
        s.div(x, safe),
        s.div(y, safe),
        s.mul(radius, 0.205)
    )

    fibres = s.noise(radial, 15.7, 3.0, 0.59, 0.14)
    fine_fibres = s.noise(radial, 34.0, 2.1, 0.53)
    edge_noise = s.noise(radial, 7.8, 2.5, 0.54)
    mottling = s.noise(pos, 0.75, 2.7, 0.53)

    r = s.add(radius, s.mad(edge_noise, 0.017, -0.0085))
    pupil = s.inv(s.remap(r, 0.578, 0.604))
    outer = s.inv(s.remap(r, 0.808, 0.850))
    iris_mask = s.mul(outer, s.inv(pupil))

    iris = s.ramp(fibres, [
        (0.08, (0.086, 0.102, 0.090)),
        (0.29, (0.189, 0.239, 0.209)),
        (0.44, (0.386, 0.439, 0.365)),
        (0.57, (0.614, 0.647, 0.551)),
        (0.70, (0.790, 0.796, 0.676)),
        (0.91, (0.904, 0.908, 0.820)),
    ])

    iris = s.tint(iris, s.mad(fine_fibres, 0.44, 0.78))
    iris = s.tint(iris, s.mad(mottling, 0.24, 0.88))

    dorsal = s.inv(s.remap(x, -0.68, 0.55))
    iris = s.mix(
        s.mul(dorsal, 0.62),
        iris, (0.394, 0.613, 0.639, 1.0), 'MULTIPLY'
    )

    ring = s.ramp(r, [
        (0.000, (0.0018, 0.0030, 0.0035)),
        (0.740, (0.0060, 0.0100, 0.0100)),
        (0.830, (0.0090, 0.0160, 0.0150)),
        (0.886, (0.0190, 0.0340, 0.0320)),
        (0.935, (0.0640, 0.1050, 0.1050)),
        (1.000, (0.1760, 0.2380, 0.2230)),
    ])

    color = s.mix(iris_mask, ring, iris)
    color = s.mix(pupil, color, (0.0012, 0.0021, 0.0028, 1.0))

    metallic = s.add(
        s.mul(iris_mask, 0.82),
        s.mul(s.remap(radius, 0.89, 1.0), 0.39)
    )

    roughness = s.add(
        0.069,
        s.mul(s.remap(radius, 0.79, 1.0), 0.128)
    )
    roughness = s.add(roughness, s.mul(mottling, 0.015))

    return s.finish(
        color, metallic, roughness, None,
        (0.044, 0.063, 0.059)
    )


def make_fin():
    s = Shader("PackingHerring | Ribbed translucent-looking fin web")

    pos = s.attr("AnatomicalPosition")
    ray, span, fraction = s.split(s.attr("FinField"))
    pale, peduncle, lateral = s.split(s.attr("FinRoot"))

    wash = s.noise(pos, 0.095, 2.8, 0.54, 0.12)
    small = s.noise(pos, 0.77, 2.4, 0.56)
    waviness = s.noise(pos, 0.186, 2.5, 0.52)
    micro = s.noise(pos, 2.25, 2.0, 0.52)

    phase = s.add(ray, s.mad(waviness, 0.12, -0.060))

    d = s.absolute(
        s.mad(s.fract(s.add(phase, 0.5)), 2.0, -1.0)
    )

    # A broad translucent-looking channel and a narrower bony ray.
    broad_ray = s.inv(s.remap(d, 0.10, 0.64))
    main_ray = s.inv(s.remap(d, 0.035, 0.315))
    ray_shoulder = s.inv(
        s.remap(s.absolute(s.sub(d, 0.39)), 0.025, 0.205)
    )

    split_phase = s.add(
        s.mul(phase, 2.0),
        s.mad(waviness, 0.16, -0.080)
    )
    ds = s.absolute(
        s.mad(s.fract(s.add(split_phase, 0.5)), 2.0, -1.0)
    )
    split = s.mul(
        s.inv(s.remap(ds, 0.04, 0.265)),
        s.remap(span, 0.34, 0.87)
    )

    rays = s.maximum(main_ray, s.mul(split, 0.57))

    variation = s.white(
        s.vector(s.floor(s.add(phase, 0.5)), 9.12, 4.63)
    )

    dark_web = s.ramp(wash, [
        (0.10, (0.058, 0.086, 0.092)),
        (0.35, (0.096, 0.135, 0.138)),
        (0.52, (0.153, 0.198, 0.194)),
        (0.70, (0.223, 0.266, 0.251)),
        (0.94, (0.286, 0.323, 0.306)),
    ])

    pale_web = s.ramp(wash, [
        (0.08, (0.190, 0.245, 0.236)),
        (0.35, (0.266, 0.309, 0.282)),
        (0.55, (0.355, 0.395, 0.354)),
        (0.75, (0.452, 0.484, 0.427)),
        (0.94, (0.563, 0.571, 0.499)),
    ])

    web = s.mix(pale, dark_web, pale_web)
    web = s.tint(web, s.mad(small, 0.115, 0.9425))
    web = s.tint(web, s.mad(variation, 0.132, 0.934))

    base = s.inv(s.remap(span, 0.0, 0.57))
    web = s.mix(
        s.mul(base, 0.35),
        web, (0.470, 0.551, 0.520, 1.0)
    )

    bone = s.mix(
        pale,
        (0.382, 0.431, 0.394, 1.0),
        (0.730, 0.702, 0.578, 1.0)
    )
    bone = s.tint(bone, s.mad(wash, 0.32, 0.84))
    bone = s.tint(bone, s.mad(variation, 0.25, 0.875))

    web = s.tint(web, s.mad(broad_ray, 0.145, 0.935))
    web = s.tint(web, s.mad(ray_shoulder, -0.115, 1.0))
    color = s.mix(s.mul(rays, 0.725), web, bone)

    edge_distance = s.minimum(fraction, s.inv(fraction))
    edge = s.inv(s.remap(edge_distance, 0.0, 0.075))
    end = s.remap(span, 0.87, 1.0)
    border = s.maximum(edge, end)

    color = s.tint(color, s.mad(border, -0.26, 1.0))
    color = s.tint(color, s.mad(micro, 0.060, 0.970))

    # Continuous transition from the scaled peduncle into the tail fan.
    root_color = silver_palette(
        s, s.add(lateral, s.mad(wash, 0.07, -0.035))
    )
    root_color = s.tint(root_color, s.mad(wash, 0.18, 0.91))
    color = s.mix(peduncle, color, root_color)

    height = s.add(
        s.mul(rays, 0.80),
        s.mul(broad_ray, 0.28)
    )
    height = s.sub(height, s.mul(ray_shoulder, 0.105))
    height = s.mul(height, s.inv(s.mul(peduncle, 0.80)))
    height = s.add(height, s.mul(micro, 0.072))

    normal = s.bump(height, 0.000107, 0.65)

    metallic = s.add(0.140, s.mul(rays, 0.217))
    metallic = s.add(metallic, s.mul(base, 0.107))
    metallic = s.add(metallic, s.mul(peduncle, 0.315))

    roughness = s.mad(wash, 0.095, 0.166)
    roughness = s.add(roughness, s.mul(rays, 0.023))
    roughness = s.sub(roughness, s.mul(peduncle, 0.027))

    return s.finish(
        color, metallic, roughness, normal,
        (0.213, 0.268, 0.250)
    )


skin_material = make_skin()
eye_material = make_eye()
fin_material = make_fin()


# ---------------------------------------------------------------------------
# Mesh buffers
# ---------------------------------------------------------------------------

vertices = []
skin_fields = []
skin_reliefs = []
fin_fields = []
fin_roots = []
triangles = []
materials = []
smooth_faces = []


def vertex(x, y, z, skin=(0.0, 0.0, 0.0),
           relief=(0.0, 0.0, 0.0),
           fin=(0.0, 0.0, 0.0),
           root=(0.0, 0.0, 0.0)):
    index = len(vertices)
    vertices.append(Vector((x, y, z)))
    skin_fields.append(tuple(skin))
    skin_reliefs.append(tuple(relief))
    fin_fields.append(tuple(fin))
    fin_roots.append(tuple(root))
    return index


def triangle(a, b, c, material=0, smooth_face=True):
    if a == b or b == c or c == a:
        raise RuntimeError("Repeated index in triangle")
    triangles.append((a, b, c))
    materials.append(material)
    smooth_faces.append(smooth_face)


def quad(a, b, c, d, material=0,
         smooth_face=True, alternate=False):
    if alternate:
        triangle(a, b, d, material, smooth_face)
        triangle(b, c, d, material, smooth_face)
    else:
        triangle(a, b, c, material, smooth_face)
        triangle(a, c, d, material, smooth_face)


def join_rings(a, b, material=0):
    if len(a) != len(b):
        raise RuntimeError("Ring size mismatch")
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        quad(a[i], a[j], b[j], b[i],
             material, True, (i % 2) == 1)


def orient_component(first_face):
    reference = vertices[triangles[first_face][0]]
    volume = 0.0

    for a, b, c in triangles[first_face:]:
        volume += (vertices[a] - reference).dot(
            (vertices[b] - reference).cross(vertices[c] - reference)
        )

    if volume < 0.0:
        for i in range(first_face, len(triangles)):
            a, b, c = triangles[i]
            triangles[i] = (a, c, b)


# ---------------------------------------------------------------------------
# Body profile
#
# Axial station, dorsal edge, ventral edge, half-thickness and resting height.
# The lower jaw projects approximately 3 mm ahead of the upper lip.
# ---------------------------------------------------------------------------

profile = [
    (0.00,  -3.40, -2.61,  0.71, 10.40),
    (0.38,  -3.89, -1.57,  1.98, 10.42),
    (1.18,  -4.12, -0.12,  2.97, 10.46),
    (2.12,  -4.18,  1.35,  3.40, 10.52),
    (2.72,  -4.26,  2.05,  3.58, 10.56),
    (3.04,  -4.67,  2.46,  3.75, 10.58),
    (3.46,  -5.83,  3.01,  4.02, 10.60),
    (4.65,  -6.91,  4.24,  4.48, 10.68),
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


eye_cx = -4.68
eye_cy = 19.75
eye_rx = 6.29
eye_ry = 6.72


def orbital_depth(x, y):
    return (7.55 + 0.164 * (y - eye_cy) +
            0.148 * (x - eye_cx))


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

    # Cheek muscle, temporal depression and thin lower opercular bone.
    depth += (
        0.39 * gaussian(y - 36.7, 10.7) *
        gaussian(x - 3.6, 7.1) * cross
    )
    depth -= (
        0.29 * gaussian(y - 29.6, 4.6) *
        gaussian(x + 5.7, 6.1) * cross
    )
    depth += (
        0.19 * gaussian(y - 40.0, 12.2) *
        gaussian(x - 10.55, 3.4) * cross
    )

    dx = (x - eye_cx) / eye_rx
    dy = (y - eye_cy) / eye_ry
    radius = sqrt(dx * dx + dy * dy)

    if radius < 1.44:
        influence = 1.0 - smooth(0.78, 1.39, radius)
        influence *= smooth(0.01, 0.17, t)
        plane = orbital_depth(x, y)
        bed = plane - 0.49 * (1.0 - smooth(0.57, 1.0, radius))
        bed += 0.205 * gaussian(radius - 1.065, 0.145)
        depth = lerp(depth, bed, influence)

    if t <= 0.000001 or t >= 0.999999:
        depth = 0.0

    return x, center_z + side * depth, u, half, width, center_z


# ---------------------------------------------------------------------------
# Continuous mouth, cheek and sculpted operculum
# ---------------------------------------------------------------------------

head_stations = [
    0.00, 0.38, 1.18, 2.12, 2.72, 3.04, 3.46,
    4.65, 6.80, 9.20, 11.45, 13.40, 15.45,
    17.60, 19.75, 21.78, 23.65, 25.30, 27.55,
    29.20, 31.00,
]

gill_edge = [
    43.00, 43.15, 43.75, 44.86, 46.61,
    48.94, 51.58, 53.29, 54.18, 54.56,
    54.32, 53.67, 52.00, 49.65, 46.53,
    42.80, 39.20, 36.95, 36.45, 37.32, 38.78,
]

# Axial offset, plate relief, occlusion, nacre and scale coverage.
gill_sections = [
    (-3.05,  0.260, 0.010, 0.47, 0.00),
    (-1.48,  0.520, 0.004, 0.71, 0.00),
    (-0.52,  0.770, 0.012, 0.86, 0.00),
    ( 0.09,  0.665, 0.075, 0.57, 0.00),
    (-0.08,  0.035, 0.770, 0.00, 0.00),
    ( 0.41, -0.205, 0.575, 0.00, 0.06),
    ( 1.28, -0.105, 0.185, 0.05, 0.42),
    ( 2.72,  0.015, 0.023, 0.09, 0.84),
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
for f in (0.18, 0.39, 0.63, 0.84):
    stations.append(("CHEEK", f))
for i in range(len(gill_sections)):
    stations.append(("GILL", i))
for f in (0.33, 0.67):
    stations.append(("SHOULDER", f))
for y in trunk_stations:
    stations.append(("BODY", y))


def mouth_parameter(y, i):
    if y >= 29.2:
        return i / 20.0

    dorsal, ventral, width, h = section(y)
    half = 0.5 * (ventral - dorsal)
    mid = 0.5 * (ventral + dorsal)

    seam = -3.65 + 0.595 * (y - 2.72)
    seam -= 0.0125 * max(0.0, y - 14.7) ** 2
    seam -= 0.68 * smooth(20.0, 24.7, y)

    seam = clamp(
        seam,
        dorsal + 0.071 * (ventral - dorsal),
        ventral - 0.16 * (ventral - dorsal)
    )

    t0 = math.acos(
        clamp((mid - seam) / max(half, 0.001), -1.0, 1.0)
    ) / pi

    derivative = max(1.75, pi * half * sin(pi * t0))
    before = min(0.74 * t0, 1.16 / derivative)
    after = min(0.73 * (1.0 - t0), 2.14 / derivative)

    if i <= 8:
        t = (t0 - before) * i / 8.0
    elif i == 9:
        t = t0 - before * 0.315
    elif i == 10:
        t = t0
    elif i == 11:
        t = t0 + after * 0.165
    elif i == 12:
        t = t0 + after * 0.45
    else:
        t = t0 + after + (1.0 - t0 - after) * (i - 13) / 7.0

    influence = smooth(0.65, 2.75, y)
    influence *= 1.0 - smooth(23.8, 29.2, y)

    return lerp(i / 20.0, t, influence)


def body_vertex(kind, value, i, side):
    t = i / 20.0
    edge = gill_edge[i]
    relief = 0.0
    shade = 0.0
    pearl = 0.0
    scale_amount = 0.0

    gate = smooth(0.085, 0.335, t)
    gate *= 1.0 - smooth(0.775, 0.975, t)
    gate *= max(0.0, sin(pi * t)) ** 0.23

    if kind == "HEAD":
        y = value
        t = mouth_parameter(y, i)

        strength = smooth(2.08, 3.75, y)
        strength *= 1.0 - smooth(21.9, 25.3, y)

        lip = {
            7: 0.060,
            8: 0.245,
            9: 0.335,
            10: -0.535,
            11: 0.142,
            12: 0.394,
            13: 0.254,
            14: 0.110,
        }

        relief += strength * lip.get(i, 0.0)

        shade = strength * {
            8: 0.045,
            9: 0.205,
            10: 0.980,
            11: 0.345,
            12: 0.045,
            13: 0.010,
        }.get(i, 0.0)

        pearl = strength * {
            7: 0.10,
            8: 0.51,
            9: 0.42,
            11: 0.21,
            12: 0.81,
            13: 0.64,
            14: 0.26,
        }.get(i, 0.0)

    elif kind == "CHEEK":
        y = lerp(31.0, edge - 3.05, value)
        relief = gate * (
            0.23 * value -
            0.135 * gaussian(value - 0.18, 0.19)
        )
        pearl = gate * (
            0.135 + 0.455 * value -
            0.09 * gaussian(value - 0.18, 0.20)
        )
        shade = gate * 0.071 * gaussian(value - 0.18, 0.18)

    elif kind == "GILL":
        offset, lift, shadow, shine, scales = gill_sections[value]

        ordinary = (
            -3.05, -1.48, -0.52, 0.02,
            0.23, 0.52, 1.28, 2.72
        )

        y = edge + lerp(ordinary[value], offset, gate)
        relief = lift * gate
        shade = shadow * gate
        pearl = shine * gate
        scale_amount = scales

    elif kind == "SHOULDER":
        y = lerp(edge + 2.72, 62.0, value)
        scale_amount = lerp(0.84, 1.0, value)
        relief = 0.055 * gate * (1.0 - value)

    else:
        y = value
        scale_amount = 1.0 - 0.24 * smooth(196.0, 209.0, y)

    x, z, u, half, width, center_z = body_point(y, t, side)
    z += side * relief

    if y < 43.0:
        jaw = gaussian(x - (6.23 + 0.265 * (y - 22.0)), 1.63)
        jaw *= smooth(16.0, 23.65, y)
        jaw *= 1.0 - smooth(26.0, 42.0, y)
        jaw *= max(0.0, sin(pi * t))

        z += side * 0.265 * jaw
        pearl = max(pearl, jaw * 0.54)

    if i == 0 or i == 20:
        z = center_z

    lateral = 0.5 * (u + 1.0)
    arc = u * half + (pi * (t - 0.5) - u) * width * 0.86

    return vertex(
        x, y, max(0.0, z),
        (y, lateral, arc),
        (clamp(shade), clamp(pearl), clamp(scale_amount)),
        (19.0 * lateral, 0.0, lateral),
        (0.095, 1.0, lateral)
    )


body_start = len(triangles)
body_rings = []

for kind, value in stations:
    ring = []
    for i in range(21):
        ring.append(body_vertex(kind, value, i, 1.0))
    for i in range(19, 0, -1):
        ring.append(body_vertex(kind, value, i, -1.0))
    body_rings.append(ring)

for a, b in zip(body_rings[:-1], body_rings[1:]):
    join_rings(a, b, 0)

dorsal, ventral, width, height = section(0.0)

nose = vertex(
    0.5 * (dorsal + ventral), 0.0, height,
    (0.0, 0.50, 0.0), (0.0, 0.18, 0.0)
)

for i in range(40):
    j = (i + 1) % 40
    triangle(nose, body_rings[0][j], body_rings[0][i], 0)

body_surface_end = len(triangles)


# ---------------------------------------------------------------------------
# Continuous caudal peduncle and forked tail
# ---------------------------------------------------------------------------

# The tail shares the final body ring. The central ridge flattens progressively
# into the thin web and the outer lobes have wet, slightly uneven free edges.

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
tail_rag = [rng.uniform(-0.22, 0.19) for i in range(33)]
tail_wave = [rng.uniform(-0.058, 0.062) for i in range(33)]

tail_rag[0] = 0.0
tail_rag[1] = 0.0
tail_rag[31] = 0.0
tail_rag[32] = 0.0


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

    lower = max(0.0, center_z - half)
    upper = max(lower + 2.0 * half, center_z + half)

    return x, y, upper, lower, field, attributes


tail_rings = []
for row in range(6):
    top = []
    bottom = []
    for i in range(33):
        x, y, upper, lower, field, attributes = tail_point(i, row)

        top.append(vertex(
            x, y, upper,
            fin=field, root=attributes
        ))
        bottom.append(vertex(
            x, y, lower,
            fin=field, root=attributes
        ))

    tail_rings.append(top + list(reversed(bottom)))


def bridge_open_chains(old, new):
    n = len(old) - 1
    m = len(new) - 1
    i = 0
    j = 0

    while i < n or j < m:
        a = (i + 1) / n if i < n else 2.0
        b = (j + 1) / m if j < m else 2.0

        if abs(a - b) < 0.0000001:
            quad(old[i], old[i + 1], new[j + 1], new[j], 2)
            i += 1
            j += 1
        elif a < b:
            triangle(old[i], old[i + 1], new[j], 2)
            i += 1
        else:
            triangle(old[i], new[j + 1], new[j], 2)
            j += 1


last_body = body_rings[-1]
first_tail = tail_rings[0]

bridge_open_chains(last_body[:21], first_tail[:33])
bridge_open_chains(last_body[20:] + [last_body[0]], first_tail[33:])

triangle(last_body[20], first_tail[33], first_tail[32], 2)
triangle(last_body[0], first_tail[0], first_tail[65], 2)

for a, b in zip(tail_rings[:-1], tail_rings[1:]):
    for i in range(66):
        j = (i + 1) % 66
        is_edge = i == 32 or i == 65
        quad(
            a[i], a[j], b[j], b[i],
            2, not is_edge, (i % 2) == 1
        )

tail_end = tail_rings[-1]
for i in range(32):
    quad(
        tail_end[i], tail_end[i + 1],
        tail_end[64 - i], tail_end[65 - i],
        2, False
    )

orient_component(body_start)


# ---------------------------------------------------------------------------
# Exact skin surface queries
# ---------------------------------------------------------------------------

body_bins = {}

for a, b, c in triangles[body_start:body_surface_end]:
    p, q, r = vertices[a], vertices[b], vertices[c]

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

    dorsal, ventral, width, h = section(y)
    u = clamp(
        (2.0 * x - dorsal - ventral) /
        max(0.01, ventral - dorsal),
        -1.0, 1.0
    )
    t = math.acos(-u) / pi
    return max(0.0, body_point(y, t, side)[1])


# ---------------------------------------------------------------------------
# Flush corneas and recessed orbital margins
# ---------------------------------------------------------------------------

def build_eye(side):
    first_face = len(triangles)
    count = 28

    def plane(x, y):
        return section(y)[3] + side * orbital_depth(x, y)

    layers = [
        (1.000, -0.49, 0.00, -0.40),
        (1.000, -0.03, 0.00,  0.00),
        (0.955,  0.13, 0.06,  0.06),
        (0.885,  0.08, 0.28,  0.11),
        (0.801,  0.16, 0.74,  0.25),
        (0.585,  0.29, 0.96,  0.50),
        (0.291,  0.46, 1.00,  0.71),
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
            z = lerp(
                skin + side * lift,
                plane(x, y) + side * dome,
                blend
            )

            if radius < 0.90:
                if side > 0.0:
                    z = max(z, skin + 0.080)
                else:
                    z = min(z, skin - 0.080)

            ring.append(vertex(
                x, y, max(0.0, z),
                (dx, dy, side)
            ))

        rings.append(ring)

    for a, b in zip(rings[:-1], rings[1:]):
        join_rings(a, b, 1)

    under = vertex(
        eye_cx, eye_cy,
        max(0.0, surface_z(eye_cx, eye_cy, side) - side * 1.20),
        (0.0, 0.0, side)
    )

    center = vertex(
        eye_cx, eye_cy,
        max(0.0, plane(eye_cx, eye_cy) + side * 0.775),
        (0.0, 0.0, side)
    )

    for i in range(count):
        j = (i + 1) % count
        triangle(under, rings[0][j], rings[0][i], 1)
        triangle(center, rings[-1][i], rings[-1][j], 1)

    orient_component(first_face)


build_eye(1.0)
build_eye(-1.0)


# ---------------------------------------------------------------------------
# Closed, tapered paired and median fin membranes
# ---------------------------------------------------------------------------

def fin_shell(rows, steps, evaluator):
    first_face = len(triangles)
    upper = []
    lower = []

    for i in range(rows + 1):
        tr = []
        br = []

        for j in range(steps + 1):
            t = j / steps
            x, y, z, thickness, field, attributes = evaluator(i, t)

            thickness = max(0.114, thickness)
            low = max(0.0, z - 0.5 * thickness)
            high = max(low + thickness, z + 0.5 * thickness)

            tr.append(vertex(
                x, y, high,
                fin=field, root=attributes
            ))
            br.append(vertex(
                x, y, low,
                fin=field, root=attributes
            ))

        upper.append(tr)
        lower.append(br)

    for i in range(rows):
        for j in range(steps):
            alternate = (i + j) % 2 == 1

            quad(
                upper[i][j], upper[i + 1][j],
                upper[i + 1][j + 1], upper[i][j + 1],
                2, True, alternate
            )

            quad(
                lower[i][j], lower[i][j + 1],
                lower[i + 1][j + 1], lower[i + 1][j],
                2, True, alternate
            )

    def wall(a, b):
        i, j = a
        k, l = b
        quad(
            lower[i][j], lower[k][l],
            upper[k][l], upper[i][j],
            2, False
        )

    for i in range(rows):
        wall((i, 0), (i + 1, 0))
        wall((i + 1, steps), (i, steps))

    for j in range(steps):
        wall((rows, j), (rows, j + 1))
        wall((0, j + 1), (0, j))

    orient_component(first_face)


# ---------------------------------------------------------------------------
# Single soft dorsal with a raked leading edge and uneven free margin
# ---------------------------------------------------------------------------

dorsal_outline = [
    (-41.19, 124.90),
    (-41.81, 127.62),
    (-41.49, 129.72),
    (-40.63, 131.65),
    (-39.46, 133.35),
    (-38.02, 134.88),
    (-36.60, 136.35),
    (-35.11, 137.72),
    (-33.49, 139.00),
    (-31.99, 140.24),
    (-30.57, 141.38),
    (-29.17, 142.38),
    (-27.94, 143.36),
    (-26.79, 144.18),
    (-25.76, 144.84),
    (-24.77, 145.34),
    (-23.83, 145.73),
]

dorsal_phase = [rng.uniform(-0.095, 0.095) for i in range(17)]
dorsal_rag = [rng.uniform(-0.24, 0.19) for i in range(17)]


def dorsal_eval(i, t):
    f = i / 16.0
    base_y = 102.65 + 29.65 * f
    dorsal, ventral, width, h = section(base_y)

    base_x = dorsal + 1.62
    tip_x, tip_y = dorsal_outline[i]

    tip_x += dorsal_rag[i] * (0.42 + 0.58 * f)

    x = lerp(base_x, tip_x, t)
    x -= (1.21 - 0.68 * f) * sin(pi * t)

    y = lerp(base_y, tip_y, t)
    y -= (1.04 - 0.79 * f) * sin(pi * t)

    target = 0.87 + 5.96 * f ** 1.85

    z = lerp(h, target, smooth(0.0, 1.03, t))
    z -= 0.51 * sin(pi * t) * (1.0 - f)
    z += 0.20 * sin(pi * t) * sin(4.6 * f)
    z += 0.127 * sin(i * 1.61 + 0.27) * t

    thickness = lerp(1.18, 0.155, t ** 0.75)
    thickness += 0.185 * (1.0 - f) ** 5 * (1.0 - 0.57 * t)

    field = (
        14.8 * f + dorsal_phase[i] * t,
        t, f
    )
    attributes = (0.105 + 0.135 * f, 0.0, 0.0)

    return x, y, z, thickness, field, attributes


fin_shell(16, 4, dorsal_eval)


# ---------------------------------------------------------------------------
# Low anal fin following the changing depth of the caudal peduncle
# ---------------------------------------------------------------------------

anal_phase = [rng.uniform(-0.085, 0.085) for i in range(19)]
anal_rag = [rng.uniform(-0.27, 0.24) for i in range(19)]


def anal_eval(i, t):
    f = i / 18.0

    base_y = 160.35 + 38.25 * f
    dorsal, ventral, width, h = section(base_y)
    base_x = ventral - 1.45

    tip_y = 172.61 + 32.62 * f + 0.74 * sin(pi * f)
    tip_x = section(tip_y)[1]
    tip_x += 1.72 + 6.66 * (1.0 - f) ** 1.46
    tip_x += anal_rag[i]

    y = lerp(base_y, tip_y, t)
    y -= 0.29 * sin(pi * t)

    boundary = section(y)[1]
    root_distance = base_x - section(base_y)[1]
    tip_distance = tip_x - section(tip_y)[1]

    x = boundary + lerp(root_distance, tip_distance, t)
    x += 0.36 * sin(pi * t) * (1.0 - f)

    local_h = section(y)[3]
    end_height = 0.76 + 1.16 * f

    z = lerp(local_h, end_height, smooth(0.08, 1.0, t))
    z += 0.128 * sin(pi * t) * sin(5.0 * f)
    z += 0.093 * t * sin(i * 1.88)

    thickness = lerp(0.95, 0.147, t ** 0.75)

    field = (
        17.45 * f + anal_phase[i] * t,
        t, f
    )
    attributes = (0.565 + 0.155 * f, 0.0, 1.0)

    return x, y, z, thickness, field, attributes


fin_shell(18, 4, anal_eval)


# ---------------------------------------------------------------------------
# Pectoral fins folded over the curvature of the flanks
# ---------------------------------------------------------------------------

def build_pectoral(side):
    count = 14
    phases = [rng.uniform(-0.085, 0.085) for i in range(count + 1)]
    rag = [rng.uniform(-0.37, 0.34) for i in range(count + 1)]

    def evaluate(i, t):
        f = i / count

        base_x = 3.89 + 8.14 * f
        base_y = 53.89 - 5.22 * f + 0.41 * sin(pi * f)

        if side > 0.0:
            tip_x = 10.13 + 10.81 * f - 1.58 * f ** 4
            tip_y = 90.72 - 21.61 * f ** 1.37
        else:
            tip_x = 11.35 + 10.66 * f - 1.47 * f ** 4
            tip_y = 88.88 - 21.25 * f ** 1.33

        tip_y += rag[i] * (0.63 + 0.37 * f)

        x = lerp(base_x, tip_x, t)
        x -= 0.83 * sin(pi * t) * (1.0 - 0.42 * f)

        y = lerp(base_y, tip_y, t)
        y += 0.31 * sin(pi * t) * sin(pi * f)

        skin = surface_z(x, y, side)

        thickness = lerp(0.94, 0.149, t ** 0.72)
        thickness += (
            0.186 * (1.0 - f) ** 4 *
            (1.0 - t * 0.76)
        )

        if side > 0.0:
            clearance = -0.57 + 0.635 * smooth(0.0, 0.24, t)
            clearance += (
                0.20 * sin(pi * t) *
                (0.63 + 0.37 * sin(pi * f))
            )
            clearance += 0.043 * t * sin(i * 1.65)
            z = skin + clearance + thickness * 0.38
        else:
            clearance = -0.42 + 0.49 * smooth(0.0, 0.28, t)
            z = max(
                0.5 * thickness,
                skin - clearance - 0.41 * thickness
            )

        field = (
            13.2 * f + phases[i] * t,
            t, f
        )
        attributes = (0.255 + 0.185 * f, 0.0, 0.65)

        return x, y, z, thickness, field, attributes

    fin_shell(count, 5, evaluate)


build_pectoral(1.0)
build_pectoral(-1.0)


# ---------------------------------------------------------------------------
# Pelvic pair beneath the dorsal
# ---------------------------------------------------------------------------

def build_pelvic(side):
    count = 9
    phases = [rng.uniform(-0.082, 0.082) for i in range(count + 1)]
    rag = [rng.uniform(-0.27, 0.22) for i in range(count + 1)]

    def evaluate(i, t):
        f = i / count

        base_y = 110.12 + 5.41 * f
        dorsal, ventral, width, h = section(base_y)

        if side > 0.0:
            base_x = ventral - 5.67 + 3.89 * f
            tip_x = 18.88 + 7.73 * f
            tip_y = 136.14 - 9.38 * f ** 1.22
        else:
            base_x = ventral - 4.74 + 3.27 * f
            tip_x = 23.91 + 6.23 * f
            tip_y = 134.37 - 10.32 * f ** 1.17

        tip_y += rag[i]

        x = lerp(base_x, tip_x, t)
        x += 0.42 * sin(pi * t)

        y = lerp(base_y, tip_y, t)
        y -= 0.32 * sin(pi * t)

        thickness = lerp(0.87, 0.145, t ** 0.73)
        thickness += 0.105 * (1.0 - f) ** 4

        dorsal_y, ventral_y, width_y, h_y = section(y)
        distance = ventral_y - x

        if side > 0.0:
            sample_x = min(x, ventral_y - 0.85)
            contact = surface_z(sample_x, y, 1.0)

            clearance = -0.48 + 0.58 * smooth(0.0, 0.28, t)
            clearance += 0.14 * sin(pi * t)

            on_flank = contact + clearance + 0.38 * thickness
            over_edge = h_y + 0.50 - max(0.0, -distance) * 0.83

            blend = 1.0 - smooth(-1.65, 1.49, distance)
            z = lerp(on_flank, over_edge, blend)
            z += 0.072 * t * sin(i * 1.28)

        else:
            sample_x = min(x, ventral_y - 0.68)
            contact = surface_z(sample_x, y, -1.0)

            attached = contact + 0.36 - 0.47 * smooth(0.0, 0.24, t)
            ground = 0.5 * thickness + 0.09 + 0.03 * sin(i * 1.29)

            settle = smooth(0.02, 0.72, t)
            z = lerp(attached, ground, settle)

            if distance > 0.25:
                z = min(z, contact + 0.12)

        z = max(0.5 * thickness, z)

        field = (
            8.10 * f + phases[i] * t,
            t, f
        )
        attributes = (0.70 + 0.125 * f, 0.0, 0.91)

        return x, y, z, thickness, field, attributes

    fin_shell(count, 4, evaluate)


build_pelvic(1.0)
build_pelvic(-1.0)


# ---------------------------------------------------------------------------
# Validation and final assembly
# ---------------------------------------------------------------------------

if len(triangles) > 8000:
    raise RuntimeError("PackingHerring exceeds the 8000 triangle budget")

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
    raise RuntimeError("Unexpected snout-to-tail measurement")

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

mesh.materials.append(skin_material)
mesh.materials.append(eye_material)
mesh.materials.append(fin_material)

for polygon, material_index, smooth_face in zip(
        mesh.polygons, materials, smooth_faces):
    polygon.material_index = material_index
    polygon.use_smooth = smooth_face

# Point attributes carry anatomical pigmentation and fin-ray coordinates.
# No UV maps are created.

attribute_data = (
    ("AnatomicalPosition", [tuple(v) for v in vertices]),
    ("SkinField", skin_fields),
    ("SkinRelief", skin_reliefs),
    ("FinField", fin_fields),
    ("FinRoot", fin_roots),
)

for name, values in attribute_data:
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attribute.data.foreach_set(
        "vector",
        [component for value in values for component in value]
    )

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Open boundary in PackingHerring")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent face winding in PackingHerring")

bm.free()

fish = bpy.data.objects.new("PackingHerring", mesh)
bpy.context.scene.collection.objects.link(fish)

fish.location = (0.0, 0.0, 0.0)
fish.rotation_euler = (0.0, 0.0, 0.0)
fish.scale = (1.0, 1.0, 1.0)

mesh.update()
