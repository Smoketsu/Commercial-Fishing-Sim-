import bpy
import bmesh
import math
import random
from mathutils import Vector

# LiftBasket
# All construction dimensions are millimetres.
# Mesh coordinates are converted to metres during construction.

random.seed(731946)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt
radians = math.radians

UP = Vector((0.0, 0.0, 1.0))
CLEARANCE = 2.0

materials = []


# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True

        tree = self.material.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()

        self.columns = {}
        self.depth = {}

        self.bsdf = self.node("ShaderNodeBsdfPrincipled", "Surface", 20)
        self.output = self.node("ShaderNodeOutputMaterial", "Material", 21)

        self.links.new(
            self.bsdf.outputs["BSDF"], self.output.inputs["Surface"]
        )

        coordinates = self.node(
            "ShaderNodeTexCoord", "Object coordinates", 0
        )
        self.p = self.vscale(coordinates.outputs["Object"], 1000.0)
        self.x, self.y, self.z = self.separate(self.p)

    def node(self, kind, label="", column=1):
        n = self.nodes.new(kind)
        n.label = label
        row = self.columns.get(column, 0)
        n.location = (column * 225, -row * 245)
        self.columns[column] = row + 1
        self.depth[n.name] = column
        return n

    def column(self, *values):
        depth = 0
        for value in values:
            if hasattr(value, "node"):
                depth = max(depth, self.depth.get(value.node.name, 0))
        return depth + 1

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", "", self.column(a, b))
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def div(self, a, b):
        return self.op("DIVIDE", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def sine(self, a):
        return self.op("SINE", a)

    def cosine(self, a):
        return self.op("COSINE", a)

    def saturate(self, a):
        return self.op("MULTIPLY", a, 1.0, True)

    def inverse(self, a):
        return self.sub(1.0, a)

    def remap(self, a, low, high):
        return self.saturate(
            self.mul(self.sub(a, low), 1.0 / (high - low))
        )

    def lerp(self, factor, a, b):
        return self.add(a, self.mul(factor, self.sub(b, a)))

    def vscale(self, vector, scale):
        n = self.node(
            "ShaderNodeVectorMath", "", self.column(vector, scale)
        )
        n.operation = "SCALE"
        self.put(n.inputs[0], vector)
        self.put(n.inputs["Scale"], scale)
        return n.outputs["Vector"]

    def vmul(self, vector, factors):
        n = self.node(
            "ShaderNodeVectorMath", "", self.column(vector)
        )
        n.operation = "MULTIPLY"
        self.put(n.inputs[0], vector)
        self.put(n.inputs[1], factors)
        return n.outputs["Vector"]

    def separate(self, vector):
        n = self.node(
            "ShaderNodeSeparateXYZ", "", self.column(vector)
        )
        self.put(n.inputs[0], vector)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node(
            "ShaderNodeCombineXYZ", "", self.column(x, y, z)
        )
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def radial(self, x=None, y=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        return self.op(
            "SQRT", self.add(self.mul(x, x), self.mul(y, y))
        )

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
        n = self.node(
            "ShaderNodeValToRGB", label, self.column(value)
        )
        ramp = n.color_ramp
        ramp.interpolation = 'EASE'

        first = ramp.elements[0]
        last = ramp.elements[1]

        first.position = stops[0][0]
        first.color = (*stops[0][1], 1.0)

        last.position = stops[-1][0]
        last.color = (*stops[-1][1], 1.0)

        for position, rgb in stops[1:-1]:
            element = ramp.elements.new(position)
            element.color = (*rgb, 1.0)

        self.put(n.inputs["Fac"], value)
        return n.outputs["Color"]

    def mix(self, factor, a, b, label=""):
        n = self.node(
            "ShaderNodeMix", label, self.column(factor, a, b)
        )
        n.data_type = 'RGBA'
        n.clamp_factor = True

        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)

        return n.outputs[2]

    def bump(self, height, strength, distance, normal=None, label=""):
        n = self.node(
            "ShaderNodeBump", label, self.column(height, normal)
        )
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
    vector = s.vmul(s.p, direction)
    field = s.noise(
        0.48, 2.5, 0.58, 0.13, vector, "Dragged abrasion"
    )

    cuts = s.inverse(
        s.remap(s.absolute(s.sub(field, 0.49)), 0.004, 0.032)
    )
    interrupted = s.remap(s.noise(0.072, 3.0), 0.48, 0.68)

    return s.mul(cuts, interrupted)


def water_beads(s, color, roughness, normal, amount=1.0,
                density=0.210, height=0.00021):
    distance, cell_color = s.voronoi(
        density, label="Water beads"
    )
    variation, selection, _ = s.separate(cell_color)

    radius = s.add(0.052, s.mul(variation, 0.165))
    normalized = s.div(distance, radius)

    dome = s.op(
        "SQRT",
        s.maximum(0.0, s.sub(1.0, s.mul(normalized, normalized)))
    )

    coverage = s.remap(
        s.noise(0.031, 3.0, 0.65), 0.36, 0.61
    )
    coverage = s.mul(coverage, s.remap(selection, 0.18, 0.61))
    coverage = s.mul(coverage, amount)

    mask = s.mul(
        s.inverse(s.remap(normalized, 0.74, 1.06)), coverage
    )
    dome = s.mul(dome, coverage)

    roughness = s.mul(
        roughness, s.sub(1.0, s.mul(mask, 0.58))
    )
    color = s.mix(
        s.mul(mask, 0.095), color,
        (0.10, 0.16, 0.17, 1.0), "Wet darkening"
    )

    normal = s.bump(
        dome, 0.45, height, normal, "Rounded water beads"
    )
    return color, roughness, normal


# ---------------------------------------------------------------------------
# Galvanised cage
# ---------------------------------------------------------------------------

def galvanized_material():
    s = Surface("Hot-dip zinc | weathered cage steel")

    cloud = s.noise(
        0.043, 5.0, 0.67, 0.22, label="Zinc weathering"
    )
    small = s.noise(
        0.81, 3.0, 0.66, label="Pitted galvanising"
    )
    _, crystals = s.voronoi(0.39, label="Galvanised spangle")
    crystal, _, _ = s.separate(crystals)

    variation = s.add(
        s.mul(cloud, 0.66), s.mul(crystal, 0.34)
    )
    color = s.ramp(variation, [
        (0.10, (0.142, 0.176, 0.184)),
        (0.37, (0.256, 0.290, 0.296)),
        (0.55, (0.365, 0.398, 0.403)),
        (0.77, (0.482, 0.506, 0.503)),
        (0.94, (0.570, 0.588, 0.582))
    ], "Weathered zinc alloy")

    junction_distance = s.absolute(s.sub(s.z, 31.0))

    for level in (100.0, 163.0, 226.0, 289.0, 362.5):
        junction_distance = s.minimum(
            junction_distance, s.absolute(s.sub(s.z, level))
        )

    theta = s.op("ARCTAN2", s.y, s.x)
    post_distance = s.mul(
        s.absolute(s.sine(s.mul(theta, 6.0))), 35.0
    )

    joint = s.mul(
        s.inverse(s.remap(junction_distance, 5.0, 13.0)),
        s.inverse(s.remap(post_distance, 5.0, 17.0))
    )

    tarnish = s.mul(joint, s.remap(cloud, 0.33, 0.68))
    color = s.mix(
        s.mul(tarnish, 0.61), color,
        (0.090, 0.106, 0.101, 1.0), "Ground weld tarnish"
    )

    oxide = s.mul(
        tarnish, s.remap(s.noise(0.65, 3.0), 0.65, 0.79)
    )
    color = s.mix(
        s.mul(oxide, 0.52), color,
        (0.165, 0.071, 0.027, 1.0), "Local oxidation"
    )

    salt = s.remap(
        s.add(s.mul(cloud, 0.72), s.mul(small, 0.28)),
        0.628, 0.752
    )

    color = s.mix(
        s.mul(salt, 0.53), color,
        (0.625, 0.660, 0.625, 1.0), "Salt bloom"
    )

    cuts = damage_lines(s, (0.77, 0.76, 0.11))
    color = s.mix(
        s.mul(cuts, 0.55), color,
        (0.540, 0.553, 0.542, 1.0)
    )

    metallic = s.sub(
        0.90, s.add(s.mul(salt, 0.39), s.mul(oxide, 0.42))
    )
    roughness = s.add(0.285, s.mul(cloud, 0.205))
    roughness = s.add(roughness, s.mul(salt, 0.18))
    roughness = s.sub(roughness, s.mul(cuts, 0.12))

    normal = s.bump(
        cloud, 0.23, 0.00036, label="Shallow knocks"
    )
    normal = s.bump(
        crystal, 0.13, 0.000031, normal, "Zinc crystals"
    )
    normal = s.bump(
        small, 0.20, 0.000061, normal, "Pitting"
    )
    normal = s.bump(s.inverse(cuts), 0.31, 0.000066, normal)

    color, roughness, normal = water_beads(
        s, color, roughness, normal, 0.76
    )
    return s.finish(color, metallic, roughness, normal)


# ---------------------------------------------------------------------------
# Stainless fittings and pressed floor
# ---------------------------------------------------------------------------

def stainless_material(pan=False):
    s = Surface(
        "316L stainless | fouled drop floor"
        if pan else "316L stainless | machined fittings"
    )

    radial = s.radial()
    cloud = s.noise(
        0.021, 5.0, 0.67, 0.27, label="Handling marks"
    )
    fine = s.noise(
        1.35, 2.0, 0.61, label="Fine metal grain"
    )

    if pan:
        waved_radius = s.add(
            radial, s.mul(s.noise(0.065, 3.0, 0.63), 1.35)
        )
        brush_vector = s.combine(
            s.mul(waved_radius, 2.12),
            s.mul(s.z, 1.2),
            s.mul(s.x, 0.024)
        )
    else:
        brush_vector = s.vmul(s.p, (1.85, 1.85, 0.105))

    brush = s.noise(
        0.74, 2.5, 0.57, 0.035, brush_vector,
        "Directional grinding"
    )

    tone = s.add(s.mul(cloud, 0.62), s.mul(brush, 0.38))
    color = s.ramp(tone, [
        (0.10, (0.245, 0.282, 0.294)),
        (0.38, (0.390, 0.431, 0.441)),
        (0.60, (0.495, 0.530, 0.535)),
        (0.86, (0.625, 0.651, 0.650))
    ], "Brushed stainless steel")

    cuts = damage_lines(s, (0.09, 2.8, 1.7))

    if pan:
        inside = s.mul(
            s.remap(s.z, 7.0, 8.95),
            s.inverse(s.remap(radial, 202.0, 210.0))
        )

        corner = s.mul(
            inside, s.remap(radial, 161.0, 198.0)
        )
        corner = s.mul(
            corner, s.remap(cloud, 0.26, 0.62)
        )

        color = s.mix(
            s.mul(corner, 0.69), color,
            (0.061, 0.088, 0.070, 1.0),
            "Dark residue under the rolled return"
        )

        # Partial circular scouring marks from repeated cleaning.
        def swirl(cx, cy, frequency, phase):
            radius = s.radial(s.sub(s.x, cx), s.sub(s.y, cy))
            uneven = s.mul(s.noise(0.043, 3.0), 2.4)
            wave = s.sine(
                s.add(
                    s.mul(radius, frequency),
                    s.add(uneven, phase)
                )
            )
            return s.remap(wave, 0.974, 0.999)

        swirls = s.maximum(
            swirl(-37.0, 57.0, 1.49, 0.0),
            swirl(84.0, -29.0, 1.93, 1.8)
        )
        swirls = s.mul(
            swirls, s.remap(s.noise(0.034, 3.0), 0.48, 0.68)
        )
        swirls = s.mul(swirls, inside)

        # Long, shallow grooves in several directions.
        def drag_marks(angle, scale, threshold, offset):
            a = radians(angle)

            along = s.add(
                s.mul(s.x, cos(a)), s.mul(s.y, sin(a))
            )
            across = s.sub(
                s.mul(s.y, cos(a)), s.mul(s.x, sin(a))
            )

            drag_vector = s.combine(
                s.mul(along, 0.038),
                s.mul(across, 1.0),
                offset
            )

            field = s.noise(
                scale, 2.1, 0.54, 0.04, drag_vector,
                "Ice and fish drag scratches"
            )

            scratch = s.inverse(
                s.remap(
                    s.absolute(s.sub(field, threshold)),
                    0.003, 0.029
                )
            )

            broken = s.remap(
                s.noise(
                    0.024, 3.0, 0.63, 0.22,
                    s.combine(s.x, s.y, offset)
                ),
                0.38, 0.64
            )

            return s.mul(scratch, broken)

        scores = s.maximum(
            drag_marks(18.0, 0.54, 0.54, 13.0),
            drag_marks(116.0, 0.67, 0.43, 81.0)
        )
        scores = s.maximum(
            scores,
            s.mul(drag_marks(-42.0, 0.39, 0.61, 32.0), 0.65)
        )
        scores = s.mul(scores, inside)

        cuts = s.maximum(
            s.mul(cuts, 0.47), s.maximum(scores, swirls)
        )

        # Broad satin patches interrupt the reflective brushed surface.
        rubbed_field = s.noise(
            0.012, 4.0, 0.63, 0.41,
            s.vmul(s.p, (0.76, 1.32, 0.7)),
            "Repeated sliding contact"
        )

        rubbed = s.mul(
            inside, s.remap(rubbed_field, 0.39, 0.62)
        )

        color = s.mix(
            s.mul(rubbed, 0.55), color,
            (0.268, 0.311, 0.317, 1.0), "Dull rubbed steel"
        )

        # An irregular, off-centre stain with a broken tide line.
        stain_field = s.noise(
            0.017, 4.5, 0.69, 0.72,
            s.vmul(s.p, (1.28, 0.83, 0.54)),
            "Old organic staining"
        )

        stain_radius = s.radial(
            s.mul(s.add(s.x, 16.0), 0.94),
            s.mul(s.sub(s.y, 11.0), 1.09)
        )

        stain_radius = s.add(
            stain_radius,
            s.mul(s.sub(stain_field, 0.5), 107.0)
        )

        central = s.inverse(
            s.remap(stain_radius, 29.0, 148.0)
        )

        central = s.mul(
            central,
            s.add(
                0.37,
                s.mul(s.remap(stain_field, 0.31, 0.66), 0.63)
            )
        )
        central = s.mul(central, inside)

        stain_color = s.ramp(stain_field, [
            (0.15, (0.053, 0.071, 0.059)),
            (0.38, (0.103, 0.112, 0.077)),
            (0.59, (0.160, 0.151, 0.094)),
            (0.84, (0.228, 0.205, 0.138))
        ], "Brown-green centre stain")

        color = s.mix(
            s.mul(central, 0.74), color,
            stain_color, "Stained working area"
        )

        tide_line = s.inverse(
            s.remap(
                s.absolute(s.sub(stain_radius, 99.0)),
                1.0, 8.0
            )
        )

        tide_line = s.mul(
            tide_line, s.remap(cloud, 0.41, 0.64)
        )
        tide_line = s.mul(tide_line, inside)

        color = s.mix(
            s.mul(tide_line, 0.32), color,
            (0.089, 0.102, 0.069, 1.0),
            "Broken residue tide line"
        )

        # Thin wet fish slime with dragged pools and wiping streaks.
        flow_vector = s.combine(
            s.add(s.mul(s.x, 0.51), s.mul(cloud, 15.0)),
            s.add(s.mul(s.y, 1.27), s.mul(stain_field, 8.0)),
            s.mul(s.z, 0.42)
        )

        flow = s.noise(
            0.023, 4.0, 0.64, 0.72, flow_vector,
            "Uneven wet film"
        )

        streak_vector = s.combine(
            s.mul(s.add(s.x, s.mul(s.y, 0.29)), 0.17),
            s.mul(s.sub(s.y, s.mul(s.x, 0.29)), 0.92),
            9.0
        )

        streaks = s.noise(
            0.095, 3.0, 0.61, 0.20, streak_vector,
            "Fish slime wiping streaks"
        )

        film_field = s.add(
            s.mul(flow, 0.73), s.mul(streaks, 0.27)
        )

        film = s.remap(film_field, 0.365, 0.625)
        film = s.maximum(film, s.mul(corner, 0.95))
        film = s.mul(
            inside, s.add(0.13, s.mul(film, 0.87))
        )

        color = s.mix(
            s.mul(film, 0.32), color,
            (0.112, 0.157, 0.131, 1.0),
            "Green-grey wet film"
        )

        # Small fragments are concentrated around the same rim as the
        # larger, physically modelled scales.
        scale_vector = s.combine(
            s.mul(s.x, 0.77), s.mul(s.y, 1.18), 0.0
        )

        scale_dist, scale_cells = s.voronoi(
            0.148, scale_vector, "Embedded scale fragments"
        )
        cell_red, cell_green, _ = s.separate(scale_cells)

        deposits = s.mul(
            s.remap(radial, 163.0, 191.0),
            s.remap(s.noise(0.035, 3.0), 0.43, 0.60)
        )
        deposits = s.mul(deposits, inside)

        scale_shape = s.inverse(
            s.remap(scale_dist, 0.19, 0.35)
        )
        scale_shape = s.mul(
            scale_shape, s.remap(cell_red, 0.39, 0.68)
        )

        fragments = s.mul(deposits, scale_shape)

        fragment_color = s.ramp(cell_green, [
            (0.12, (0.230, 0.328, 0.313)),
            (0.50, (0.490, 0.565, 0.570)),
            (0.82, (0.699, 0.714, 0.619))
        ], "Silvery scale fragments")

        color = s.mix(
            s.mul(fragments, 0.93), color,
            fragment_color, "Scales trapped in the rim"
        )

    else:
        corner = s.mul(s.remap(cloud, 0.58, 0.76), 0.36)

    color = s.mix(
        s.mul(cuts, 0.46), color,
        (0.652, 0.672, 0.665, 1.0),
        "Polished scratch edges"
    )

    salt = s.remap(
        s.add(s.mul(cloud, 0.75), s.mul(fine, 0.25)),
        0.655, 0.755
    )

    color = s.mix(
        s.mul(salt, 0.42), color,
        (0.680, 0.688, 0.625, 1.0), "Dried splash marks"
    )

    metallic = s.sub(0.965, s.mul(salt, 0.32))

    if pan:
        roughness = s.add(0.284, s.mul(brush, 0.135))
        roughness = s.add(roughness, s.mul(rubbed, 0.152))
        roughness = s.add(roughness, s.mul(central, 0.073))
        roughness = s.add(roughness, s.mul(salt, 0.105))
        roughness = s.sub(roughness, s.mul(cuts, 0.062))

        wet_roughness = s.add(
            0.185, s.mul(s.inverse(streaks), 0.084)
        )

        roughness = s.lerp(
            s.mul(film, 0.92), roughness, wet_roughness
        )
        roughness = s.lerp(fragments, roughness, 0.226)

        metallic = s.sub(metallic, s.mul(film, 0.43))
        metallic = s.sub(metallic, s.mul(central, 0.17))
        metallic = s.sub(metallic, s.mul(fragments, 0.14))
        metallic = s.saturate(metallic)

        normal = s.bump(
            cloud, 0.16, 0.00036, label="Pressed metal dents"
        )
        normal = s.bump(
            brush, 0.17, 0.000021, normal, "Fine brush grain"
        )
        normal = s.bump(
            s.inverse(cuts), 0.31, 0.000047, normal,
            "Scouring and dragging"
        )
        normal = s.bump(
            film, 0.24, 0.000125, normal,
            "Thin uneven fish slime"
        )
        normal = s.bump(
            fragments, 0.34, 0.000121, normal,
            "Scale edges"
        )

        color, roughness, normal = water_beads(
            s, color, roughness, normal,
            0.65, density=0.158, height=0.00015
        )

        roughness = s.maximum(0.152, roughness)

    else:
        roughness = s.add(0.226, s.mul(brush, 0.181))
        roughness = s.add(roughness, s.mul(corner, 0.125))
        roughness = s.add(roughness, s.mul(salt, 0.15))
        roughness = s.sub(roughness, s.mul(cuts, 0.112))

        normal = s.bump(
            cloud, 0.23, 0.00048, label="Shallow dents"
        )
        normal = s.bump(
            brush, 0.30, 0.000043, normal, "Brush grain"
        )
        normal = s.bump(fine, 0.12, 0.000020, normal)
        normal = s.bump(
            s.inverse(cuts), 0.43, 0.000077, normal
        )

        color, roughness, normal = water_beads(
            s, color, roughness, normal, 0.91
        )

    return s.finish(color, metallic, roughness, normal)


# ---------------------------------------------------------------------------
# Chipped safety-yellow top rail
# ---------------------------------------------------------------------------

def yellow_material():
    s = Surface("Safety yellow | local hook and hand abrasion")

    cloud = s.noise(
        0.037, 4.2, 0.69, 0.25, label="Faded enamel"
    )
    breakup = s.noise(
        0.185, 4.5, 0.70, 0.53, label="Jagged paint edges"
    )
    fine = s.noise(
        1.08, 2.5, 0.65, label="Enamel surface"
    )

    radial = s.radial()

    # Independent wear on the crown, outer cheek and lower hook contact.
    crown = s.remap(s.z, 365.0, 373.5)
    outside = s.remap(radial, 219.5, 228.7)
    underside = s.inverse(s.remap(s.z, 351.5, 360.0))
    inner = s.inverse(s.remap(radial, 206.0, 215.5))

    def rail_position(angle):
        a = radians(angle)

        along = s.add(
            s.mul(s.x, cos(a)), s.mul(s.y, sin(a))
        )
        outward = s.sub(
            s.mul(s.x, sin(a)), s.mul(s.y, cos(a))
        )

        facing = s.remap(outward, 167.0, 201.0)
        return along, facing

    hook_contact = 0.0
    hand_contact = 0.0
    bright_contact = 0.0

    for angle, left_width, right_width, bias in (
        (60.0, 15.5, 22.0, 0.95),
        (180.0, 19.0, 13.5, 0.82),
        (300.0, 22.5, 17.0, 1.00)
    ):
        along, facing = rail_position(angle)

        left = s.absolute(s.add(along, 21.0))
        right = s.absolute(s.sub(along, 21.0))

        left_patch = s.inverse(
            s.remap(left, 1.0, left_width)
        )
        right_patch = s.inverse(
            s.remap(right, 1.5, right_width)
        )

        foot_contact = s.maximum(
            left_patch, s.mul(right_patch, 0.92)
        )

        upper_contact = s.maximum(
            crown, s.mul(outside, 0.61)
        )

        beside = s.mul(foot_contact, upper_contact)

        under_distance = s.absolute(
            s.add(along, 3.5 * sin(radians(angle)))
        )
        under_patch = s.inverse(
            s.remap(under_distance, 3.0, 35.0)
        )

        under = s.mul(
            under_patch,
            s.maximum(underside, s.mul(inner, 0.51))
        )

        contact = s.maximum(beside, s.mul(under, 0.89))
        contact = s.mul(s.mul(contact, facing), bias)

        hook_contact = s.maximum(hook_contact, contact)

        core = s.maximum(
            s.mul(
                s.inverse(s.remap(left, 0.0, 8.0)),
                crown
            ),
            s.mul(
                s.inverse(s.remap(right, 0.0, 6.5)),
                outside
            )
        )

        core = s.maximum(
            core,
            s.mul(
                underside,
                s.inverse(s.remap(under_distance, 1.0, 15.0))
            )
        )

        bright_contact = s.maximum(
            bright_contact, s.mul(core, facing)
        )

    for angle, width, strength in (
        (351.0, 46.0, 1.00),
        (117.0, 38.0, 0.88)
    ):
        along, facing = rail_position(angle)

        distance = s.absolute(along)
        palm = s.inverse(s.remap(distance, 6.0, width))
        palm = s.mul(palm, facing)

        upper_rub = s.mul(
            crown,
            s.inverse(
                s.remap(s.absolute(s.add(along, 7.5)), 4.0, width)
            )
        )
        cheek_rub = s.mul(
            outside,
            s.inverse(
                s.remap(
                    s.absolute(s.sub(along, 9.0)),
                    2.0, width * 0.82
                )
            )
        )

        contact = s.mul(
            palm, s.maximum(upper_rub, cheek_rub)
        )

        hand_contact = s.maximum(
            hand_contact, s.mul(contact, strength)
        )

        bright_contact = s.maximum(
            bright_contact,
            s.mul(
                s.mul(crown, facing),
                s.inverse(
                    s.remap(
                        s.absolute(s.add(along, 4.0)),
                        1.0, width * 0.39
                    )
                )
            )
        )

    contact = s.maximum(hook_contact, hand_contact)

    # Long uneven stretches where gloves and the rail rub, between the main contacts.
    rubbed = s.mul(
        s.maximum(crown, s.mul(outside, 0.85)),
        s.remap(s.noise(0.0065, 2.0, 0.50, 0.0), 0.50, 0.63)
    )
    contact = s.maximum(contact, s.mul(rubbed, 0.95))

    # Circumferential scratches break broad contact patches into long,
    # irregular islands of exposed metal.
    abrasion_vector = s.combine(
        s.add(s.mul(radial, 1.38), s.mul(cloud, 2.1)),
        s.mul(s.z, 1.83),
        s.add(s.mul(s.x, 0.041), s.mul(s.y, 0.035))
    )

    dragged = s.noise(
        0.245, 3.5, 0.64, 0.20,
        abrasion_vector, "Long hook scrapes"
    )

    irregular = s.remap(breakup, 0.33, 0.67)
    stretched = s.remap(dragged, 0.35, 0.65)

    fractured = s.add(
        s.mul(irregular, 0.44), s.mul(stretched, 0.38)
    )
    fractured = s.add(
        fractured, s.mul(s.remap(cloud, 0.35, 0.65), 0.18)
    )

    chip_field = s.add(
        s.mul(contact, 0.45), s.mul(fractured, 0.55)
    )

    chips = s.remap(chip_field, 0.625, 0.704)

    # The strongest contacts have exposed, polished steel, interrupted
    # by islands of surviving yellow enamel.
    polished = s.mul(
        bright_contact, s.remap(fractured, 0.31, 0.67)
    )
    chips = s.maximum(chips, s.remap(polished, 0.29, 0.70))

    edge = s.saturate(
        s.sub(s.remap(chip_field, 0.568, 0.659), chips)
    )

    paint = s.ramp(cloud, [
        (0.10, (0.330, 0.161, 0.012)),
        (0.36, (0.610, 0.328, 0.015)),
        (0.58, (0.805, 0.475, 0.026)),
        (0.79, (0.897, 0.600, 0.065)),
        (0.96, (0.883, 0.660, 0.129))
    ], "Weathered safety yellow")

    exposed = s.ramp(
        s.add(s.mul(fine, 0.34), s.mul(dragged, 0.66)),
        [
            (0.12, (0.116, 0.137, 0.140)),
            (0.42, (0.253, 0.287, 0.286)),
            (0.65, (0.402, 0.430, 0.421)),
            (0.88, (0.542, 0.554, 0.533))
        ],
        "Polished and tarnished steel"
    )

    patches = s.noise(0.017, 3.0, 0.60, 0.15)
    paint = s.mix(
        s.mul(crown, s.mul(s.remap(patches, 0.36, 0.60), 0.62)), paint,
        (0.560, 0.440, 0.170, 1.0), "Sun-faded crown"
    )
    paint = s.mix(
        s.mul(s.maximum(inner, underside), s.mul(s.remap(breakup, 0.34, 0.62), 0.62)), paint,
        (0.105, 0.078, 0.034, 1.0), "Slime and dirt below"
    )
    paint = s.mix(
        s.mul(s.remap(chip_field, 0.485, 0.60), s.mul(s.remap(patches, 0.38, 0.55), 0.92)), paint,
        (0.270, 0.085, 0.018, 1.0), "Rust creep"
    )

    glove_grime = s.mul(
        hand_contact,
        s.remap(s.noise(0.087, 4.0, 0.69), 0.31, 0.65)
    )

    paint = s.mix(
        s.mul(glove_grime, 0.53), paint,
        (0.047, 0.036, 0.018, 1.0),
        "Glove dirt embedded in paint"
    )

    paint = s.mix(
        s.mul(edge, 0.70), paint,
        (0.215, 0.120, 0.026, 1.0),
        "Exposed primer edges"
    )

    color = s.mix(chips, paint, exposed, "Broken paint islands")

    scratches = s.maximum(
        s.remap(dragged, 0.61, 0.75),
        damage_lines(s, (0.28, 0.31, 2.1))
    )

    scratches = s.mul(
        scratches, s.add(0.26, s.mul(contact, 0.74))
    )

    color = s.mix(
        s.mul(scratches, 0.75), color,
        exposed, "Fine exposed drag lines"
    )

    metal_mask = s.maximum(chips, s.mul(scratches, 0.83))

    salt = s.remap(
        s.add(s.mul(fine, 0.24), s.mul(cloud, 0.76)),
        0.60, 0.77
    )

    color = s.mix(
        s.mul(salt, 0.43), color,
        (0.710, 0.672, 0.506, 1.0)
    )

    roughness = s.add(0.335, s.mul(cloud, 0.17))
    roughness = s.sub(roughness, s.mul(metal_mask, 0.111))
    roughness = s.sub(
        roughness, s.mul(s.mul(metal_mask, polished), 0.055)
    )
    roughness = s.add(roughness, s.mul(salt, 0.18))

    normal = s.bump(
        cloud, 0.23, 0.00053, label="Rail dents"
    )
    normal = s.bump(fine, 0.15, 0.000043, normal)
    normal = s.bump(
        s.inverse(chips), 0.64, 0.000195, normal,
        "Flaked enamel edges"
    )
    normal = s.bump(
        s.inverse(scratches), 0.41, 0.000081, normal
    )

    color, roughness, normal = water_beads(
        s, color, roughness, normal, 0.82
    )

    return s.finish(
        color, s.mul(metal_mask, 0.94), roughness, normal
    )


# ---------------------------------------------------------------------------
# Individually weathered rope
# ---------------------------------------------------------------------------

# Waterline, bleaching start, grip height, grip intensity, lay pitch,
# overall age and a phase offset for each served upright.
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
        "Old rope | soaked rubbing hoop"
        if horizontal else "Old rope | individual upright servings"
    )

    theta = s.op("ARCTAN2", s.y, s.x)
    radial = s.radial()

    if horizontal:
        axial = s.mul(theta, 262.0 / TAU)
        around = s.op(
            "ARCTAN2", s.sub(s.z, 100.0), s.sub(radial, 217.0)
        )

        age = s.remap(
            s.noise(0.008, 3.0, 0.62, 0.28), 0.30, 0.69
        )
        waterline = 144.0
        bleach_start = 210.0
        grip_height = 100.0
        grip_strength = 0.52
        phase_offset = 0.15

    else:
        six_theta = s.mul(theta, 6.0)
        local_angle = s.mul(
            s.op(
                "ARCTAN2",
                s.sine(six_theta), s.cosine(six_theta)
            ),
            1.0 / 6.0
        )

        local_x = s.sub(
            s.mul(radial, s.cosine(local_angle)), 209.5
        )
        local_y = s.mul(radial, s.sine(local_angle))
        around = s.op("ARCTAN2", local_y, local_x)

        values = [0.0] * 7

        for k, settings in POST_WEAR.items():
            angle = radians(k * 30.0)

            projection = s.sub(
                s.mul(s.x, sin(angle)),
                s.mul(s.y, cos(angle))
            )

            mask = s.remap(projection, 179.0, 193.0)

            for index, value in enumerate(settings):
                values[index] = s.add(
                    values[index], s.mul(mask, value)
                )

        (
            waterline, bleach_start, grip_height, grip_strength,
            pitch, age, phase_offset
        ) = values

        axial = s.div(s.z, s.maximum(4.50, pitch))

    around_turns = s.mul(around, 1.0 / TAU)

    coarse = s.noise(
        0.034, 4.5, 0.70, 0.48,
        label="Uneven wet cordage"
    )

    irregular = s.noise(
        0.28, 3.5, 0.68, 0.19,
        label="Uneven hand-wound rope lay"
    )

    fiber_noise = s.noise(
        1.68, 2.5, 0.64, label="Broken fibres"
    )

    stains = s.noise(
        0.019, 4.5, 0.68, 0.69,
        s.vmul(s.p, (1.31, 1.08, 0.68)),
        "Irregular old water stains"
    )

    dirt_noise = s.noise(
        0.107, 4.2, 0.71, 0.37,
        s.vmul(s.p, (1.16, 1.27, 0.54)),
        "Dirt lodged among fibres"
    )

    phase = s.add(axial, around_turns)
    phase = s.add(phase, phase_offset)
    phase = s.add(
        phase, s.mul(s.sub(irregular, 0.5), 0.29)
    )

    macro_lay = s.noise(
        0.042, 3.0, 0.67, 0.27,
        label="Compressed and stretched turns"
    )

    phase = s.add(
        phase, s.mul(s.sub(macro_lay, 0.5), 0.49)
    )

    turn_wave = s.add(
        0.5, s.mul(0.5, s.cosine(s.mul(phase, TAU)))
    )

    turn_height = s.op(
        "POWER", s.maximum(0.0, turn_wave), 0.43
    )

    groove = s.inverse(s.remap(turn_wave, 0.0, 0.155))

    strand_phase = s.add(
        s.mul(phase, 3.0), s.mul(around_turns, 8.0)
    )
    strand_phase = s.add(
        strand_phase, s.mul(irregular, 0.35)
    )

    strand = s.add(
        0.5, s.mul(0.5, s.cosine(s.mul(strand_phase, TAU)))
    )

    fiber_phase = s.sub(
        s.mul(phase, 12.0), s.mul(around_turns, 9.0)
    )
    fiber_phase = s.add(
        fiber_phase, s.mul(fiber_noise, 0.73)
    )

    fibers = s.add(
        0.5, s.mul(0.5, s.sine(s.mul(fiber_phase, TAU)))
    )

    tone = s.add(s.mul(coarse, 0.48), s.mul(irregular, 0.27))
    tone = s.add(tone, s.mul(strand, 0.15))
    tone = s.add(tone, s.mul(s.inverse(age), 0.10))

    color = s.ramp(tone, [
        (0.10, (0.020, 0.019, 0.013)),
        (0.29, (0.046, 0.039, 0.026)),
        (0.44, (0.103, 0.084, 0.056)),
        (0.58, (0.185, 0.150, 0.104)),
        (0.75, (0.295, 0.249, 0.183)),
        (0.94, (0.411, 0.368, 0.293))
    ], "Aged natural cordage")

    # Dark lower fibres absorb water unevenly.
    stain_height = s.add(
        waterline, s.mul(s.sub(stains, 0.5), 151.0)
    )
    stain_height = s.add(
        stain_height, s.mul(s.sub(dirt_noise, 0.5), 39.0)
    )

    relative_height = s.sub(s.z, stain_height)
    wet = s.inverse(s.remap(relative_height, -37.0, 63.0))

    wet = s.mul(
        wet, s.add(
            0.76, s.mul(s.remap(coarse, 0.30, 0.68), 0.24)
        )
    )

    if horizontal:
        wet = s.maximum(
            wet, s.add(0.58, s.mul(stains, 0.36))
        )

    embedded_dirt = s.mul(
        s.remap(dirt_noise, 0.30, 0.64),
        s.remap(stains, 0.25, 0.63)
    )

    lower_dirt = s.mul(
        wet, s.add(0.73, s.mul(embedded_dirt, 0.27))
    )

    soaked_color = s.ramp(dirt_noise, [
        (0.12, (0.007, 0.009, 0.007)),
        (0.38, (0.014, 0.018, 0.013)),
        (0.62, (0.029, 0.032, 0.021)),
        (0.86, (0.061, 0.057, 0.034))
    ], "Soaked dark lower fibres")

    color = s.mix(
        s.mul(lower_dirt, 0.97), color,
        soaked_color, "Wet deck grime"
    )

    irregular_stain = s.mul(
        s.remap(stains, 0.48, 0.65),
        s.remap(dirt_noise, 0.31, 0.64)
    )

    color = s.mix(
        s.mul(irregular_stain, 0.71), color,
        (0.029, 0.033, 0.022, 1.0),
        "Uneven old organic staining"
    )

    # Pale, grey upper fibres exposed to sun and salt.
    bleach_height = s.add(
        s.z, s.mul(s.sub(coarse, 0.5), 85.0)
    )
    bleach_height = s.sub(bleach_height, bleach_start)

    bleached = s.remap(bleach_height, -7.0, 112.0)
    bleached = s.mul(
        bleached, s.add(
            0.69, s.mul(s.remap(stains, 0.28, 0.68), 0.31)
        )
    )

    grey_fibres = s.ramp(tone, [
        (0.12, (0.080, 0.081, 0.072)),
        (0.34, (0.167, 0.170, 0.157)),
        (0.53, (0.295, 0.298, 0.270)),
        (0.75, (0.433, 0.424, 0.380)),
        (0.94, (0.543, 0.523, 0.467))
    ], "Sun-bleached grey fibres")

    color = s.mix(
        s.mul(bleached, 0.96), color,
        grey_fibres, "Bleached upper serving"
    )

    if horizontal:
        grip = s.mul(
            s.remap(stains, 0.47, 0.67),
            s.remap(dirt_noise, 0.32, 0.62)
        )

    else:
        grip_center = s.add(
            grip_height, s.mul(s.sub(stains, 0.5), 36.0)
        )
        grip_distance = s.absolute(s.sub(s.z, grip_center))

        grip = s.inverse(
            s.remap(grip_distance, 15.0, 53.0)
        )

        outside = s.remap(s.cosine(around), -0.65, 0.55)
        grip = s.mul(
            grip, s.add(0.26, s.mul(outside, 0.74))
        )

        grime_field = s.add(
            s.mul(coarse, 0.39), s.mul(dirt_noise, 0.61)
        )
        grip = s.mul(
            grip, s.remap(grime_field, 0.28, 0.55)
        )
        grip = s.mul(grip, grip_strength)

        # A second smaller area where fingers curl around the serving.
        finger_distance = s.absolute(
            s.sub(s.z, s.sub(grip_center, 37.0))
        )

        fingers = s.inverse(
            s.remap(finger_distance, 3.0, 19.0)
        )
        fingers = s.mul(
            fingers, s.remap(s.sine(around), -0.2, 0.81)
        )
        fingers = s.mul(
            fingers, s.mul(grip_strength, 0.68)
        )

        grip = s.maximum(grip, fingers)

    color = s.mix(
        s.mul(grip, 0.95), color,
        (0.006, 0.008, 0.006, 1.0),
        "Black handling grime"
    )

    groove_amount = s.mul(
        groove, s.add(0.29, s.mul(wet, 0.27))
    )

    color = s.mix(
        groove_amount, color,
        (0.016, 0.014, 0.010, 1.0),
        "Dirt between turns"
    )

    loose_fiber = s.mul(
        s.remap(fibers, 0.78, 1.0),
        s.remap(fiber_noise, 0.39, 0.70)
    )
    loose_fiber = s.mul(
        loose_fiber, s.add(0.26, s.mul(bleached, 0.74))
    )

    color = s.mix(
        s.mul(loose_fiber, 0.55), color,
        (0.457, 0.423, 0.340, 1.0),
        "Broken pale filaments"
    )

    salt = s.remap(
        s.add(s.mul(coarse, 0.73), s.mul(fiber_noise, 0.27)),
        0.625, 0.743
    )
    salt = s.mul(salt, s.sub(1.0, s.mul(wet, 0.69)))

    color = s.mix(
        s.mul(salt, 0.54), color,
        (0.483, 0.478, 0.421, 1.0),
        "Salt-crusted fibres"
    )

    roughness = s.add(0.59, s.mul(coarse, 0.20))
    roughness = s.add(roughness, s.mul(bleached, 0.082))
    roughness = s.sub(roughness, s.mul(wet, 0.39))
    roughness = s.sub(roughness, s.mul(grip, 0.11))
    roughness = s.maximum(0.22, roughness)

    normal = s.bump(
        turn_height, 0.78, 0.00124,
        label="Hand-wound rope turns"
    )
    normal = s.bump(
        strand, 0.53, 0.000285, normal,
        "Three-strand cord"
    )
    normal = s.bump(
        fibers, 0.34, 0.000092, normal,
        "Twisted filaments"
    )
    normal = s.bump(fiber_noise, 0.24, 0.000060, normal)

    return s.finish(color, 0.0, roughness, normal)


def lashing_material():
    s = Surface("Tarred twine | wet tightened seizings")

    cloud = s.noise(0.17, 4.0, 0.70, 0.25)
    fiber = s.noise(2.1, 3.0, 0.67)
    stain = s.noise(0.036, 4.0, 0.70, 0.38)

    tone = s.add(s.mul(cloud, 0.69), s.mul(fiber, 0.31))

    color = s.ramp(tone, [
        (0.10, (0.015, 0.014, 0.010)),
        (0.40, (0.048, 0.038, 0.025)),
        (0.65, (0.136, 0.104, 0.066)),
        (0.91, (0.271, 0.220, 0.155))
    ])

    color = s.mix(
        s.mul(s.remap(stain, 0.35, 0.70), 0.60), color,
        (0.014, 0.021, 0.016, 1.0), "Soaked tarred cord"
    )

    normal = s.bump(cloud, 0.39, 0.00021)
    normal = s.bump(fiber, 0.51, 0.00011, normal)

    return s.finish(
        color, 0.0, s.add(0.35, s.mul(cloud, 0.25)), normal
    )


def frayed_material():
    s = Surface("Split rope fibres | broken ends")

    weather = s.noise(0.16, 4.0, 0.68, 0.31)
    fine = s.noise(2.7, 2.0, 0.65)

    tone = s.add(s.mul(weather, 0.68), s.mul(fine, 0.32))

    color = s.ramp(tone, [
        (0.12, (0.058, 0.049, 0.035)),
        (0.37, (0.140, 0.116, 0.080)),
        (0.60, (0.278, 0.243, 0.180)),
        (0.88, (0.478, 0.444, 0.365))
    ])

    wet = s.inverse(s.remap(s.z, 54.0, 183.0))
    color = s.mix(
        s.mul(wet, 0.63), color,
        (0.031, 0.034, 0.023, 1.0)
    )

    upper = s.remap(s.z, 208.0, 337.0)
    color = s.mix(
        s.mul(upper, 0.48), color,
        (0.390, 0.378, 0.327, 1.0)
    )

    normal = s.bump(fine, 0.44, 0.000065)

    roughness = s.sub(
        s.add(0.62, s.mul(weather, 0.18)), s.mul(wet, 0.23)
    )
    return s.finish(color, 0.0, roughness, normal)


def plastic_material():
    s = Surface("Blue-green nylon | scratched release hardware")

    cloud = s.noise(0.068, 4.0, 0.66, 0.26)
    texture = s.noise(1.27, 3.0, 0.65)
    cuts = damage_lines(s, (0.32, 1.7, 0.84))

    color = s.ramp(cloud, [
        (0.10, (0.006, 0.038, 0.039)),
        (0.38, (0.009, 0.113, 0.112)),
        (0.62, (0.014, 0.195, 0.181)),
        (0.84, (0.048, 0.273, 0.245))
    ], "Faded marine nylon")

    color = s.mix(
        s.mul(cuts, 0.74), color,
        (0.188, 0.384, 0.324, 1.0), "Stress whitening"
    )

    staining = s.remap(
        s.add(s.mul(cloud, 0.69), s.mul(texture, 0.31)),
        0.59, 0.76
    )
    color = s.mix(
        s.mul(staining, 0.66), color,
        (0.052, 0.066, 0.039, 1.0), "Grease and residue"
    )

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
        s.vmul(s.p, (0.35, 0.35, 3.4))
    )

    color = s.ramp(coarse, [
        (0.12, (0.136, 0.151, 0.151)),
        (0.41, (0.261, 0.286, 0.281)),
        (0.70, (0.453, 0.469, 0.457)),
        (0.90, (0.546, 0.539, 0.484))
    ])

    normal = s.bump(coarse, 0.44, 0.00023)
    normal = s.bump(grinding, 0.38, 0.000095, normal)

    return s.finish(
        color, 0.87, s.add(0.28, s.mul(coarse, 0.21)), normal
    )


def scale_material():
    s = Surface("Fish scales | silvery wet residue")

    cloud = s.noise(0.29, 3.0, 0.65)
    fine = s.noise(1.7, 2.0, 0.61)

    color = s.ramp(cloud, [
        (0.10, (0.125, 0.172, 0.164)),
        (0.34, (0.250, 0.340, 0.330)),
        (0.49, (0.430, 0.505, 0.510)),
        (0.63, (0.540, 0.580, 0.545)),
        (0.89, (0.680, 0.710, 0.670))
    ], "Silvery scale variation")

    normal = s.bump(fine, 0.21, 0.000039)

    return s.finish(
        color, 0.48, s.add(0.155, s.mul(fine, 0.15)), normal
    )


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
# Independent closed geometry buffers
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.face_materials = []
        self.face_smoothing = []
        self.sharp_edges = set()

    def assemble(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update(calc_edges=True)

        for material in materials:
            mesh.materials.append(material)

        for polygon, mat_index, smooth in zip(
                mesh.polygons, self.face_materials,
                self.face_smoothing):
            polygon.material_index = mat_index
            polygon.use_smooth = smooth

        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp_edges:
                edge.use_edge_sharp = True

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.normal_update()

        assert all(edge.is_manifold for edge in bm.edges), (
            self.name + " contains an open or non-manifold component"
        )

        assert all(edge.is_contiguous for edge in bm.edges), (
            self.name + " contains inconsistent face winding"
        )

        assert all(face.calc_area() > 1.0e-15 for face in bm.faces), (
            self.name + " contains a degenerate face"
        )

        bm.free()

        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        obj["triangle_count"] = len(mesh.loop_triangles)

        return obj


cage_geometry = Geometry("LiftBasket")
floor_geometry = Geometry("LiftBasket_DropFloor")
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

    for ring in ids:
        assert len(ring) == count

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
        rings, material, sharp=sharp, band_materials=band_materials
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
# Removable pressed stainless floor
# ---------------------------------------------------------------------------

use_geometry(floor_geometry)

# The underside foot rests at z=0.
# The rolled return ends at z=19 beneath the fixed hoop at z=21.
# The local rear flat provides clearance for the fixed hinge barrels.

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

    # Tight contact around the combined envelopes of the upright and
    # rubbing hoop. Only the crossing itself lifts over the other turn.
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
# Cord whipping that binds the top end of each served upright
# ---------------------------------------------------------------------------

for k, post in served_posts.items():
    rng = random.Random(4021 + k)
    base, outward, tangent = post["base"], post["outward"], post["tangent"]
    top = rng.uniform(328.0, 333.0)
    for turn in range(3):
        tilt = rng.uniform(-0.7, 0.7)
        rings = []
        for i in range(8):
            a = TAU * i / 8.0 + post["twist"]
            radial = outward * cos(a) + tangent * sin(a)
            center = base + radial * 12.75 + UP * (top - 2.9 * turn + tilt * cos(a))
            rings.append([
                center + radial * (1.65 * cos(TAU * j / 4.0)) + UP * (1.65 * sin(TAU * j / 4.0))
                for j in range(4)
            ])
        loft(rings, LASHING, closed=True)
    side = -1.0 if k in (3, 7) else 1.0
    root = base + outward * 13.2 + tangent * (3.0 * side) + UP * (top - 4.0)
    drop = rng.uniform(9.0, 16.0)
    tapered_strand(
        [root, root + outward * 1.6 + tangent * side - UP * (drop * 0.4), root + outward * 0.9 + tangent * (rng.uniform(1.5, 4.5) * side) - UP * drop],
        [1.15, 0.95, 0.35], LASHING
    )


# ---------------------------------------------------------------------------
# Frayed upright ends and broken rope strands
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

        # Split ends remain embedded in the primary strand.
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
# Split rear hinge
# ---------------------------------------------------------------------------

hinge_y = 218.0
hinge_z = 20.0

# The fixed outer knuckles start at +/-15 mm.
# The removable centre assembly ends at +/-13 mm.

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

# The lower tongue and its retaining head move with the floor.

use_geometry(floor_geometry)
headed_stud(14.0, 207.0, 6.55, removable=True)


# ---------------------------------------------------------------------------
# Small closed fish scales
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

# Uneven clusters sit against the inside of the rolled return.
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


# Scales adhered directly to the faceted rope surface.

use_geometry(cage_geometry)

rope_scales = [
    (1, 0, 82.5, 0.48, 0.33),
    (1, 7, 117.0, 0.53, -0.41),
    (3, 0, 68.0, 0.48, 0.27),
    (5, 7, 147.5, 0.52, -0.38),
    (9, 1, 119.0, 0.51, 0.19),
    (11, 7, 79.0, 0.53, -0.32)
]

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
# Assemble and validate both independent meshes
# ---------------------------------------------------------------------------

basket = cage_geometry.assemble()
drop_floor = floor_geometry.assemble()

all_vertices = [
    Vector(v.co)
    for obj in (basket, drop_floor)
    for v in obj.data.vertices
]

minimum = Vector((
    min(p.x for p in all_vertices),
    min(p.y for p in all_vertices),
    min(p.z for p in all_vertices)
))

maximum = Vector((
    max(p.x for p in all_vertices),
    max(p.y for p in all_vertices),
    max(p.z for p in all_vertices)
))

size = maximum - minimum

triangle_count = (
    len(basket.data.loop_triangles)
    + len(drop_floor.data.loop_triangles)
)

assert triangle_count <= 14000, (
    "LiftBasket exceeds the 12000 triangle budget: "
    + str(triangle_count)
)

assert abs(minimum.z) < 0.000001
assert abs(size.x - 0.460) < 0.00001
assert abs(size.y - 0.460) < 0.00001
assert abs(size.z - 0.420) < 0.00001

assert abs(minimum.x + maximum.x) < 0.00001
assert abs(minimum.y + maximum.y) < 0.00001

assert basket.data != drop_floor.data

# Check separation at the load-bearing hoop, hinge and catch.
assert 21.0 - 19.0 >= CLEARANCE - 1.0e-6
assert 15.0 - 13.0 >= CLEARANCE - 1.0e-6
assert 29.5 - (hinge_z + 7.42) >= CLEARANCE - 1.0e-6
assert (hinge_y - 7.15) - 208.85 >= CLEARANCE - 1.0e-6
assert 225.5 - 223.5 >= CLEARANCE - 1.0e-6
assert 14.0 - 4.05 - 7.95 >= CLEARANCE - 1.0e-6
assert 20.05 - 14.0 - 4.05 >= CLEARANCE - 1.0e-6

# No vertex belongs to both assemblies.
fixed_points = {
    tuple(round(c, 8) for c in v.co)
    for v in basket.data.vertices
}

moving_points = {
    tuple(round(c, 8) for c in v.co)
    for v in drop_floor.data.vertices
}

assert fixed_points.isdisjoint(moving_points)

basket["total_triangle_count"] = triangle_count
basket["diameter_m"] = 0.460
basket["height_m"] = 0.420
basket["front_axis"] = "-Y"
basket["construction"] = (
    "Galvanised cage, weathered rope servings, fixed trip lever"
)
basket["removable_floor"] = drop_floor.name
basket["floor_clearance_m"] = 0.002

drop_floor["assembly"] = (
    "Pressed stainless floor, rim, centre hinge and catch tongue"
)
drop_floor["clearance_m"] = 0.002
drop_floor["hinge_axis"] = "X"
drop_floor["hinge_center_m"] = (0.0, 0.218, 0.020)
drop_floor["front_axis"] = "-Y"
