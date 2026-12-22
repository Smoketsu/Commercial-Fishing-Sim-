import bpy
import bmesh
import math
import random
from mathutils import Vector

# LiftBasket
# Dimensions are specified in millimetres throughout construction.
# Vertex coordinates are converted to metres when the mesh is assembled.

random.seed(731946)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt
radians = math.radians

vertices = []
faces = []
face_materials = []
face_smoothing = []
sharp_edges = set()
materials = []


# ---------------------------------------------------------------------------
# Material construction
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.columns = {}
        self.depth = {}

        self.bsdf = self.node("ShaderNodeBsdfPrincipled", "Surface", 20)
        self.output = self.node("ShaderNodeOutputMaterial", "Material", 21)
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])

        coordinates = self.node("ShaderNodeTexCoord", "Object coordinates", 0)
        self.p = self.vector_scale(coordinates.outputs["Object"], 1000.0)
        self.x, self.y, self.z = self.separate(self.p)

    def node(self, kind, label="", column=1):
        n = self.nodes.new(kind)
        if label:
            n.label = label
        row = self.columns.get(column, 0)
        n.location = (column * 225, -row * 245)
        self.columns[column] = row + 1
        self.depth[n.name] = column
        return n

    def column(self, *values):
        result = 0
        for value in values:
            if hasattr(value, "node"):
                result = max(result, self.depth.get(value.node.name, 0))
        return result + 1

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, clamp=False, label=""):
        n = self.node("ShaderNodeMath", label, self.column(a, b))
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def div(self, a, b):
        return self.math("DIVIDE", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def sine(self, a):
        return self.math("SINE", a)

    def cosine(self, a):
        return self.math("COSINE", a)

    def saturate(self, a):
        return self.math("MULTIPLY", a, 1.0, True)

    def inverse(self, a):
        return self.sub(1.0, a)

    def remap(self, a, low, high):
        return self.saturate(self.mul(self.sub(a, low), 1.0 / (high - low)))

    def vector_scale(self, v, scale):
        n = self.node("ShaderNodeVectorMath", "", self.column(v, scale))
        n.operation = "SCALE"
        self.put(n.inputs[0], v)
        self.put(n.inputs["Scale"], scale)
        return n.outputs["Vector"]

    def vector_multiply(self, v, factors):
        n = self.node("ShaderNodeVectorMath", "", self.column(v))
        n.operation = "MULTIPLY"
        self.put(n.inputs[0], v)
        self.put(n.inputs[1], factors)
        return n.outputs["Vector"]

    def separate(self, v):
        n = self.node("ShaderNodeSeparateXYZ", "", self.column(v))
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ", "", self.column(x, y, z))
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def radial(self, x=None, y=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        return self.math("SQRT", self.add(self.mul(x, x), self.mul(y, y)))

    def noise(self, scale, detail=3.0, roughness=0.62,
              distortion=0.0, vector=None, label=""):
        v = self.p if vector is None else vector
        n = self.node("ShaderNodeTexNoise", label, self.column(v))
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, scale, vector=None, label=""):
        v = self.p if vector is None else vector
        n = self.node("ShaderNodeTexVoronoi", label, self.column(v))
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0
        return n.outputs["Distance"], n.outputs["Color"]

    def ramp(self, value, stops, label=""):
        n = self.node("ShaderNodeValToRGB", label, self.column(value))
        cr = n.color_ramp
        cr.interpolation = 'EASE'

        first = cr.elements[0]
        last = cr.elements[1]
        first.position = stops[0][0]
        first.color = (*stops[0][1], 1.0)
        last.position = stops[-1][0]
        last.color = (*stops[-1][1], 1.0)

        for position, rgb in stops[1:-1]:
            element = cr.elements.new(position)
            element.color = (*rgb, 1.0)

        self.put(n.inputs["Fac"], value)
        return n.outputs["Color"]

    def mix(self, factor, a, b, label=""):
        n = self.node("ShaderNodeMix", label, self.column(factor, a, b))
        n.data_type = 'RGBA'
        n.clamp_factor = True
        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def bump(self, height, strength, distance, normal=None, label=""):
        n = self.node("ShaderNodeBump", label,
                      self.column(height, normal))
        self.put(n.inputs["Height"], height)
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs["Normal"]

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)

        last = max(self.depth.values()) + 1
        self.bsdf.location = (last * 225, 0)
        self.output.location = ((last + 1) * 225, 0)

        index = len(materials)
        materials.append(self.material)
        return index


def damage_lines(s, direction=(0.13, 3.8, 1.1)):
    grain_vector = s.vector_multiply(s.p, direction)
    cut_field = s.noise(0.48, 2.5, 0.58, 0.16, grain_vector,
                        "Dragged abrasion")
    fine_cuts = s.inverse(
        s.remap(s.absolute(s.sub(cut_field, 0.49)), 0.003, 0.028)
    )
    interrupted = s.remap(s.noise(0.086, 3.0), 0.49, 0.67)
    return s.mul(fine_cuts, interrupted)


def water_beads(s, color, roughness, normal, amount=1.0):
    distance, cell_color = s.voronoi(0.265, label="Small water beads")
    randomness, _, _ = s.separate(cell_color)
    radius = s.add(0.045, s.mul(randomness, 0.155))
    normalized = s.div(distance, radius)

    dome = s.math(
        "SQRT",
        s.maximum(0.0, s.sub(1.0, s.mul(normalized, normalized)))
    )

    wet_field = s.remap(s.noise(0.038, 2.0), 0.35, 0.59)
    wet_field = s.mul(wet_field, amount)
    dome = s.mul(dome, wet_field)
    mask = s.mul(s.inverse(s.remap(normalized, 0.78, 1.04)), wet_field)

    roughness = s.mul(roughness, s.sub(1.0, s.mul(mask, 0.76)))
    color = s.mix(s.mul(mask, 0.10), color,
                  (0.10, 0.16, 0.17, 1.0), "Wet darkening")
    normal = s.bump(dome, 0.63, 0.00034, normal, "Beaded water")
    return color, roughness, normal


def galvanized_material():
    s = Surface("Hot-dip zinc | worn cage steel")

    cloud = s.noise(0.043, 5.0, 0.67, 0.22, label="Zinc weathering")
    small = s.noise(0.92, 3.0, 0.68, label="Pitted galvanising")
    _, crystals = s.voronoi(0.39, label="Galvanised spangle")
    crystal, _, _ = s.separate(crystals)

    variation = s.add(s.mul(cloud, 0.61), s.mul(crystal, 0.39))
    color = s.ramp(variation, [
        (0.10, (0.142, 0.176, 0.184)),
        (0.37, (0.256, 0.290, 0.296)),
        (0.55, (0.365, 0.398, 0.403)),
        (0.77, (0.482, 0.506, 0.503)),
        (0.94, (0.570, 0.588, 0.582))
    ], "Weathered zinc alloy")

    radial = s.radial()
    junction_distance = s.absolute(s.sub(s.z, 31.0))
    for level in (100.0, 163.0, 226.0, 289.0, 362.5):
        junction_distance = s.minimum(
            junction_distance, s.absolute(s.sub(s.z, level))
        )

    angle = s.math("ARCTAN2", s.y, s.x)
    nearest_post = s.mul(
        s.absolute(s.sine(s.mul(angle, 6.0))), 35.0
    )
    joint = s.mul(
        s.inverse(s.remap(junction_distance, 5.0, 13.0)),
        s.inverse(s.remap(nearest_post, 5.0, 17.0))
    )

    tarnish = s.mul(joint, s.remap(cloud, 0.33, 0.68))
    color = s.mix(s.mul(tarnish, 0.61), color,
                  (0.090, 0.106, 0.101, 1.0), "Weld tarnish")

    oxide = s.mul(tarnish, s.remap(s.noise(0.65, 3.0), 0.65, 0.79))
    color = s.mix(s.mul(oxide, 0.52), color,
                  (0.165, 0.071, 0.027, 1.0), "Local oxidation")

    salt_noise = s.add(s.mul(cloud, 0.72), s.mul(small, 0.28))
    salt = s.remap(salt_noise, 0.628, 0.752)
    color = s.mix(s.mul(salt, 0.53), color,
                  (0.625, 0.660, 0.625, 1.0), "Salt bloom")

    cuts = damage_lines(s, (0.77, 0.76, 0.11))
    color = s.mix(s.mul(cuts, 0.55), color,
                  (0.540, 0.553, 0.542, 1.0))

    metallic = s.sub(0.90, s.add(s.mul(salt, 0.39),
                                  s.mul(oxide, 0.42)))
    roughness = s.add(0.285, s.mul(cloud, 0.205))
    roughness = s.add(roughness, s.mul(salt, 0.18))
    roughness = s.sub(roughness, s.mul(cuts, 0.12))

    normal = s.bump(cloud, 0.23, 0.00036, label="Shallow knocks")
    normal = s.bump(crystal, 0.19, 0.000045, normal, "Zinc crystals")
    normal = s.bump(small, 0.27, 0.000077, normal, "Pitting")
    normal = s.bump(s.inverse(cuts), 0.38, 0.000075, normal)
    color, roughness, normal = water_beads(
        s, color, roughness, normal, 0.78
    )

    return s.finish(color, metallic, roughness, normal)


def stainless_material(pan=False):
    name = ("316L stainless | pressed trap floor" if pan
            else "316L stainless | machined fittings")
    s = Surface(name)

    radial = s.radial()
    cloud = s.noise(0.021, 5.0, 0.67, 0.27, label="Handling marks")
    fine = s.noise(1.8, 2.0, 0.61, label="Fine metal grain")

    if pan:
        waved_radius = s.add(
            radial,
            s.mul(s.noise(0.079, 3.0, 0.63), 1.7)
        )
        brushed_vector = s.combine(
            s.mul(waved_radius, 3.9),
            s.mul(s.z, 2.0),
            s.mul(s.x, 0.032)
        )
    else:
        brushed_vector = s.vector_multiply(s.p, (1.85, 1.85, 0.105))

    brush = s.noise(0.85, 2.5, 0.57, 0.035, brushed_vector,
                    "Directional grinding")

    tone = s.add(s.mul(cloud, 0.56), s.mul(brush, 0.44))
    color = s.ramp(tone, [
        (0.10, (0.245, 0.282, 0.294)),
        (0.38, (0.390, 0.431, 0.441)),
        (0.60, (0.495, 0.530, 0.535)),
        (0.86, (0.625, 0.651, 0.650))
    ], "Brushed stainless steel")

    cuts = damage_lines(s, (0.09, 2.8, 1.7))

    if pan:
        swirl_a = s.radial(s.add(s.x, 37.0), s.sub(s.y, 57.0))
        swirl_b = s.radial(s.sub(s.x, 84.0), s.add(s.y, 29.0))

        def swirl(radius, frequency, phase):
            uneven = s.mul(s.noise(0.065, 3.0), 2.9)
            wave = s.sine(s.add(s.mul(radius, frequency),
                                s.add(uneven, phase)))
            return s.remap(wave, 0.987, 0.999)

        swirls = s.maximum(swirl(swirl_a, 2.77, 0.0),
                            swirl(swirl_b, 4.15, 1.8))
        swirls = s.mul(swirls,
                        s.remap(s.noise(0.048, 3.0), 0.49, 0.65))
        cuts = s.maximum(cuts, swirls)

        corner = s.remap(radial, 177.0, 203.0)
        corner = s.mul(corner, s.remap(cloud, 0.28, 0.68))
        color = s.mix(s.mul(corner, 0.35), color,
                      (0.115, 0.149, 0.135, 1.0), "Trapped residue")
    else:
        corner = s.mul(s.remap(cloud, 0.58, 0.76), 0.36)

    color = s.mix(s.mul(cuts, 0.44), color,
                  (0.652, 0.672, 0.665, 1.0), "Polished scratch edges")

    salt = s.remap(
        s.add(s.mul(cloud, 0.75), s.mul(fine, 0.25)), 0.655, 0.755
    )
    color = s.mix(s.mul(salt, 0.42), color,
                  (0.680, 0.688, 0.625, 1.0), "Dried splash marks")

    roughness = s.add(0.226, s.mul(brush, 0.181))
    roughness = s.add(roughness, s.mul(corner, 0.125))
    roughness = s.add(roughness, s.mul(salt, 0.15))
    roughness = s.sub(roughness, s.mul(cuts, 0.112))
    metallic = s.sub(0.965, s.mul(salt, 0.32))

    normal = s.bump(cloud, 0.23, 0.00048, label="Pressed metal dents")
    normal = s.bump(brush, 0.32, 0.000048, normal, "Brush grain")
    normal = s.bump(fine, 0.14, 0.000024, normal)
    normal = s.bump(s.inverse(cuts), 0.48, 0.000087, normal,
                    "Swirling scratches")
    color, roughness, normal = water_beads(
        s, color, roughness, normal, 1.0
    )

    return s.finish(color, metallic, roughness, normal)


def yellow_material():
    s = Surface("Safety yellow | chipped marine enamel")

    cloud = s.noise(0.037, 4.2, 0.69, 0.25, label="Faded enamel")
    breakup = s.noise(0.235, 4.0, 0.68, 0.30, label="Paint failure")
    fine = s.noise(1.28, 2.5, 0.66, label="Orange peel")

    radial = s.radial()
    outside = s.remap(radial, 216.0, 229.5)
    crown = s.remap(s.z, 362.0, 374.5)

    exposure = s.maximum(outside, crown)
    chips_field = s.add(s.mul(breakup, 0.55), s.mul(cloud, 0.45))
    chips_field = s.add(chips_field, s.mul(exposure, 0.082))

    chips = s.remap(chips_field, 0.655, 0.706)
    chip_border = s.sub(s.remap(chips_field, 0.626, 0.676), chips)
    chip_border = s.saturate(chip_border)

    paint = s.ramp(cloud, [
        (0.10, (0.330, 0.161, 0.012)),
        (0.36, (0.610, 0.328, 0.015)),
        (0.58, (0.805, 0.475, 0.026)),
        (0.79, (0.897, 0.600, 0.065)),
        (0.96, (0.883, 0.660, 0.129))
    ], "Weathered safety yellow")

    exposed = s.ramp(fine, [
        (0.12, (0.110, 0.140, 0.145)),
        (0.48, (0.285, 0.320, 0.324)),
        (0.83, (0.510, 0.530, 0.510))
    ], "Exposed steel")

    paint = s.mix(s.mul(chip_border, 0.76), paint,
                  (0.205, 0.121, 0.031, 1.0), "Old primer")
    color = s.mix(chips, paint, exposed, "Lost enamel")

    circular_vector = s.combine(
        s.mul(radial, 1.35), s.mul(s.z, 2.1), s.mul(s.x, 0.032)
    )
    abrasion = s.noise(0.92, 2.0, 0.59, 0.15, circular_vector)
    abrasion = s.remap(abrasion, 0.625, 0.76)
    abrasion = s.mul(abrasion, s.remap(cloud, 0.38, 0.67))
    cuts = s.maximum(abrasion, damage_lines(s, (0.32, 0.34, 2.3)))

    color = s.mix(s.mul(cuts, 0.64), color, exposed, "Dragged steel")
    metal_mask = s.maximum(chips, s.mul(cuts, 0.71))

    salt = s.remap(
        s.add(s.mul(fine, 0.24), s.mul(cloud, 0.76)), 0.68, 0.79
    )
    color = s.mix(s.mul(salt, 0.45), color,
                  (0.710, 0.672, 0.506, 1.0))

    roughness = s.add(0.335, s.mul(cloud, 0.17))
    roughness = s.sub(roughness, s.mul(metal_mask, 0.111))
    roughness = s.add(roughness, s.mul(salt, 0.18))

    normal = s.bump(cloud, 0.23, 0.00053, label="Rail dents")
    normal = s.bump(fine, 0.17, 0.000047, normal)
    normal = s.bump(s.inverse(chips), 0.65, 0.000205, normal,
                    "Enamel thickness")
    normal = s.bump(s.inverse(cuts), 0.45, 0.000090, normal)
    color, roughness, normal = water_beads(
        s, color, roughness, normal, 0.87
    )

    return s.finish(color, s.mul(metal_mask, 0.91), roughness, normal)


def rope_material(horizontal=False):
    name = ("Worn cordage | circumferential serving" if horizontal
            else "Worn cordage | upright serving")
    s = Surface(name)

    theta = s.math("ARCTAN2", s.y, s.x)
    radial = s.radial()

    if horizontal:
        axial = s.mul(theta, 262.0 / TAU)
        around = s.math(
            "ARCTAN2", s.sub(s.z, 100.0), s.sub(radial, 217.0)
        )
    else:
        # Fold the six served uprights into a common local polar frame.
        six_theta = s.mul(theta, 6.0)
        local_angle = s.mul(
            s.math("ARCTAN2", s.sine(six_theta), s.cosine(six_theta)),
            1.0 / 6.0
        )
        local_x = s.sub(s.mul(radial, s.cosine(local_angle)), 209.5)
        local_y = s.mul(radial, s.sine(local_angle))
        around = s.math("ARCTAN2", local_y, local_x)
        axial = s.mul(s.z, 1.0 / 5.05)

    around_turns = s.mul(around, 1.0 / TAU)
    coarse = s.noise(0.051, 5.0, 0.72, 0.23, label="Wet cordage")
    irregular = s.noise(0.33, 3.5, 0.69, label="Uneven rope lay")
    fiber_noise = s.noise(2.75, 2.0, 0.64, label="Broken fibres")

    phase = s.add(axial, around_turns)
    phase = s.add(phase, s.mul(s.sub(irregular, 0.5), 0.16))

    turn_wave = s.add(0.5, s.mul(0.5, s.cosine(s.mul(phase, TAU))))
    turn_height = s.math("POWER", turn_wave, 0.42)
    groove = s.inverse(s.remap(turn_wave, 0.0, 0.125))

    strand_phase = s.add(s.mul(phase, 3.0), s.mul(around_turns, 8.0))
    strand_phase = s.add(strand_phase, s.mul(irregular, 0.27))
    strand = s.add(0.5, s.mul(
        0.5, s.cosine(s.mul(strand_phase, TAU))
    ))

    fiber_phase = s.sub(s.mul(phase, 18.0), s.mul(around_turns, 11.0))
    fiber_phase = s.add(fiber_phase, s.mul(fiber_noise, 0.84))
    fibers = s.add(0.5, s.mul(
        0.5, s.sine(s.mul(fiber_phase, TAU))
    ))

    tone = s.add(s.mul(coarse, 0.61), s.mul(irregular, 0.25))
    tone = s.add(tone, s.mul(strand, 0.14))

    color = s.ramp(tone, [
        (0.12, (0.044, 0.040, 0.029)),
        (0.31, (0.091, 0.077, 0.051)),
        (0.46, (0.157, 0.130, 0.084)),
        (0.61, (0.247, 0.204, 0.139)),
        (0.77, (0.360, 0.307, 0.221)),
        (0.93, (0.476, 0.422, 0.328))
    ], "Salt-bleached working rope")

    color = s.mix(s.mul(groove, 0.76), color,
                  (0.029, 0.026, 0.018, 1.0), "Shadow between turns")

    loose_fiber = s.mul(s.remap(fibers, 0.83, 1.0),
                        s.remap(fiber_noise, 0.43, 0.71))
    color = s.mix(s.mul(loose_fiber, 0.32), color,
                  (0.459, 0.395, 0.289, 1.0), "Abraded filaments")

    lower_stain = s.inverse(s.remap(s.z, 45.0, 156.0))
    lower_stain = s.mul(lower_stain, s.remap(coarse, 0.26, 0.65))
    color = s.mix(s.mul(lower_stain, 0.37), color,
                  (0.043, 0.058, 0.042, 1.0), "Deck staining")

    salt = s.remap(s.add(s.mul(coarse, 0.78),
                          s.mul(fiber_noise, 0.22)), 0.645, 0.766)
    color = s.mix(s.mul(salt, 0.47), color,
                  (0.494, 0.466, 0.379, 1.0))

    roughness = s.add(0.58, s.mul(coarse, 0.24))
    roughness = s.sub(roughness, s.mul(lower_stain, 0.14))

    normal = s.bump(turn_height, 0.90, 0.00150,
                    label="Helically served rope")
    normal = s.bump(strand, 0.57, 0.00029, normal,
                    "Three-strand cord")
    normal = s.bump(fibers, 0.38, 0.000099, normal,
                    "Twisted filaments")
    normal = s.bump(fiber_noise, 0.30, 0.000066, normal)

    return s.finish(color, 0.0, roughness, normal)


def lashing_material():
    s = Surface("Tarred twine | crossed seizings")
    cloud = s.noise(0.17, 4.0, 0.70, 0.25)
    fiber = s.noise(2.8, 3.0, 0.67)
    tone = s.add(s.mul(cloud, 0.69), s.mul(fiber, 0.31))
    color = s.ramp(tone, [
        (0.10, (0.036, 0.033, 0.021)),
        (0.40, (0.106, 0.081, 0.047)),
        (0.65, (0.225, 0.169, 0.101)),
        (0.91, (0.360, 0.287, 0.180))
    ])
    normal = s.bump(cloud, 0.42, 0.00023)
    normal = s.bump(fiber, 0.66, 0.00013, normal)
    return s.finish(color, 0.0, s.add(0.54, s.mul(cloud, 0.23)), normal)


def plastic_material():
    s = Surface("Blue-green nylon | worn release hardware")

    cloud = s.noise(0.068, 4.0, 0.66, 0.26)
    texture = s.noise(1.27, 3.0, 0.65)
    cuts = damage_lines(s, (0.32, 1.7, 0.84))

    color = s.ramp(cloud, [
        (0.10, (0.006, 0.038, 0.039)),
        (0.38, (0.009, 0.113, 0.112)),
        (0.62, (0.014, 0.195, 0.181)),
        (0.84, (0.048, 0.273, 0.245))
    ], "Faded marine nylon")

    color = s.mix(s.mul(cuts, 0.74), color,
                  (0.188, 0.384, 0.324, 1.0), "Stress whitening")

    staining = s.remap(s.add(s.mul(cloud, 0.69),
                              s.mul(texture, 0.31)), 0.59, 0.76)
    color = s.mix(s.mul(staining, 0.66), color,
                  (0.052, 0.066, 0.039, 1.0), "Grease and residue")

    roughness = s.add(0.32, s.mul(cloud, 0.19))
    roughness = s.add(roughness, s.mul(cuts, 0.16))

    normal = s.bump(texture, 0.28, 0.000058)
    normal = s.bump(s.inverse(cuts), 0.54, 0.00014, normal)
    color, roughness, normal = water_beads(
        s, color, roughness, normal, 0.74
    )
    return s.finish(color, 0.0, roughness, normal)


def weld_material():
    s = Surface("Ground weld | stainless filler")

    coarse = s.noise(0.41, 4.0, 0.67, 0.38)
    grinding = s.noise(
        0.83, 2.0, 0.61, 0.12,
        s.vector_multiply(s.p, (0.35, 0.35, 3.4))
    )
    color = s.ramp(coarse, [
        (0.12, (0.136, 0.151, 0.151)),
        (0.41, (0.261, 0.286, 0.281)),
        (0.70, (0.453, 0.469, 0.457)),
        (0.90, (0.546, 0.539, 0.484))
    ])
    normal = s.bump(coarse, 0.48, 0.00025)
    normal = s.bump(grinding, 0.42, 0.000105, normal)
    return s.finish(color, 0.87, s.add(0.28, s.mul(coarse, 0.21)), normal)


def scale_material():
    s = Surface("Fish scales | pearlescent residue")

    cloud = s.noise(0.56, 3.0, 0.65)
    fine = s.noise(3.1, 2.0, 0.61)
    color = s.ramp(cloud, [
        (0.10, (0.133, 0.177, 0.164)),
        (0.34, (0.295, 0.399, 0.386)),
        (0.49, (0.486, 0.575, 0.585)),
        (0.63, (0.634, 0.636, 0.547)),
        (0.89, (0.780, 0.804, 0.732))
    ], "Silvery scale variation")
    normal = s.bump(fine, 0.27, 0.000046)
    return s.finish(color, 0.42, s.add(0.135, s.mul(fine, 0.18)), normal)


ZINC = galvanized_material()
STEEL = stainless_material()
PAN = stainless_material(True)
YELLOW = yellow_material()
ROPE_VERTICAL = rope_material(False)
ROPE_HORIZONTAL = rope_material(True)
LASHING = lashing_material()
NYLON = plastic_material()
WELD = weld_material()
SCALE = scale_material()


# ---------------------------------------------------------------------------
# Closed mesh primitives
# ---------------------------------------------------------------------------

def vertex(point):
    vertices.append(tuple(float(c) * 0.001 for c in point))
    return len(vertices) - 1


def face(indices, material, smooth=True):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smoothing.append(smooth)


def sharp_loop(indices):
    for i in range(len(indices)):
        a = indices[i]
        b = indices[(i + 1) % len(indices)]
        sharp_edges.add(tuple(sorted((a, b))))


def orient_component(start):
    # Every primitive is a closed shell with internally consistent winding.
    # Signed volume selects the outward orientation independently per shell.
    origin = Vector(vertices[faces[start][0]])
    volume = 0.0

    for polygon in faces[start:]:
        a = Vector(vertices[polygon[0]]) - origin
        for i in range(1, len(polygon) - 1):
            b = Vector(vertices[polygon[i]]) - origin
            c = Vector(vertices[polygon[i + 1]]) - origin
            volume += a.dot(b.cross(c))

    if volume < 0.0:
        for i in range(start, len(faces)):
            faces[i] = tuple(reversed(faces[i]))


def loft(rings, material, closed=False, sharp=(),
         band_materials=None, smooth=True, cap_material=None):
    start = len(faces)
    ids = [[vertex(p) for p in ring] for ring in rings]
    count = len(ids[0])
    ring_count = len(ids)

    for ring in ids:
        assert len(ring) == count

    steps = ring_count if closed else ring_count - 1
    for i in range(steps):
        j = (i + 1) % ring_count
        mat = (band_materials[i] if band_materials is not None
               else material)

        for k in range(count):
            m = (k + 1) % count
            face((ids[i][k], ids[i][m], ids[j][m], ids[j][k]),
                 mat, smooth)

    if not closed:
        cap = material if cap_material is None else cap_material
        face(tuple(reversed(ids[0])), cap, False)
        face(ids[-1], cap, False)
        sharp_loop(ids[0])
        sharp_loop(ids[-1])

    for i in sharp:
        sharp_loop(ids[i])

    orient_component(start)
    return ids


def lathe(profile, segments, material, center=(0.0, 0.0),
          sharp=(), phase=0.0, band_materials=None):
    cx, cy = center
    rings = []
    for radius, z in profile:
        rings.append([
            (cx + radius * cos(TAU * i / segments + phase),
             cy + radius * sin(TAU * i / segments + phase),
             z)
            for i in range(segments)
        ])
    return loft(rings, material, sharp=sharp,
                band_materials=band_materials)


def torus(major, minor, z, segments, sides, material,
          phase=0.0, irregularity=0.0):
    rings = []

    for i in range(segments):
        a = TAU * i / segments
        radial = Vector((cos(a), sin(a), 0.0))
        center = radial * major + Vector((0.0, 0.0, z))
        radius = minor + irregularity * (
            0.55 * sin(7.0 * a + 0.4) +
            0.27 * sin(13.0 * a + 1.8) +
            0.18 * cos(19.0 * a)
        )
        rings.append([
            center + radial * (radius * cos(TAU * j / sides + phase))
            + Vector((0.0, 0.0, radius * sin(TAU * j / sides + phase)))
            for j in range(sides)
        ])

    return loft(rings, material, closed=True)


def axis_basis(axis):
    direction = Vector(axis).normalized()
    helper = (Vector((0.0, 0.0, 1.0))
              if abs(direction.z) < 0.92 else Vector((1.0, 0.0, 0.0)))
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
            center + u * (radius * cos(TAU * i / sides + phase))
            + v * (radius * sin(TAU * i / sides + phase))
            for i in range(sides)
        ])

    return loft(rings, material, sharp=sharp,
                band_materials=band_materials)


def cylinder(a, b, radius, sides, material, phase=0.0):
    a = Vector(a)
    b = Vector(b)
    axis = b - a
    return axial_profile(a, axis, [(0.0, radius), (axis.length, radius)],
                         sides, material, phase=phase)


def block(center, dimensions, material):
    x, y, z = center
    dx, dy, dz = (dimension * 0.5 for dimension in dimensions)
    rings = [
        [(x - dx, y - dy, z + side * dz),
         (x + dx, y - dy, z + side * dz),
         (x + dx, y + dy, z + side * dz),
         (x - dx, y + dy, z + side * dz)]
        for side in (-1.0, 1.0)
    ]
    return loft(rings, material, smooth=False)


def frame(angle_degrees):
    a = radians(angle_degrees)
    outward = Vector((sin(a), -cos(a), 0.0))
    tangent = Vector((cos(a), sin(a), 0.0))
    return outward, tangent


UP = Vector((0.0, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Pressed stainless drop floor
# ---------------------------------------------------------------------------

# The return underneath the pan forms a continuous supporting foot at z=0.
# Its outer edge closes against the underside of the fixed galvanized hoop.

floor_profile = [
    (165.0, 3.0),
    (170.0, 0.0),
    (180.0, 0.0),
    (185.0, 3.0),
    (205.0, 3.0),
    (212.0, 7.0),
    (212.0, 19.0),
    (210.0, 21.0),
    (205.0, 21.0),
    (199.0, 11.0),
    (193.0, 9.0)
]

lathe(floor_profile, 64, PAN, sharp=(1, 2, 4, 6, 7, 8))


# ---------------------------------------------------------------------------
# Load-bearing cage
# ---------------------------------------------------------------------------

# Maximum outside diameter is 460 mm.
torus(217.5, 12.5, 362.5, 72, 12, YELLOW)
torus(211.0, 10.0, 31.0, 64, 8, ZINC)

for hoop_z in (163.0, 226.0, 289.0):
    torus(219.8, 5.2, hoop_z, 64, 6, ZINC)

# The lower rubbing hoop is served continuously with weathered cordage.
torus(217.0, 8.2, 100.0, 64, 8, ROPE_HORIZONTAL,
      irregularity=0.25)

for k in range(12):
    angle = 30.0 * k
    outward, tangent = frame(angle)
    base = outward * 209.5

    cylinder(base + UP * 31.0, base + UP * 362.5,
             7.25, 8, ZINC, phase=PI / 8.0)

    if k % 2 == 1:
        # Slightly built-up whipping at either end of the serving.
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
        for station, (radius, z) in enumerate(profile):
            ring = []
            for j in range(9):
                a = TAU * j / 9.0
                radius_at_point = radius + (
                    0.19 * sin(3.0 * a + k * 0.47 + station * 0.27)
                    + 0.09 * cos(2.0 * a + station)
                )
                variation = 0.31 * sin(2.0 * a + k * 0.91)
                ring.append(
                    base
                    + outward * (radius_at_point * cos(a))
                    + tangent * (radius_at_point * sin(a))
                    + UP * (z + variation)
                )
            sleeve_rings.append(ring)

        loft(sleeve_rings, ROPE_VERTICAL, sharp=(2, 5))


# ---------------------------------------------------------------------------
# Crossed rope seizings at the lower rubbing hoop
# ---------------------------------------------------------------------------

def crossed_seizing(angle, direction, outer):
    outward, tangent = frame(angle)
    rings = []

    # A tilted closed oval passes over the rubbing hoop and behind the post.
    # The second turn sits slightly proud where the two turns cross.
    front = 228.02 if outer else 225.65
    back = 195.50 if outer else 197.85
    mid = (front + back) * 0.5
    depth = (front - back) * 0.5

    diagonal = (tangent + UP * direction).normalized()
    plane_normal = diagonal.cross(outward).normalized()

    for i in range(12):
        a = TAU * i / 12.0
        center = (
            outward * (mid + depth * sin(a))
            + tangent * (15.5 * cos(a))
            + UP * (100.0 + direction * 15.5 * cos(a))
        )

        derivative = (
            outward * (depth * cos(a))
            - tangent * (15.5 * sin(a))
            - UP * (direction * 15.5 * sin(a))
        ).normalized()

        perpendicular = derivative.cross(plane_normal).normalized()
        radius = 1.81 + 0.05 * sin(3.0 * a + angle)

        rings.append([
            center
            + plane_normal * (radius * cos(TAU * j / 5.0))
            + perpendicular * (radius * sin(TAU * j / 5.0))
            for j in range(5)
        ])

    loft(rings, LASHING, closed=True)


for position in (30, 90, 150, 210, 270, 330):
    crossed_seizing(position, 1.0, False)
    crossed_seizing(position, -1.0, True)


# ---------------------------------------------------------------------------
# Three forged lifting eyes, evenly spaced on the painted top rail
# ---------------------------------------------------------------------------

def lifting_eye(angle):
    outward, tangent = frame(angle)

    # Each eye is bent from 12 mm round bar. The widened ends represent
    # the ground weld fillets where the bar meets the top hoop.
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
    loft(rings, STEEL, sharp=(1, len(rings) - 2),
         band_materials=bands, cap_material=WELD)


for eye_angle in (60.0, 180.0, 300.0):
    lifting_eye(eye_angle)


# ---------------------------------------------------------------------------
# Rear hinge of the drop floor
# ---------------------------------------------------------------------------

# The two outer knuckles belong to the fixed cage. The middle knuckle
# and its lower tab are carried by the hinged stainless floor.

hinge_y = 218.0
hinge_z = 20.0

for x1, x2 in ((-36.0, -15.0), (-12.0, 12.0), (15.0, 36.0)):
    cylinder((x1, hinge_y, hinge_z), (x2, hinge_y, hinge_z),
             7.15, 10, STEEL, phase=PI / 10.0)

for x1, x2 in ((-15.1, -11.9), (11.9, 15.1)):
    cylinder((x1, hinge_y, hinge_z), (x2, hinge_y, hinge_z),
             7.42, 8, NYLON, phase=PI / 8.0)

# Captured hinge axle and upset ends.
axial_profile(
    (0.0, hinge_y, hinge_z), (1.0, 0.0, 0.0),
    [
        (-42.0, 4.10),
        (-40.8, 5.65),
        (-36.0, 5.65),
        (36.0, 5.65),
        (40.8, 5.65),
        (42.0, 4.10)
    ],
    8, STEEL, sharp=(1, 2, 3, 4), phase=PI / 8.0
)

for x in (-25.5, 25.5):
    block((x, 214.2, 28.3), (18.5, 9.2, 17.0), STEEL)

block((0.0, 211.8, 13.3), (22.0, 14.0, 12.8), STEEL)


# ---------------------------------------------------------------------------
# Front trip catch
# ---------------------------------------------------------------------------

# The hook rotates in the front plane about the upper headed stud.
# Its open throat captures the lower stud on the pressed floor.

block((0.0, -214.3, 42.0), (20.0, 9.4, 25.0), STEEL)

catch_outline = [
    (-8.0, 4.0),
    (6.0, 4.0),
    (7.0, 6.0),
    (6.0, 9.2),
    (-3.7, 9.2),
    (-5.9, 13.9),
    (-3.6, 19.0),
    (5.8, 19.0),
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
    # Parallel offset of a simple polygon for the ground edge bevel.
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

# Protective nylon thrust washer behind the release lever.
cylinder((0.0, -217.4, 46.0), (0.0, -219.4, 46.0),
         9.15, 8, NYLON, phase=PI / 8.0)


def headed_stud(z, start_depth, head_radius):
    axial_profile(
        (0.0, 0.0, z), (0.0, -1.0, 0.0),
        [
            (start_depth, 4.05),
            (223.8, 4.05),
            (224.1, head_radius),
            (227.6, head_radius),
            (228.7, head_radius - 1.1)
        ],
        10, STEEL, sharp=(1, 2, 3), phase=PI / 10.0
    )


headed_stud(14.0, 207.0, 6.55)
headed_stud(46.0, 210.0, 7.10)

# Moulded, slightly ribbed release grip.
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


# ---------------------------------------------------------------------------
# Small remnants of scales collected around the pressed floor return
# ---------------------------------------------------------------------------

def fish_scale(x, y, angle, length, width, lift):
    # A thin closed lenticular shell with a rounded, slightly asymmetric rim.
    start = len(faces)
    direction = Vector((cos(angle), sin(angle), 0.0))
    transverse = Vector((-sin(angle), cos(angle), 0.0))
    center = Vector((x, y, 9.095 + lift))

    perimeter = []
    for j in range(6):
        a = TAU * j / 6.0
        taper = 1.0 - 0.24 * cos(a)
        point = (
            center
            + direction * (0.5 * length * cos(a))
            + transverse * (0.5 * width * sin(a) * taper)
            + UP * (0.036 * sin(2.0 * a))
        )
        perimeter.append(vertex(point))

    upper = vertex(center - direction * (length * 0.09) + UP * 0.245)
    lower = vertex(center + UP * -0.145)

    for i in range(6):
        j = (i + 1) % 6
        face((perimeter[i], perimeter[j], upper), SCALE, True)
        face((perimeter[j], perimeter[i], lower), SCALE, True)

    sharp_loop(perimeter)
    orient_component(start)


scale_clusters = [
    (24.0, 4),
    (96.0, 3),
    (153.0, 5),
    (207.0, 2),
    (272.0, 4),
    (327.0, 4)
]

for center_angle, count in scale_clusters:
    for i in range(count):
        a = radians(center_angle + random.uniform(-5.3, 5.3))
        r = random.uniform(181.8, 190.5)
        x = r * sin(a)
        y = -r * cos(a)

        fish_scale(
            x, y,
            a + random.uniform(-1.9, 1.9),
            random.uniform(5.7, 10.2),
            random.uniform(3.8, 6.4),
            random.uniform(0.0, 0.068)
        )


# ---------------------------------------------------------------------------
# Assemble and validate a single mesh without UV generation or operators
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("LiftBasket")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for polygon, mat_index, smooth in zip(
        mesh.polygons, face_materials, face_smoothing):
    polygon.material_index = mat_index
    polygon.use_smooth = smooth

for edge in mesh.edges:
    if tuple(sorted(edge.vertices)) in sharp_edges:
        edge.use_edge_sharp = True

mesh.update()

# Verify that all separate manufactured parts have closed manifold surfaces.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), (
    "LiftBasket contains an open or non-manifold component"
)

assert all(edge.is_contiguous for edge in bm.edges), (
    "LiftBasket contains inconsistent face winding"
)

bm.free()

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)

assert triangle_count <= 12000, (
    "LiftBasket exceeds the 12000 triangle budget: "
    + str(triangle_count)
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

size = maximum - minimum

assert abs(minimum.z) < 0.000001
assert abs(size.x - 0.460) < 0.00001
assert abs(size.y - 0.460) < 0.00001
assert abs(size.z - 0.420) < 0.00001

basket = bpy.data.objects.new("LiftBasket", mesh)
bpy.context.scene.collection.objects.link(basket)

basket.location = (0.0, 0.0, 0.0)
basket.rotation_euler = (0.0, 0.0, 0.0)
basket.scale = (1.0, 1.0, 1.0)

basket["triangle_count"] = triangle_count
basket["diameter_m"] = 0.460
basket["height_m"] = 0.420
basket["front_axis"] = "-Y"
basket["construction"] = "Galvanised cage, served uprights, stainless drop floor"
