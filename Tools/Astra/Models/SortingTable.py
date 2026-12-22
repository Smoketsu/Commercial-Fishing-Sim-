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
# Procedural material utilities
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
        return self * -1.0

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

        out = self.node("ShaderNodeOutputMaterial", 27)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 26)
        self.links.new(self.bsdf.outputs["BSDF"], out.inputs["Surface"])

        geo = self.node("ShaderNodeNewGeometry", 0)
        self.p = geo.outputs["Position"]
        self.x, self.y, self.z = self.split(self.p)

    def node(self, kind, column=5):
        n = self.nodes.new(kind)
        row = self.columns.get(column, 0)
        n.location = (column * 240, -row * 215)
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
            merged = []
            for i in range(0, len(values), 2):
                if i + 1 < len(values):
                    merged.append(self.maximum(values[i], values[i + 1]))
                else:
                    merged.append(values[i])
            values = merged
        return values[0]

    def sqrt(self, a):
        return self.math("SQRT", a)

    def sine(self, a):
        return self.math("SINE", a)

    def smooth(self, value, low, high):
        n = self.node("ShaderNodeMapRange", 10)
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        self.put(n.inputs["Value"], value)
        self.put(n.inputs["From Min"], low)
        self.put(n.inputs["From Max"], high)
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

    def vec(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath", 3)
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if operation in {'DOT_PRODUCT', 'DISTANCE', 'LENGTH'}:
            return Field(self, n.outputs["Value"])
        return n.outputs["Vector"]

    def scaled(self, factors, p=None):
        return self.vec(
            "MULTIPLY", self.p if p is None else p, factors
        )

    def offset(self, vector, p=None):
        return self.vec("ADD", self.p if p is None else p, vector)

    def dot(self, vector, p=None):
        return self.vec(
            "DOT_PRODUCT", self.p if p is None else p, vector
        )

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

    def cells(self, scale, p=None):
        n = self.node("ShaderNodeTexVoronoi", 5)
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0
        return Field(self, n.outputs["Distance"]), self.split(
            n.outputs["Color"]
        )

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

    def bump(self, height, distance, strength, previous=None, col=21):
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
# Brushed marine stainless
# ---------------------------------------------------------------------------

def stainless():
    s = Surface("316L | Worked Atlantic stainless")
    x, y, z = s.x, s.y, s.z
    ax, ay = abs(x), abs(y)

    mill = s.attribute("MillSpace")
    brightness, base_rough, fabrication = s.split(
        s.attribute("SteelFinish")
    )
    rail, trough, hardware = s.split(
        s.attribute("FabricationRegion")
    )

    turned = s.smooth(-fabrication, 0.1, 0.9)
    welded = s.smooth(fabrication, 0.1, 0.9)

    broad = s.noise(4.1, 2.8, 0.53, 0.13)
    patches = s.noise(17.5, 3.4, 0.58, 0.28)
    granular = s.noise(131.0, 2.7, 0.59, 0.14)

    drain_distance = s.distance(x, y, 0.245, -0.336)
    drain_fitting = (
        (1.0 - s.smooth(drain_distance, 0.036, 0.040))
        * s.band(z, 0.824, 0.005, 0.012)
    )

    clean_trough = s.maximum(trough, drain_fitting)
    ordinary = 1.0 - clean_trough

    drawn_fine = s.noise(
        1.0, 1.8, 0.47, 0.012,
        s.scaled((710.0, 710.0, 12.0), mill)
    )
    drawn_medium = s.noise(
        1.0, 2.1, 0.49, 0.023,
        s.scaled((263.0, 263.0, 7.5), mill)
    )
    drawn_long = s.noise(
        1.0, 2.1, 0.51, 0.022,
        s.scaled((87.0, 87.0, 4.8), mill)
    )

    lathe_fine = s.noise(
        1.0, 1.8, 0.48, 0.012,
        s.scaled((8.0, 8.0, 730.0), mill)
    )
    lathe_medium = s.noise(
        1.0, 2.1, 0.51, 0.017,
        s.scaled((5.0, 5.0, 260.0), mill)
    )

    grain = drawn_fine * (1.0 - turned) + lathe_fine * turned
    medium = drawn_medium * (1.0 - turned) + lathe_medium * turned

    grind = s.noise(
        1.0, 2.7, 0.56, 0.15,
        s.scaled((235.0, 235.0, 52.0), mill)
    )
    grain = grain * (1.0 - welded) + grind * welded

    brushed = s.sat(
        0.50 + (medium - 0.5) * 1.28
        + (grain - 0.5) * 0.66
        + (drawn_long - 0.5) * 0.43
    )

    brush_lines = (
        s.smooth(medium, 0.57, 0.70)
        * (0.37 + drawn_long * 0.63)
    )

    # Short overlapping arcs from abrasive pads and cleaning cloths.
    arc_layers = []
    wipe_layers = []

    for frequency, phase_scale, shift in (
        (3.7, 175.0, (0.142, -0.201, 0.137)),
        (5.2, 137.0, (-0.311, 0.426, -0.251)),
        (7.1, 109.0, (0.387, 0.122, -0.403)),
    ):
        wp = s.offset(shift)
        radius, (r0, r1, r2) = s.cells(frequency, wp)
        irregular = s.noise(10.5, 2.0, 0.52, 0.12, wp)

        phase = radius * phase_scale + irregular * 3.4 + r1 * 5.3
        coverage = (
            s.smooth(s.noise(6.6, 2.5, 0.55, 0.21, wp), 0.38, 0.63)
            * (1.0 - s.smooth(radius, 0.35, 0.64))
            * (0.33 + r0 * 0.67)
        )

        arc_layers.append(
            s.smooth(s.sine(phase), 0.65, 0.98) * coverage
        )
        wipe_layers.append(
            (0.5 + 0.5 * s.sine(phase * 0.115 + r2 * 3.1))
            * coverage
        )

    arcs = s.max_all(arc_layers) * ordinary
    wipes = s.max_all(wipe_layers) * ordinary

    runs = s.noise(
        1.0, 3.1, 0.58, 0.20,
        s.scaled((71.0, 71.0, 5.4))
    )
    run_mask = (
        s.smooth(runs, 0.50, 0.703)
        * s.smooth(broad, 0.35, 0.62)
        * ordinary
    )

    spot_layers = []
    rim_layers = []

    for frequency, radius, shift in (
        (19.0, 0.226, (0.101, -0.211, 0.417)),
        (36.0, 0.188, (-0.427, 0.331, 0.519)),
    ):
        sp = s.offset(shift)
        d, (r0, r1, r2) = s.cells(frequency, sp)
        d = d / (radius * (0.72 + 0.66 * r0))
        d = d + (granular - 0.5) * 0.15
        keep = s.smooth(r1, 0.50, 0.77) * (0.53 + r2 * 0.47)
        spot_layers.append((1.0 - s.smooth(d, 0.65, 1.06)) * keep)
        rim_layers.append(s.band(d, 0.945, 0.025, 0.18) * keep)

    spots = s.max_all(spot_layers) * ordinary
    spot_rims = s.max_all(rim_layers) * ordinary

    deck = 1.0 - s.smooth(z, 0.045, 0.193)
    on_leg = (
        (1.0 - s.smooth(abs(ax - 0.326), 0.037, 0.046))
        * (1.0 - s.smooth(abs(ay - 0.250), 0.037, 0.046))
    )
    feet = on_leg * (1.0 - s.smooth(z, 0.107, 0.147))

    leg_joints = on_leg * s.max_all([
        s.band(z, 0.750, 0.0012, 0.011),
        s.band(z, 0.806, 0.0010, 0.010),
        s.band(z, 0.105, 0.0009, 0.0085),
        s.band(z, 0.081, 0.0008, 0.0070),
        s.band(z, 0.065, 0.0007, 0.0050),
        s.band(z, 0.034, 0.0007, 0.0040),
        s.band(z, 0.011, 0.0004, 0.0040),
    ])

    inside_rail = rail * (1.0 - s.smooth(ax, 0.3733, 0.3750))
    outside_rail = rail * s.smooth(ax, 0.3732, 0.3750)

    rail_board_seam = inside_rail * s.band(z, 0.900, 0.0008, 0.013)
    rail_lower_seam = rail * s.band(z, 0.822, 0.0007, 0.006)
    rail_upper_seam = (
        rail * s.smooth(ax, 0.385, 0.392)
        * s.band(z, 0.982, 0.0006, 0.005)
    )

    side_bolt_dist = s.minimum(
        s.distance(ay, z, 0.250, 0.847),
        s.distance(y, z, 0.012, 0.847)
    )
    side_bolts = (
        (1.0 - s.smooth(side_bolt_dist, 0.0074, 0.0205))
        * s.smooth(ax, 0.370, 0.375)
    )

    front_bolt_dist = s.distance(ax, z, 0.350, 0.849)
    front_bolts = (
        (1.0 - s.smooth(front_bolt_dist, 0.007, 0.018))
        * s.smooth(-y, 0.375, 0.383)
    )

    bolts = s.max_all([side_bolts, front_bolts, hardware * 0.62])

    side_trail = (
        s.maximum(
            s.band(ay, 0.250, 0.001, 0.007),
            s.band(y, 0.012, 0.001, 0.007)
        )
        * s.smooth(z, 0.820, 0.836)
        * (1.0 - s.smooth(z, 0.840, 0.848))
        * outside_rail
    )

    # Follow the actual inclined drain floor and its two internal seams.
    slope_left = s.maximum(0.19985 - x, 0.0) * (0.009 / 0.573)
    slope_right = s.maximum(x - 0.29015, 0.0) * (0.002 / 0.083)
    floor_z = 0.824 + slope_left + slope_right
    above_floor = z - floor_z

    gutter_floor = (
        trough
        * (1.0 - s.smooth(abs(above_floor), 0.0010, 0.0044))
        * s.smooth(y, -0.383, -0.3805)
        * (1.0 - s.smooth(y, -0.292, -0.289))
    )

    wall_distance = s.minimum(abs(y + 0.381), abs(y + 0.292))

    gutter_inside = (
        trough
        * s.smooth(y, -0.3821, -0.3807)
        * (1.0 - s.smooth(y, -0.2916, -0.2900))
    )

    gutter_wall = (
        gutter_inside
        * (1.0 - s.smooth(wall_distance, 0.0014, 0.0055))
    )

    flow = s.noise(
        1.0, 2.4, 0.49, 0.09,
        s.scaled((4.2, 19.0, 7.0))
    )
    flow_long = s.noise(
        1.0, 2.5, 0.52, 0.10,
        s.scaled((7.5, 103.0, 12.0))
    )

    water_height = (
        0.0092 + (flow - 0.5) * 0.0065
        + (flow_long - 0.5) * 0.0018
    )

    waterline = (
        gutter_wall
        * s.band(above_floor - water_height, 0.0, 0.0006, 0.0027)
    )

    tide_stain = (
        gutter_wall
        * (1.0 - s.smooth(above_floor - water_height, -0.0003, 0.0042))
        * s.smooth(above_floor, -0.002, 0.002)
    )

    gutter_corner = (
        gutter_inside
        * (1.0 - s.smooth(wall_distance, 0.0005, 0.013))
        * (1.0 - s.smooth(above_floor, 0.001, 0.008))
    )

    drain_joint = (
        s.band(drain_distance, 0.0367, 0.0008, 0.0056)
        * s.band(z, 0.824, 0.0015, 0.0075)
    )

    joint = s.max_all([
        welded,
        bolts,
        leg_joints * 0.96,
        rail_board_seam * 0.93,
        rail_lower_seam * 0.75,
        rail_upper_seam * 0.57,
        drain_joint * 0.68,
        side_trail * 0.72
    ])

    accumulation = s.max_all([
        deck * 0.84,
        joint,
        inside_rail * 0.21
    ])

    salt_cloud = s.noise(9.7, 3.1, 0.60, 0.45)
    salt_field = 0.63 * salt_cloud + 0.37 * patches

    haze = (
        s.smooth(salt_field, 0.42, 0.67)
        * (0.19 + accumulation * 0.59)
    )
    crust = (
        s.smooth(salt_field, 0.57, 0.715)
        * (0.15 + accumulation * 0.74)
        * ordinary
    )
    salt = s.sat(
        haze * 0.66 + crust * 0.35 + run_mask * 0.10
    ) * ordinary

    tea_field = s.noise(32.0, 3.1, 0.60, 0.37)
    tea = s.sat(
        joint * (0.17 + 0.83 * s.smooth(tea_field, 0.39, 0.67))
        + run_mask * joint * 0.30
        + feet * leg_joints * 0.25
    )
    tea = tea * (1.0 - clean_trough * 0.76)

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

    tonal = s.sat(
        0.49 + (brushed - 0.5) * 0.66
        + (broad - 0.5) * 0.44 * ordinary
        + (drawn_long - 0.5) * 0.19
    )

    steel_color = s.mix(
        tonal,
        (0.139, 0.164, 0.176, 1.0),
        (0.373, 0.405, 0.415, 1.0)
    )
    color = s.mix(
        brightness, (0.016, 0.023, 0.027, 1.0), steel_color
    )
    color = s.mix(
        brush_lines * 0.17, color, (0.099, 0.119, 0.131, 1.0)
    )
    color = s.mix(
        welded * 0.25, color, (0.202, 0.190, 0.163, 1.0)
    )
    color = s.mix(
        arcs * 0.36, color, (0.451, 0.479, 0.487, 1.0)
    )
    color = s.mix(
        wipes * 0.21, color, (0.110, 0.134, 0.142, 1.0)
    )
    color = s.mix(
        run_mask * 0.18, color, (0.104, 0.135, 0.143, 1.0)
    )
    color = s.mix(
        spots * 0.20, color, (0.160, 0.181, 0.180, 1.0)
    )
    color = s.mix(
        spot_rims * 0.30, color, (0.413, 0.428, 0.393, 1.0)
    )
    color = s.mix(
        salt * 0.34, color, (0.344, 0.366, 0.351, 1.0)
    )
    color = s.mix(
        tea * 0.73, color, (0.185, 0.072, 0.024, 1.0)
    )

    rough = (
        base_rough + grain * 0.059 + medium * 0.053
        + broad * 0.035 * ordinary
        + brush_lines * 0.063
        + arcs * 0.098 + wipes * 0.084
        + spots * 0.132 + spot_rims * 0.154
        + salt * 0.176 + tea * 0.117
        - run_mask * 0.052
    )

    metallic = (
        0.992 - salt * 0.20 - tea * 0.34
        - spots * 0.033 - spot_rims * 0.067
    )

    normal = s.bump(1.0 - dents, 0.00125, 0.67)
    normal = s.bump(broad * ordinary, 0.00021, 0.13, normal)
    normal = s.bump(drawn_long, 0.000072, 0.20, normal)
    normal = s.bump(medium, 0.000058, 0.25, normal)
    normal = s.bump(grain, 0.000025, 0.19, normal)
    normal = s.bump(1.0 - arcs, 0.000041, 0.30, normal)
    normal = s.bump(crust, 0.000074, 0.22, normal)
    normal = s.bump(spot_rims, 0.000032, 0.17, normal)
    normal = s.bump(
        grind * welded * ordinary, 0.00025, 0.40, normal
    )

    # Continuous wet film with lengthwise flow and retained residue.
    slime = gutter_floor * (
        0.23 + 0.52 * flow + 0.25 * flow_long
    )
    trapped = s.max_all([
        gutter_corner * (0.61 + flow * 0.39),
        waterline * (0.72 + flow_long * 0.28),
        tide_stain * 0.42,
        drain_joint * (0.42 + flow * 0.30),
    ])

    color = s.mix(
        slime * 0.27, color, (0.080, 0.111, 0.090, 1.0), 19
    )
    color = s.mix(
        trapped * 0.69, color, (0.060, 0.063, 0.036, 1.0), 19
    )
    color = s.mix(
        waterline * 0.46, color, (0.108, 0.068, 0.030, 1.0), 19
    )

    film_outline = drain_distance + (flow - 0.5) * 0.024
    pool = 1.0 - s.smooth(film_outline, 0.038, 0.130)
    wet_floor = s.maximum(gutter_floor, drain_fitting)

    wet_track = (
        gutter_floor
        * s.band(y + (flow - 0.5) * 0.012, -0.344, 0.005, 0.031)
        * s.smooth(x, -0.315, 0.228)
    )

    film = s.max_all([
        gutter_floor * (0.63 + flow * 0.24),
        wet_floor * pool * 0.97,
        wet_track * 0.96,
        tide_stain * 0.73,
        gutter_corner * 0.88
    ])

    bead_layers = []
    for bx, by, radius, ratio in (
        (0.173, -0.327, 0.0022, 0.83),
        (0.194, -0.361, 0.0025, 0.81),
        (0.203, -0.331, 0.0018, 0.94),
        (0.235, -0.376, 0.0020, 0.88),
        (0.279, -0.308, 0.0018, 0.95),
        (0.291, -0.327, 0.0026, 0.86),
        (0.316, -0.340, 0.0021, 0.92),
    ):
        d2 = s.ellipse(x, y, bx, by, radius, radius * ratio)
        dome = s.sat(1.0 - d2)
        bead_layers.append(s.math("POWER", dome, 0.72))

    beads = s.max_all(bead_layers) * wet_floor
    wet = s.maximum(film, s.smooth(beads, 0.012, 0.15))

    rough = (
        rough * (1.0 - wet)
        + wet * (0.077 + flow_long * 0.043)
        + waterline * 0.084
    )
    color = s.mix(
        wet * 0.19, color, (0.071, 0.104, 0.108, 1.0), 20
    )
    metallic = metallic - trapped * 0.29 - slime * 0.048 - wet * 0.055

    normal = s.bump(flow_long * slime, 0.000047, 0.21, normal, 22)
    normal = s.bump(waterline, 0.000092, 0.28, normal, 22)
    normal = s.bump(film, 0.000082, 0.31, normal, 22)
    normal = s.bump(beads, 0.00062, 0.62, normal, 22)

    # Foot-specific abrasion and salt exposure.
    foot_patches = s.noise(37.0, 3.4, 0.62, 0.38)
    foot_rub = s.noise(
        1.0, 2.7, 0.56, 0.17,
        s.scaled((46.0, 46.0, 255.0))
    )
    scuff_fine = s.noise(
        1.0, 2.3, 0.55, 0.10,
        s.scaled((91.0, 91.0, 470.0))
    )

    foot_lower = feet * (1.0 - s.smooth(z, 0.019, 0.036))
    stem = (
        feet * s.smooth(z, 0.026, 0.036)
        * (1.0 - s.smooth(z, 0.062, 0.069))
    )
    locknut = feet * s.band(z, 0.073, 0.006, 0.011)
    sleeve = feet * s.band(z, 0.093, 0.009, 0.017)

    oxidation = feet * s.sat(
        0.25 + 0.62 * s.smooth(foot_patches, 0.37, 0.65)
        + leg_joints * 0.40 + stem * 0.21
        + locknut * 0.13
    )

    foot_tea = feet * s.sat(
        (leg_joints * 0.75 + stem * 0.49 + locknut * 0.28)
        * (0.25 + 0.75 * s.smooth(tea_field, 0.33, 0.65))
    )

    lower_scrape = (
        foot_lower * s.band(z, 0.0135, 0.0021, 0.0066)
        * s.smooth(foot_rub, 0.42, 0.66)
    )

    scuff = feet * s.smooth(scuff_fine, 0.55, 0.70) * (
        0.28 + foot_lower * 0.61 + sleeve * 0.27 + locknut * 0.31
    )

    transfer = (
        feet * s.smooth(foot_rub, 0.47, 0.64)
        * s.smooth(foot_patches, 0.37, 0.59)
        * (0.23 + foot_lower * 0.77 + sleeve * 0.27)
    )

    black_edge = (
        feet * s.band(z, 0.0114, 0.0007, 0.0040)
        * (0.39 + foot_patches * 0.61)
    )

    color = s.mix(
        oxidation * 0.62, color, (0.100, 0.104, 0.085, 1.0), 21
    )
    color = s.mix(
        foot_tea * 0.80, color, (0.176, 0.061, 0.017, 1.0), 21
    )
    color = s.mix(
        foot_tea * foot_patches * 0.47,
        color, (0.073, 0.026, 0.009, 1.0), 21
    )
    color = s.mix(
        lower_scrape * 0.67,
        color, (0.288, 0.301, 0.284, 1.0), 21
    )
    color = s.mix(
        scuff * 0.57, color, (0.267, 0.288, 0.276, 1.0), 21
    )
    color = s.mix(
        s.maximum(transfer, black_edge) * 0.91,
        color, (0.007, 0.010, 0.010, 1.0), 21
    )

    rough = (
        rough + feet * 0.184 + oxidation * 0.113
        + transfer * 0.087 + foot_tea * 0.053
        - lower_scrape * 0.078 - scuff * 0.051
    )
    metallic = (
        metallic - oxidation * 0.148 - foot_tea * 0.22
        - s.maximum(transfer, black_edge) * 0.78
        + lower_scrape * 0.12
    )

    normal = s.bump(foot_rub * feet, 0.00013, 0.35, normal, 23)
    normal = s.bump(1.0 - scuff, 0.000093, 0.40, normal, 23)
    normal = s.bump(1.0 - lower_scrape, 0.00022, 0.51, normal, 23)
    normal = s.bump(foot_tea * granular, 0.00014, 0.32, normal, 23)

    return s.finish(color, s.sat(metallic), s.sat(rough), normal)


# ---------------------------------------------------------------------------
# Continuous knife marks with compact, bake-filtered cross sections
# ---------------------------------------------------------------------------

def incision_profile(s, distance, width):
    # A narrow centre and a finite reconstruction shoulder keep the
    # incision connected when sampled into the shared game texture.
    inner = width * 0.44
    outer = width + 0.00097
    t = s.sat((outer - distance) / (outer - inner))
    return t * t * (3.0 - 2.0 * t)


def knife_population(s, angle, pitch, seed, half_min, half_max,
                     width, strength, bias=0.0, edge_mode=0):
    ca, sa = cos(angle), sin(angle)

    u = s.dot((ca, sa, 0.0)) - 0.0405 * sa
    v = s.dot((-sa, ca, 0.0)) - 0.0405 * ca

    lane_coord = (v - bias) / pitch + seed
    lane = s.math("FLOOR", lane_coord)
    within = lane_coord - lane - 0.5

    r0, r1, r2 = s.random_triplet(lane + seed * 173.71)
    r3, r4, r5 = s.random_triplet(lane + seed * 91.17 + 53.33)

    projected_extent = 0.371 * abs(ca) + 0.3385 * abs(sa)
    center = (r0 - 0.5) * projected_extent * 2.0

    # Bias toward shorter strokes, with occasional long slicing passes.
    half_length = half_min + r1 * r1 * (half_max - half_min)
    t = (u - center) / half_length
    tc = s.maximum(-1.0, s.minimum(t, 1.0))

    lateral = (
        (r2 - 0.5) * 0.50
        + (r3 - 0.5) * 0.165 * tc
        + (r5 - 0.5) * 0.040 * tc * tc
    )

    distance = abs((within - lateral) * pitch)

    taper = 1.0 - s.smooth(abs(t), 0.872, 1.0)
    pressure = (
        0.79 + r3 * 0.19
        + 0.044 * s.sine(tc * 4.7 + r5 * TAU)
    )
    local_width = width * (0.77 + r4 * 0.48)

    profile = incision_profile(s, distance, local_width)
    envelope = taper * pressure * strength

    if edge_mode == 1:
        edge_distance = s.minimum(
            abs(s.y + 0.2980), abs(s.y - 0.3790)
        )
        envelope = envelope * (
            1.0 - s.smooth(edge_distance, 0.057, 0.129)
        )
    elif edge_mode == 2:
        edge_distance = 0.371 - abs(s.x)
        envelope = envelope * (
            1.0 - s.smooth(edge_distance, 0.033, 0.089)
        )

    return profile * envelope


def individual_cut(s, x0, y0, x1, y1, width, bend, phase):
    dx, dy = x1 - x0, y1 - y0
    length = math.sqrt(dx * dx + dy * dy)
    ux, uy = dx / length, dy / length

    u = s.dot((ux, uy, 0.0)) - (x0 * ux + y0 * uy)
    v = s.dot((-uy, ux, 0.0)) - (-x0 * uy + y0 * ux)
    t = u / length

    taper = (
        s.smooth(t, 0.0, 0.044)
        * (1.0 - s.smooth(t, 0.938, 1.0))
    )

    bow = s.sine(t * PI) * bend
    pressure = (
        0.89 + 0.074 * s.sine(t * 7.9 + phase)
        + 0.027 * s.sine(t * 15.1 + phase * 1.73)
    )

    signed_distance = v - bow
    distance = abs(signed_distance)
    local_width = width * (0.85 + pressure * 0.15)

    core = incision_profile(s, distance, local_width)
    shoulder = incision_profile(
        s, abs(signed_distance - local_width - 0.00054), 0.00029
    )
    shoulder = shoulder * (1.0 - core)

    return core * taper * pressure, shoulder * taper


def cutting_board():
    s = Surface("HDPE | Working Atlantic teal")
    x, y, z = s.x, s.y, s.z
    ax = abs(x)

    cloud = s.noise(4.8, 3.1, 0.56, 0.15)
    work = s.noise(15.2, 3.3, 0.57, 0.21)
    grain = s.noise(490.0, 2.0, 0.51)
    mottling = s.noise(73.0, 2.7, 0.58, 0.18)

    top = s.smooth(z, 0.8984, 0.89993)
    side = 1.0 - top

    tint = cloud * 0.54 + work * 0.46
    color = s.mix(
        tint,
        (0.007, 0.107, 0.124, 1.0),
        (0.019, 0.187, 0.184, 1.0)
    )

    scrub = s.noise(
        1.0, 3.0, 0.55, 0.12,
        s.scaled((5.2, 65.0, 16.0), s.rotate(-0.094))
    )
    scrub_cross = s.noise(
        1.0, 2.6, 0.54, 0.10,
        s.scaled((7.6, 37.0, 13.0), s.rotate(0.32))
    )
    abrasion = top * (0.54 * scrub + 0.46 * scrub_cross)

    color = s.mix(
        abrasion * 0.19, color, (0.101, 0.277, 0.254, 1.0)
    )

    qx = ax - 0.3565
    qy = abs(y - 0.0405) - 0.3240
    ox = s.maximum(qx, 0.0)
    oy = s.maximum(qy, 0.0)
    outside = s.sqrt(ox * ox + oy * oy)
    inside = s.minimum(s.maximum(qx, qy), 0.0)
    edge_distance = 0.0145 - outside - inside

    perimeter = 1.0 - s.smooth(edge_distance, 0.001, 0.029)
    lip = 1.0 - s.smooth(edge_distance, 0.0003, 0.0062)

    corners = (
        s.smooth(ax, 0.320, 0.370)
        * s.smooth(abs(y - 0.0405), 0.288, 0.338)
    )

    brown_field = s.noise(
        1.0, 3.1, 0.59, 0.23,
        s.scaled((8.0, 41.0, 16.0), s.rotate(-0.21))
    )
    pink_field = s.noise(
        1.0, 3.0, 0.58, 0.22,
        s.scaled((9.0, 55.0, 15.0), s.rotate(0.36))
    )
    stain_detail = s.noise(
        1.0, 2.7, 0.58, 0.12,
        s.scaled((23.0, 121.0, 31.0), s.rotate(0.094))
    )

    brown = (
        s.smooth(brown_field, 0.52, 0.68)
        * top * (0.46 + stain_detail * 0.54)
    )
    pink = (
        s.smooth(pink_field, 0.53, 0.70)
        * top * (0.35 + scrub * 0.65)
    )

    residue = (
        (perimeter * 0.75 + corners * 0.25)
        * (0.31 + stain_detail * 0.69) * top
    )

    color = s.mix(
        brown * 0.19, color, (0.127, 0.063, 0.033, 1.0)
    )
    color = s.mix(
        pink * 0.16, color, (0.217, 0.080, 0.078, 1.0)
    )
    color = s.mix(
        residue * 0.75, color, (0.020, 0.052, 0.041, 1.0)
    )
    color = s.mix(
        residue * brown_field * 0.45,
        color, (0.102, 0.048, 0.026, 1.0)
    )

    # Full-slab distribution with independent lengths and directions.
    families = [
        ( 0.014, 0.0177, 11.237, 0.031, 0.196, 0.00039, 0.80, -0.009, 0),
        (-0.047, 0.0213, 23.812, 0.040, 0.209, 0.00049, 0.90,  0.018, 0),
        ( 0.079, 0.0164, 36.479, 0.021, 0.153, 0.00035, 0.72, -0.024, 0),
        (-0.121, 0.0198, 48.349, 0.027, 0.179, 0.00043, 0.84,  0.007, 0),
        ( 0.164, 0.0231, 57.914, 0.036, 0.221, 0.00052, 0.92,  0.025, 0),
        (-0.205, 0.0189, 69.627, 0.018, 0.141, 0.00037, 0.73, -0.039, 0),
        ( 0.259, 0.0205, 77.105, 0.028, 0.184, 0.00045, 0.85,  0.003, 0),
        (-0.312, 0.0247, 85.521, 0.031, 0.199, 0.00048, 0.87, -0.014, 0),
        ( 0.369, 0.0191, 96.184, 0.019, 0.129, 0.00036, 0.73,  0.046, 0),
        (-0.437, 0.0272, 107.67, 0.030, 0.185, 0.00051, 0.88, -0.029, 0),
        ( 0.518, 0.0259, 118.25, 0.023, 0.157, 0.00040, 0.77,  0.012, 0),
        (-0.622, 0.0284, 127.49, 0.030, 0.166, 0.00045, 0.84, -0.008, 0),
        ( 0.747, 0.0313, 138.85, 0.021, 0.152, 0.00039, 0.75, -0.025, 0),
        (-0.876, 0.0351, 149.33, 0.024, 0.146, 0.00047, 0.85,  0.016, 0),
        ( 1.058, 0.0381, 161.17, 0.025, 0.121, 0.00038, 0.73, -0.011, 0),
        (-1.243, 0.0425, 176.54, 0.021, 0.143, 0.00042, 0.79,  0.021, 0),
        ( 1.411, 0.0477, 187.39, 0.019, 0.111, 0.00036, 0.72, -0.015, 0),
        (-0.036, 0.0159, 203.71, 0.021, 0.134, 0.00037, 0.80, -0.042, 1),
        ( 0.112, 0.0177, 214.36, 0.024, 0.158, 0.00044, 0.85,  0.029, 1),
        (-0.194, 0.0231, 225.14, 0.029, 0.182, 0.00047, 0.87, -0.013, 1),
        ( 0.327, 0.0213, 237.91, 0.023, 0.131, 0.00039, 0.78,  0.011, 1),
        ( 1.457, 0.0201, 248.53, 0.019, 0.125, 0.00042, 0.79, -0.007, 2),
        (-1.302, 0.0254, 259.28, 0.022, 0.144, 0.00045, 0.83,  0.004, 2),
    ]

    fresh_layers = []
    old_layers = []

    for i, params in enumerate(families):
        stroke = knife_population(s, *params)
        if i in (1, 4, 6, 9, 11, 13, 15, 18, 19, 22):
            old_layers.append(stroke)
        else:
            fresh_layers.append(stroke)

    fresh = s.max_all(fresh_layers) * top
    old = s.max_all(old_layers) * top

    deep_strokes = [
        (-0.337, -0.227, 0.253, -0.172, 0.00077,  0.0017, 0.3),
        (-0.269, -0.111, 0.321, -0.212, 0.00064, -0.0015, 1.7),
        (-0.306, -0.057, 0.219,  0.024, 0.00068,  0.0014, 2.8),
        (-0.252,  0.133, 0.287, -0.057, 0.00073, -0.0019, 3.9),
        (-0.331,  0.241, 0.293,  0.294, 0.00063,  0.0012, 4.7),
        (-0.201,  0.341, 0.334,  0.209, 0.00081, -0.0016, 5.6),
        (-0.293,  0.017, 0.077,  0.202, 0.00057,  0.0011, 2.1),
        (-0.128,  0.302, 0.188, -0.092, 0.00067,  0.0014, 3.2),
        (-0.358, -0.163, 0.052, -0.263, 0.00070, -0.0010, 4.2),
        ( 0.089, -0.151, 0.355,  0.122, 0.00059,  0.0008, 1.2),
    ]

    deep_cores = []
    shoulders = []

    for params in deep_strokes:
        core, shoulder = individual_cut(s, *params)
        deep_cores.append(core)
        shoulders.append(shoulder)

    deep = s.max_all(deep_cores) * top
    ridge = s.max_all(shoulders) * top
    all_cuts = s.max_all([fresh, old, deep])

    color = s.mix(
        fresh * 0.43, color, (0.157, 0.340, 0.303, 1.0)
    )
    color = s.mix(
        old * 0.55, color, (0.008, 0.051, 0.046, 1.0)
    )
    color = s.mix(
        ridge * 0.20, color, (0.157, 0.342, 0.306, 1.0)
    )
    color = s.mix(
        deep * 0.74, color, (0.005, 0.032, 0.027, 1.0)
    )

    absorbed = (
        s.maximum(old * 0.63, deep)
        * (0.32 + s.maximum(brown_field, pink_field) * 0.68)
    )
    color = s.mix(
        absorbed * 0.52, color, (0.070, 0.029, 0.015, 1.0)
    )

    edge_grain = s.noise(
        1.0, 2.2, 0.54, 0.045,
        s.scaled((21.0, 21.0, 460.0))
    )
    edge_color = s.mix(
        edge_grain,
        (0.007, 0.091, 0.104, 1.0),
        (0.024, 0.176, 0.173, 1.0)
    )
    color = s.mix(side, color, edge_color)

    edge_band = (
        s.maximum(lip, side)
        * s.band(z, 0.8980, 0.0005, 0.0075)
    )

    nick_layers = []
    nick_ridges = []

    def add_nick(along, inward, center, width, reach, skew, depth):
        q = inward / reach
        shifted = (along - center) / width - q * skew
        asymmetric = s.maximum(shifted * 0.82, -shifted * 1.19)
        notch = asymmetric + s.maximum(q, 0.0) * 0.86
        notch = notch + s.maximum(-q - 0.58, 0.0) * 1.8

        chip = (1.0 - s.smooth(notch, 0.49, 1.0)) * depth
        shoulder = s.band(notch, 1.02, 0.035, 0.24) * depth
        nick_layers.append(chip)
        nick_ridges.append(shoulder)

    for nx, width, reach, skew, depth in (
        (-0.3491, 0.0017, 0.0028,  0.48, 0.59),
        (-0.3255, 0.0048, 0.0067, -0.33, 0.93),
        (-0.3178, 0.0013, 0.0024,  0.18, 0.46),
        (-0.2732, 0.0025, 0.0037,  0.59, 0.69),
        (-0.1966, 0.0061, 0.0084, -0.42, 0.99),
        (-0.1850, 0.0020, 0.0033, -0.64, 0.57),
        (-0.1796, 0.0011, 0.0022,  0.44, 0.43),
        (-0.1073, 0.0037, 0.0051,  0.31, 0.81),
        (-0.0219, 0.0014, 0.0026, -0.56, 0.52),
        ( 0.0037, 0.0031, 0.0040,  0.74, 0.76),
        ( 0.0884, 0.0055, 0.0074, -0.37, 0.97),
        ( 0.0962, 0.0016, 0.0027,  0.52, 0.56),
        ( 0.1149, 0.0022, 0.0038, -0.18, 0.66),
        ( 0.2125, 0.0019, 0.0031,  0.68, 0.63),
        ( 0.2377, 0.0045, 0.0064, -0.48, 0.90),
        ( 0.2451, 0.0012, 0.0025,  0.23, 0.49),
        ( 0.3238, 0.0036, 0.0048,  0.40, 0.79),
        ( 0.3537, 0.0024, 0.0039, -0.46, 0.68),
    ):
        add_nick(x, y + 0.2980, nx, width, reach, skew, depth)

    for side_sign, ny, width, reach, skew, depth in (
        (-1, -0.233, 0.0022, 0.0038,  0.46, 0.66),
        (-1, -0.217, 0.0037, 0.0052, -0.28, 0.88),
        (-1, -0.091, 0.0017, 0.0031,  0.38, 0.57),
        (-1,  0.047, 0.0040, 0.0063, -0.45, 0.94),
        (-1,  0.183, 0.0022, 0.0034,  0.58, 0.65),
        (-1,  0.302, 0.0038, 0.0059, -0.39, 0.89),
        ( 1, -0.246, 0.0038, 0.0059, -0.44, 0.91),
        ( 1, -0.131, 0.0018, 0.0036,  0.63, 0.63),
        ( 1,  0.024, 0.0042, 0.0064, -0.36, 0.94),
        ( 1,  0.113, 0.0028, 0.0046,  0.40, 0.80),
        ( 1,  0.289, 0.0030, 0.0055, -0.55, 0.83),
    ):
        add_nick(
            y, 0.3710 - x * side_sign,
            ny, width, reach, skew, depth
        )

    for nx, width, reach, skew, depth in (
        (-0.303, 0.0018, 0.0031,  0.42, 0.58),
        (-0.241, 0.0031, 0.0056, -0.57, 0.76),
        (-0.197, 0.0013, 0.0029,  0.25, 0.49),
        ( 0.165, 0.0048, 0.0052, -0.46, 0.85),
        ( 0.181, 0.0019, 0.0036,  0.38, 0.61),
    ):
        add_nick(x, 0.3790 - y, nx, width, reach, skew, depth)

    nicks = s.max_all(nick_layers) * edge_band
    nick_lip = s.max_all(nick_ridges) * edge_band

    bruised = (
        corners * s.band(z, 0.895, 0.002, 0.017)
        * (0.31 + mottling * 0.69)
    )
    rub = edge_band * (0.30 + work * 0.70)

    color = s.mix(
        rub * 0.41, color, (0.139, 0.317, 0.277, 1.0)
    )
    color = s.mix(
        bruised * 0.68, color, (0.018, 0.066, 0.053, 1.0)
    )
    color = s.mix(
        nicks * 0.91, color, (0.007, 0.033, 0.027, 1.0)
    )
    color = s.mix(
        nick_lip * 0.53, color, (0.187, 0.372, 0.328, 1.0)
    )

    rough = (
        0.385 + grain * 0.074 + abrasion * 0.081
        + all_cuts * 0.094 + ridge * 0.031
        + residue * 0.078 + nicks * 0.136
        + bruised * 0.089 - pink * 0.021
    )

    # Shared continuous height fields avoid sub-texel alternating ridges
    # and the broken specular highlights they can produce after baking.
    incision_depth = s.max_all([
        fresh * 0.27,
        old * 0.49,
        deep
    ])
    normal = s.bump(grain, 0.000034, 0.16)
    normal = s.bump(edge_grain * side, 0.000043, 0.20, normal)
    normal = s.bump(
        1.0 - incision_depth, 0.000245, 0.46, normal
    )
    normal = s.bump(1.0 - nicks, 0.00138, 0.81, normal, 22)
    normal = s.bump(nick_lip, 0.00019, 0.39, normal, 22)
    normal = s.bump(1.0 - bruised, 0.00076, 0.44, normal, 22)

    damp = (
        s.band(y + (scrub - 0.5) * 0.005, -0.295, 0.001, 0.014)
        * s.smooth(x, 0.078, 0.217)
        * (1.0 - s.smooth(x, 0.304, 0.366))
        * top * (0.48 + stain_detail * 0.52)
    )

    rough = rough - damp * 0.185
    color = s.mix(
        damp * 0.21, color, (0.005, 0.056, 0.061, 1.0), 23
    )

    return s.finish(color, 0.0, s.sat(rough), normal)


# ---------------------------------------------------------------------------
# Scuffed rubber and fish-scale nacre
# ---------------------------------------------------------------------------

def elastomer():
    s = Surface("EPDM | Worn deck rubber and board bedding")
    z = s.z

    coarse = s.noise(57.0, 3.7, 0.62, 0.22)
    fine = s.noise(720.0, 2.3, 0.58)
    deck = 1.0 - s.smooth(z, 0.016, 0.045)

    abrasion = s.noise(
        1.0, 2.7, 0.55, 0.12,
        s.scaled((71.0, 71.0, 530.0))
    )
    rub = s.noise(
        1.0, 3.1, 0.60, 0.19,
        s.scaled((39.0, 39.0, 195.0))
    )

    edge = deck * (1.0 - s.smooth(z, 0.0026, 0.0085))
    scrape = (
        edge * s.smooth(abrasion, 0.46, 0.67)
        * (0.43 + coarse * 0.57)
    )
    black = (
        deck * s.smooth(rub, 0.49, 0.69)
        * s.smooth(coarse, 0.34, 0.59)
    )
    salt = (
        deck * s.smooth(coarse, 0.51, 0.70)
        * (0.53 + rub * 0.47)
    )

    color = s.mix(
        coarse,
        (0.003, 0.005, 0.006, 1.0),
        (0.021, 0.026, 0.025, 1.0)
    )
    color = s.mix(
        salt * 0.33, color, (0.103, 0.109, 0.093, 1.0)
    )
    color = s.mix(
        scrape * 0.67, color, (0.074, 0.080, 0.075, 1.0)
    )
    color = s.mix(
        black * 0.79, color, (0.0015, 0.0021, 0.0023, 1.0)
    )

    rough = (
        0.48 + fine * 0.15 + scrape * 0.13
        + salt * 0.084 - black * 0.076
    )
    normal = s.bump(fine, 0.000060, 0.26)
    normal = s.bump(abrasion * deck, 0.000110, 0.35, normal)
    normal = s.bump(1.0 - scrape, 0.00024, 0.46, normal)

    return s.finish(color, 0.0, s.sat(rough), normal)


def fish_scale_material():
    s = Surface("Fish scales | Wet silver-grey nacre")

    u, v, variation = s.split(s.attribute("ScaleSpace"))
    substrate = s.attribute("ScaleBed")

    focus = u + 0.49
    compressed_v = v * 0.91
    radial = s.sqrt(focus * focus + compressed_v * compressed_v)
    outline = s.sqrt(u * u + v * v)

    rings = radial * 19.0 + variation * 4.5
    growth = s.smooth(s.sine(rings), 0.24, 0.94)

    angle = s.math("ARCTAN2", v, focus)
    spokes = (
        s.smooth(s.sine(angle * 11.0 + variation * 3.1), 0.65, 0.97)
        * s.smooth(radial, 0.34, 1.18)
    )

    rim = s.smooth(outline, 0.62, 0.97)
    leading = s.smooth(u, -0.47, 0.91)
    crescent = rim * (0.18 + leading * 0.82)

    nacre = s.mix(
        variation,
        (0.147, 0.237, 0.234, 1.0),
        (0.364, 0.401, 0.347, 1.0)
    )

    coverage = 0.12 + leading * 0.14 + rim * 0.23
    color = s.mix(coverage, substrate, nacre)
    color = s.mix(
        growth * 0.14, color, (0.388, 0.449, 0.415, 1.0)
    )
    color = s.mix(
        spokes * 0.15, color, (0.075, 0.142, 0.154, 1.0)
    )
    color = s.mix(
        crescent * 0.49, color, (0.521, 0.564, 0.512, 1.0)
    )

    rough = 0.112 + variation * 0.094 + growth * 0.044
    metallic = 0.14 + crescent * 0.34

    normal = s.bump(growth, 0.000016, 0.21)
    normal = s.bump(spokes, 0.000010, 0.17, normal)
    normal = s.bump(crescent, 0.000039, 0.32, normal)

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
    STEEL_X: (0.956, 0.175, 0.0),
    STEEL_Y: (0.956, 0.175, 0.0),
    STEEL_Z: (0.977, 0.165, 0.0),
    TURNED:  (0.997, 0.145, -1.0),
    WELD:    (0.799, 0.227, 1.0),
    DRAIN:   (0.412, 0.265, 0.0),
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
            (bend_y - y) * sin(angle)
            + (bend_z - z) * cos(angle)
        )
        longitudinal = (
            0.8240 - bend_start_z
            + bend_radius * angle + extension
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
# Sparse, cupped fish scales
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
            random.uniform(0.012, 0.029),
            random.uniform(0.098, 0.149),
            random.uniform(0.099, 0.143)
        )

        def support(px):
            return 0.9000
    else:
        grey = random.uniform(0.108, 0.180)
        bed = (grey * 0.84, grey * 1.01, grey * 0.972)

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
    ('GUTTER',  0.0510, -0.3678, 0.0072,  0.45),
    ('GUTTER',  0.1835, -0.3131, 0.0084,  0.53),
    ('GUTTER',  0.1900, -0.3060, 0.0053, -0.11),
    ('GUTTER',  0.1930, -0.3225, 0.0075,  1.25),
    ('GUTTER',  0.2872, -0.3485, 0.0056,  2.71),
    ('GUTTER',  0.2955, -0.3544, 0.0082, -0.48),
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

assert len(mesh.uv_layers) == 0

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
