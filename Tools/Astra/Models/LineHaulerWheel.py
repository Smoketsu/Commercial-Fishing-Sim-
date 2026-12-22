import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(841729)

NAME = "LineHaulerWheel"
TAU = math.tau
PI = math.pi
Z_CENTER = 0.228
DISC_RADIUS = 0.228
CHANNEL_RADIUS = 0.198
CHANNEL_HALF_WIDTH = 0.050
BOLT_CIRCLE = 0.067
RIB_COUNT = 32
MARKED_RIB = 3
MARK_ANGLE = TAU * MARKED_RIB / RIB_COUNT

sin = math.sin
cos = math.cos


# ------------------------------------------------------------------------
# Procedural surface construction
# ------------------------------------------------------------------------

class Surface:

    def __init__(self, name, viewport):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*viewport, 1.0)

        tree = self.mat.node_tree
        tree.nodes.clear()
        self.nodes = tree.nodes
        self.links = tree.links
        self.rows = {}

        self.bsdf = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.bsdf.location = (2200, 100)
        self.bsdf.label = name

        output = self.nodes.new("ShaderNodeOutputMaterial")
        output.location = (2520, 100)
        self.links.new(self.bsdf.outputs["BSDF"], output.inputs["Surface"])

        tex = self.nodes.new("ShaderNodeTexCoord")
        tex.location = (-3000, 100)
        self.pos = tex.outputs["Object"]

    def node(self, kind, column=0, label=""):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        self.rows[column] = row + 1
        n.location = (-2720 + column * 245, 850 - row * 235)
        if label:
            n.label = label
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            if socket.type == 'RGBA':
                socket.default_value = (value, value, value, 1.0)
            elif socket.type == 'VECTOR':
                socket.default_value = (value, value, value)
            else:
                socket.default_value = value
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, column=5):
        n = self.node("ShaderNodeMath", column)
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b, column=5):
        return self.math('ADD', a, b, column)

    def sub(self, a, b, column=5):
        return self.math('SUBTRACT', a, b, column)

    def mul(self, a, b, column=5):
        return self.math('MULTIPLY', a, b, column)

    def inv(self, a, column=8):
        return self.sub(1.0, a, column)

    def linear(self, bias, terms, column=5):
        result = bias
        for coefficient, value in terms:
            term = value if coefficient == 1.0 else self.mul(
                coefficient, value, column)
            result = self.add(result, term, column + 1)
        return result

    def ramp(self, value, low, high, column=8, label=""):
        n = self.node("ShaderNodeMapRange", column, label)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs["Value"], value)
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def mix(self, factor, a, b, column=10, label=""):
        n = self.node("ShaderNodeMix", column, label)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def scale(self, value, factors, column=0):
        n = self.node("ShaderNodeVectorMath", column)
        n.operation = 'MULTIPLY'
        self.put(n.inputs[0], value)
        self.put(n.inputs[1], factors)
        return n.outputs[0]

    def separate(self, value, column=1):
        n = self.node("ShaderNodeSeparateXYZ", column)
        self.put(n.inputs[0], value)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def noise(self, scale, detail=3.0, roughness=0.6,
              distortion=0.0, vec=None, column=2, label=""):
        n = self.node("ShaderNodeTexNoise", column, label)
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.pos if vec is None else vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def weather(self):
        n = self.node("ShaderNodeAttribute", 0, "Local service wear")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = "Weather"
        return self.separate(n.outputs["Color"], 1)

    def finish(self, color, metallic, roughness,
               height=None, distance=0.00015, strength=0.35):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump", 19, "Surface relief")
            self.put(bump.inputs["Height"], height)
            bump.inputs["Distance"].default_value = distance
            bump.inputs["Strength"].default_value = strength
            self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        return self.mat


def marine_steel():
    s = Surface("Atlantic marine blue and worn galvanising",
                (0.022, 0.119, 0.230))

    wear, oxidation, cavity = s.weather()

    broad = s.noise(5.3, 3.7, 0.64, 0.44,
                    label="Uneven weather exposure")
    flake = s.noise(30.0, 4.5, 0.67, 0.37,
                    label="Undercut enamel")
    chip = s.noise(162.0, 3.4, 0.67, 0.18,
                   label="Broken coating")
    grain = s.noise(880.0, 2.4, 0.57,
                    label="Galvanised grain")

    runoff_vec = s.scale(s.pos, (128.0, 139.0, 13.0))
    runoff = s.noise(1.0, 3.7, 0.62, 0.43, runoff_vec,
                     label="Seawater runoff")

    abrasion_vec = s.scale(s.pos, (940.0, 22.0, 22.0))
    scuff = s.noise(1.0, 2.5, 0.58, 0.14, abrasion_vec,
                    label="Line abrasion")

    damage = s.linear(
        -0.855,
        [(1.0, wear), (0.54, broad), (0.55, flake),
         (0.34, chip), (0.13, grain), (0.15, scuff)], 5)

    exposed = s.ramp(damage, 0.453, 0.531, 7,
                     "Worn through enamel")
    polished = s.ramp(damage, 0.681, 0.952, 7,
                      "Burnished steel")

    oxide_field = s.linear(
        -0.77,
        [(1.0, oxidation), (0.43, broad), (0.53, flake),
         (0.36, chip), (0.22, runoff)], 6)

    rust = s.ramp(oxide_field, 0.404, 0.635, 8,
                  "Oxidation around seams")
    rust = s.mul(rust, s.inv(s.mul(polished, 0.93, 8), 9), 10)

    salt_field = s.linear(
        -0.235,
        [(0.49, runoff), (0.46, broad), (0.28, flake),
         (0.20, chip), (0.29, cavity)], 6)

    salt = s.ramp(salt_field, 0.741, 0.879, 8,
                  "Dried brine deposits")

    salt_edge = s.sub(
        s.ramp(salt_field, 0.706, 0.749, 8),
        s.ramp(salt_field, 0.754, 0.801, 8), 9)

    salt = s.add(s.mul(salt, 0.64, 9),
                 s.mul(salt_edge, 0.23, 9), 10)
    salt = s.mul(salt, s.inv(s.mul(polished, 0.96, 10), 11), 12)

    deposit_field = s.linear(
        -0.58,
        [(1.0, cavity), (0.69, flake), (0.43, broad),
         (0.37, chip), (0.14, grain)], 6)

    debris = s.ramp(deposit_field, 1.20, 1.39, 8,
                    "Accumulated organic residue")

    paint_variation = s.linear(
        -0.43,
        [(1.09, broad), (0.54, flake), (0.23, grain)], 6)

    paint = s.mix(
        paint_variation,
        (0.007, 0.038, 0.086),
        (0.028, 0.163, 0.302),
        8, "Marine blue enamel")

    fade = s.ramp(
        s.linear(-0.29, [(0.83, broad), (0.62, runoff),
                         (0.21, flake)], 6),
        0.61, 0.84, 8)

    paint = s.mix(
        s.mul(fade, 0.28, 9), paint,
        (0.104, 0.216, 0.287), 10,
        "Chalked paint")

    zinc_variation = s.linear(
        -0.38,
        [(0.54, flake), (0.70, grain),
         (0.31, chip), (0.21, scuff)], 7)

    zinc = s.mix(
        zinc_variation,
        (0.184, 0.216, 0.235),
        (0.483, 0.528, 0.547),
        9, "Weathered zinc")

    bright_steel = s.mix(
        scuff,
        (0.340, 0.389, 0.412),
        (0.666, 0.706, 0.721),
        9, "Polished steel")

    steel = s.mix(polished, zinc, bright_steel, 10)
    color = s.mix(exposed, paint, steel, 11)

    oxide_color = s.mix(
        s.ramp(chip, 0.30, 0.72, 8),
        (0.036, 0.010, 0.004),
        (0.326, 0.094, 0.022),
        10, "Layered iron oxide")

    color = s.mix(rust, color, oxide_color, 12)

    crust = s.mix(
        grain,
        (0.304, 0.329, 0.313),
        (0.731, 0.740, 0.684),
        11)

    color = s.mix(salt, color, crust, 13)

    organic_color = s.mix(
        flake,
        (0.067, 0.022, 0.008),
        (0.378, 0.208, 0.078),
        12)

    color = s.mix(debris, color, organic_color, 14)

    crevice = s.ramp(cavity, 0.55, 0.98, 10)
    color = s.mix(
        s.mul(crevice, 0.27, 13),
        color, (0.019, 0.025, 0.025), 15)

    metallic = s.mul(exposed, 0.965, 11)
    metallic = s.mul(metallic, s.inv(s.mul(rust, 0.98, 11), 12), 13)
    metallic = s.mul(metallic, s.inv(salt, 12), 14)
    metallic = s.mul(metallic, s.inv(debris, 12), 15)

    roughness = s.linear(
        0.157,
        [(0.129, flake), (0.073, grain),
         (0.084, runoff), (0.060, exposed),
         (-0.184, polished), (0.272, rust),
         (0.247, salt), (0.192, debris),
         (0.042, scuff)], 15)

    relief = s.linear(
        0.29,
        [(0.155, grain), (0.105, chip),
         (-0.17, exposed), (0.29, rust),
         (0.17, salt), (0.32, debris),
         (0.093, scuff)], 17)

    return s.finish(color, metallic, roughness,
                    relief, 0.00029, 0.45)


def hardware(yellow=False):
    if yellow:
        s = Surface("Yellow rotation witness bolt", (0.91, 0.53, 0.025))
    else:
        s = Surface("Wet zinc plated hardware", (0.34, 0.38, 0.39))

    wear, oxidation, dirt = s.weather()

    patches = s.noise(89.0, 4.1, 0.68, 0.24,
                      label="Fastener weathering")
    chips = s.noise(337.0, 3.2, 0.62, 0.18)
    grain = s.noise(1250.0, 2.2, 0.54)

    steel = s.mix(
        s.linear(-0.31, [(0.82, patches), (0.51, grain),
                         (0.29, chips)], 5),
        (0.161, 0.185, 0.198),
        (0.620, 0.657, 0.665), 7)

    if yellow:
        coating_loss = s.linear(
            -0.70,
            [(1.0, wear), (0.62, patches),
             (0.53, chips), (0.25, grain)], 6)

        exposed = s.ramp(coating_loss, 0.457, 0.548, 8,
                         "Worn yellow paint")

        paint = s.mix(
            patches,
            (0.695, 0.323, 0.008),
            (1.0, 0.718, 0.042), 8)

        color = s.mix(exposed, paint, steel, 9)
        metallic = s.mul(exposed, 0.96, 10)

        rust_field = s.linear(
            -0.50,
            [(1.0, oxidation), (0.52, patches),
             (0.48, chips)], 6)

        rust = s.mul(
            s.ramp(rust_field, 0.490, 0.670, 8),
            exposed, 10)

    else:
        color = steel
        metallic = 0.955
        exposed = 1.0

        rust_field = s.linear(
            -0.695,
            [(1.0, oxidation), (0.72, patches),
             (0.48, chips), (0.19, grain)], 6)

        rust = s.ramp(rust_field, 0.365, 0.605, 8,
                      "Pitted fastener edges")

    oxide = s.mix(
        chips,
        (0.045, 0.012, 0.003),
        (0.304, 0.078, 0.014), 9)

    color = s.mix(rust, color, oxide, 11)

    grime = s.mul(s.ramp(dirt, 0.37, 0.87, 8), 0.33, 9)
    color = s.mix(grime, color, (0.018, 0.022, 0.020), 12)

    metallic = s.mul(metallic, s.inv(s.mul(rust, 0.97, 10), 11), 12)

    roughness = s.linear(
        0.146,
        [(0.134, patches), (0.087, grain),
         (0.295, rust), (0.079, dirt)], 13)

    relief = s.linear(
        0.0,
        [(0.18, grain), (0.10, chips), (0.42, rust),
         (-0.09, exposed)], 15)

    return s.finish(color, metallic, roughness,
                    relief, 0.00019, 0.48)


def rubber_finish(yellow=False):
    name = "Worn yellow rubber rib" if yellow else "Wet transverse rubber tread"
    viewport = (0.80, 0.46, 0.017) if yellow else (0.022, 0.028, 0.029)
    s = Surface(name, viewport)

    groove, _, edge_dirt = s.weather()

    px, _, _ = s.separate(s.pos)
    ax = s.math('ABSOLUTE', px, column=2)

    broad = s.noise(19.0, 3.7, 0.64, 0.33,
                    label="Aged rubber")
    grain = s.noise(1110.0, 2.5, 0.58,
                    label="Fine rubber grain")
    torn = s.noise(211.0, 3.5, 0.68, 0.29,
                   label="Scraped paint")

    rub_vec = s.scale(s.pos, (1490.0, 14.0, 14.0))
    rub = s.noise(1.0, 2.4, 0.55, 0.16, rub_vec,
                  label="Rope burnishing")

    contact_distance = s.linear(
        -0.0038,
        [(1.0, ax), (0.0051, broad), (0.0025, rub)], 4)

    contact = s.inv(
        s.ramp(contact_distance, 0.014, 0.032, 6,
               "Rope contact strip"), 7)

    groove_dark = s.ramp(groove, 0.34, 0.91, 6,
                         "Recessed grooves")
    trough = s.ramp(groove, 0.78, 0.98, 6)

    rubber = s.mix(
        broad,
        (0.008, 0.011, 0.012),
        (0.042, 0.050, 0.051), 7)

    polished = s.mix(
        rub,
        (0.010, 0.014, 0.015),
        (0.033, 0.039, 0.041), 8)

    color = s.mix(contact, rubber, polished, 9)

    deposit_field = s.linear(
        -0.34,
        [(0.77, broad), (0.50, torn), (0.31, grain),
         (0.55, edge_dirt)], 6)

    deposits = s.ramp(deposit_field, 0.922, 1.098, 8)
    deposits = s.mul(deposits, s.inv(contact, 8), 9)

    color = s.mix(
        s.mul(deposits, 0.54, 9), color,
        (0.356, 0.353, 0.290), 10)

    paint_mask = 0.0

    if yellow:
        paint_field = s.linear(
            -0.18,
            [(0.68, broad), (0.71, torn), (0.26, grain),
             (-0.29, contact), (-0.12, edge_dirt),
             (-0.33, groove)], 8)

        paint_mask = s.ramp(
            paint_field, 0.232, 0.410, 10,
            "Scuffed yellow witness")

        paint_color = s.mix(
            torn,
            (0.525, 0.248, 0.007),
            (0.990, 0.637, 0.034), 10)

        color = s.mix(paint_mask, color, paint_color, 11)

    groove_strength = s.mul(
        groove_dark,
        s.linear(0.83, [(-0.53, contact)], 10), 11)

    color = s.mix(
        groove_strength, color,
        (0.0025, 0.0035, 0.004), 12)

    roughness = s.linear(
        0.313,
        [(0.100, broad), (0.078, grain),
         (-0.288, contact), (0.051, rub),
         (0.110, groove_dark), (0.21, deposits),
         (0.050, paint_mask)], 13)

    subdued_grain = s.mul(
        grain, s.inv(s.mul(contact, 0.84, 9), 10), 11)

    relief = s.linear(
        0.25,
        [(0.36, subdued_grain), (0.20, rub),
         (0.12, torn), (0.17, deposits),
         (0.10, paint_mask), (-0.22, trough)], 15)

    return s.finish(color, 0.0, roughness,
                    relief, 0.00017, 0.44)


def bore_finish():
    s = Surface("Greased machined bore", (0.047, 0.055, 0.058))
    oily = s.noise(39.0, 3.6, 0.66, 0.35)
    fine = s.noise(780.0, 2.5, 0.55)
    color = s.mix(oily, (0.007, 0.009, 0.010),
                  (0.078, 0.091, 0.095), 7)
    roughness = s.linear(0.145, [(0.12, oily), (0.07, fine)], 9)
    return s.finish(color, 0.79, roughness, fine, 0.00006, 0.32)


def scale_finish():
    s = Surface("Fish scale fragments", (0.47, 0.54, 0.51))
    fleck = s.noise(790.0, 2.6, 0.62)
    tint = s.noise(180.0, 2.4, 0.57)
    color = s.mix(tint, (0.198, 0.294, 0.301),
                  (0.688, 0.688, 0.509), 7)
    color = s.mix(s.ramp(fleck, 0.51, 0.72, 7), color,
                  (0.799, 0.840, 0.777), 8)
    roughness = s.linear(0.117, [(0.16, fleck)], 9)
    return s.finish(color, 0.46, roughness, fleck, 0.000035, 0.28)


def bait_finish():
    s = Surface("Dried bait caught in joints", (0.21, 0.086, 0.028))
    mass = s.noise(263.0, 3.7, 0.68, 0.27)
    fiber = s.noise(1240.0, 2.5, 0.62)
    color = s.mix(mass, (0.058, 0.015, 0.004),
                  (0.334, 0.139, 0.041), 7)
    color = s.mix(s.ramp(fiber, 0.55, 0.78, 7), color,
                  (0.476, 0.307, 0.148), 8)
    roughness = s.linear(0.36, [(0.24, fiber)], 9)
    return s.finish(color, 0.0, roughness, fiber, 0.00022, 0.60)


materials = [
    marine_steel(),
    hardware(False),
    hardware(True),
    rubber_finish(False),
    rubber_finish(True),
    bore_finish(),
    scale_finish(),
    bait_finish(),
]

STEEL = 0
HARDWARE = 1
YELLOW_BOLT = 2
RUBBER = 3
YELLOW_RUBBER = 4
BORE = 5
SCALE = 6
BAIT = 7


# ------------------------------------------------------------------------
# Geometry assembly
# ------------------------------------------------------------------------

vertices = []
weather_data = []
faces = []
face_materials = []
face_smoothing = []
sharp_edges = set()
seam_edges = set()


def clamp(value):
    return max(0.0, min(1.0, value))


def vertex(co, weather=(0.0, 0.0, 0.0)):
    index = len(vertices)
    vertices.append(tuple(co))
    weather_data.append((
        clamp(weather[0]),
        clamp(weather[1]),
        clamp(weather[2]),
        1.0
    ))
    return index


def face(indices, material=STEEL, smooth=True, flip=False):
    indices = tuple(indices)
    if flip:
        indices = indices[::-1]
    faces.append(indices)
    face_materials.append(material)
    face_smoothing.append(smooth)


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def seam(a, b):
    seam_edges.add((min(a, b), max(a, b)))


def mark_ring(ring, operation):
    ids = ring[0]
    for i, index in enumerate(ids):
        operation(index, ids[(i + 1) % len(ids)])


def sharpen_ring(ring):
    mark_ring(ring, sharp)


def seam_ring(ring):
    mark_ring(ring, seam)


def regular_ring(x, radius, count, weather=(0.0, 0.0, 0.0),
                 cy=0.0, cz=Z_CENTER, phase=0.0):
    ids = []
    fractions = []

    for i in range(count):
        f = i / count
        angle = phase + TAU * f
        point = (x, cy - radius * cos(angle), cz + radius * sin(angle))
        w = weather(angle) if callable(weather) else weather
        ids.append(vertex(point, w))
        fractions.append(f)

    return ids, fractions


def bridge(ring_a, ring_b, material=STEEL, smooth=True, flip=False):
    aa, fa = ring_a
    bb, fb = ring_b
    na = len(aa)
    nb = len(bb)

    if na == nb and fa == fb:
        for i in range(na):
            j = (i + 1) % na
            m = material(i) if callable(material) else material
            face((aa[i], bb[i], bb[j], aa[j]), m, smooth, flip)
        return

    i = 0
    j = 0

    while i < na or j < nb:
        next_a = (fa[i + 1] if i + 1 < na else 1.0) if i < na else 2.0
        next_b = (fb[j + 1] if j + 1 < nb else 1.0) if j < nb else 2.0

        a0 = aa[i % na]
        b0 = bb[j % nb]
        m = material(i % na) if callable(material) else material

        if abs(next_a - next_b) < 1.0e-9:
            face((a0, b0, bb[(j + 1) % nb], aa[(i + 1) % na]),
                 m, smooth, flip)
            i += 1
            j += 1
        elif next_a < next_b:
            face((a0, b0, aa[(i + 1) % na]), m, smooth, flip)
            i += 1
        else:
            face((a0, b0, bb[(j + 1) % nb]), m, smooth, flip)
            j += 1


def angular_patch(angle, center, width):
    d = math.atan2(sin(angle - center), cos(angle - center))
    return math.exp(-0.5 * (d / width) ** 2)


# ------------------------------------------------------------------------
# Continuous pressed-steel body
#
# Each row contains axial position, radius, abrasion, oxidation
# and accumulation of residue in recesses.
# ------------------------------------------------------------------------

profile = [
    (0.05000, 0.19470, 0.27, 0.34, 0.89),
    (0.05055, 0.19775, 0.71, 0.15, 0.48),
    (0.05220, 0.19845, 0.97, 0.03, 0.08),
    (0.07700, 0.20000, 0.58, 0.06, 0.13),
    (0.13900, 0.21110, 0.20, 0.10, 0.21),
    (0.16700, 0.21470, 0.24, 0.15, 0.32),
    (0.18400, 0.21500, 0.36, 0.34, 0.73),
    (0.18800, 0.21665, 0.38, 0.58, 0.97),
    (0.19000, 0.21900, 0.44, 0.41, 0.78),
    (0.19000, 0.22250, 0.62, 0.17, 0.31),
    (0.19160, 0.22600, 0.79, 0.08, 0.15),
    (0.19500, 0.22800, 0.90, 0.07, 0.10),
    (0.19950, 0.22800, 0.74, 0.10, 0.13),
    (0.20330, 0.22640, 0.58, 0.15, 0.22),
    (0.20500, 0.22270, 0.42, 0.16, 0.26),
    (0.20400, 0.21860, 0.23, 0.19, 0.41),
    (0.20000, 0.21580, 0.14, 0.32, 0.71),
    (0.20000, 0.21100, 0.22, 0.22, 0.42),
    (0.19500, 0.20500, 0.30, 0.32, 0.69),
    (0.19500, 0.18700, 0.15, 0.19, 0.52),
    (0.19630, 0.18200, 0.26, 0.15, 0.30),
    (0.20850, 0.16350, 0.24, 0.11, 0.22),
    (0.21000, 0.15700, 0.31, 0.11, 0.23),
    (0.21000, 0.10500, 0.13, 0.18, 0.38),
    (0.20500, 0.09700, 0.23, 0.34, 0.69),
    (0.20500, 0.09300, 0.34, 0.57, 0.93),
    (0.20800, 0.09000, 0.40, 0.49, 0.83),
    (0.22250, 0.09000, 0.29, 0.23, 0.37),
    (0.22500, 0.08700, 0.59, 0.22, 0.23),
    (0.22500, 0.04900, 0.19, 0.24, 0.24),
    (0.22850, 0.04500, 0.51, 0.30, 0.57),
    (0.24200, 0.04500, 0.76, 0.19, 0.21),
    (0.24500, 0.04200, 0.99, 0.04, 0.07),
    (0.24500, 0.03350, 0.93, 0.07, 0.12),
    (0.24250, 0.03100, 0.98, 0.09, 0.26),
]


def body_weather(side, row, angle, base):
    wear, oxide, dirt = base
    p = angular_patch

    if side > 0:
        broad_scar = p(angle, 0.39, 0.39)
        narrow_scar = p(angle, 2.31, 0.125)
        old_scuff = p(angle, 4.87, 0.51)
        intact = p(angle, 1.44, 0.38)
        rain = p(angle, 5.81, 0.26)
        corrosion = p(angle, 3.35, 0.18)
        residue = p(angle, 0.253, 0.125)
        rim_damage = p(angle, 2.78, 0.28)
        face_damage = p(angle, 5.18, 0.245)
        face_chip = p(angle, 1.08, 0.115)
        seam_clean = p(angle, 1.61, 0.48)
    else:
        broad_scar = p(angle, 1.65, 0.24)
        narrow_scar = p(angle, 5.50, 0.17)
        old_scuff = p(angle, 3.11, 0.47)
        intact = p(angle, 4.05, 0.31)
        rain = p(angle, 4.71, 0.41)
        corrosion = p(angle, 0.93, 0.21)
        residue = p(angle, 1.94, 0.15)
        rim_damage = p(angle, 0.19, 0.35)
        face_damage = p(angle, 2.23, 0.38)
        face_chip = p(angle, 5.74, 0.13)
        seam_clean = p(angle, 3.98, 0.54)

    if row == 3:
        wear += (0.31 * broad_scar + 0.28 * narrow_scar
                 + 0.15 * old_scuff - 0.27 * intact)

    elif row == 4:
        wear += (0.28 * broad_scar + 0.40 * narrow_scar
                 + 0.16 * old_scuff - 0.12 * intact)

    elif row == 5:
        wear += (0.09 * broad_scar + 0.27 * narrow_scar
                 + 0.22 * old_scuff)

    elif row in (6, 7, 8):
        wear += 0.18 * old_scuff + 0.21 * seam_clean
        oxide += 0.24 * corrosion + 0.15 * rain - 0.31 * seam_clean
        dirt += 0.13 * residue - 0.21 * seam_clean

    elif 9 <= row <= 15:
        wear += (0.24 * broad_scar + 0.25 * old_scuff
                 + 0.19 * rim_damage - 0.30 * intact)

    elif 16 <= row <= 20:
        wear += 0.25 * rim_damage + 0.26 * face_chip
        oxide += 0.13 * rain + 0.14 * corrosion

    elif 21 <= row <= 23:
        wear += (0.25 * face_damage + 0.34 * face_chip
                 + 0.105 * narrow_scar)

    elif 24 <= row <= 26:
        oxide += 0.17 * rain + 0.20 * corrosion - 0.23 * seam_clean
        wear += 0.14 * broad_scar

    elif 27 <= row <= 31:
        wear += 0.13 * old_scuff + 0.16 * broad_scar

        if row in (28, 29):
            for i in range(6):
                bolt_angle = MARK_ANGLE + i * TAU / 6
                influence = p(angle, bolt_angle, 0.16)
                oxide += influence * (0.075 + 0.022 * ((i + side) % 4))
                dirt += influence * 0.13

    oxide += 0.13 * rain + 0.08 * corrosion - 0.065 * narrow_scar
    dirt += 0.15 * corrosion

    if row in (6, 7, 8, 17, 18, 19, 25, 26):
        dirt += 0.32 * residue

    wear += random.uniform(-0.056, 0.056)
    oxide += random.uniform(-0.061, 0.061)
    dirt += random.uniform(-0.065, 0.065)

    return wear, oxide, dirt


body = {}

for side in (-1, 1):
    rings = []

    for row, (x, radius, wear, oxide, dirt) in enumerate(profile):
        count = 64 if row <= 24 else 48
        ids = []
        fractions = []

        for i in range(count):
            f = i / count
            angle = TAU * f
            xx = x
            rr = radius

            if row == 7:
                xx += random.uniform(-0.00028, 0.00028)
                rr += random.uniform(-0.00036, 0.00036)

            weather = body_weather(
                side, row, angle, (wear, oxide, dirt))

            ids.append(vertex(
                (side * xx, -rr * cos(angle),
                 Z_CENTER + rr * sin(angle)),
                weather))

            fractions.append(f)

        rings.append((ids, fractions))

    for row in range(len(rings) - 1):
        planar = row in (8, 16, 18, 22, 24, 28, 32)

        bridge(
            rings[row], rings[row + 1],
            STEEL, smooth=not planar, flip=side < 0)

    for row in (
        0, 1, 6, 8, 16, 17, 18, 19,
        22, 23, 24, 25, 26, 27, 28,
        29, 30, 31, 32, 33, 34
    ):
        sharpen_ring(rings[row])

    # Natural chart boundaries for subsequent texture preparation.
    # The broad pressed faces remain uninterrupted concentric quad rings.
    for row in (0, 8, 16, 25, 28, 30, 32, 34):
        seam_ring(rings[row])

    for first, last in ((0, 8), (8, 16), (25, 28), (30, 32)):
        for row in range(first, last):
            a = rings[row][0]
            b = rings[row + 1][0]
            seam(a[3 * len(a) // 4], b[3 * len(b) // 4])

    body[side] = rings


# Open machined axle bore, with a continuous inward-facing cylindrical wall.
bridge(body[1][34], body[-1][34], BORE, True)
seam(body[1][34][0][36], body[-1][34][0][36])


# ------------------------------------------------------------------------
# Rubber liner
#
# All working crests follow the 198 mm radius.
# The transverse grooves recede below the running envelope.
# ------------------------------------------------------------------------

rib_samples = (
    (0.000, 0.0),
    (0.355, 0.0),
    (0.432, 1.0),
    (0.568, 1.0),
    (0.645, 0.0),
)

rubber_rings = []

for x, groove_depth in (
    (-0.0487, 0.00285),
    (-0.0170, 0.00055),
    ( 0.0170, 0.00055),
    ( 0.0487, 0.00285),
):
    ids = []
    fractions = []

    for rib in range(RIB_COUNT):
        for phase, recess in rib_samples:
            f = (rib + phase) / RIB_COUNT
            angle = TAU * f
            radius = CHANNEL_RADIUS - groove_depth * recess

            edge_dirt = 0.08 if abs(x) < 0.020 else 0.57
            edge_dirt += recess * 0.23

            ids.append(vertex(
                (x, -radius * cos(angle),
                 Z_CENTER + radius * sin(angle)),
                (recess, 0.0, edge_dirt)))

            fractions.append(f)

    rubber_rings.append((ids, fractions))


def rib_material(index):
    rib, sample = divmod(index, len(rib_samples))

    if sample in (0, 1) and rib == MARKED_RIB:
        return YELLOW_RUBBER

    if sample in (3, 4) and (rib + 1) % RIB_COUNT == MARKED_RIB:
        return YELLOW_RUBBER

    return RUBBER


bridge(body[-1][0], rubber_rings[0], RUBBER, True)

for i in range(len(rubber_rings) - 1):
    bridge(rubber_rings[i], rubber_rings[i + 1],
           rib_material, True)

bridge(rubber_rings[-1], body[1][0], RUBBER, True)

sharpen_ring(rubber_rings[0])
sharpen_ring(rubber_rings[-1])
seam_ring(rubber_rings[0])
seam_ring(rubber_rings[-1])

for i in range(len(rubber_rings) - 1):
    seam(rubber_rings[i][0][120], rubber_rings[i + 1][0][120])

    for rib in range(RIB_COUNT):
        for sample in (2, 3):
            k = rib * len(rib_samples) + sample
            sharp(rubber_rings[i][0][k], rubber_rings[i + 1][0][k])

seam(body[-1][0][0][48], rubber_rings[0][0][120])
seam(body[1][0][0][48], rubber_rings[-1][0][120])


# ------------------------------------------------------------------------
# Hub hardware
# ------------------------------------------------------------------------

def solid_axial_part(side, cy, cz, sections, segments,
                     material, phase=0.0, smooth=False):
    rings = []

    for x, radius, weather in sections:
        rings.append(regular_ring(
            side * x, radius, segments,
            weather, cy, cz, phase))

    for a, b in zip(rings, rings[1:]):
        bridge(a, b, material, smooth, side < 0)
        seam(a[0][0], b[0][0])

    face(rings[0][0], material, False, side < 0)
    face(rings[-1][0], material, False, side > 0)

    for ring in (rings[0], rings[-1]):
        sharpen_ring(ring)
        seam_ring(ring)

    return rings


def add_washer(side, cy, cz, severity, phase):
    sections = [
        (0.22465, 0.01550, (0.73, 0.47 + severity, 0.74)),
        (0.22750, 0.01550, (0.88, 0.24 + severity, 0.36)),
        (0.22835, 0.01470, (0.97, 0.13 + severity, 0.22)),
        (0.22835, 0.00830, (0.76, 0.35 + severity, 0.57)),
        (0.22465, 0.00830, (0.68, 0.54 + severity, 0.68)),
    ]

    rings = [
        regular_ring(side * x, radius, 12, w, cy, cz, phase)
        for x, radius, w in sections
    ]

    for i in range(len(rings)):
        a = rings[i]
        b = rings[(i + 1) % len(rings)]

        bridge(a, b, HARDWARE, i in (0, 3), side < 0)
        sharpen_ring(a)
        seam(a[0][0], b[0][0])

    seam_ring(rings[0])
    seam_ring(rings[3])


bolt_severity = {
    -1: (0.055, -0.107, 0.176, -0.043, 0.094, -0.076),
     1: (-0.031, 0.136, -0.092, 0.030, -0.105, 0.201),
}


def add_bolt(side, index):
    angle = MARK_ANGLE + index * TAU / 6
    cy = -BOLT_CIRCLE * cos(angle)
    cz = Z_CENTER + BOLT_CIRCLE * sin(angle)

    phase = random.uniform(0.0, PI / 3)
    severity = bolt_severity[side][index]
    marked = side == 1 and index == 0

    add_washer(side, cy, cz, severity, phase)

    if marked:
        sections = [
            (0.22805, 0.01386, (0.36, 0.22, 0.38)),
            (0.23705, 0.01386, (0.52, 0.13, 0.20)),
            (0.23870, 0.01192, (0.29, 0.06, 0.10)),
        ]
        material = YELLOW_BOLT
    else:
        sections = [
            (0.22805, 0.01386, (0.69, 0.39 + severity, 0.48)),
            (0.23705, 0.01386, (0.95, 0.17 + severity, 0.18)),
            (0.23870, 0.01192, (0.84, 0.21 + severity, 0.17)),
        ]
        material = HARDWARE

    solid_axial_part(
        side, cy, cz, sections, 6,
        material, phase, False)


for side in (-1, 1):
    for index in range(6):
        add_bolt(side, index)


# ------------------------------------------------------------------------
# Grease nipple
# ------------------------------------------------------------------------

grease_angle = MARK_ANGLE + PI / 6
grease_radius = 0.066
gy = -grease_radius * cos(grease_angle)
gz = Z_CENTER + grease_radius * sin(grease_angle)

solid_axial_part(
    1, gy, gz,
    [
        (0.22460, 0.00635, (0.67, 0.32, 0.53)),
        (0.22935, 0.00635, (0.88, 0.14, 0.31)),
        (0.23035, 0.00543, (0.96, 0.07, 0.16)),
    ],
    6, HARDWARE, grease_angle + 0.21, False
)

nipple_profile = [
    (0.23005, 0.00450, (0.88, 0.14, 0.33)),
    (0.23150, 0.00450, (0.94, 0.09, 0.21)),
    (0.23330, 0.00312, (0.96, 0.09, 0.32)),
    (0.23500, 0.00312, (0.94, 0.06, 0.23)),
    (0.23755, 0.00487, (0.99, 0.04, 0.13)),
    (0.23995, 0.00487, (0.98, 0.05, 0.11)),
    (0.24235, 0.00330, (0.98, 0.04, 0.14)),
    (0.24235, 0.00168, (0.89, 0.08, 0.38)),
    (0.24195, 0.00108, (0.75, 0.18, 0.56)),
    (0.24240, 0.00063, (0.98, 0.03, 0.19)),
]

nipple_rings = [
    regular_ring(x, radius, 12, w, gy, gz, 0.13)
    for x, radius, w in nipple_profile
]

for i in range(len(nipple_rings) - 1):
    bridge(nipple_rings[i], nipple_rings[i + 1],
           BORE if i == 7 else HARDWARE, i != 6)
    seam(nipple_rings[i][0][0], nipple_rings[i + 1][0][0])

face(nipple_rings[0][0], HARDWARE, False)
face(nipple_rings[-1][0], HARDWARE, False, True)

for i in (0, 1, 4, 5, 6, 7, 8, 9):
    sharpen_ring(nipple_rings[i])

for i in (0, 6, 9):
    seam_ring(nipple_rings[i])


# ------------------------------------------------------------------------
# Sparse, embedded fish scales and fragments of dried bait
# ------------------------------------------------------------------------

def polygon_radius(radius, angle, count):
    step = TAU / count
    local = (angle % step) - step * 0.5
    return radius * cos(step * 0.5) / cos(local)


def fragment(center, u, v, normal, half_u, half_v,
             height, sides, material, rotation, irregularity,
             surface_projection=None):

    center = Vector(center)
    u = Vector(u).normalized()
    v = Vector(v).normalized()
    normal = Vector(normal).normalized()

    u_rot = u * cos(rotation) + v * sin(rotation)
    v_rot = -u * sin(rotation) + v * cos(rotation)

    lower = []
    upper = []

    burial = 0.00029 if material == SCALE else 0.00054

    for i in range(sides):
        a = TAU * i / sides
        radial = 1.0 + random.uniform(-irregularity, irregularity)

        du = half_u * cos(a) * radial
        dv = half_v * sin(a) * radial

        if material == SCALE:
            dv *= 0.88 + 0.18 * cos(a)

        base = center + u_rot * du + v_rot * dv

        if surface_projection is not None:
            base = surface_projection(base)

        rim_height = height * random.uniform(0.31, 0.68)

        lower.append(vertex(base - normal * burial))
        upper.append(vertex(base + normal * rim_height))

    top = vertex(center + normal * height)
    bottom = vertex(center - normal * (burial + 0.00010))

    for i in range(sides):
        j = (i + 1) % sides
        face((lower[i], lower[j], upper[j], upper[i]),
             material, material == BAIT)
        face((upper[i], upper[j], top), material, True)
        face((lower[j], lower[i], bottom), material, False)
        seam(lower[i], lower[j])


def shoulder_fragment(side, x, angle, length, width, height,
                      rotation, material):

    radial = Vector((0.0, -cos(angle), sin(angle)))
    tangent = Vector((0.0, sin(angle), cos(angle)))

    def project(point):
        xx = abs(point.x)
        a = math.atan2(point.z - Z_CENTER, -point.y)
        radius = 0.21470 + 0.00030 * (xx - 0.167) / 0.017
        radius = polygon_radius(radius, a, 64)

        return Vector((
            point.x,
            -radius * cos(a),
            Z_CENTER + radius * sin(a)
        ))

    center = project(
        Vector((side * x, 0.0, Z_CENTER)) + radial * 0.215)

    fragment(
        center,
        (side, 0.0, 0.0),
        tangent * side,
        radial,
        length, width, height,
        7 if material == SCALE else 6,
        material, rotation,
        0.13 if material == SCALE else 0.26,
        project
    )


def disc_fragment(side, radius, angle, length, width,
                  height, rotation, material):

    radial = Vector((0.0, -cos(angle), sin(angle)))
    tangent = Vector((0.0, sin(angle), cos(angle)))
    center = Vector((side * 0.195, 0.0, Z_CENTER)) + radial * radius

    fragment(
        center, radial, tangent * (-side), (side, 0.0, 0.0),
        length, width, height,
        7 if material == SCALE else 6,
        material, rotation,
        0.14 if material == SCALE else 0.25
    )


shoulder_fragment(
    1, 0.1806, 0.242, 0.00315, 0.00212,
    0.00052, 0.98, SCALE)

shoulder_fragment(
    1, 0.1812, 0.267, 0.00233, 0.00167,
    0.00043, -0.58, SCALE)

shoulder_fragment(
    1, 0.1760, 0.255, 0.00280, 0.00192,
    0.00044, 0.31, SCALE)

disc_fragment(
    -1, 0.1983, 1.938, 0.00365, 0.00228,
    0.00051, 1.32, SCALE)

disc_fragment(
    -1, 0.1949, 1.962, 0.00265, 0.00198,
    0.00046, -0.43, SCALE)

shoulder_fragment(
    1, 0.1819, 0.219, 0.00214, 0.00169,
    0.00134, 1.04, BAIT)

shoulder_fragment(
    1, 0.1820, 0.288, 0.00163, 0.00117,
    0.00092, 0.66, BAIT)

disc_fragment(
    -1, 0.2010, 1.909, 0.00210, 0.00149,
    0.00116, 1.24, BAIT)

disc_fragment(
    -1, 0.2005, 1.923, 0.00139, 0.00113,
    0.00083, -0.46, BAIT)


# ------------------------------------------------------------------------
# Final mesh and validation
# ------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for polygon, material, smooth in zip(
        mesh.polygons, face_materials, face_smoothing):
    polygon.material_index = material
    polygon.use_smooth = smooth

for edge in mesh.edges:
    a, b = edge.vertices
    key = (min(a, b), max(a, b))

    if key in sharp_edges:
        edge.use_edge_sharp = True

    if key in seam_edges:
        edge.use_seam = True

weather_attribute = mesh.color_attributes.new(
    name="Weather",
    type='FLOAT_COLOR',
    domain='POINT'
)

for item, color in zip(weather_attribute.data, weather_data):
    item.color = color

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("Open or non-manifold mesh edge.")

if any(not edge.is_contiguous for edge in bm.edges):
    bm.free()
    raise RuntimeError("Inconsistent face winding.")

if any(face_item.calc_area() < 1.0e-13 for face_item in bm.faces):
    bm.free()
    raise RuntimeError("Degenerate mesh face.")

# Check the orientation of each disconnected closed component separately.
bm.faces.ensure_lookup_table()
unvisited = set(bm.faces)

while unvisited:
    first = unvisited.pop()
    stack = [first]
    component = [first]

    while stack:
        current = stack.pop()

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in unvisited:
                    unvisited.remove(neighbor)
                    component.append(neighbor)
                    stack.append(neighbor)

    origin = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for polygon in component:
        points = [v.co - origin for v in polygon.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            signed_volume += a.dot(points[i].cross(points[i + 1])) / 6.0

    if signed_volume <= 0.0:
        bm.free()
        raise RuntimeError("Inward-facing or zero-volume component.")

bm.free()

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)

if triangle_count > 12000:
    raise RuntimeError(
        "Triangle budget exceeded: " + str(triangle_count))

tolerance = 1.0e-7

xs = [co[0] for co in vertices]
ys = [co[1] for co in vertices]
zs = [co[2] for co in vertices]

assert abs(max(xs) - 0.245) < tolerance
assert abs(min(xs) + 0.245) < tolerance
assert abs(max(ys) - DISC_RADIUS) < tolerance
assert abs(min(ys) + DISC_RADIUS) < tolerance
assert abs(min(zs)) < tolerance
assert abs(max(zs) - 0.456) < tolerance

for x, y, z in vertices:
    if abs(x) <= CHANNEL_HALF_WIDTH + 1.0e-10:
        radius = math.hypot(y, z - Z_CENTER)

        if radius > CHANNEL_RADIUS + tolerance:
            raise RuntimeError("Running channel clearance exceeded.")

assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

obj["triangle_count"] = triangle_count
obj["axial_length_m"] = 0.490
obj["disc_diameter_m"] = 0.456
obj["disc_inner_spacing_m"] = 0.380
obj["channel_width_m"] = 0.100
obj["channel_running_radius_m"] = 0.198
obj["shoulder_radius_m"] = 0.215
obj["hub_diameter_m"] = 0.180
obj["rope_diameter_m"] = 0.046

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
