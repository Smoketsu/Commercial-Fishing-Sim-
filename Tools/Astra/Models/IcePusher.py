import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731904)

# IcePusher
# All construction coordinates below are millimetres, relative to the
# blade centreline in Y. The finished mesh is in metres, with its object
# origin at the operator's feet.

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
P = Vector((0, 0, 140))
TOP = Vector((0, 650, 1100))
AXIS = (TOP - P).normalized()
LENGTH = (TOP - P).length
BACK = AXIS.cross(X).normalized()
WORLD_OFFSET = Vector((0, -950, 0))
TAU = 2.0 * math.pi

materials = []


# ---------------------------------------------------------------------
# Procedural material construction
# ---------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.counter = 0

        tex = self.node("ShaderNodeTexCoord")
        metres = tex.outputs["Object"]
        mm = self.vector_math("MULTIPLY", metres, (1000, 1000, 1000))
        self.coord = self.vector_math("ADD", mm, (0, 950, 0))

        self.x, self.y, self.z = self.split(self.coord)
        self.ax = self.absolute(self.x)
        relative = self.vector_math("SUBTRACT", self.coord, tuple(P))
        self.t = self.dot(relative, AXIS)
        self.b = self.dot(relative, BACK)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        n.location = ((i % 12) * 215 - 1600, -(i // 12) * 245)
        self.counter += 1
        return n

    def plug(self, socket, value):
        if isinstance(value, (int, float, tuple, list, Vector)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.plug(n.inputs[0], a)
        if b is not None:
            self.plug(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def dist(self, a, b):
        return self.absolute(self.sub(a, b))

    def sat(self, a):
        return self.maximum(0.0, self.minimum(1.0, a))

    def remap(self, a, lo, hi, out_lo=0.0, out_hi=1.0):
        n = self.node("ShaderNodeMapRange")
        n.clamp = True
        n.interpolation_type = 'LINEAR'
        for i, v in enumerate((a, lo, hi, out_lo, out_hi)):
            self.plug(n.inputs[i], v)
        return n.outputs[0]

    def vector_math(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.plug(n.inputs[0], a)
        self.plug(n.inputs[1], b)
        return n.outputs["Vector"]

    def dot(self, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'DOT_PRODUCT'
        self.plug(n.inputs[0], a)
        self.plug(n.inputs[1], tuple(b))
        return n.outputs["Value"]

    def split(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.plug(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.plug(n.inputs[i], v)
        return n.outputs[0]

    def noise(self, size, detail=3.0, roughness=0.67,
              vector=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.plug(n.inputs["Vector"],
                  self.coord if vector is None else vector)
        n.inputs["Scale"].default_value = 1.0 / size
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def mix(self, factor, a, b):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        self.plug(n.inputs[0], factor)
        for index, value in ((1, a), (2, b)):
            if isinstance(value, (tuple, list)) and len(value) == 3:
                value = (*value, 1.0)
            self.plug(n.inputs[index], value)
        return n.outputs[0]

    def lerp(self, f, a, b):
        return self.add(a, self.mul(f, self.sub(b, a)))

    def nearest(self, value, positions):
        result = self.dist(value, positions[0])
        for p in positions[1:]:
            result = self.minimum(result, self.dist(value, p))
        return result

    def finish(self, color, metallic, roughness, height,
               strength=0.28, distance=0.00024):
        bump = self.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.plug(bump.inputs["Height"], height)

        bs = self.node("ShaderNodeBsdfPrincipled")
        self.plug(bs.inputs["Base Color"], color)
        self.plug(bs.inputs["Metallic"], metallic)
        self.plug(bs.inputs["Roughness"], roughness)
        self.plug(bs.inputs["Normal"], bump.outputs["Normal"])

        out = self.node("ShaderNodeOutputMaterial")
        self.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        out.location = (bs.location.x + 330, bs.location.y)

        materials.append(self.mat)
        return len(materials) - 1


def painted_steel(kind):
    s = Surface("IcePusher | " + kind)

    broad = s.noise(116, 4.0, 0.69, distortion=0.24)
    paint = s.noise(25, 4.3, 0.72, distortion=0.32)
    chip = s.noise(6.4, 3.3, 0.73, distortion=0.38)
    grit = s.noise(1.28, 2.4, 0.69)

    # Long gravity-fed stains. Independent spatial scales keep the
    # deposited oxide from repeating across the width of the blade.
    run_coords = s.combine(
        s.add(s.x, s.mul(broad, 5.8)),
        s.mul(s.y, 0.43),
        s.mul(s.z, 0.075)
    )
    runs = s.noise(8.3, 3.2, 0.71, run_coords, 0.19)

    if kind == "Mouldboard":
        scratch_coords = s.combine(
            s.mul(s.x, 0.045),
            s.mul(s.y, 0.37),
            s.add(s.z, s.mul(s.x, 0.063))
        )
        end_wear = s.remap(s.ax, 458, 475)
        lower = s.remap(s.z, 94, 40)
        lip = s.remap(s.z, 201, 219)
        seam = s.remap(s.dist(s.z, 48), 11, 0)
        outer_lip = s.remap(s.y, 16, 25)

        plate_x = s.nearest(s.x, (-305, 0, 305))
        plate_border = s.remap(s.dist(plate_x, 41), 10, 0)
        plate_height = s.mul(
            s.remap(s.z, 60, 82),
            s.remap(s.z, 180, 130)
        )
        plates = s.mul(plate_border, plate_height)
        plates = s.mul(plates, s.remap(s.y, -2, 4))

        edge = s.maximum(
            s.maximum(s.mul(end_wear, 0.87), s.mul(lower, 0.86)),
            s.maximum(s.mul(lip, 0.68), s.mul(outer_lip, 0.77))
        )
        cavity = s.maximum(seam, plates)
        cavity = s.maximum(
            cavity,
            s.mul(s.remap(s.dist(s.z, 211), 11, 0),
                  s.remap(s.y, -18, -4))
        )
        runoff = s.mul(
            s.remap(runs, 0.56, 0.74),
            s.mul(s.remap(s.z, 25, 105),
                  s.remap(s.z, 218, 158))
        )
        runoff = s.mul(runoff, s.remap(broad, 0.32, 0.63))

    elif kind == "Pole":
        scratch_coords = s.combine(
            s.x, s.b,
            s.mul(s.t, 0.055)
        )
        grips = s.nearest(
            s.t, (LENGTH - 570, LENGTH - 310, LENGTH - 22)
        )
        near_grip = s.remap(grips, 57, 1)
        socket = s.remap(s.dist(s.t, 160), 28, 0)
        thumb = s.mul(
            s.remap(s.t, LENGTH - 285, LENGTH - 100),
            s.remap(s.t, LENGTH, LENGTH - 32)
        )
        edge = s.maximum(
            s.mul(near_grip, 0.89),
            s.maximum(s.mul(socket, 0.76), s.mul(thumb, 0.5))
        )
        edge = s.maximum(edge, s.mul(s.remap(s.t, 155, 12), 0.48))
        cavity = s.maximum(
            s.remap(grips, 8, 0),
            s.maximum(s.remap(s.dist(s.t, 160), 9, 0),
                      s.remap(s.t, 80, 18))
        )
        runoff = s.mul(
            s.remap(runs, 0.57, 0.74),
            s.remap(s.t, 385, 65)
        )

    else:
        scratch_coords = s.combine(
            s.mul(s.x, 0.21),
            s.mul(s.y, 0.78),
            s.add(s.z, s.mul(s.ax, 1.07))
        )
        brace_height = s.add(
            s.sub(s.t, LENGTH / 3.0),
            s.mul(s.ax, 1.285)
        )
        longitudinal_edge = s.remap(
            s.absolute(brace_height), 12, 24
        )
        exposed = s.remap(s.ax, 18, 52)
        edge = s.mul(longitudinal_edge, exposed)
        edge = s.maximum(
            s.mul(edge, 0.69),
            s.mul(s.remap(s.dist(s.b, 0), 14, 3), 0.34)
        )
        feet = s.remap(s.y, 44, 12)
        collar = s.remap(s.ax, 50, 17)
        cavity = s.maximum(feet, s.mul(collar, 0.72))
        runoff = s.mul(
            s.remap(runs, 0.53, 0.72),
            s.remap(s.z, 225, 85)
        )

    line_noise = s.noise(1.12, 2.1, 0.58, scratch_coords)
    scratches = s.mul(
        s.remap(line_noise, 0.655, 0.78),
        s.remap(paint, 0.33, 0.63)
    )

    damage_field = s.add(
        s.add(s.mul(chip, 0.51), s.mul(paint, 0.29)),
        s.add(s.mul(broad, 0.20), s.mul(grit, 0.085))
    )
    damage_field = s.add(damage_field, s.mul(edge, 0.245))
    damage_field = s.add(damage_field, s.mul(cavity, 0.105))
    damage_field = s.add(damage_field, s.mul(scratches, 0.25))

    loss = s.remap(damage_field, 0.695, 0.751)
    loss = s.maximum(loss, s.mul(scratches, 0.89))
    fracture = s.remap(damage_field, 0.65, 0.724)

    oxide_field = s.add(
        s.mul(paint, 0.51),
        s.add(s.mul(broad, 0.35), s.mul(grit, 0.14))
    )
    oxide_field = s.add(oxide_field, s.mul(cavity, 0.16))
    rust = s.mul(fracture, s.remap(oxide_field, 0.443, 0.596))
    rust = s.mul(rust, s.sub(1, s.mul(edge, 0.46)))
    rust_stain = s.maximum(
        s.mul(runoff, 0.64),
        s.mul(rust, 0.39)
    )

    yellow = s.mix(
        s.remap(broad, 0.22, 0.76),
        (0.335, 0.164, 0.012),
        (0.795, 0.457, 0.035)
    )
    yellow = s.mix(
        s.mul(s.remap(paint, 0.31, 0.74), 0.31),
        yellow, (0.92, 0.615, 0.095)
    )
    yellow = s.mix(
        s.mul(cavity, 0.27),
        yellow, (0.104, 0.074, 0.031)
    )

    steel = s.mix(
        s.remap(grit, 0.23, 0.76),
        (0.127, 0.143, 0.144),
        (0.394, 0.413, 0.414)
    )
    steel = s.mix(
        s.mul(edge, 0.47), steel, (0.51, 0.518, 0.497)
    )

    oxide = s.mix(
        s.remap(chip, 0.33, 0.72),
        (0.047, 0.019, 0.007),
        (0.291, 0.076, 0.016)
    )
    color = s.mix(rust_stain, yellow, (0.214, 0.072, 0.017))
    color = s.mix(loss, color, steel)
    color = s.mix(rust, color, oxide)

    salt_field = s.add(
        s.add(s.mul(grit, 0.47), s.mul(chip, 0.29)),
        s.add(s.mul(broad, 0.24), s.mul(cavity, 0.195))
    )
    salt = s.mul(
        s.remap(salt_field, 0.685, 0.796),
        s.sub(1.0, s.mul(edge, 0.53))
    )
    color = s.mix(s.mul(salt, 0.72), color, (0.595, 0.595, 0.516))

    metallic = s.mul(
        s.mul(loss, s.sub(1.0, rust)),
        s.mul(s.sub(1.0, salt), 0.91)
    )
    rough = s.remap(paint, 0.24, 0.76, 0.36, 0.576)
    rough = s.lerp(loss, rough, 0.293)
    rough = s.lerp(rust, rough, 0.752)
    rough = s.lerp(salt, rough, 0.682)
    rough = s.add(rough, s.mul(s.sub(grit, 0.5), 0.125))

    height = s.add(
        s.add(s.mul(grit, 0.21), s.mul(chip, 0.09)),
        s.add(s.mul(rust, 0.17), s.mul(salt, 0.145))
    )
    height = s.sub(height, s.mul(loss, 0.39))
    height = s.sub(height, s.mul(scratches, 0.225))

    return s.finish(color, metallic, rough, height, 0.34, 0.00032)


def wear_edge_material():
    s = Surface("IcePusher | Hardened cutting strip")

    broad = s.noise(53, 4.0, 0.69)
    pits = s.noise(3.8, 3.3, 0.72)
    fine = s.noise(0.74, 2.1, 0.62)

    grinding = s.combine(
        s.mul(s.x, 0.027),
        s.mul(s.y, 0.57),
        s.add(s.z, s.mul(s.x, 0.026))
    )
    striae = s.noise(0.62, 2.0, 0.57, grinding)
    abrasion = s.remap(striae, 0.57, 0.78)

    # The lower grind is a material transition. Its irregular boundary
    # leaves the true cutting silhouette and deck contact intact.
    grind_line = s.add(
        s.add(7.3, s.mul(broad, 13.5)),
        s.mul(pits, 4.5)
    )
    polished = s.remap(s.sub(s.z, grind_line), 4, -2)

    bolt_x = s.nearest(s.x, (-420, -210, 0, 210, 420))
    bolt_z = s.dist(s.z, 34)
    radius_squared = s.add(
        s.mul(bolt_x, bolt_x),
        s.mul(bolt_z, bolt_z)
    )
    halo = s.remap(radius_squared, 342, 93)

    run_vec = s.combine(
        s.add(s.x, s.mul(pits, 1.7)),
        s.y, s.mul(s.z, 0.085)
    )
    streak = s.noise(4.1, 3, 0.72, run_vec)
    drips = s.mul(
        s.mul(s.remap(bolt_x, 16, 1), s.remap(s.z, 35, 21)),
        s.remap(streak, 0.36, 0.69)
    )

    corrosion = s.add(
        s.add(s.mul(pits, 0.48), s.mul(broad, 0.44)),
        s.add(s.mul(halo, 0.245), s.mul(drips, 0.29))
    )
    rust = s.mul(
        s.remap(corrosion, 0.55, 0.72),
        s.sub(1.0, s.mul(polished, 0.93))
    )

    rolled = s.mix(
        broad, (0.085, 0.101, 0.104), (0.294, 0.318, 0.322)
    )
    bright = s.mix(
        striae, (0.281, 0.304, 0.309), (0.614, 0.628, 0.614)
    )
    color = s.mix(polished, rolled, bright)
    color = s.mix(
        s.mul(halo, 0.32), color, (0.071, 0.046, 0.021)
    )

    paint_left = s.mul(
        s.remap(s.z, 31, 47),
        s.remap(s.add(s.mul(broad, 0.63), s.mul(pits, 0.37)),
                0.46, 0.604)
    )
    color = s.mix(paint_left, color, (0.469, 0.241, 0.017))
    color = s.mix(
        rust, color,
        s.mix(pits, (0.068, 0.022, 0.008), (0.33, 0.085, 0.019))
    )
    color = s.mix(
        s.mul(abrasion, 0.21), color, (0.676, 0.689, 0.659)
    )

    nicks = s.mul(
        s.remap(s.z, 8, 0),
        s.remap(s.noise(2.5, 2.6, 0.73), 0.61, 0.754)
    )
    color = s.mix(nicks, color, (0.069, 0.077, 0.074))

    metallic = s.mul(
        s.mul(s.sub(1, rust), s.sub(1, paint_left)), 0.95
    )
    rough = s.lerp(polished, 0.409, 0.221)
    rough = s.add(rough, s.mul(s.sub(striae, 0.5), 0.17))
    rough = s.lerp(rust, rough, 0.73)

    height = s.add(s.mul(fine, 0.20), s.mul(striae, 0.19))
    height = s.sub(height, s.mul(abrasion, 0.16))
    height = s.sub(height, s.mul(nicks, 0.68))
    height = s.add(height, s.mul(rust, 0.25))
    height = s.add(height, s.mul(paint_left, 0.27))

    return s.finish(color, metallic, rough, height, 0.39, 0.00028)


def rubber_material(crossbar):
    s = Surface(
        "IcePusher | T grip rubber" if crossbar
        else "IcePusher | Hand sleeve rubber"
    )
    broad = s.noise(33, 3.8, 0.68)
    pores = s.noise(0.72, 2.3, 0.71)
    dirt = s.noise(5.8, 3.0, 0.71)

    if crossbar:
        along = s.x
        u = s.sub(s.t, LENGTH)
        v = s.b
        end_distance = s.sub(80, s.ax)
        hand = s.mul(
            s.remap(s.ax, 9, 30),
            s.remap(s.ax, 79, 58)
        )
    else:
        along = s.t
        u = s.x
        v = s.b
        end_distance = s.minimum(
            s.dist(s.t, LENGTH - 570),
            s.dist(s.t, LENGTH - 310)
        )
        hand = s.mul(
            s.remap(s.t, LENGTH - 570, LENGTH - 500),
            s.remap(s.t, LENGTH - 310, LENGTH - 382)
        )

    # Shallow moulded texture, with the high points rubbed smooth.
    angle = s.op("ARCTAN2", u, v)
    axial = s.mul(along, TAU / 4.3)
    around = s.mul(angle, 24.0)

    line_a = s.op("SINE", s.add(axial, around))
    line_b = s.op("SINE", s.sub(axial, around))
    tread = s.maximum(
        s.remap(line_a, 0.57, 0.96),
        s.remap(line_b, 0.57, 0.96)
    )
    tread = s.mul(tread, s.remap(end_distance, 6, 13))

    polish = s.mul(hand, s.remap(broad, 0.21, 0.69))
    tread = s.mul(tread, s.sub(1, s.mul(polish, 0.69)))
    band = s.remap(s.dist(end_distance, 5.9), 0.94, 0.2)
    lip = s.remap(end_distance, 4.7, 0)

    rubber = s.mix(
        broad, (0.006, 0.009, 0.011), (0.029, 0.037, 0.039)
    )
    rubber = s.mix(
        s.mul(polish, 0.43), rubber, (0.042, 0.046, 0.045)
    )
    rubber = s.mix(
        s.mul(tread, 0.37), rubber, (0.005, 0.007, 0.008)
    )
    rubber = s.mix(
        s.mul(band, 0.73), rubber, (0.006, 0.008, 0.008)
    )

    salt = s.mul(
        s.remap(s.add(s.mul(dirt, 0.63), s.mul(pores, 0.37)),
                0.61, 0.754),
        s.maximum(s.mul(lip, 0.93), s.mul(tread, 0.29))
    )
    rubber = s.mix(
        s.mul(salt, 0.61), rubber, (0.283, 0.288, 0.258)
    )

    rough = s.lerp(polish, 0.582, 0.334)
    rough = s.add(rough, s.mul(s.sub(pores, 0.5), 0.14))
    rough = s.lerp(salt, rough, 0.681)

    height = s.add(s.mul(pores, 0.22), s.mul(dirt, 0.048))
    height = s.sub(height, s.mul(tread, 0.32))
    height = s.sub(height, s.mul(band, 0.42))

    return s.finish(rubber, 0.0, rough, height, 0.36, 0.00032)


def bare_metal(weld=False):
    s = Surface(
        "IcePusher | Welds" if weld
        else "IcePusher | Galvanized fasteners"
    )

    large = s.noise(18, 4.0, 0.72)
    corrosion = s.noise(3.4, 3.2, 0.73)
    crystal = s.noise(0.81, 2.4, 0.67)
    field = s.add(s.mul(large, 0.53), s.mul(corrosion, 0.47))

    if weld:
        steel = s.mix(
            large, (0.076, 0.075, 0.059), (0.293, 0.270, 0.190)
        )
        oxide = s.remap(field, 0.482, 0.69)
        color = s.mix(oxide, steel, (0.205, 0.059, 0.014))
        paint = s.remap(corrosion, 0.48, 0.69)
        color = s.mix(paint, color, (0.397, 0.204, 0.018))

        phase = s.add(
            s.mul(s.x, 1.41),
            s.add(s.mul(s.t, 1.18), s.mul(large, 4.1))
        )
        ripples = s.op("SINE", phase)
        height = s.add(s.mul(ripples, 0.22), s.mul(crystal, 0.27))
        metal = s.mul(
            s.sub(1, oxide), s.mul(s.sub(1, paint), 0.79)
        )
        rough = s.lerp(oxide, 0.398, 0.688)
        return s.finish(color, metal, rough, height, 0.38, 0.00043)

    steel = s.mix(
        crystal, (0.175, 0.193, 0.192), (0.455, 0.468, 0.449)
    )
    oxide = s.remap(field, 0.559, 0.693)
    color = s.mix(
        oxide, steel,
        s.mix(corrosion, (0.057, 0.024, 0.010),
              (0.297, 0.093, 0.024))
    )
    salt = s.mul(
        s.remap(crystal, 0.655, 0.795),
        s.remap(large, 0.34, 0.65)
    )
    color = s.mix(s.mul(salt, 0.5), color, (0.649, 0.655, 0.588))
    metallic = s.mul(s.sub(1, oxide), 0.91)
    rough = s.lerp(oxide, 0.313, 0.727)
    rough = s.add(rough, s.mul(s.sub(crystal, 0.5), 0.14))
    height = s.add(s.mul(crystal, 0.28), s.mul(oxide, 0.21))

    return s.finish(color, metallic, rough, height, 0.31, 0.00019)


M_BLADE = painted_steel("Mouldboard")
M_POLE = painted_steel("Pole")
M_FRAME = painted_steel("Braces and mounting steel")
M_EDGE = wear_edge_material()
M_SLEEVE = rubber_material(False)
M_HANDLE = rubber_material(True)
M_BOLT = bare_metal(False)
M_WELD = bare_metal(True)


# ---------------------------------------------------------------------
# Mesh assembly
# Each piece is a closed shell. All shells are built into one mesh.
# ---------------------------------------------------------------------

verts = []
faces = []
face_materials = []
face_detail = []
corner_normals = []


def unit(v):
    v = Vector(v)
    if v.length_squared < 1.0e-18:
        raise ValueError("Degenerate direction")
    return v.normalized()


def vertex(v):
    verts.append(tuple((Vector(v) + WORLD_OFFSET) * 0.001))
    return len(verts) - 1


def face(indices, mat, detail, normals=None):
    faces.append(tuple(indices))
    face_materials.append(mat)
    face_detail.append(float(detail))
    if normals is None:
        corner_normals.append(None)
    else:
        corner_normals.append([tuple(unit(n)) for n in normals])


def ring_normal(ring):
    center = sum(ring, Vector((0, 0, 0))) / len(ring)
    n = Vector((0, 0, 0))
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        n += (a - center).cross(b - center)
    return unit(n)


def loft(rows, mat, detail=0.85, smooth_profile=False,
         radial_normals=None, cap_detail=None):
    rows = [[Vector(v) for v in r] for r in rows]
    count = len(rows[0])
    assert count >= 3 and all(len(r) == count for r in rows)

    direction = (
        sum(rows[-1], Vector((0, 0, 0))) -
        sum(rows[0], Vector((0, 0, 0)))
    )
    if ring_normal(rows[0]).dot(direction) < 0:
        rows = [list(reversed(r)) for r in rows]
        if radial_normals is not None:
            radial_normals = [
                list(reversed(r)) for r in radial_normals
            ]

    indices = [[vertex(v) for v in row] for row in rows]
    cd = detail if cap_detail is None else cap_detail

    face(indices[0][::-1], mat, cd)
    face(indices[-1], mat, cd)

    for layer in range(len(rows) - 1):
        a = rows[layer]
        b = rows[layer + 1]
        ia = indices[layer]
        ib = indices[layer + 1]

        side_normals = []
        side_lengths = []
        for i in range(count):
            j = (i + 1) % count
            edge = a[j] - a[i]
            advance = b[i] - a[i]
            side_normals.append(unit(edge.cross(advance)))
            side_lengths.append(edge.length)

        def profile_corner(i, side):
            prev = (i - 1) % count
            curr = i % count
            n0 = side_normals[prev]
            n1 = side_normals[curr]
            cosine = n0.dot(n1)
            if cosine < 0.37:
                return side_normals[side]
            if cosine > 0.888:
                return unit(n0 + n1)
            # Keep broad planar faces visually flat while rounding
            # the highlight across a short physical chamfer.
            w0 = min(12.0, side_lengths[prev])
            w1 = min(12.0, side_lengths[curr])
            return unit(n0 * w0 + n1 * w1)

        for i in range(count):
            j = (i + 1) % count
            normal_data = None

            if radial_normals is not None:
                normal_data = [
                    radial_normals[layer][i],
                    radial_normals[layer][j],
                    radial_normals[layer + 1][j],
                    radial_normals[layer + 1][i]
                ]
            elif smooth_profile:
                ni = profile_corner(i, i)
                nj = profile_corner(j, i)
                normal_data = (ni, nj, nj, ni)

            face((ia[i], ia[j], ib[j], ib[i]),
                 mat, detail, normal_data)


def prism_x(section, half_width, mat, detail=0.9,
            smooth=True, xcenter=0.0):
    rows = [
        [Vector((xcenter - half_width, y, z)) for y, z in section],
        [Vector((xcenter + half_width, y, z)) for y, z in section]
    ]
    loft(rows, mat, detail, smooth_profile=smooth,
         cap_detail=max(0.45, detail * 0.72))


def round_part(origin, axis, reference, profile, mat, detail=0.9,
               miter_y=None, normal_angles=None):
    axis = unit(axis)
    u = unit(reference - axis * reference.dot(axis))
    v = unit(axis.cross(u))
    rows = []
    normals = []

    for k, (distance, radius) in enumerate(profile):
        row = []
        normal_row = []
        tilt = math.radians(
            normal_angles[k] if normal_angles is not None else 0.0
        )
        for i in range(20):
            a = TAU * i / 20.0
            radial = u * math.cos(a) + v * math.sin(a)
            p = origin + axis * distance + radial * radius

            if k == 0 and miter_y is not None:
                p += axis * ((miter_y - p.y) / axis.y)

            row.append(p)
            normal_row.append(
                unit(radial * math.cos(tilt) + axis * math.sin(tilt))
            )

        rows.append(row)
        normals.append(normal_row)

    loft(rows, mat, detail, radial_normals=normals,
         cap_detail=max(0.48, detail * 0.82))


def hex_fastener(point, axis, reference, radius, depth, inset,
                 bevel, rotation, detail=1.0):
    axis = unit(axis)
    u = unit(reference - axis * reference.dot(axis))
    v = unit(axis.cross(u))
    rings = []
    for t, r in (
        (-inset, radius),
        (depth - bevel, radius),
        (depth, radius - bevel * 0.92)
    ):
        ring = []
        for i in range(6):
            a = rotation + TAU * i / 6.0
            d = u * math.cos(a) + v * math.sin(a)
            ring.append(point + axis * t + d * r)
        rings.append(ring)
    loft(rings, M_BOLT, detail)


# ---------------------------------------------------------------------
# Curved steel mouldboard
# 27-point closed section, including rolled return and six-mm wall.
# 104 triangles
# ---------------------------------------------------------------------

blade_profile = [
    (-18.00, 10.00),
    (-7.80, 44.00),
    (-2.80, 74.00),
    (-1.35, 105.00),
    (-2.35, 135.00),
    (-6.20, 163.00),
    (-12.30, 188.00),
    (-19.30, 207.00),
    (-20.00, 212.00),
    (-18.20, 216.20),
    (-14.90, 219.00),
    (-10.50, 220.00),
    (23.50, 220.00),
    (25.00, 218.50),
    (25.00, 215.30),
    (23.70, 214.00),
    (-10.50, 214.00),
    (-13.10, 213.00),
    (-14.35, 210.60),
    (-13.60, 209.20),
    (-6.55, 189.90),
    (-0.35, 164.00),
    (3.65, 135.50),
    (4.65, 105.00),
    (3.23, 73.40),
    (-1.50, 43.50),
    (-11.70, 10.00)
]

prism_x(blade_profile, 475, M_BLADE, 1.0)


# ---------------------------------------------------------------------
# Replaceable hardened wear edge
# Eight-point section with a ground cutting bevel and eased upper lip.
# 28 triangles
# ---------------------------------------------------------------------

wear_profile = [
    (-25.00, 0.00),
    (-25.00, 6.00),
    (-12.70, 47.00),
    (-11.10, 48.50),
    (-6.94, 48.50),
    (-5.80, 47.00),
    (-17.80, 7.00),
    (-23.00, 0.00)
]

prism_x(wear_profile, 474.6, M_EDGE, 1.0)

# Five paired front heads and rear nuts, aligned on the inclined plate.
# 320 triangles

front_normal = unit(Vector((0, -1.0, 0.30)))
front_y = -25.0 + (34.0 - 6.0) * 0.30

for bolt_x in (-420, -210, 0, 210, 420):
    front = Vector((bolt_x, front_y, 34.0))

    hex_fastener(
        front, front_normal, X,
        radius=11.4, depth=5.15, inset=1.8, bevel=1.43,
        rotation=random.uniform(0, math.pi / 3)
    )

    # Back of the six-mm mouldboard, measured along the bolt axis.
    back_axis = -front_normal
    rear_t = (
        (-14.70 + 0.30 * front.z) - front.y
    ) / (back_axis.y - 0.30 * back_axis.z)
    rear = front + back_axis * rear_t

    hex_fastener(
        rear, back_axis, X,
        radius=10.8, depth=9.1, inset=2.0, bevel=1.35,
        rotation=random.uniform(0, math.pi / 3),
        detail=0.88
    )


# ---------------------------------------------------------------------
# Pole and socket
# The shaft centreline runs exactly between the specified hand anchors.
# Its lower end is mitred into the welded shoe.
# 76 + 116 triangles
# ---------------------------------------------------------------------

round_part(
    P, AXIS, X,
    [(0.0, 21.0), (LENGTH, 21.0)],
    M_POLE, detail=0.98, miter_y=0.0,
    normal_angles=(0, 0)
)

round_part(
    P, AXIS, X,
    [(0.0, 26.0), (157.0, 26.0), (160.5, 23.15)],
    M_FRAME, detail=0.91, miter_y=1.0,
    normal_angles=(0, 2, 61)
)

# Heavy central mounting shoe follows the rear curve of the plate.
# 24 triangles

shoe_profile = [
    (-0.40, 82.0),
    (11.00, 82.0),
    (15.00, 87.0),
    (15.00, 167.0),
    (8.00, 190.0),
    (-9.50, 190.0),
    (-1.00, 146.0)
]

prism_x(shoe_profile, 39.0, M_FRAME, 0.88)


# ---------------------------------------------------------------------
# Rubber hand contacts
# The transverse grip is exactly 160 mm wide.
# 156 + 156 triangles
# ---------------------------------------------------------------------

round_part(
    P, AXIS, X,
    [
        (LENGTH - 570.0, 21.55),
        (LENGTH - 566.4, 24.45),
        (LENGTH - 313.6, 24.45),
        (LENGTH - 310.0, 21.55)
    ],
    M_SLEEVE, detail=1.0,
    normal_angles=(-66, -3, 3, 66)
)

round_part(
    TOP, X, BACK,
    [
        (-80.0, 18.70),
        (-75.8, 23.20),
        (75.8, 23.20),
        (80.0, 18.70)
    ],
    M_HANDLE, detail=1.0,
    normal_angles=(-74, -5, 5, 74)
)


# ---------------------------------------------------------------------
# Twin chamfered flat-steel braces, mitred into their mounting pads.
# 56 triangles
# ---------------------------------------------------------------------

H = P + AXIS * (LENGTH / 3.0)
brace_data = {}

bar_section = [
    (-12.6, -4.5),
    (12.6, -4.5),
    (14.5, -2.6),
    (14.5, 2.6),
    (12.6, 4.5),
    (-12.6, 4.5),
    (-14.5, 2.6),
    (-14.5, -2.6)
]

for sign in (-1, 1):
    foot = Vector((sign * 310.0, 10.0, 119.0))
    d = unit(foot - H)
    w = unit(BACK.cross(d))
    n = unit(d.cross(w))

    brace_data[sign] = (foot, d, w, n)

    top_row = []
    foot_row = []

    for lateral, thickness in bar_section:
        offset = w * lateral + n * thickness

        top_point = H + offset
        top_point += d * ((sign * 10.4 - top_point.x) / d.x)

        foot_point = foot + offset
        foot_point += d * ((10.0 - foot_point.y) / d.y)

        top_row.append(top_point)
        foot_row.append(foot_point)

    loft(
        [top_row, foot_row],
        M_FRAME, 0.96, smooth_profile=True, cap_detail=0.43
    )


# ---------------------------------------------------------------------
# Reinforcing pads and their exposed, bevelled mounting bolts
# 40 + 64 triangles
# ---------------------------------------------------------------------

pad_profile = [
    (1.0, 74.0),
    (12.5, 74.0),
    (16.0, 77.5),
    (16.0, 140.0),
    (12.5, 143.5),
    (1.0, 143.5)
]

for sign in (-1, 1):
    prism_x(
        pad_profile, 42.0, M_FRAME, 0.90,
        smooth=True, xcenter=sign * 305.0
    )
    hex_fastener(
        Vector((sign * 305.0, 16.0, 94.0)),
        Y, X, radius=11.15,
        depth=8.65, inset=2.0, bevel=1.55,
        rotation=random.uniform(0.0, math.pi / 3.0),
        detail=0.98
    )


# ---------------------------------------------------------------------
# Upper load-spreading gusset behind the brace junction.
# A closed nine-mm plate with clipped corners.
# 20 triangles
# ---------------------------------------------------------------------

gusset_outline = [
    (-78.0, 288.0),
    (78.0, 288.0),
    (78.0, 300.0),
    (19.0, 382.0),
    (-19.0, 382.0),
    (-78.0, 300.0)
]

gusset_rows = [
    [P + X * x + AXIS * t + BACK * depth
     for x, t in gusset_outline]
    for depth in (-7.0, 2.0)
]

loft(gusset_rows, M_FRAME, detail=0.88)


# ---------------------------------------------------------------------
# Structural fillet welds
# Closed triangular sections, seated into both adjoining members.
# Surface ripple and oxidation live in the weld material.
# 5 x 8 triangles
# ---------------------------------------------------------------------

for sign in (-1, 1):
    foot, d, w, n = brace_data[sign]

    # Intersection of the underside of each brace with the pad.
    def underside_z(x, y):
        return foot.z + (
            -4.5 - n.x * (x - foot.x) - n.y * (y - foot.y)
        ) / n.z

    weld_rows = []
    xmid = foot.x + d.x * ((16.0 - foot.y) / d.y)
    for dx in (-15.0, 15.0):
        xx = xmid + dx
        z0 = underside_z(xx, 16.0)
        weld_rows.append([
            Vector((xx, 15.3, z0 - 6.2)),
            Vector((xx, 20.2, underside_z(xx, 20.2) + 0.8)),
            Vector((xx, 15.3, z0 + 1.7))
        ])
    loft(weld_rows, M_WELD, detail=0.95)

    # Twin longitudinal fillets at the pole junction.
    weld_rows = []
    for t in (344.0, 369.0):
        weld_rows.append([
            P + AXIS * t + X * (sign * 16.8) + BACK * 11.7,
            P + AXIS * t + X * (sign * 27.0) + BACK * 4.3,
            P + AXIS * t + X * (sign * 17.2) + BACK * 2.0
        ])
    loft(weld_rows, M_WELD, detail=0.92)

# Weld along the foot of the central socket shoe.
prism_x(
    [(3.0, 76.5), (11.4, 83.1), (3.0, 84.3)],
    35.5, M_WELD, 0.90, smooth=False
)


# ---------------------------------------------------------------------
# Finish as a single mesh with one origin and a FACE-domain priority.
# The weighted split normals preserve flats, rounded tube silhouettes,
# and the highlights along the physical chamfers.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("IcePusher")
mesh.from_pydata(verts, [], faces)

for material in materials:
    mesh.materials.append(material)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = True

mesh.update(calc_edges=True)

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_detail)

split = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for i, poly in enumerate(mesh.polygons):
    overrides = corner_normals[i]
    if overrides is None:
        normal = tuple(poly.normal)
        for loop_index in poly.loop_indices:
            split[loop_index] = normal
    else:
        for k, loop_index in enumerate(poly.loop_indices):
            split[loop_index] = overrides[k]

mesh.normals_split_custom_set(split)
mesh.update()

# Check topology without altering the carefully authored split normals.
check = bmesh.new()
check.from_mesh(mesh)
assert all(e.is_manifold for e in check.edges), "Open shell detected"
assert all(e.is_contiguous for e in check.edges), "Winding error"
assert all(f.calc_area() > 1.0e-12 for f in check.faces), "Zero-area face"
check.free()

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 1200, (
    "IcePusher exceeds the triangle budget: " + str(triangle_count)
)

obj = bpy.data.objects.new("IcePusher", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
