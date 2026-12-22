import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(41729)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

materials = []


# ---------------------------------------------------------------------------
# Bake-compatible procedural material utilities
# ---------------------------------------------------------------------------

class Field:
    def __init__(self, surface, socket):
        self.s = surface
        self.socket = socket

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
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.columns = {}

        out = self.node("ShaderNodeOutputMaterial", 25)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 24)
        self.links.new(self.bsdf.outputs["BSDF"], out.inputs["Surface"])

        geo = self.node("ShaderNodeNewGeometry", 0)
        self.p = geo.outputs["Position"]
        self.x, self.y, self.z = self.split(self.p)

    def node(self, kind, column=5):
        n = self.nodes.new(kind)
        row = self.columns.get(column, 0)
        n.location = (column * 230, -row * 220)
        self.columns[column] = row + 1
        return n

    def put(self, socket, value):
        if isinstance(value, Field):
            self.links.new(value.socket, socket)
        elif hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attribute(self, name):
        n = self.node("ShaderNodeAttribute", 0)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Vector"]

    def split(self, p):
        n = self.node("ShaderNodeSeparateXYZ", 2)
        self.put(n.inputs[0], p)
        return tuple(Field(self, n.outputs[i]) for i in range(3))

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ", 4)
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def math(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", 9)
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return Field(self, n.outputs[0])

    def sat(self, a):
        return self.math("MULTIPLY", a, 1.0, True)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def max_all(self, values):
        values = list(values)
        while len(values) > 1:
            next_values = []
            for i in range(0, len(values), 2):
                if i + 1 < len(values):
                    next_values.append(self.maximum(values[i], values[i + 1]))
                else:
                    next_values.append(values[i])
            values = next_values
        return values[0]

    def sqrt(self, a):
        return self.math("SQRT", a)

    def sine(self, a):
        return self.math("SINE", a)

    def smooth(self, value, low, high):
        n = self.node("ShaderNodeMapRange", 10)
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        self.put(n.inputs["Value"], value)
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return Field(self, n.outputs["Result"])

    def band(self, value, center, inner, outer):
        return 1.0 - self.smooth(abs(value - center), inner, outer)

    def ellipse(self, x, y, cx, cy, rx, ry):
        dx = (x - cx) / rx
        dy = (y - cy) / ry
        return dx * dx + dy * dy

    def distance(self, x, y, cx, cy):
        dx = x - cx
        dy = y - cy
        return self.sqrt(dx * dx + dy * dy)

    def vec(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", 3)
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if op in {'DOT_PRODUCT', 'DISTANCE', 'LENGTH'}:
            return Field(self, n.outputs["Value"])
        return n.outputs["Vector"]

    def scaled(self, factors, p=None):
        return self.vec("MULTIPLY", self.p if p is None else p, factors)

    def offset(self, vector, p=None):
        return self.vec("ADD", self.p if p is None else p, vector)

    def dot(self, vector, p=None):
        return self.vec("DOT_PRODUCT", self.p if p is None else p, vector)

    def rotate(self, angle, p=None):
        n = self.node("ShaderNodeVectorRotate", 3)
        n.rotation_type = 'AXIS_ANGLE'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
        n.inputs["Angle"].default_value = angle
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.6,
              distortion=0.0, p=None):
        n = self.node("ShaderNodeTexNoise", 5)
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return Field(self, n.outputs["Fac"])

    def cells(self, scale, p=None, dimensions='3D'):
        n = self.node("ShaderNodeTexVoronoi", 5)
        n.voronoi_dimensions = dimensions
        n.feature = 'F1'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0
        return Field(self, n.outputs["Distance"]), self.split(n.outputs["Color"])

    def random_triplet(self, seed):
        n = self.node("ShaderNodeTexWhiteNoise", 6)
        n.noise_dimensions = '1D'
        self.put(n.inputs["W"], seed)
        return self.split(n.outputs["Color"])

    def mix(self, factor, a, b, col=17):
        n = self.node("ShaderNodeMix", col)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], factor)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def bump(self, height, distance, strength, previous=None, col=20):
        n = self.node("ShaderNodeBump", col)
        self.put(n.inputs["Height"], height)
        n.inputs["Distance"].default_value = distance
        n.inputs["Strength"].default_value = strength
        if previous is not None:
            self.put(n.inputs["Normal"], previous)
        return n.outputs["Normal"]

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)

        index = len(materials)
        materials.append(self.mat)
        return index


# ---------------------------------------------------------------------------
# Directional, weathered marine stainless steel
# ---------------------------------------------------------------------------

def stainless():
    s = Surface("316L | Worked marine stainless steel")
    x, y, z = s.x, s.y, s.z
    ax, ay = abs(x), abs(y)

    mill = s.attribute("MillSpace")
    brightness, base_rough, fabrication = s.split(
        s.attribute("SteelFinish")
    )
    rail, trough, hardware = s.split(s.attribute("FabricationRegion"))

    turned = s.smooth(-fabrication, 0.1, 0.9)
    welded = s.smooth(fabrication, 0.1, 0.9)

    broad = s.noise(4.6, 3.0, 0.55, 0.13)
    patches = s.noise(19.5, 3.6, 0.62, 0.32)
    fine = s.noise(510.0, 2.2, 0.56)
    granular = s.noise(137.0, 2.7, 0.61, 0.20)

    # Local longitudinal grain follows each tube, sheet and brace.
    drawn_fine = s.noise(
        1.0, 2.1, 0.52, 0.035,
        s.scaled((890.0, 890.0, 15.0), mill)
    )
    drawn_medium = s.noise(
        1.0, 2.3, 0.56, 0.065,
        s.scaled((178.0, 178.0, 5.7), mill)
    )
    drawn_long = s.noise(
        1.0, 2.1, 0.53, 0.035,
        s.scaled((63.0, 63.0, 3.5), mill)
    )

    lathe_fine = s.noise(
        1.0, 2.0, 0.52, 0.025,
        s.scaled((18.0, 18.0, 930.0), mill)
    )
    lathe_medium = s.noise(
        1.0, 2.2, 0.54, 0.025,
        s.scaled((8.0, 8.0, 205.0), mill)
    )

    grain = drawn_fine * (1.0 - turned) + lathe_fine * turned
    medium = drawn_medium * (1.0 - turned) + lathe_medium * turned

    grind = s.noise(235.0, 3.1, 0.64, 0.27)
    grain = grain * (1.0 - welded) + grind * welded

    # Broad hand-wiped arcs with overlapping fields of abrasive grain.
    arc_layers = []
    wipe_layers = []

    for frequency, phase_scale, shift in (
        (4.2, 171.0, (0.142, -0.201, 0.137)),
        (6.3, 132.0, (-0.311, 0.426, -0.251)),
    ):
        wp = s.offset(shift)
        radius, random_values = s.cells(frequency, wp)
        r0, r1, r2 = random_values

        irregular = s.noise(13.5, 2.4, 0.54, 0.18, wp)
        phase = radius * phase_scale + irregular * 5.2 + r1 * 2.4

        coverage = (
            s.smooth(s.noise(7.8, 3.2, 0.58, 0.26, wp), 0.37, 0.64)
            * (1.0 - s.smooth(radius, 0.43, 0.76))
            * (0.44 + r0 * 0.56)
        )

        arc_layers.append(
            s.smooth(s.sine(phase), 0.52, 0.98) * coverage
        )
        wipe_layers.append(
            (0.5 + 0.5 * s.sine(phase * 0.139 + r2 * 3.1))
            * coverage
        )

    arcs = s.max_all(arc_layers)
    wipes = s.max_all(wipe_layers)

    runs = s.noise(
        1.0, 3.4, 0.59, 0.29,
        s.scaled((83.0, 83.0, 7.2))
    )
    run_mask = s.smooth(runs, 0.50, 0.705) * s.smooth(broad, 0.36, 0.64)

    # Evaporation spots with soft central deposits and irregular rims.
    spot_layers = []
    rim_layers = []

    for frequency, radius, shift in (
        (31.0, 0.263, (0.101, -0.211, 0.417)),
        (57.0, 0.215, (-0.427, 0.331, 0.519)),
    ):
        sp = s.offset(shift)
        d, (r0, r1, r2) = s.cells(frequency, sp)
        d = d / (radius * (0.71 + 0.72 * r0))
        d = d + (granular - 0.5) * 0.24

        keep = s.smooth(r1, 0.40, 0.67) * (0.48 + r2 * 0.52)
        spot_layers.append((1.0 - s.smooth(d, 0.56, 1.095)) * keep)
        rim_layers.append(s.band(d, 0.92, 0.015, 0.24) * keep)

    spots = s.max_all(spot_layers)
    spot_rims = s.max_all(rim_layers)

    # Localised seams and contact marks.
    # Fabrication masks prevent horizontal stains crossing unrelated parts.
    deck = 1.0 - s.smooth(z, 0.027, 0.181)
    on_leg = (
        (1.0 - s.smooth(abs(ax - 0.326), 0.026, 0.041))
        * (1.0 - s.smooth(abs(ay - 0.250), 0.026, 0.041))
    )

    leg_joints = on_leg * s.max_all([
        s.band(z, 0.750, 0.0012, 0.010),
        s.band(z, 0.806, 0.0010, 0.009),
        s.band(z, 0.105, 0.0007, 0.0065),
        s.band(z, 0.080, 0.0005, 0.0050),
    ])

    inside_rail = rail * (1.0 - s.smooth(ax, 0.3733, 0.3750))
    outside_rail = rail * s.smooth(ax, 0.3732, 0.3750)

    rail_board_seam = inside_rail * s.band(z, 0.900, 0.0008, 0.012)
    rail_lower_seam = rail * s.band(z, 0.822, 0.0007, 0.006)
    rail_upper_seam = (
        rail
        * s.smooth(ax, 0.385, 0.392)
        * s.band(z, 0.982, 0.0006, 0.005)
    )

    side_bolt_dist = s.minimum(
        s.distance(ay, z, 0.250, 0.847),
        s.distance(y, z, 0.012, 0.847)
    )
    side_bolts = (
        (1.0 - s.smooth(side_bolt_dist, 0.0074, 0.0195))
        * s.smooth(ax, 0.370, 0.375)
    )
    front_bolt_dist = s.distance(ax, z, 0.350, 0.849)
    front_bolts = (
        (1.0 - s.smooth(front_bolt_dist, 0.007, 0.018))
        * s.smooth(-y, 0.375, 0.383)
    )
    bolts = s.max_all([side_bolts, front_bolts, hardware * 0.57])

    # Short downward traces beneath the fasteners.
    side_trail = (
        s.maximum(
            s.band(ay, 0.250, 0.001, 0.008),
            s.band(y, 0.012, 0.001, 0.008)
        )
        * s.smooth(z, 0.820, 0.838)
        * (1.0 - s.smooth(z, 0.840, 0.848))
        * outside_rail
    )

    # Gutter-specific masks follow the actual inclined bottom.
    drain_distance = s.distance(x, y, 0.245, -0.336)

    slope_left = s.maximum(0.19985 - x, 0.0) * (0.009 / 0.573)
    slope_right = s.maximum(x - 0.29015, 0.0) * (0.002 / 0.083)
    floor_z = 0.824 + slope_left + slope_right

    gutter_floor = (
        trough
        * (1.0 - s.smooth(abs(z - floor_z), 0.0011, 0.006))
        * s.smooth(y, -0.383, -0.379)
        * (1.0 - s.smooth(y, -0.294, -0.289))
    )

    gutter_corner = (
        trough
        * s.max_all([
            s.band(y, -0.381, 0.001, 0.013),
            s.band(y, -0.292, 0.001, 0.012),
            s.band(ax, 0.373, 0.001, 0.014)
        ])
        * (1.0 - s.smooth(z - floor_z, 0.004, 0.026))
    )

    drain_joint = (
        s.band(drain_distance, 0.0367, 0.0008, 0.0075)
        * s.band(z, 0.824, 0.0015, 0.0085)
    )

    joint = s.max_all([
        welded,
        bolts,
        leg_joints * 0.88,
        rail_board_seam * 0.91,
        rail_lower_seam * 0.72,
        rail_upper_seam * 0.55,
        drain_joint,
        gutter_corner * 0.81,
        side_trail * 0.61
    ])

    accumulation = s.max_all([
        deck * 0.83,
        joint,
        gutter_floor * 0.72,
        inside_rail * 0.20
    ])

    # Salt haze, local crusts and tea-coloured weld discolouration.
    salt_cloud = s.noise(11.7, 4.0, 0.65, 0.68)
    salt_field = 0.49 * salt_cloud + 0.34 * patches + 0.17 * fine

    haze = (
        s.smooth(salt_field, 0.405, 0.665)
        * (0.24 + accumulation * 0.64)
    )
    crust = (
        s.smooth(salt_field, 0.565, 0.695)
        * (0.17 + accumulation * 0.83)
    )
    salt = s.sat(haze * 0.65 + crust * 0.58 + run_mask * 0.145)

    tea_field = s.noise(38.0, 3.7, 0.65, 0.54)
    tea = s.sat(
        joint * (0.115 + 0.885 * s.smooth(tea_field, 0.408, 0.69))
        + run_mask * joint * 0.27
    )

    # Retained brown-grey debris concentrated in the trough fillets.
    sludge = s.noise(49.0, 4.1, 0.66, 0.64)
    sludge_fine = s.noise(261.0, 2.7, 0.63, 0.23)
    sludge_field = 0.73 * sludge + 0.27 * sludge_fine

    trapped = s.max_all([
        gutter_floor * 0.49,
        gutter_corner,
        drain_joint * 0.89
    ])
    dirt = trapped * (0.20 + 0.80 * s.smooth(sludge_field, 0.41, 0.663))

    # Irregular shallow sheet deformation without pronounced circular rims.
    dent_layers = []

    for side, cy, cz, ry, rz, angle, amount in (
        (-1, -0.175, 0.942, 0.048, 0.020, 0.29, 0.66),
        (-1,  0.208, 0.927, 0.036, 0.015, -0.34, 0.49),
        ( 1, -0.084, 0.953, 0.052, 0.022, -0.22, 0.81),
        ( 1,  0.272, 0.937, 0.030, 0.013, 0.38, 0.51),
        ( 1, -0.267, 0.920, 0.023, 0.011, 0.09, 0.37),
    ):
        dy = y - cy
        dz = z - cz
        u = (dy * cos(angle) + dz * sin(angle)) / ry
        v = (dz * cos(angle) - dy * sin(angle)) / rz

        u = u + (patches - 0.5) * 0.29
        v = v + (broad - 0.5) * 0.32 + u * u * 0.11
        d2 = u * u + v * v

        bowl = 1.0 / (1.0 + d2 * 2.65 + d2 * d2 * 1.9)
        bowl = bowl * (1.0 - s.smooth(d2, 1.4, 2.8))
        dent_layers.append(
            bowl * amount * rail * s.smooth(x * side, 0.368, 0.373)
        )

    dents = sum(dent_layers)

    tonal = (
        medium * 0.40 + grain * 0.22
        + broad * 0.20 + drawn_long * 0.18
    )

    steel_color = s.mix(
        tonal,
        (0.285, 0.319, 0.332, 1.0),
        (0.653, 0.674, 0.680, 1.0)
    )
    color = s.mix(
        brightness, (0.025, 0.034, 0.038, 1.0), steel_color
    )
    color = s.mix(
        welded * 0.27, color, (0.335, 0.319, 0.281, 1.0)
    )
    color = s.mix(
        arcs * 0.21, color, (0.648, 0.668, 0.673, 1.0)
    )
    color = s.mix(
        wipes * 0.165, color, (0.269, 0.301, 0.311, 1.0)
    )
    color = s.mix(
        run_mask * 0.154, color, (0.210, 0.247, 0.254, 1.0)
    )
    color = s.mix(
        spots * 0.185, color, (0.321, 0.346, 0.346, 1.0)
    )
    color = s.mix(
        spot_rims * 0.29, color, (0.619, 0.633, 0.596, 1.0)
    )
    color = s.mix(
        salt * 0.56, color, (0.532, 0.551, 0.533, 1.0)
    )
    color = s.mix(
        tea * 0.66, color, (0.231, 0.119, 0.048, 1.0)
    )
    color = s.mix(
        dirt * 0.83, color, (0.060, 0.069, 0.046, 1.0)
    )
    color = s.mix(
        dirt * sludge_fine * 0.41, color, (0.129, 0.081, 0.045, 1.0)
    )

    rough = (
        base_rough + grain * 0.079 + medium * 0.068
        + broad * 0.043 + arcs * 0.108 + wipes * 0.097
        + spots * 0.121 + spot_rims * 0.144
        + salt * 0.234 + tea * 0.121 + dirt * 0.207
        - run_mask * 0.061
    )

    metallic = 0.986 - salt * 0.39 - tea * 0.42 - dirt * 0.75

    normal = s.bump(1.0 - dents, 0.00115, 0.63)
    normal = s.bump(broad, 0.00025, 0.14, normal)
    normal = s.bump(drawn_long, 0.000081, 0.19, normal)
    normal = s.bump(medium, 0.000065, 0.21, normal)
    normal = s.bump(grain, 0.000029, 0.20, normal)
    normal = s.bump(1.0 - arcs, 0.000038, 0.25, normal)
    normal = s.bump(crust, 0.000087, 0.27, normal)
    normal = s.bump(spot_rims, 0.000035, 0.16, normal)
    normal = s.bump(grind * welded, 0.00027, 0.43, normal)
    normal = s.bump(dirt * sludge_fine, 0.00018, 0.36, normal)

    # A retained wet film with an asymmetric meniscus around the outlet.
    film_noise = s.noise(27.0, 3.2, 0.58, 0.43)
    drainage_radius = drain_distance + (film_noise - 0.5) * 0.036
    pool = 1.0 - s.smooth(drainage_radius, 0.041, 0.126)

    wet_floor = s.maximum(gutter_floor, drain_joint)
    film = wet_floor * pool * (0.70 + film_noise * 0.30)

    wet_track = (
        gutter_floor
        * s.band(y + (patches - 0.5) * 0.010, -0.344, 0.002, 0.022)
        * s.smooth(x, -0.258, 0.223)
    )
    film = s.maximum(film, wet_track * 0.74)

    # Individually positioned beads avoid a regular droplet distribution.
    bead_layers = []
    for bx, by, radius, ratio in (
        (0.173, -0.327, 0.0022, 0.83),
        (0.181, -0.351, 0.0015, 0.91),
        (0.194, -0.361, 0.0025, 0.81),
        (0.203, -0.331, 0.0018, 0.94),
        (0.212, -0.369, 0.0016, 0.85),
        (0.235, -0.376, 0.0020, 0.88),
        (0.279, -0.308, 0.0018, 0.95),
        (0.291, -0.327, 0.0026, 0.86),
        (0.302, -0.359, 0.0015, 0.78),
        (0.316, -0.340, 0.0021, 0.92),
    ):
        d2 = s.ellipse(x, y, bx, by, radius, radius * ratio)
        dome = s.sat(1.0 - d2)
        bead_layers.append(s.math("POWER", dome, 0.72))

    beads = s.max_all(bead_layers) * wet_floor
    wet = s.maximum(film * 0.89, s.smooth(beads, 0.012, 0.15))

    rough = rough * (1.0 - wet) + wet * 0.072
    color = s.mix(
        wet * 0.27, color, (0.121, 0.166, 0.169, 1.0), 21
    )
    metallic = metallic - wet * 0.12

    normal = s.bump(film, 0.000080, 0.30, normal, 21)
    normal = s.bump(beads, 0.00072, 0.68, normal, 22)

    return s.finish(color, s.sat(metallic), s.sat(rough), normal)


# ---------------------------------------------------------------------------
# Continuous, softly filtered knife strokes
#
# A stroke is represented by a continuous distance field. Each stroke
# has its own fixed endpoints, slope, curvature and pressure envelope.
# Broad shoulders preserve the score through texture baking and mipmaps.
# ---------------------------------------------------------------------------

def soft_line(s, distance, half_width):
    t = distance / half_width
    t2 = t * t
    return 1.0 / (1.0 + t2 * 0.88 + t2 * t2 * 0.145)


def stroke_population(s, angle, pitch, seed, span, center_spread,
                      half_min, half_max, width, strength, bias):
    ca, sa = cos(angle), sin(angle)
    u = s.dot((ca, sa, 0.0))
    v = s.dot((-sa, ca, 0.0))

    lane_coord = (v - bias) / pitch + seed
    lane = s.math("FLOOR", lane_coord)
    within = lane_coord - lane - 0.5

    r0, r1, r2 = s.random_triplet(lane + seed * 137.77)
    r3, r4, r5 = s.random_triplet(lane + seed * 93.41 + 71.9)

    center = (r0 - 0.5) * center_spread * 2.0
    half_length = half_min + r1 * (half_max - half_min)
    along = (u - center) / half_length

    offset = (r2 - 0.5) * 0.52
    slope = (r3 - 0.5) * 0.19
    bow = (r5 - 0.5) * 0.041 * along * along
    centerline = offset + slope * along + bow

    distance = abs(within - centerline) * pitch
    end_fade = 1.0 - s.smooth(abs(along), 0.76, 1.0)
    local_width = width * (0.81 + r4 * 0.41)

    profile = soft_line(s, distance, local_width)

    pressure = (
        (0.90 + 0.10 * s.sine(along * 3.3 + r5 * TAU))
        * (0.64 + r3 * 0.36)
    )

    # Fade the population at its perimeter without interrupting strokes.
    lane_position = (lane - seed + 0.5) * pitch
    envelope = 1.0 - s.smooth(abs(lane_position), span * 0.56, span)

    return profile * end_fade * pressure * envelope * strength


def individual_cut(s, x0, y0, x1, y1, width, bend, phase):
    dx, dy = x1 - x0, y1 - y0
    length = math.sqrt(dx * dx + dy * dy)
    ux, uy = dx / length, dy / length

    u = s.dot((ux, uy, 0.0)) - (x0 * ux + y0 * uy)
    v = s.dot((-uy, ux, 0.0)) - (-x0 * uy + y0 * ux)
    t = u / length

    taper = s.smooth(t, 0.0, 0.075) * (1.0 - s.smooth(t, 0.909, 1.0))
    bow = s.sine(t * PI) * bend

    # Pressure varies slowly over the complete incision.
    pressure = 0.88 + 0.12 * s.sine(t * 6.15 + phase)
    distance = abs(v - bow)
    local_width = width * (0.86 + 0.14 * pressure)

    core = soft_line(s, distance, local_width)
    shoulder = soft_line(s, distance, local_width * 1.93)
    ridge = s.maximum(shoulder - core, 0.0)

    return core * taper * pressure, ridge * taper


def cutting_board():
    s = Surface("HDPE | Heavily worked Atlantic blue-green")
    x, y, z = s.x, s.y, s.z
    ax = abs(x)

    cloud = s.noise(4.8, 3.1, 0.58, 0.19)
    work = s.noise(15.2, 3.6, 0.62, 0.31)
    grain = s.noise(720.0, 2.4, 0.55)
    micro = s.noise(1570.0, 2.0, 0.52)
    mottling = s.noise(73.0, 3.0, 0.61, 0.23)

    top = s.smooth(z, 0.8983, 0.89994)
    side = 1.0 - top

    tint = cloud * 0.59 + work * 0.41
    color = s.mix(
        tint,
        (0.008, 0.116, 0.133, 1.0),
        (0.024, 0.209, 0.204, 1.0)
    )

    # Broad, slightly asymmetric dish from years of knife work.
    wear_x = x + (cloud - 0.5) * 0.044
    wear_y = y + (work - 0.5) * 0.034
    bowl_d = s.ellipse(
        wear_x, wear_y, -0.021, -0.004, 0.319, 0.264
    )

    hollow = (1.0 - s.smooth(bowl_d, 0.018, 1.39)) * top
    main_zone = (1.0 - s.smooth(bowl_d, 0.09, 1.50)) * top

    second_d = s.ellipse(x, y, 0.117, -0.098, 0.185, 0.124)
    secondary = (1.0 - s.smooth(second_d, 0.0, 1.23)) * top

    scrub = s.noise(
        1.0, 3.1, 0.57, 0.25,
        s.scaled((8.5, 48.0, 13.0), s.rotate(-0.12))
    )
    haze = main_zone * (0.57 + scrub * 0.43)

    color = s.mix(
        haze * 0.49,
        color, (0.154, 0.365, 0.332, 1.0)
    )
    color = s.mix(
        secondary * 0.14,
        color, (0.193, 0.393, 0.356, 1.0)
    )

    # Signed distance to the rounded outline of the original slab.
    qx = ax - 0.3565
    qy = abs(y - 0.0405) - 0.3240

    ox = s.maximum(qx, 0.0)
    oy = s.maximum(qy, 0.0)
    outside = s.sqrt(ox * ox + oy * oy)
    inside = s.minimum(s.maximum(qx, qy), 0.0)
    edge_distance = 0.0145 - outside - inside

    perimeter = 1.0 - s.smooth(edge_distance, 0.002, 0.055)
    lip = 1.0 - s.smooth(edge_distance, 0.0004, 0.0080)

    corners = (
        s.smooth(ax, 0.313, 0.370)
        * s.smooth(abs(y - 0.0405), 0.278, 0.338)
    )

    # Patchy old juices and a few broad, faded pink-brown smears.
    stain_cloud = s.noise(9.1, 4.0, 0.64, 0.72)
    stain_detail = s.noise(32.0, 3.5, 0.64, 0.51)
    brown_field = stain_cloud * 0.66 + stain_detail * 0.34

    brown = (
        s.smooth(brown_field, 0.495, 0.677)
        * top * (0.37 + main_zone * 0.63)
    )

    pink_field = s.noise(
        1.0, 3.6, 0.62, 0.64,
        s.scaled((7.2, 13.7, 9.0), s.rotate(0.31))
    )
    pink = (
        s.smooth(pink_field, 0.514, 0.695)
        * top * (0.22 + main_zone * 0.78)
    )

    local_stains = []
    for cx, cy, rx, ry, weight in (
        (-0.137, -0.083, 0.117, 0.051, 0.72),
        (0.096, 0.103, 0.129, 0.060, 0.53),
        (0.182, -0.132, 0.081, 0.036, 0.69),
        (-0.207, 0.187, 0.073, 0.042, 0.44),
    ):
        d = s.ellipse(
            x + (work - 0.5) * 0.036,
            y + (stain_detail - 0.5) * 0.027,
            cx, cy, rx, ry
        )
        local_stains.append(
            (1.0 - s.smooth(d, 0.03, 1.46))
            * (0.51 + stain_detail * 0.49) * weight
        )

    local_stain = s.max_all(local_stains) * top

    residue = (
        (perimeter * 0.70 + corners * 0.30)
        * (0.36 + stain_detail * 0.64) * top
    )

    color = s.mix(
        brown * 0.31, color, (0.151, 0.075, 0.039, 1.0)
    )
    color = s.mix(
        pink * 0.23, color, (0.267, 0.106, 0.105, 1.0)
    )
    color = s.mix(
        local_stain * 0.29, color, (0.239, 0.087, 0.073, 1.0)
    )
    color = s.mix(
        residue * 0.78, color, (0.026, 0.061, 0.047, 1.0)
    )
    color = s.mix(
        residue * brown_field * 0.46,
        color, (0.113, 0.056, 0.030, 1.0)
    )

    # Hundreds of continuous incisions. Most follow the width of the
    # board, with varied shorter diagonal cuts and a few steep strokes.
    families = [
        ( 0.018, 0.0142, 11.237, 0.276, 0.179, 0.044, 0.210, 0.00112, 0.81, -0.009),
        (-0.049, 0.0181, 23.812, 0.292, 0.187, 0.053, 0.227, 0.00120, 0.84,  0.018),
        ( 0.081, 0.0134, 36.479, 0.211, 0.165, 0.035, 0.176, 0.00103, 0.76, -0.024),
        (-0.125, 0.0169, 48.349, 0.241, 0.181, 0.043, 0.205, 0.00121, 0.82,  0.007),
        ( 0.159, 0.0206, 57.914, 0.292, 0.192, 0.050, 0.241, 0.00129, 0.88,  0.025),
        (-0.198, 0.0142, 69.627, 0.203, 0.152, 0.032, 0.167, 0.00108, 0.79, -0.039),
        ( 0.243, 0.0178, 77.105, 0.256, 0.158, 0.040, 0.196, 0.00118, 0.85,  0.003),
        (-0.296, 0.0209, 85.521, 0.274, 0.185, 0.039, 0.218, 0.00126, 0.84, -0.014),
        ( 0.351, 0.0160, 96.184, 0.192, 0.136, 0.031, 0.142, 0.00106, 0.76,  0.046),
        (-0.413, 0.0241, 107.67, 0.268, 0.164, 0.049, 0.204, 0.00131, 0.87, -0.029),
        ( 0.493, 0.0217, 118.25, 0.227, 0.154, 0.031, 0.169, 0.00112, 0.82,  0.012),
        (-0.603, 0.0256, 127.49, 0.241, 0.178, 0.042, 0.175, 0.00118, 0.77, -0.008),
        ( 0.716, 0.0281, 138.85, 0.256, 0.169, 0.035, 0.182, 0.00119, 0.78, -0.025),
        (-0.849, 0.0315, 149.33, 0.233, 0.153, 0.041, 0.175, 0.00121, 0.79,  0.016),
        ( 1.037, 0.0348, 161.17, 0.218, 0.142, 0.040, 0.151, 0.00111, 0.72, -0.011),
        (-1.224, 0.0386, 176.54, 0.224, 0.158, 0.033, 0.145, 0.00115, 0.73,  0.021),
        ( 0.061, 0.0127, 183.71, 0.174, 0.142, 0.023, 0.128, 0.00100, 0.68, -0.042),
        (-0.097, 0.0133, 194.36, 0.183, 0.134, 0.026, 0.148, 0.00104, 0.73,  0.029),
    ]

    fresh_layers = []
    old_layers = []

    for i, params in enumerate(families):
        stroke = stroke_population(s, *params)
        if i in (1, 4, 6, 9, 11, 14, 17):
            old_layers.append(stroke)
        else:
            fresh_layers.append(stroke)

    density = top * (0.35 + main_zone * 0.65)
    fresh = s.max_all(fresh_layers) * density
    old = s.max_all(old_layers) * density
    scores = s.maximum(fresh, old)

    deep_strokes = [
        (-0.306, -0.087, 0.236, -0.008, 0.00192,  0.0024, 0.3),
        (-0.251,  0.107, 0.204, -0.077, 0.00173, -0.0021, 1.7),
        (-0.289,  0.031, 0.171,  0.102, 0.00163,  0.0015, 2.8),
        (-0.202, -0.162, 0.267, -0.091, 0.00196, -0.0023, 3.9),
        (-0.167,  0.161, 0.112, -0.137, 0.00159,  0.0019, 4.7),
        (-0.136, -0.087, 0.212,  0.141, 0.00172, -0.0014, 5.6),
        (-0.248,  0.194, 0.274,  0.164, 0.00157,  0.0021, 2.1),
    ]

    deep_cores = []
    shoulders = []

    for params in deep_strokes:
        core, shoulder = individual_cut(s, *params)
        deep_cores.append(core)
        shoulders.append(shoulder)

    deep = s.max_all(deep_cores) * top
    ridge = s.max_all(shoulders) * top
    all_cuts = s.maximum(scores, deep)

    color = s.mix(
        fresh * 0.43, color, (0.224, 0.416, 0.369, 1.0)
    )
    color = s.mix(
        old * 0.51, color, (0.012, 0.070, 0.060, 1.0)
    )
    color = s.mix(
        deep * 0.62, color, (0.012, 0.058, 0.049, 1.0)
    )

    absorbed = (
        s.maximum(old, deep)
        * (0.37 + s.maximum(brown_field, pink_field) * 0.63)
    )
    color = s.mix(
        absorbed * 0.47, color, (0.093, 0.043, 0.029, 1.0)
    )
    color = s.mix(
        ridge * 0.29, color, (0.220, 0.421, 0.376, 1.0)
    )

    # Horizontal machining streaks on the exposed polymer edge.
    edge_grain = s.noise(
        1.0, 2.2, 0.55, 0.055,
        s.scaled((21.0, 21.0, 670.0))
    )
    edge_color = s.mix(
        edge_grain,
        (0.008, 0.098, 0.109, 1.0),
        (0.029, 0.191, 0.186, 1.0)
    )
    color = s.mix(side, color, edge_color)

    edge_band = (
        s.maximum(lip, side)
        * s.band(z, 0.8980, 0.0005, 0.0067)
    )

    # Explicit asymmetric edge nicks. These follow the bevel and stop
    # at the exposed side, with a lighter stress-whitened shoulder.
    nick_layers = []
    nick_ridges = []

    for nx, ny, rx, ry, depth in (
        (-0.3689, -0.216, 0.0053, 0.0031, 0.86),
        (-0.3693, -0.083, 0.0044, 0.0025, 0.72),
        (-0.3690,  0.046, 0.0057, 0.0036, 0.93),
        (-0.3694,  0.173, 0.0039, 0.0024, 0.65),
        (-0.3683,  0.292, 0.0061, 0.0043, 0.89),
        ( 0.3692, -0.243, 0.0057, 0.0037, 0.91),
        ( 0.3693, -0.137, 0.0040, 0.0024, 0.63),
        ( 0.3688,  0.018, 0.0064, 0.0033, 0.92),
        ( 0.3690,  0.104, 0.0047, 0.0029, 0.80),
        ( 0.3694,  0.285, 0.0055, 0.0034, 0.83),
        (-0.318, -0.2964, 0.0041, 0.0057, 0.86),
        (-0.251, -0.2968, 0.0032, 0.0044, 0.72),
        (-0.182, -0.2960, 0.0058, 0.0068, 0.96),
        (-0.073, -0.2963, 0.0037, 0.0047, 0.81),
        ( 0.056, -0.2967, 0.0028, 0.0049, 0.68),
        ( 0.145, -0.2958, 0.0046, 0.0064, 0.91),
        ( 0.219, -0.2966, 0.0037, 0.0046, 0.72),
        ( 0.308, -0.2961, 0.0056, 0.0060, 0.91),
        (-0.241,  0.3772, 0.0031, 0.0056, 0.70),
        ( 0.165,  0.3770, 0.0048, 0.0052, 0.85),
    ):
        d2 = s.ellipse(x, y, nx, ny, rx, ry)
        nick_layers.append((1.0 - s.smooth(d2, 0.04, 1.0)) * depth)
        nick_ridges.append(s.band(d2, 1.04, 0.05, 0.62) * depth)

    nicks = s.max_all(nick_layers) * edge_band
    nick_lip = s.max_all(nick_ridges) * edge_band

    bruised = (
        corners
        * s.band(z, 0.895, 0.002, 0.017)
        * (0.31 + mottling * 0.69)
    )
    rub = edge_band * (0.30 + work * 0.70)

    color = s.mix(
        rub * 0.48, color, (0.166, 0.352, 0.302, 1.0)
    )
    color = s.mix(
        bruised * 0.65, color, (0.024, 0.082, 0.064, 1.0)
    )
    color = s.mix(
        nicks * 0.88, color, (0.010, 0.041, 0.034, 1.0)
    )
    color = s.mix(
        nick_lip * 0.58, color, (0.226, 0.423, 0.364, 1.0)
    )

    rough = (
        0.334 + grain * 0.116 + haze * 0.176
        + all_cuts * 0.137 + ridge * 0.065
        + residue * 0.083 + nicks * 0.143
        + bruised * 0.091 - pink * 0.038
    )

    # Low-frequency dish and filtered cut profiles remain continuous
    # after normal-map baking, including shallow viewing angles.
    normal = s.bump(1.0 - hollow, 0.00315, 0.95)
    normal = s.bump(1.0 - secondary, 0.00073, 0.64, normal)
    normal = s.bump(grain, 0.000066, 0.25, normal)
    normal = s.bump(micro, 0.000018, 0.14, normal)
    normal = s.bump(edge_grain * side, 0.000048, 0.23, normal)
    normal = s.bump(1.0 - scores, 0.000119, 0.43, normal)
    normal = s.bump(1.0 - deep, 0.000295, 0.56, normal)
    normal = s.bump(ridge, 0.000062, 0.29, normal)
    normal = s.bump(1.0 - nicks, 0.00135, 0.81, normal, 21)
    normal = s.bump(nick_lip, 0.00022, 0.46, normal, 21)
    normal = s.bump(1.0 - bruised, 0.00083, 0.48, normal, 22)

    damp_d = s.ellipse(x, y, 0.239, -0.291, 0.105, 0.043)
    damp = (
        (1.0 - s.smooth(damp_d, 0.04, 1.32))
        * top * s.smooth(stain_detail, 0.31, 0.63)
    )

    rough = rough - damp * 0.217
    color = s.mix(
        damp * 0.19, color, (0.006, 0.068, 0.073, 1.0), 22
    )

    return s.finish(color, 0.0, s.sat(rough), normal)


def elastomer():
    s = Surface("EPDM | Wet graphite rubber")
    coarse = s.noise(62.0, 4.0, 0.65)
    fine = s.noise(1090.0, 2.6, 0.64)

    color = s.mix(
        coarse,
        (0.004, 0.007, 0.008, 1.0),
        (0.024, 0.030, 0.029, 1.0)
    )

    deck = 1.0 - s.smooth(s.z, 0.005, 0.030)
    salt = deck * s.smooth(coarse, 0.53, 0.71)
    color = s.mix(
        salt * 0.24, color, (0.153, 0.160, 0.140, 1.0)
    )

    rough = 0.46 + fine * 0.16
    normal = s.bump(fine, 0.000070, 0.32)
    return s.finish(color, 0.0, rough, normal)


def fish_scale_material():
    s = Surface("Fish scales | Wet translucent-looking nacre")

    # Substrate-tinted centres and reflective crescent-shaped edges
    # approximate thin translucent scales in the four baked channels.
    u, v, variation = s.split(s.attribute("ScaleSpace"))
    substrate = s.attribute("ScaleBed")

    focus = u + 0.49
    compressed_v = v * 0.91
    radial = s.sqrt(focus * focus + compressed_v * compressed_v)
    outline = s.sqrt(u * u + v * v)

    rings = radial * 26.0 + variation * 4.5
    growth = s.smooth(s.sine(rings), 0.21, 0.98)

    angle = s.math("ARCTAN2", v, focus)
    spokes = (
        s.smooth(s.sine(angle * 13.0 + variation * 3.1), 0.68, 0.99)
        * s.smooth(radial, 0.34, 1.18)
    )

    rim = s.smooth(outline, 0.57, 0.96)
    leading = s.smooth(u, -0.47, 0.91)
    crescent = rim * (0.22 + leading * 0.78)

    nacre = s.mix(
        variation,
        (0.264, 0.379, 0.363, 1.0),
        (0.548, 0.584, 0.509, 1.0)
    )

    coverage = 0.19 + leading * 0.16 + rim * 0.25
    color = s.mix(coverage, substrate, nacre)
    color = s.mix(
        growth * 0.19, color, (0.538, 0.608, 0.568, 1.0)
    )
    color = s.mix(
        spokes * 0.17, color, (0.149, 0.235, 0.247, 1.0)
    )
    color = s.mix(
        crescent * 0.53, color, (0.701, 0.730, 0.660, 1.0)
    )

    rough = 0.112 + variation * 0.105 + growth * 0.049
    metallic = 0.13 + crescent * 0.29

    normal = s.bump(growth, 0.000019, 0.24)
    normal = s.bump(spokes, 0.000011, 0.20, normal)
    normal = s.bump(crescent, 0.000043, 0.36, normal)

    return s.finish(color, metallic, rough, normal)


STEEL = stainless()
BOARD = cutting_board()
RUBBER = elastomer()
SCALE = fish_scale_material()

STEEL_X = 100
STEEL_Y = 101
STEEL_Z = 102
TURNED = 103
WELD = 104
DRAIN = 105

steel_finishes = {
    STEEL_X: (0.949, 0.183, 0.0),
    STEEL_Y: (0.949, 0.183, 0.0),
    STEEL_Z: (0.982, 0.157, 0.0),
    TURNED:  (1.000, 0.119, -1.0),
    WELD:    (0.776, 0.253, 1.0),
    DRAIN:   (0.415, 0.291, 0.0),
}


# ---------------------------------------------------------------------------
# Closed solid construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_materials = []
face_regions = []
mill_space = []
scale_space = []
scale_bed = []

REGULAR = (0.0, 0.0, 0.0)
RAIL = (1.0, 0.0, 0.0)
TROUGH = (0.0, 1.0, 0.0)
FASTENER = (0.0, 0.0, 1.0)
current_region = REGULAR


def vertex(p, mill=None, scale=None, bed=None):
    p = tuple(p)
    verts.append(p)
    mill_space.append(p if mill is None else tuple(mill))
    scale_space.append(
        (0.0, 0.0, 0.0) if scale is None else tuple(scale)
    )
    scale_bed.append(
        (0.0, 0.0, 0.0) if bed is None else tuple(bed)
    )
    return len(verts) - 1


def face(indices, mat):
    indices = tuple(indices)
    if len(indices) >= 3:
        faces.append(indices)
        face_materials.append(mat)
        face_regions.append(current_region)


def bridge(a, b, mat):
    count = len(a)
    assert count == len(b)

    for i in range(count):
        j = (i + 1) % count
        face((a[i], a[j], b[j], b[i]), mat)


def skin(rings, mat, close=False, caps=True, strip_mats=None,
         cap_mats=None):
    for i in range(len(rings) - 1):
        m = mat if strip_mats is None else strip_mats[i]
        bridge(rings[i], rings[i + 1], m)

    if close:
        m = mat if strip_mats is None else strip_mats[-1]
        bridge(rings[-1], rings[0], m)
    elif caps:
        first = mat if cap_mats is None else cap_mats[0]
        last = mat if cap_mats is None else cap_mats[1]
        face(reversed(rings[0]), first)
        face(rings[-1], last)


def rounded_profile(points):
    result = []
    count = len(points)

    for i, data in enumerate(points):
        p = Vector((data[0], data[1]))

        if len(data) < 3 or data[2] <= 0.0:
            result.append((p.x, p.y))
            continue

        prev = points[(i - 1) % count]
        nxt = points[(i + 1) % count]
        a = Vector((prev[0], prev[1])) - p
        b = Vector((nxt[0], nxt[1])) - p
        la, lb = a.length, b.length
        a.normalize()
        b.normalize()

        angle = math.acos(max(-1.0, min(1.0, a.dot(b))))

        if angle < 0.0001 or PI - angle < 0.0001:
            result.append((p.x, p.y))
            continue

        run = min(
            data[2] / math.tan(angle * 0.5),
            la * 0.48,
            lb * 0.48
        )
        center = p + (a + b).normalized() * (
            run / math.cos(angle * 0.5)
        )
        start = p + a * run - center
        end = p + b * run - center

        sweep = math.atan2(
            start.x * end.y - start.y * end.x,
            start.dot(end)
        )
        steps = data[3] if len(data) > 3 else 3

        for k in range(steps + 1):
            theta = sweep * k / steps
            qx = center.x + start.x * cos(theta) - start.y * sin(theta)
            qy = center.y + start.x * sin(theta) + start.y * cos(theta)
            result.append((qx, qy))

    return result


def rect_profile(u0, u1, v0, v1, radius, steps=2):
    if radius <= 0.0:
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    return rounded_profile([
        (u0, v0, radius, steps),
        (u1, v0, radius, steps),
        (u1, v1, radius, steps),
        (u0, v1, radius, steps),
    ])


def prism(profile, start, end, axis, mat, cap_mat=None):
    def point(u, v, t):
        if axis == 'X':
            return (t, u, v)
        if axis == 'Y':
            return (u, t, v)
        return (u, v, t)

    rings = [
        [
            vertex(point(u, v, t), mill=(u, v, t))
            for u, v in profile
        ]
        for t in (start, end)
    ]
    cm = None if cap_mat is None else (cap_mat, cap_mat)
    skin(rings, mat, cap_mats=cm)


def beam_x(x0, x1, y0, y1, z0, z1, radius, mat=STEEL_X):
    prism(rect_profile(y0, y1, z0, z1, radius), x0, x1, 'X', mat)


def beam_y(y0, y1, x0, x1, z0, z1, radius, mat=STEEL_Y):
    prism(rect_profile(x0, x1, z0, z1, radius), y0, y1, 'Y', mat)


def slab(x0, x1, y0, y1, z0, z1, radius, edge, mat, corners=5):
    rings = []

    if edge > 0.0:
        sections = []
        for a in (0.0, PI * 0.25, PI * 0.5):
            sections.append((
                edge * (1.0 - sin(a)),
                z0 + edge * (1.0 - cos(a))
            ))
        for a in (PI * 0.5, PI * 0.25, 0.0):
            sections.append((
                edge * (1.0 - sin(a)),
                z1 - edge * (1.0 - cos(a))
            ))
    else:
        sections = [(0.0, z0), (0.0, z1)]

    for inset, z in sections:
        profile = rect_profile(
            x0 + inset, x1 - inset,
            y0 + inset, y1 - inset,
            max(0.0001, radius - inset), corners
        )
        rings.append([vertex((x, y, z)) for x, y in profile])

    skin(rings, mat)


def lathe(x, y, profile, segments, mat, strip_mats=None,
          cap_mats=None, phase=0.0):
    rings = []

    for radius, z in profile:
        ring = []
        for i in range(segments):
            angle = phase + TAU * i / segments
            dx = radius * cos(angle)
            dy = radius * sin(angle)
            ring.append(vertex(
                (x + dx, y + dy, z),
                mill=(x + dx, y + dy, z)
            ))
        rings.append(ring)

    skin(rings, mat, strip_mats=strip_mats, cap_mats=cap_mats)


def basis(direction):
    axis = Vector(direction).normalized()
    ref = Vector((0.0, 0.0, 1.0))

    if abs(axis.dot(ref)) > 0.91:
        ref = Vector((0.0, 1.0, 0.0))

    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def cylinder_between(p, q, radius, segments, mat):
    p, q = Vector(p), Vector(q)
    axis, u, v = basis(q - p)

    rings = []
    for center in (p, q):
        ring = []
        for i in range(segments):
            a = TAU * i / segments
            dx = radius * cos(a)
            dy = radius * sin(a)
            pos = center + u * dx + v * dy
            ring.append(vertex(
                pos, mill=(dx, dy, center.dot(axis))
            ))
        rings.append(ring)

    skin(rings, mat)


def axial_profile(origin, direction, profile, segments, mat,
                  strip_mats=None):
    origin = Vector(origin)
    axis, u, v = basis(direction)
    rings = []

    for distance, radius in profile:
        center = origin + axis * distance
        ring = []

        for i in range(segments):
            a = TAU * i / segments
            dx = radius * cos(a)
            dy = radius * sin(a)
            pos = center + u * dx + v * dy

            ring.append(vertex(
                pos,
                mill=(
                    dx + origin.dot(u),
                    dy + origin.dot(v),
                    distance + origin.dot(axis)
                )
            ))

        rings.append(ring)

    skin(rings, mat, strip_mats=strip_mats)


# ---------------------------------------------------------------------------
# Welded frame, underside pan and socket reinforcement
# ---------------------------------------------------------------------------

beam_x(
    -0.37315, 0.37315, -0.2910, 0.3830,
    0.8640, 0.8700, 0.00145
)

for side in (-1, 1):
    x0, x1 = sorted((side * 0.2870, side * 0.37315))
    beam_y(
        -0.2885, 0.3825, x0, x1,
        0.8100, 0.8665, 0.0040
    )

for yc in (-0.250, 0.250):
    beam_x(
        -0.2895, 0.2895, yc - 0.0385, yc + 0.0385,
        0.8100, 0.8660, 0.0036
    )

beam_x(
    -0.2890, 0.2890, 0.3500, 0.3810,
    0.8300, 0.8655, 0.0030
)

for sx in (-1, 1):
    for sy in (-1, 1):
        yc = sy * 0.250
        section = rounded_profile([
            (sx * 0.2980, 0.7530, 0.0030, 2),
            (sx * 0.2980, 0.8130, 0.0030, 2),
            (sx * 0.2180, 0.8130, 0.0040, 2),
        ])
        prism(section, yc - 0.0026, yc + 0.0026, 'Y', WELD)


# ---------------------------------------------------------------------------
# Replaceable cutting board and bedding
# ---------------------------------------------------------------------------

slab(
    -0.3675, 0.3675, -0.2900, 0.3755,
    0.8696, 0.8727, 0.0110, 0.0, RUBBER, 3
)

slab(
    -0.3710, 0.3710, -0.2980, 0.3790,
    0.8720, 0.9000, 0.0145, 0.0028, BOARD, 5
)

rear_section = rounded_profile([
    (0.3794, 0.8520, 0.0012, 2),
    (0.3794, 0.8984, 0.0030, 3),
    (0.3900, 0.8984, 0.0030, 3),
    (0.3900, 0.8795, 0.0010, 2),
    (0.3876, 0.8795),
    (0.3876, 0.8960, 0.0010, 2),
    (0.3818, 0.8960, 0.0010, 2),
    (0.3818, 0.8520),
])
prism(rear_section, -0.3731, 0.3731, 'X', STEEL_X)


# ---------------------------------------------------------------------------
# Folded stainless side guides and doubled safety hems
# ---------------------------------------------------------------------------

rail_section = rounded_profile([
    (0.3730, 0.8200, 0.0040, 3),
    (0.3730, 1.0000, 0.0055, 4),
    (0.3950, 1.0000, 0.0055, 4),
    (0.3950, 0.9810, 0.0019, 3),
    (0.3908, 0.9810, 0.0019, 3),
    (0.3908, 0.9870),
    (0.3928, 0.9870),
    (0.3928, 0.9978, 0.0033, 3),
    (0.3752, 0.9978, 0.0033, 3),
    (0.3752, 0.8222, 0.0020, 2),
    (0.3870, 0.8222, 0.00065, 2),
    (0.3870, 0.8200, 0.00065, 2),
])

rail_stations = [
    (-0.3890, -0.0520),
    (-0.3850, -0.0465),
    (-0.3790, -0.0420),
    (-0.3230, -0.0031),
    (-0.3170, -0.0008),
    (-0.3110, 0.0000),
    (0.3780, 0.0000),
    (0.3840, -0.0012),
    (0.3890, -0.0055),
]

for side in (-1, 1):
    current_region = RAIL
    rings = []

    for y, drop in rail_stations:
        ring = []
        for x, z in rail_section:
            new_z = z + drop if z > 0.930 else z
            ring.append(vertex(
                (side * x, y, new_z),
                mill=(side * x, new_z, y)
            ))
        rings.append(ring)

    skin(rings, STEEL_Y, cap_mats=(TURNED, TURNED))

    current_region = FASTENER

    for y in (-0.250, 0.012, 0.250):
        axial_profile(
            (side * 0.3750, y, 0.8470),
            (side, 0.0, 0.0),
            [
                (0.0000, 0.0090),
                (0.0008, 0.0090),
                (0.0012, 0.0081),
                (0.0015, 0.0068),
                (0.0029, 0.0056),
                (0.0037, 0.0035),
            ],
            10, TURNED,
            [DRAIN, TURNED, WELD, TURNED, TURNED]
        )

current_region = REGULAR


# ---------------------------------------------------------------------------
# Sloping front drain gutter with through-hole
# ---------------------------------------------------------------------------

drain_x = 0.245
drain_y = -0.336
hole_radius = 0.0260
drain_segments = 24
half_width = 0.04515

current_region = TROUGH


def gutter_vertex(x, y, z):
    return vertex((x, y, z), mill=(y, z, x))


def gutter_height(x):
    left = drain_x - half_width
    right = drain_x + half_width

    if x < left:
        return 0.8240 + 0.0090 * (left - x) / (left + 0.37315)
    if x > right:
        return 0.8240 + 0.0020 * (x - right) / (0.37315 - right)
    return 0.8240


outer_top = []
outer_bottom = []
inner_top = []
inner_bottom = []

for i in range(drain_segments):
    theta = PI * 0.25 + TAU * i / drain_segments
    cx, cy = cos(theta), sin(theta)
    outer_r = half_width / max(abs(cx), abs(cy))

    x = drain_x + cx * outer_r
    y = drain_y + cy * outer_r

    outer_top.append(gutter_vertex(x, y, 0.8240))
    outer_bottom.append(gutter_vertex(x, y, 0.8210))

    inner_top.append(gutter_vertex(
        drain_x + cx * hole_radius,
        drain_y + cy * hole_radius,
        0.8240
    ))
    inner_bottom.append(gutter_vertex(
        drain_x + cx * hole_radius,
        drain_y + cy * hole_radius,
        0.8210
    ))

bridge(outer_top, inner_top, STEEL_X)
bridge(inner_bottom, outer_bottom, STEEL_X)
bridge(inner_top, inner_bottom, DRAIN)

for i in list(range(0, 6)) + list(range(12, 18)):
    j = (i + 1) % drain_segments
    face((
        outer_top[i], outer_top[j],
        outer_bottom[j], outer_bottom[i]
    ), STEEL_X)

for indices, x_end, top_z in (
    (list(range(6, 13)), -0.37315, 0.8330),
    ([18, 19, 20, 21, 22, 23, 0], 0.37315, 0.8260),
):
    end_top = []
    end_bottom = []

    for i in indices:
        y = verts[outer_top[i]][1]
        end_top.append(gutter_vertex(x_end, y, top_z))
        end_bottom.append(gutter_vertex(x_end, y, 0.8210))

    for k in range(len(indices) - 1):
        i, j = indices[k], indices[k + 1]

        face((
            outer_top[i], end_top[k],
            end_top[k + 1], outer_top[j]
        ), STEEL_X)

        face((
            outer_bottom[i], outer_bottom[j],
            end_bottom[k + 1], end_bottom[k]
        ), STEEL_X)

        face((
            end_top[k], end_bottom[k],
            end_bottom[k + 1], end_top[k + 1]
        ), STEEL_X)

    for k in (0, len(indices) - 1):
        i = indices[k]
        face((
            outer_top[i], outer_bottom[i],
            end_bottom[k], end_top[k]
        ), STEEL_X)

beam_x(
    -0.37315, 0.37315, -0.2920, -0.2875,
    0.8205, 0.8722, 0.00135
)

gutter_front = rounded_profile([
    (-0.3810, 0.8205, 0.0018, 2),
    (-0.3810, 0.8850, 0.0038, 3),
    (-0.3900, 0.8850, 0.0038, 3),
    (-0.3900, 0.8720, 0.0010, 2),
    (-0.3875, 0.8720, 0.0009, 2),
    (-0.3875, 0.8825, 0.0012, 2),
    (-0.3835, 0.8825, 0.0012, 2),
    (-0.3835, 0.8180, 0.0020, 2),
    (-0.3695, 0.8180, 0.0008, 2),
    (-0.3695, 0.8205, 0.0008, 2),
])
prism(gutter_front, -0.37315, 0.37315, 'X', STEEL_X)

floor_stations = [
    (-0.3731, 0.8330),
    (drain_x - half_width, 0.8240),
    (drain_x + half_width, 0.8240),
    (0.3731, 0.8260),
]

for wall_y, inward in ((-0.3810, 1.0), (-0.2920, -1.0)):
    rings = []

    for x, floor_z in floor_stations:
        section = [
            (-0.00025, -0.00035),
            (0.0045, -0.00035),
            (0.0035, 0.00032),
            (0.0017, 0.00135),
            (0.00055, 0.00310),
            (-0.00025, 0.0045),
        ]
        rings.append([
            gutter_vertex(x, wall_y + inward * offset, floor_z + rise)
            for offset, rise in section
        ])

    skin(rings, WELD)

current_region = FASTENER

for x in (-0.3500, 0.3500):
    axial_profile(
        (x, -0.38325, 0.8490),
        (0.0, -1.0, 0.0),
        [
            (0.0000, 0.0085),
            (0.0008, 0.0085),
            (0.0012, 0.0077),
            (0.0015, 0.0063),
            (0.0025, 0.0052),
            (0.0031, 0.0030),
        ],
        10, TURNED,
        [DRAIN, TURNED, WELD, TURNED, TURNED]
    )

current_region = REGULAR


# ---------------------------------------------------------------------------
# Continuous hollow sanitary outlet
# ---------------------------------------------------------------------------

pipe_segments = 20
bend_radius = 0.052
bend_angle = math.radians(42.0)
bend_start_z = 0.7770
pipe_rings = []
pipe_mats = []


def pipe_ring(y, z, angle, radius, material):
    ring = []

    if angle <= 0.000001:
        longitudinal = 0.8240 - z
    else:
        bend_y = drain_y - bend_radius * (1.0 - cos(angle))
        bend_z = bend_start_z - bend_radius * sin(angle)
        extension = (
            (bend_y - y) * sin(angle) +
            (bend_z - z) * cos(angle)
        )
        longitudinal = (
            0.8240 - bend_start_z +
            bend_radius * angle + extension
        )

    for i in range(pipe_segments):
        a = TAU * i / pipe_segments
        dx = radius * cos(a)
        dy = radius * sin(a)

        ring.append(vertex(
            (
                drain_x + dx,
                y + dy * cos(angle),
                z - dy * sin(angle),
            ),
            mill=(drain_x + dx, drain_y + dy, longitudinal)
        ))

    pipe_rings.append(ring)
    pipe_mats.append(material)


def bend_center(a):
    return (
        drain_y - bend_radius * (1.0 - cos(a)),
        bend_start_z - bend_radius * sin(a),
    )


def pipe_end_ring(length, radius, material):
    y, z = bend_center(bend_angle)
    pipe_ring(
        y - length * sin(bend_angle),
        z - length * cos(bend_angle),
        bend_angle, radius, material
    )


for radius, z, mat in (
    (0.0370, 0.8239, TURNED),
    (0.0370, 0.8251, TURNED),
    (0.0347, 0.8264, TURNED),
    (0.0290, 0.8264, TURNED),
    (0.0260, 0.8250, TURNED),
    (0.0240, 0.8210, DRAIN),
):
    pipe_ring(drain_y, z, 0.0, radius, mat)

for j in range(5):
    a = bend_angle * j / 4.0
    y, z = bend_center(a)
    pipe_ring(y, z, a, 0.0240, DRAIN)

pipe_end_ring(0.0247, 0.0240, DRAIN)
pipe_end_ring(0.0260, 0.0249, TURNED)
pipe_end_ring(0.0260, 0.0263, TURNED)
pipe_end_ring(0.0248, 0.0271, TURNED)

pipe_end_ring(0.0215, 0.0271, TURNED)
pipe_end_ring(0.0198, 0.0290, TURNED)
pipe_end_ring(0.0172, 0.0290, TURNED)
pipe_end_ring(0.0153, 0.0270, STEEL_Z)

for j in reversed(range(5)):
    a = bend_angle * j / 4.0
    y, z = bend_center(a)
    pipe_ring(y, z, a, 0.0270, STEEL_Z)

for radius, z, mat in (
    (0.0270, 0.8145, WELD),
    (0.0290, 0.8175, WELD),
    (0.0325, 0.8194, WELD),
    (0.0325, 0.8209, TURNED),
    (0.0259, 0.8209, TURNED),
    (0.0259, 0.8239, TURNED),
):
    pipe_ring(drain_y, z, 0.0, radius, mat)

skin(
    pipe_rings, STEEL_Z, close=True, caps=False,
    strip_mats=pipe_mats
)

cylinder_between(
    (drain_x - 0.0250, drain_y, 0.8130),
    (drain_x + 0.0250, drain_y, 0.8130),
    0.0018, 8, TURNED
)
cylinder_between(
    (drain_x, drain_y - 0.0250, 0.8100),
    (drain_x, drain_y + 0.0250, 0.8100),
    0.0018, 8, TURNED
)


# ---------------------------------------------------------------------------
# Tubular legs, sockets, adjustable feet and locknuts
# ---------------------------------------------------------------------------

leg_x = 0.3260
leg_y = 0.2500
leg_radius = 0.0250

for sx in (-1, 1):
    for sy in (-1, 1):
        x = sx * leg_x
        y = sy * leg_y

        leg_profile = [
            (0.0245, 0.0810),
            (0.0270, 0.0830),
            (0.0270, 0.1030),
            (0.0262, 0.1050),
            (0.0250, 0.1060),
            (0.0250, 0.7450),
            (0.0260, 0.7470),
            (0.0294, 0.7490),
            (0.0310, 0.7515),
            (0.0310, 0.8030),
            (0.0322, 0.8058),
            (0.0350, 0.8080),
            (0.0360, 0.8105),
        ]
        leg_strips = [
            TURNED, TURNED, TURNED, WELD,
            STEEL_Z,
            WELD, WELD, WELD,
            STEEL_Z,
            WELD, WELD, WELD,
        ]
        lathe(
            x, y, leg_profile, 20, STEEL_Z,
            leg_strips, (TURNED, WELD)
        )

        foot_profile = [
            (0.0370, 0.0000),
            (0.0400, 0.0021),
            (0.0400, 0.0082),
            (0.0385, 0.0100),
            (0.0393, 0.0116),
            (0.0385, 0.0150),
            (0.0335, 0.0185),
            (0.0190, 0.0230),
            (0.0145, 0.0275),
            (0.0130, 0.0340),
        ]
        foot_strips = [
            RUBBER, RUBBER, RUBBER,
            TURNED, TURNED, TURNED,
            TURNED, TURNED, TURNED,
        ]
        lathe(
            x, y, foot_profile, 18, TURNED,
            foot_strips, (RUBBER, TURNED)
        )

        thread_profile = [(0.0092, 0.0310)]

        for i in range(6):
            z = 0.0340 + i * 0.00515
            thread_profile.extend([
                (0.01075, z),
                (0.00915, z + 0.0027),
            ])

        thread_profile.append((0.0093, 0.0720))
        thread_strips = [
            TURNED if i % 2 == 0 else DRAIN
            for i in range(len(thread_profile) - 1)
        ]
        lathe(
            x, y, thread_profile, 12, TURNED, thread_strips
        )

        lathe(
            x, y,
            [
                (0.0163, 0.0650),
                (0.0190, 0.0670),
                (0.0190, 0.0788),
                (0.0165, 0.0813),
            ],
            6, TURNED,
            [TURNED, STEEL_Z, TURNED],
            phase=random.uniform(0.0, PI / 3.0)
        )


# ---------------------------------------------------------------------------
# Coped stretchers and rear X brace
# ---------------------------------------------------------------------------

vertical = Vector((0.0, 0.0, 1.0))


def coped_tube(p, q, radius, host_a, host_b, mat, segments=12):
    p, q = Vector(p), Vector(q)
    direction, u, v = basis(q - p)

    def end_rings(center, inward, host):
        host_axis = Vector(host[0]).normalized()
        host_radius = host[1]
        d = inward - host_axis * inward.dot(host_axis)
        aa = d.dot(d)
        result = []

        for extra_r, extension in (
            (0.0000, -0.0026),
            (0.0027, -0.0006),
            (0.0019, 0.0016),
            (0.0000, 0.0042),
        ):
            ring = []

            for i in range(segments):
                a = TAU * i / segments
                radial = (radius + extra_r) * (
                    u * cos(a) + v * sin(a)
                )
                projected = radial - host_axis * radial.dot(host_axis)
                bb = projected.dot(d)
                cc = projected.dot(projected) - host_radius ** 2
                disc = max(0.0, bb * bb - aa * cc)
                t = (-bb + math.sqrt(disc)) / aa

                pos = center + radial + inward * (t + extension)
                ring.append(vertex(
                    pos,
                    mill=(
                        pos.dot(u),
                        pos.dot(v),
                        pos.dot(direction)
                    )
                ))

            result.append(ring)

        return result

    start = end_rings(p, direction, host_a)
    end = end_rings(q, -direction, host_b)
    rings = start + list(reversed(end))

    skin(
        rings, mat,
        strip_mats=[WELD, WELD, WELD, mat, WELD, WELD, WELD],
        cap_mats=(WELD, WELD)
    )


leg_host = (vertical, leg_radius)

for sx in (-1, 1):
    x = sx * leg_x
    coped_tube(
        (x, -leg_y, 0.2320),
        (x, leg_y, 0.2320),
        0.0175, leg_host, leg_host, STEEL_Y
    )

coped_tube(
    (-leg_x, leg_y, 0.1940),
    (leg_x, leg_y, 0.1940),
    0.0170, leg_host, leg_host, STEEL_X
)

p0 = Vector((-leg_x, leg_y, 0.2560))
p1 = Vector((leg_x, leg_y, 0.7110))
p2 = Vector((leg_x, leg_y, 0.2560))
p3 = Vector((-leg_x, leg_y, 0.7110))

cross_center = (p0 + p1) * 0.5
diagonal_host = ((p1 - p0).normalized(), 0.0175)

coped_tube(
    p0, p1, 0.0175, leg_host, leg_host, STEEL_X
)
coped_tube(
    p2, cross_center, 0.0145,
    leg_host, diagonal_host, STEEL_X
)
coped_tube(
    cross_center, p3, 0.0145,
    diagonal_host, leg_host, STEEL_X
)


# ---------------------------------------------------------------------------
# Thin, cupped fish scales
# ---------------------------------------------------------------------------

def scale_flake(x, y, length, width, angle, surface):
    count = 8
    lower = []
    upper = []

    ca, sa = cos(angle), sin(angle)
    variation = random.uniform(0.0, 1.0)
    crown = random.uniform(0.00011, 0.00022)
    thickness = random.uniform(0.000065, 0.000105)
    curl = random.uniform(0.000055, 0.000155)
    skew = random.uniform(-0.11, 0.11)

    if surface == 'BOARD':
        bed = (
            random.uniform(0.017, 0.037),
            random.uniform(0.119, 0.167),
            random.uniform(0.115, 0.158)
        )

        def support(px):
            return 0.9000
    else:
        grey = random.uniform(0.159, 0.272)
        bed = (grey * 0.91, grey * 1.02, grey * 0.985)

        def support(px):
            return gutter_height(px)

    phase = random.uniform(-0.10, 0.10)

    for i in range(count):
        a = TAU * i / count + phase
        radial_variation = random.uniform(0.95, 1.045)

        u, v = cos(a), sin(a)
        local_x = 0.5 * length * u * radial_variation
        local_y = (
            0.5 * width * v
            * (1.0 + 0.29 * u + skew * v)
            * radial_variation
        )

        px = x + ca * local_x - sa * local_y
        py = y + sa * local_x + ca * local_y

        # The exposed crescent lifts while the root stays seated.
        lift = curl * max(0.0, u) ** 2
        lift += 0.000010 * (v + 1.0)
        bottom = support(px) - 0.000020 + lift

        local = (u, v, variation)
        lower.append(vertex(
            (px, py, bottom), scale=local, bed=bed
        ))
        upper.append(vertex(
            (px, py, bottom + thickness), scale=local, bed=bed
        ))

    center_x = x - ca * length * 0.075
    center_y = y - sa * length * 0.075
    center = vertex(
        (
            center_x,
            center_y,
            support(center_x) + thickness + crown
        ),
        scale=(-0.15, 0.0, variation),
        bed=bed
    )

    face(reversed(lower), SCALE)
    bridge(lower, upper, SCALE)

    for i in range(count):
        face((upper[i], upper[(i + 1) % count], center), SCALE)


# Uneven groups beside the guides, at the gutter fillets and around
# the drain. Dimensions and placement are specified in metres.
scale_locations = [
    ('BOARD', -0.3600,  0.3410, 0.0072,  0.41),
    ('BOARD', -0.3558,  0.3492, 0.0051,  1.06),
    ('BOARD', -0.3610,  0.3558, 0.0080, -0.67),
    ('BOARD', -0.3548,  0.3290, 0.0043,  2.57),
    ('BOARD',  0.3598,  0.2135, 0.0076, -1.13),
    ('BOARD',  0.3564,  0.2226, 0.0045,  0.18),
    ('BOARD', -0.3580, -0.2650, 0.0062,  0.31),
    ('BOARD', -0.3520, -0.2727, 0.0081, -0.34),
    ('BOARD',  0.3581, -0.2760, 0.0056,  2.35),

    ('GUTTER', -0.3540, -0.3700, 0.0079,  0.26),
    ('GUTTER', -0.3455, -0.3667, 0.0053,  1.17),
    ('GUTTER', -0.3380, -0.3704, 0.0069, -0.56),
    ('GUTTER', -0.3281, -0.3635, 0.0044,  0.62),
    ('GUTTER', -0.1820, -0.3040, 0.0061,  2.21),
    ('GUTTER', -0.1730, -0.3075, 0.0042, -0.08),
    ('GUTTER',  0.0510, -0.3678, 0.0072,  0.45),
    ('GUTTER',  0.0632, -0.3705, 0.0051, -1.62),
    ('GUTTER',  0.0725, -0.3634, 0.0041,  0.15),
    ('GUTTER',  0.1735, -0.3090, 0.0062,  2.15),
    ('GUTTER',  0.1835, -0.3131, 0.0084,  0.53),
    ('GUTTER',  0.1900, -0.3060, 0.0053, -0.11),
    ('GUTTER',  0.1930, -0.3225, 0.0075,  1.25),
    ('GUTTER',  0.2004, -0.3129, 0.0043, -1.44),
    ('GUTTER',  0.2872, -0.3485, 0.0056,  2.71),
    ('GUTTER',  0.2955, -0.3544, 0.0082, -0.48),
    ('GUTTER',  0.3024, -0.3486, 0.0048,  0.46),
    ('GUTTER',  0.3070, -0.3580, 0.0065,  1.51),
    ('GUTTER',  0.3342, -0.3062, 0.0058,  0.36),
    ('GUTTER',  0.1324, -0.3411, 0.0047, -0.86),
]

for surface, x, y, length, angle in scale_locations:
    width = length * random.uniform(0.61, 0.83)

    if surface == 'GUTTER':
        clearance = math.sqrt(
            (x - drain_x) ** 2 + (y - drain_y) ** 2
        )
        assert clearance > 0.0370 + 0.53 * length

    scale_flake(x, y, length, width, angle, surface)


# ---------------------------------------------------------------------------
# Single mesh assembly and validation
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("SortingTable")
mesh.from_pydata(verts, [], faces)

for material in materials:
    mesh.materials.append(material)

for polygon, code in zip(mesh.polygons, face_materials):
    polygon.material_index = STEEL if code in steel_finishes else code

mesh.update()


def vector_attribute(name, domain, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain=domain
    )
    assert len(attribute.data) == len(values)

    flattened = []
    for value in values:
        flattened.extend((value[0], value[1], value[2]))

    attribute.data.foreach_set("vector", flattened)


vector_attribute("MillSpace", 'POINT', mill_space)
vector_attribute("ScaleSpace", 'POINT', scale_space)
vector_attribute("ScaleBed", 'POINT', scale_bed)
vector_attribute("FabricationRegion", 'FACE', face_regions)

finish_values = [
    steel_finishes.get(code, (1.0, 0.2, 0.0))
    for code in face_materials
]
vector_attribute("SteelFinish", 'FACE', finish_values)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

assert all(e.is_manifold for e in bm.edges), (
    "SortingTable contains an open boundary"
)

# Orient each disconnected closed solid independently.
remaining = set(bm.faces)

while remaining:
    seed_face = remaining.pop()
    component = [seed_face]
    stack = [seed_face]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    component.append(neighbour)
                    stack.append(neighbour)

    origin = component[0].verts[0].co.copy()
    signed_volume6 = 0.0

    for polygon in component:
        points = [v.co - origin for v in polygon.verts]
        a = points[0]

        for k in range(1, len(points) - 1):
            signed_volume6 += a.dot(
                points[k].cross(points[k + 1])
            )

    if signed_volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

sharp_angle = math.radians(49.0)

for f in bm.faces:
    f.smooth = True

for e in bm.edges:
    e.smooth = e.calc_face_angle(PI) < sharp_angle

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("SortingTable", mesh)
bpy.context.scene.collection.objects.link(obj)

weighted = obj.modifiers.new(
    "Area weighted fabrication normals", 'WEIGHTED_NORMAL'
)
weighted.mode = 'FACE_AREA_WITH_ANGLE'
weighted.weight = 45
weighted.keep_sharp = True

obj.location = (0.0, 0.0, 0.0)

mesh.calc_loop_triangles()
triangle_count = len(mesh.loop_triangles)

assert triangle_count <= 12000, (
    "SortingTable exceeds triangle budget: %d" % triangle_count
)

bounds_min = [
    min(v.co[i] for v in mesh.vertices) for i in range(3)
]
bounds_max = [
    max(v.co[i] for v in mesh.vertices) for i in range(3)
]

assert abs(bounds_min[0] + 0.395) < 0.00001
assert abs(bounds_max[0] - 0.395) < 0.00001
assert abs(bounds_min[1] + 0.390) < 0.00001
assert abs(bounds_max[1] - 0.390) < 0.00001
assert abs(bounds_min[2]) < 0.00001
assert abs(bounds_max[2] - 1.000) < 0.00001

for name in (
    "MillSpace", "SteelFinish", "FabricationRegion",
    "ScaleSpace", "ScaleBed"
):
    assert mesh.attributes.get(name) is not None

for material in mesh.materials:
    assert material is not None
    assert material.use_nodes
    assert sum(
        n.type == 'BSDF_PRINCIPLED'
        for n in material.node_tree.nodes
    ) == 1

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
