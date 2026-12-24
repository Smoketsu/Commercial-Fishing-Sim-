import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(341976)

# NorthboundStairs
# All coordinates are vessel coordinates in metres.
# Lower deck walking surface -2.850, main deck walking surface 0.000.
# The supplied inventory contains no individual stair tread boxes, tread
# widths, riser counts or flight centre lines. The two specified runs are
# preserved exactly. The missing dimensions are reconstructed below using
# thirteen equal rises, a 1.12 m tread and the available stairwell clearance.

NAME = "NorthboundStairs"
LOWER = -2.850
MAIN = 0.0

FLIGHTS = (
    (0.000, -8.885, -6.660, LOWER, MAIN, 1.120, 13),
    (1.770, -29.790, -27.050, LOWER, MAIN, 1.120, 13),
)

# ----------------------------------------------------------------------
# Procedural marine finishes
# ----------------------------------------------------------------------

materials = []
material_ids = {}


class Finish:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"],
                       self.output.inputs["Surface"])

        self.p = self.node("ShaderNodeTexCoord").outputs["Object"]
        self.xyz = self.separate(self.p)
        self.x, self.y, self.z = self.xyz

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (
            -1800 + (self.count % 10) * 215,
            1100 - (self.count // 10) * 235
        )
        self.count += 1
        return n

    def feed(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = tuple(value) + (1.0,)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.feed(n.inputs[0], a)
        if b is not None:
            self.feed(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def fract(self, a):
        return self.math('FRACT', a)

    def inv(self, a):
        return self.sub(1.0, a)

    def smooth(self, value, low, high):
        n = self.node("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.feed(n.inputs[0], value)
        self.feed(n.inputs[1], low)
        self.feed(n.inputs[2], high)
        self.feed(n.inputs[3], 0.0)
        self.feed(n.inputs[4], 1.0)
        return n.outputs[0]

    def mix(self, factor, a, b):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.feed(n.inputs[0], factor)
        self.feed(n.inputs[1], a)
        self.feed(n.inputs[2], b)
        return n.outputs[0]

    def vecmul(self, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        self.feed(n.inputs[0], a)
        self.feed(n.inputs[1], b)
        return n.outputs[0]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.feed(n.inputs[0], vector)
        return tuple(n.outputs[i] for i in range(3))

    def attr(self, name):
        n = self.node("ShaderNodeAttribute")
        n.attribute_name = name
        return n.outputs["Vector"]

    def noise(self, scale, detail=4.0, rough=0.62, vector=None,
              distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.feed(n.inputs["Vector"], self.p if vector is None else vector)
        self.feed(n.inputs["Scale"], scale)
        self.feed(n.inputs["Detail"], detail)
        self.feed(n.inputs["Roughness"], rough)
        if n.inputs.get("Distortion") is not None:
            self.feed(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def periodic_distance(self, q, period, offset=0.0):
        f = self.fract(self.mul(self.add(q, offset), 1.0 / period))
        return self.mul(self.minimum(f, self.inv(f)), period)

    def edge_distance(self):
        a = self.separate(self.attr("plate_position"))
        b = self.separate(self.attr("plate_extent"))
        du = self.sub(b[0], self.absolute(a[0]))
        dv = self.sub(b[1], self.absolute(a[1]))
        return self.maximum(0.0, self.minimum(du, dv))

    def finish(self, color, metal, roughness, height, strength, distance):
        self.feed(self.bsdf.inputs["Base Color"], color)
        self.feed(self.bsdf.inputs["Metallic"], metal)
        self.feed(self.bsdf.inputs["Roughness"], roughness)

        bump = self.node("ShaderNodeBump")
        self.feed(bump.inputs["Height"], height)
        self.feed(bump.inputs["Strength"], strength)
        self.feed(bump.inputs["Distance"], distance)
        self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.bsdf.location = (630, 300)
        self.output.location = (930, 300)

        index = len(materials)
        materials.append(self.mat)
        material_ids[self.mat.name] = index
        return index


def tint(rgb, multiplier):
    return tuple(min(1.0, max(0.0, c * multiplier)) for c in rgb)


def marine_finish(name, base, metallic, roughness, mode="paint",
                  wear=1.0, bump_scale=1.0):
    s = Finish(name)

    broad = s.noise(0.73, 4.0, 0.67, distortion=0.17)
    mottling = s.noise(5.7, 5.0, 0.68, distortion=0.23)
    corrosion = s.noise(36.0, 4.0, 0.70, distortion=0.32)
    grit = s.noise(187.0, 3.0, 0.62)

    streak_vector = s.vecmul(s.p, (18.0, 23.0, 1.25))
    streak = s.noise(1.0, 4.0, 0.67, streak_vector, 0.65)

    grain_vector = s.vecmul(s.p, (5.0, 96.0, 53.0))
    grain = s.noise(2.1, 3.0, 0.65, grain_vector, 0.15)

    dist = s.edge_distance()
    edge = s.inv(s.smooth(dist, 0.0015, 0.019))
    fine_edge = s.inv(s.smooth(dist, 0.0008, 0.0055))

    patch = s.smooth(
        s.add(s.mul(broad, 0.73), s.mul(mottling, 0.27)),
        0.46, 0.59
    )

    color = s.mix(patch, tint(base, 0.79), tint(base, 1.105))
    color = s.mix(
        s.mul(s.smooth(mottling, 0.32, 0.72), 0.25),
        color, tint(base, 1.24)
    )

    metal = metallic
    rough = s.add(
        roughness,
        s.add(s.mul(s.sub(mottling, 0.5), 0.20),
              s.mul(s.sub(grit, 0.5), 0.11))
    )

    height = s.add(
        s.mul(grit, 0.23),
        s.add(s.mul(corrosion, 0.17), s.mul(mottling, 0.08))
    )

    bottom_dirt = s.inv(s.smooth(s.z, -2.84, -2.49))
    salt = s.mul(
        s.smooth(s.add(s.mul(corrosion, 0.63),
                       s.mul(mottling, 0.37)), 0.59, 0.73),
        s.smooth(streak, 0.44, 0.71)
    )

    if mode in {"wall", "bulkhead"}:
        lower_paint = s.inv(s.smooth(s.z, -2.195, -2.187))
        color = s.mix(lower_paint, color, (0.105, 0.157, 0.165))

        paint_break = s.inv(
            s.smooth(s.absolute(s.add(s.z, 2.185)), 0.001, 0.006)
        )
        height = s.add(height, s.mul(paint_break, 0.09))

        if mode == "wall":
            joint = s.periodic_distance(s.y, 1.09, 10.32)
            sheet = s.periodic_distance(s.y, 2.18, 10.32)
        else:
            joint = s.periodic_distance(s.x, 1.10, 0.55)
            sheet = s.periodic_distance(s.x, 2.20, 0.55)

        groove = s.inv(s.smooth(sheet, 0.0011, 0.0042))
        bead = s.inv(
            s.smooth(s.absolute(s.sub(sheet, 0.005)), 0.0006, 0.0028)
        )
        color = s.mix(s.mul(groove, 0.49), color,
                      (0.035, 0.046, 0.045))
        height = s.add(s.sub(height, s.mul(groove, 0.37)),
                       s.mul(bead, 0.26))

        joint_rust = s.mul(
            s.inv(s.smooth(joint, 0.035, 0.155)),
            s.smooth(s.add(s.mul(streak, 0.75),
                           s.mul(broad, 0.25)), 0.50, 0.70)
        )
        fit_stain = s.mul(
            s.inv(s.smooth(s.z, -1.65, -0.53)),
            s.mul(joint_rust, 0.72)
        )
        color = s.mix(fit_stain, color, (0.167, 0.067, 0.025))

        grime = s.mul(bottom_dirt, s.add(0.29, s.mul(streak, 0.51)))
        color = s.mix(grime, color, (0.032, 0.043, 0.039))

    if mode == "deck":
        transverse = s.periodic_distance(s.y, 1.52, 10.27)
        longitudinal = s.periodic_distance(s.x, 2.20, 1.10)
        seam_d = s.minimum(transverse, longitudinal)

        seam = s.inv(s.smooth(seam_d, 0.0015, 0.0047))
        weld = s.inv(s.smooth(
            s.absolute(s.sub(seam_d, 0.006)), 0.0005, 0.0032
        ))

        height = s.add(s.sub(height, s.mul(seam, 0.33)),
                       s.mul(weld, 0.26))
        color = s.mix(s.mul(seam, 0.75), color,
                      (0.022, 0.030, 0.030))

        lane = s.inv(s.smooth(s.absolute(s.x), 0.29, 0.80))
        traffic = s.mul(lane, s.smooth(mottling, 0.24, 0.65))
        color = s.mix(s.mul(traffic, 0.37), color,
                      (0.194, 0.220, 0.217))
        rough = s.sub(rough, s.mul(traffic, 0.115))

        along_wall = s.smooth(s.absolute(s.x), 2.68, 3.29)
        drains = s.inv(s.smooth(
            s.absolute(s.sub(s.absolute(s.x), 0.88)), 0.052, 0.22
        ))
        grime = s.maximum(along_wall, s.mul(drains, 0.70))
        grime = s.mul(grime, s.add(0.23, s.mul(mottling, 0.65)))
        color = s.mix(grime, color, (0.025, 0.035, 0.033))

        oil = s.mul(
            s.smooth(s.add(s.mul(broad, 0.72),
                           s.mul(mottling, 0.28)), 0.53, 0.67),
            s.smooth(grit, 0.25, 0.55)
        )
        color = s.mix(s.mul(oil, 0.51), color,
                      (0.034, 0.047, 0.043))
        rough = s.sub(rough, s.mul(oil, 0.15))
        height = s.add(height, s.mul(grit, 0.35))

    if mode == "chequer":
        # Alternating compressed lozenges in the normal and colour maps.
        cell = 0.038
        u = s.mul(s.x, 1.0 / cell)
        v = s.mul(s.y, 1.0 / cell)
        a = s.sub(s.fract(u), 0.5)
        b = s.sub(s.fract(v), 0.5)

        parity = s.fract(s.mul(
            s.add(s.math('FLOOR', u), s.math('FLOOR', v)), 0.5
        ))
        sign = s.sub(1.0, s.mul(parity, 4.0))
        rb = s.mul(b, sign)
        long_axis = s.absolute(s.add(a, rb))
        short_axis = s.absolute(s.sub(a, rb))
        diamond = s.add(s.mul(long_axis, 1.53),
                        s.mul(short_axis, 6.7))
        raised = s.inv(s.smooth(diamond, 0.72, 1.05))
        height = s.add(height, s.mul(raised, 1.45))
        color = s.mix(s.mul(raised, 0.48), color,
                      (0.345, 0.365, 0.356))
        metal = s.add(metallic, s.mul(raised, 0.15))
        rough = s.sub(rough, s.mul(raised, 0.13))

        walked = s.smooth(grain, 0.50, 0.72)
        color = s.mix(s.mul(walked, 0.19), color,
                      (0.33, 0.35, 0.35))

    if mode == "drain":
        # Recessed drain slots with intact plate margins.
        sx = s.absolute(s.sub(s.absolute(s.x), 0.88))
        sy = s.periodic_distance(s.y, 0.031, 10.90)
        lateral = s.smooth(sx, 0.047, 0.060)
        slot_d = s.add(s.mul(sy, 1.0 / 0.0064),
                       s.mul(lateral, 2.0))
        slots = s.mul(
            s.inv(s.smooth(slot_d, 0.68, 1.13)),
            s.smooth(dist, 0.008, 0.017)
        )
        color = s.mix(slots, color, (0.008, 0.013, 0.014))
        height = s.sub(height, s.mul(slots, 1.2))
        rough = s.add(rough, s.mul(slots, 0.17))

    if mode == "tray":
        hole_y = s.periodic_distance(s.y, 0.057, 0.015)
        hole_z = s.absolute(s.add(s.z, 0.332))
        perforation = s.maximum(
            s.mul(hole_y, 1.0 / 0.015),
            s.mul(hole_z, 1.0 / 0.008)
        )
        holes = s.inv(s.smooth(perforation, 0.64, 1.05))
        height = s.sub(height, s.mul(holes, 0.73))
        color = s.mix(s.mul(holes, 0.84), color,
                      (0.015, 0.022, 0.023))

    if mode == "glass":
        frost = s.smooth(mottling, 0.27, 0.74)
        color = s.mix(frost, (0.275, 0.328, 0.315),
                      (0.590, 0.608, 0.525))
        color = s.mix(s.mul(edge, 0.31), color,
                      (0.112, 0.150, 0.145))
        rough = s.add(0.34, s.mul(grit, 0.21))
        height = s.mul(grit, 0.16)
        return s.finish(color, 0.0, rough, height, 0.17, 0.00031)

    if mode in {"rubber", "cable"}:
        color = s.mix(mottling, tint(base, 0.62), tint(base, 1.39))
        color = s.mix(s.mul(salt, 0.20), color,
                      (0.175, 0.185, 0.164))
        height = s.add(s.mul(grit, 0.25), s.mul(grain, 0.10))
        return s.finish(color, 0.0, rough, height, 0.24, 0.00048)

    if mode in {"bright", "rail", "bolt"}:
        polish = s.smooth(
            s.add(s.mul(grain, 0.63), s.mul(mottling, 0.37)),
            0.31, 0.67
        )
        color = s.mix(polish, tint(base, 0.68), tint(base, 1.17))
        color = s.mix(s.mul(salt, 0.26), color,
                      (0.426, 0.445, 0.414))
        specks = s.mul(s.smooth(corrosion, 0.65, 0.77),
                       s.smooth(mottling, 0.44, 0.63))
        color = s.mix(s.mul(specks, 0.72), color,
                      (0.127, 0.062, 0.027))
        rough = s.sub(rough, s.mul(polish, 0.075))
        height = s.add(s.mul(grain, 0.23), s.mul(grit, 0.13))
        if mode == "bright":
            grooves = s.periodic_distance(s.x, 0.008, 0.003)
            grooves = s.inv(s.smooth(grooves, 0.0005, 0.0017))
            height = s.sub(height, s.mul(grooves, 0.37))
            color = s.mix(s.mul(grooves, 0.24), color,
                          (0.115, 0.133, 0.136))
        return s.finish(color, metallic, rough, height,
                        0.32, 0.00072 * bump_scale)

    # Broken paint edges, primer, embedded oxide and exposed steel.
    damage = s.add(
        s.add(s.mul(corrosion, 0.43), s.mul(mottling, 0.28)),
        s.add(s.mul(grit, 0.12), s.mul(edge, 0.31))
    )
    chips = s.mul(
        s.smooth(damage, 0.60, 0.72),
        min(1.0, wear)
    )
    oxide = s.mul(
        chips,
        s.smooth(s.add(s.mul(streak, 0.59),
                       s.mul(corrosion, 0.41)), 0.40, 0.63)
    )

    exposed = s.mul(
        s.smooth(s.add(damage, s.mul(fine_edge, 0.15)), 0.73, 0.85),
        min(1.0, wear)
    )

    paint_primer = (0.175, 0.075, 0.040)
    rust = s.mix(corrosion, (0.063, 0.022, 0.009),
                 (0.275, 0.086, 0.022))

    color = s.mix(chips, color, paint_primer)
    color = s.mix(oxide, color, rust)
    color = s.mix(exposed, color, (0.206, 0.231, 0.229))

    metal = s.add(s.mul(metal, s.inv(chips)), s.mul(exposed, 0.84))
    rough = s.add(rough, s.mul(oxide, 0.17))
    rough = s.sub(rough, s.mul(exposed, 0.14))
    height = s.sub(height, s.mul(chips, 0.30))
    height = s.add(height, s.mul(oxide, 0.19))

    color = s.mix(s.mul(salt, 0.29), color,
                  (0.520, 0.518, 0.455))
    rough = s.add(rough, s.mul(salt, 0.12))

    scratches = s.mul(s.smooth(grain, 0.67, 0.76),
                      s.smooth(mottling, 0.36, 0.59))
    color = s.mix(s.mul(scratches, 0.30), color,
                  (0.262, 0.280, 0.272))
    height = s.sub(height, s.mul(scratches, 0.16))

    rough = s.maximum(0.16, s.minimum(0.94, rough))
    metal = s.maximum(0.0, s.minimum(1.0, metal))

    return s.finish(color, metal, rough, height,
                    0.43, 0.00195 * bump_scale)


WALL = marine_finish(
    "NB_01_Aged_ivory_lining", (0.494, 0.521, 0.474),
    0.035, 0.53, "wall", 0.83
)
BULK = marine_finish(
    "NB_02_Bulkhead_enamel", (0.444, 0.480, 0.449),
    0.035, 0.54, "bulkhead", 0.93
)
RIB = marine_finish(
    "NB_03_Frame_enamel", (0.330, 0.387, 0.367),
    0.045, 0.52, "paint", 0.96
)
DECK = marine_finish(
    "NB_04_Wet_non_skid", (0.104, 0.137, 0.142),
    0.09, 0.51, "deck", 0.95, 1.23
)
DRAIN = marine_finish(
    "NB_05_Galvanized_drain_plates", (0.163, 0.192, 0.191),
    0.63, 0.44, "drain", 0.73, 1.30
)
ANGLE = marine_finish(
    "NB_06_Walkway_edge_steel", (0.203, 0.228, 0.222),
    0.70, 0.40, "paint", 0.74
)
BUFF = marine_finish(
    "NB_07_Worn_orange_buff", (0.485, 0.181, 0.040),
    0.045, 0.48, "paint", 1.0
)
DARK = marine_finish(
    "NB_08_Grey_green_structural_steel", (0.074, 0.117, 0.128),
    0.12, 0.47, "paint", 1.0
)
STAIR = marine_finish(
    "NB_09_Folded_tread_pan", (0.102, 0.139, 0.143),
    0.43, 0.48, "paint", 1.0
)
CHECK = marine_finish(
    "NB_10_Walked_chequer", (0.136, 0.171, 0.174),
    0.62, 0.45, "chequer", 0.93, 1.75
)
NOSE = marine_finish(
    "NB_11_Bright_non_slip_nosing", (0.455, 0.487, 0.475),
    0.91, 0.30, "bright", 0.5
)
HAND = marine_finish(
    "NB_12_Hand_polished_tube", (0.365, 0.405, 0.409),
    0.93, 0.285, "rail", 0.5
)
BOLT = marine_finish(
    "NB_13_Cadmium_fasteners", (0.291, 0.309, 0.296),
    0.86, 0.36, "bolt", 0.6
)
PIPE = marine_finish(
    "NB_14_Service_pipe_enamel", (0.247, 0.313, 0.300),
    0.11, 0.45, "paint", 0.91
)
CLAMP = marine_finish(
    "NB_15_Oxidized_pipe_clamps", (0.142, 0.170, 0.163),
    0.61, 0.47, "paint", 0.98
)
TRAY = marine_finish(
    "NB_16_Cable_tray", (0.222, 0.244, 0.233),
    0.57, 0.43, "tray", 0.88
)
CABLE = marine_finish(
    "NB_17_Armoured_cable", (0.019, 0.027, 0.029),
    0.0, 0.57, "cable"
)
GASKET = marine_finish(
    "NB_18_Neoprene", (0.012, 0.018, 0.017),
    0.0, 0.69, "rubber"
)
LAMP = marine_finish(
    "NB_19_Fixture_housing", (0.350, 0.398, 0.363),
    0.16, 0.48, "paint", 0.84
)
GLASS = marine_finish(
    "NB_20_Dull_opal_glass", (0.465, 0.495, 0.451),
    0.0, 0.44, "glass"
)
CAGE = marine_finish(
    "NB_21_Lamp_guard", (0.100, 0.125, 0.119),
    0.53, 0.43, "paint", 0.97
)

# ----------------------------------------------------------------------
# Closed solid mesh construction
# ----------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_details = []
face_smoothing = []
corner_positions = []
corner_extents = []
triangle_count = 0


def vertex(co):
    vertices.append(tuple(co))
    return len(vertices) - 1


def face(indices, mat, detail=0.5, smooth=False):
    global triangle_count
    ids = tuple(indices)
    if len(ids) < 3:
        raise ValueError("Degenerate polygon")

    faces.append(ids)
    face_materials.append(mat)
    face_details.append(float(detail))
    face_smoothing.append(bool(smooth))
    triangle_count += len(ids) - 2

    # Real-distance face coordinates for edge wear, independent of UVs.
    # Curved facets deliberately share a neutral edge-wear value.
    if len(ids) == 4 and not smooth:
        p = [Vector(vertices[i]) for i in ids]
        u = (p[1] - p[0]).length * 0.5
        v = (p[3] - p[0]).length * 0.5
        corner_positions.extend((
            (-u, -v, 0.0),
            ( u, -v, 0.0),
            ( u,  v, 0.0),
            (-u,  v, 0.0),
        ))
        corner_extents.extend([(u, v, 0.0)] * 4)
    else:
        corner_positions.extend([(0.0, 0.0, 0.0)] * len(ids))
        corner_extents.extend([(1.0, 1.0, 0.0)] * len(ids))


def section_point(axis, distance, point):
    u, v = point
    if axis == 'X':
        return (distance, u, v)
    if axis == 'Y':
        return (u, distance, v)
    return (u, v, distance)


def prism(axis, low, high, profile, mat, detail=0.5,
          edge_mats=None, edge_details=None,
          cap_mat=None, cap_detail=None):
    if high <= low:
        raise ValueError("Invalid extrusion length")

    n = len(profile)
    area = sum(
        profile[i][0] * profile[(i + 1) % n][1]
        - profile[(i + 1) % n][0] * profile[i][1]
        for i in range(n)
    )

    if abs(area) < 1.0e-12:
        raise ValueError("Zero area section")

    direction = area * (-1.0 if axis == 'Y' else 1.0)
    a = [vertex(section_point(axis, low, p)) for p in profile]
    b = [vertex(section_point(axis, high, p)) for p in profile]

    cm = mat if cap_mat is None else cap_mat
    cd = detail if cap_detail is None else cap_detail

    if direction > 0.0:
        face(reversed(a), cm, cd)
        face(b, cm, cd)
    else:
        face(a, cm, cd)
        face(reversed(b), cm, cd)

    for i in range(n):
        j = (i + 1) % n
        ids = [a[i], a[j], b[j], b[i]]
        if direction < 0.0:
            ids.reverse()
        fm = mat if edge_mats is None else edge_mats.get(i, mat)
        fd = detail if edge_details is None else edge_details.get(i, detail)
        face(ids, fm, fd)


def box(center, size, mat, detail=0.5, surface=None):
    x, y, z = center
    dx, dy, dz = (c * 0.5 for c in size)
    if min(dx, dy, dz) <= 0.0:
        raise ValueError("Invalid box dimensions")

    ids = [
        vertex((x - dx, y - dy, z - dz)),
        vertex((x + dx, y - dy, z - dz)),
        vertex((x + dx, y + dy, z - dz)),
        vertex((x - dx, y + dy, z - dz)),
        vertex((x - dx, y - dy, z + dz)),
        vertex((x + dx, y - dy, z + dz)),
        vertex((x + dx, y + dy, z + dz)),
        vertex((x - dx, y + dy, z + dz)),
    ]

    planes = (
        ('bottom', (0, 3, 2, 1)),
        ('top',    (4, 5, 6, 7)),
        ('front',  (0, 1, 5, 4)),
        ('right',  (1, 2, 6, 5)),
        ('back',   (2, 3, 7, 6)),
        ('left',   (3, 0, 4, 7)),
    )
    for key, order in planes:
        fm, fd = mat, detail
        if surface and key in surface:
            fm, fd = surface[key]
        face([ids[i] for i in order], fm, fd)


def sweep(points, radius, sides, mat, detail=0.5,
          basis=None, smooth=True, phase=0.0, cap_mat=None,
          cap_detail=None):
    path = [Vector(p) for p in points]
    if len(path) < 2:
        raise ValueError("Tube needs at least two stations")

    tangents = []
    for i in range(len(path)):
        if i == 0:
            t = (path[1] - path[0]).normalized()
        elif i == len(path) - 1:
            t = (path[-1] - path[-2]).normalized()
        else:
            before = (path[i] - path[i - 1]).normalized()
            after = (path[i + 1] - path[i]).normalized()
            t = (before + after).normalized()
        tangents.append(t)

    if basis is None:
        t = tangents[0]
        basis = (1.0, 0.0, 0.0) if abs(t.x) < 0.85 else (0.0, 1.0, 0.0)

    reference = Vector(basis)
    rings = []
    for i, (p, t) in enumerate(zip(path, tangents)):
        u = (reference - t * reference.dot(t)).normalized()
        if u.length_squared < 0.5:
            raise ValueError("Invalid tube reference direction")
        v = t.cross(u).normalized()
        r = radius[i] if isinstance(radius, (tuple, list)) else radius
        ring = []
        for j in range(sides):
            a = 2.0 * math.pi * j / sides + phase
            ring.append(vertex(
                p + u * (r * math.cos(a)) + v * (r * math.sin(a))
            ))
        rings.append(ring)
        reference = u

    cm = mat if cap_mat is None else cap_mat
    cd = detail if cap_detail is None else cap_detail
    face(reversed(rings[0]), cm, cd)
    face(rings[-1], cm, cd)

    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            face((a[i], a[j], b[j], b[i]), mat, detail, smooth)


def tube(a, b, radius, mat, detail=0.5, sides=8,
         smooth=True, phase=0.0, cap_mat=None):
    sweep((a, b), radius, sides, mat, detail,
          smooth=smooth, phase=phase, cap_mat=cap_mat)


def bolt(a, b, radius=0.018, detail=1.0):
    tube(a, b, radius, BOLT, detail, 6, False,
         random.uniform(0.0, math.pi / 3.0))


# ----------------------------------------------------------------------
# Lower passage shell and framed steel lining
# ----------------------------------------------------------------------

box(
    (0.0, -20.38, -2.91), (6.68, 20.68, 0.12),
    DECK, 0.23,
    {"top": (DECK, 1.0), "bottom": (DARK, 0.15)}
)

for sign in (-1, 1):
    inside = "right" if sign < 0 else "left"
    outside = "left" if sign < 0 else "right"

    box(
        (sign * 3.36, -20.39, -1.43),
        (0.09, 20.72, 2.85), WALL, 0.27,
        {
            inside: (WALL, 0.5),
            outside: (RIB, 0.15),
            "top": (RIB, 0.15)
        }
    )

box(
    (0.0, -30.72, -1.42), (6.65, 0.11, 2.83),
    BULK, 0.27,
    {"back": (BULK, 0.5), "front": (RIB, 0.15)}
)
box(
    (0.0, -10.12, -1.44), (6.60, 0.04, 2.68),
    BULK, 0.3,
    {"front": (BULK, 0.5)}
)

frame_stations = [-10.32 - 1.09 * i for i in range(19)]

for sign in (-1, 1):
    for y in frame_stations:
        box(
            (sign * 3.26, y, -1.43), (0.14, 0.09, 2.72),
            RIB, 0.35
        )
        box(
            (sign * 3.18, y, -1.43), (0.03, 0.18, 2.72),
            RIB, 0.5
        )

    # Continuous heel angle ties the vertical frames into the deck.
    box(
        (sign * 3.247, -20.39, -2.815),
        (0.163, 20.55, 0.078), DARK, 0.5
    )

beam_stations = (
    -10.27, -11.79, -13.31, -14.83, -16.35,
    -17.87, -19.39, -20.91, -22.43, -25.47
)

for y in beam_stations:
    depth = 0.10 if y in (-11.79, -20.91) else 0.11
    box(
        (-0.03, y, -0.21), (6.47, depth, 0.16),
        RIB, 0.23,
        {"bottom": (RIB, 0.30)}
    )

short_beams = (-23.95, -26.99, -28.51, -30.03)
for y in short_beams:
    box(
        (-1.14, y, -0.20), (3.88, 0.11, 0.13),
        RIB, 0.23
    )

# Longitudinal carlings support the cropped beams beside the stairwell.
box((-3.130, -20.39, -0.171), (0.143, 20.50, 0.132),
    RIB, 0.20)
box((0.754, -20.39, -0.169), (0.108, 20.50, 0.130),
    RIB, 0.23)

# ----------------------------------------------------------------------
# Removable walkway drain covers and retaining angles
# ----------------------------------------------------------------------

for sign, count in ((1, 14), (-1, 18)):
    for i in range(count):
        y = -10.90 - 1.14 * i

        box(
            (sign * 0.88, y, -2.840),
            (0.16, 1.02, 0.02), DRAIN, 0.5,
            {
                "top": (DRAIN, 1.0),
                "bottom": (DARK, 0.15)
            }
        )
        box(
            (sign * 0.68, y, -2.840),
            (0.05, 1.06, 0.02), ANGLE, 0.5,
            {
                "top": (ANGLE, 1.0),
                "bottom": (DARK, 0.15)
            }
        )

# ----------------------------------------------------------------------
# Transverse partitions and open door coamings
# ----------------------------------------------------------------------

door_stations = (-15.75, -20.05)

for y in door_stations:
    for sign in (-1, 1):
        box(
            (sign * 2.02, y, -1.43),
            (2.64, 0.12, 2.72), BULK, 0.5
        )

    box(
        (0.0, y, -0.35),
        (1.40, 0.14, 0.52), RIB, 0.5
    )

    # Solid expanded lintel with clear, uninterrupted decal surfaces.
    box(
        (0.0, y, -0.42),
        (1.34, 0.224, 0.26), RIB, 0.5,
        {
            "front": (RIB, 0.5),
            "back": (RIB, 0.5),
            "bottom": (DARK, 0.5)
        }
    )

    for sign in (-1, 1):
        x = sign * 0.70
        box((x, y, -1.73), (0.09, 0.15, 2.24),
            BUFF, 1.0)

        box(
            (sign * 0.663, y, -1.735),
            (0.014, 0.158, 2.218), GASKET, 1.0
        )

        # Replaceable rubbing plates protect the opening at hip height.
        box(
            (x, y, -1.77),
            (0.11, 0.18, 0.85), ANGLE, 1.0
        )

        for side in (-1, 1):
            bolt(
                (x, y + side * 0.086, -1.448),
                (x, y + side * 0.101, -1.448),
                0.016, 1.0
            )

# ----------------------------------------------------------------------
# Long service pipes, split-band collars and overhead hangers
# ----------------------------------------------------------------------

clamp_stations = [-10.41 - 1.16 * i for i in range(18)]

for sign in (-1, 1):
    x = sign * 2.76

    tube(
        (x, -30.54, -0.49), (x, -10.12, -0.49),
        0.075, PIPE, 0.30, 12
    )

    box(
        (x, -20.34, -0.251),
        (0.077, 20.42, 0.086), RIB, 0.20
    )

    for y in clamp_stations:
        tube(
            (x, y - 0.030, -0.49),
            (x, y + 0.030, -0.49),
            0.100, CLAMP, 0.30, 8
        )
        box(
            (x, y, -0.343),
            (0.043, 0.044, 0.131), CLAMP, 0.25
        )

# ----------------------------------------------------------------------
# Overhead folded cable trays and armoured multicore cables
# ----------------------------------------------------------------------

for sign in (-1, 1):
    x = sign * 1.145
    start = -30.49 if sign < 0 else -25.58
    end = -10.17

    # Inverted tray with folded sides and a real steel roof.
    tray_section = (
        (x - 0.115, -0.394),
        (x - 0.115, -0.245),
        (x + 0.115, -0.245),
        (x + 0.115, -0.394),
        (x + 0.101, -0.394),
        (x + 0.101, -0.259),
        (x - 0.101, -0.259),
        (x - 0.101, -0.394),
    )
    prism('Y', start, end, tray_section, TRAY, 0.25)

    for offset, radius in ((-0.063, 0.026),
                           (0.0, 0.031),
                           (0.063, 0.026)):
        tube(
            (x + offset, start - 0.008, -0.348),
            (x + offset, end + 0.008, -0.348),
            radius, CABLE, 0.30, 6
        )

    for i in range(12):
        t = (i + 0.25) / 11.50
        y = start + (end - start) * t
        box(
            (x, y, -0.376),
            (0.231, 0.027, 0.019), CLAMP, 0.30
        )

# ----------------------------------------------------------------------
# Companion ladder, rungs, wall stand-offs and returning grab rails
# ----------------------------------------------------------------------

ladder_x = (-2.38, -3.27)
ladder_y = -10.47

for x in ladder_x:
    tube(
        (x, ladder_y, -2.85),
        (x, ladder_y, 0.908),
        0.045, BUFF, 1.0, 10
    )

    for z in (-2.66, -0.16):
        tube(
            (x, -10.475, z),
            (x, -10.137, z),
            0.040, CLAMP, 0.5, 6
        )
        box(
            (x, -10.150, z),
            (0.128, 0.034, 0.144), RIB, 0.5
        )

    # Bent pipe returns at main deck level.
    return_path = [
        (x, -10.470, 0.855),
        (x, -10.470, 0.880),
        (x, -10.47804, 0.910),
        (x, -10.500, 0.93196),
        (x, -10.530, 0.940),
        (x, -11.300, 0.940),
        (x, -11.34243, 0.92243),
        (x, -11.360, 0.880),
        (x, -11.360, 0.000),
    ]
    sweep(return_path, 0.030, 8, HAND, 1.0,
          basis=(1.0, 0.0, 0.0))

rung_heights = (
    -2.64, -2.37, -2.09, -1.81, -1.54, -1.27,
    -0.99, -0.72, -0.44, -0.17, 0.11
)

for z in rung_heights:
    tube(
        (-3.275, ladder_y, z), (-2.385, ladder_y, z),
        0.040, HAND, 1.0, 8
    )

# ----------------------------------------------------------------------
# Opaque opal work lights in steel guards
# ----------------------------------------------------------------------

central_lamps = (
    -11.53, -14.21, -16.95, -19.04,
    -21.54, -24.16, -26.16, -29.14
)
port_lamps = (
    -11.53, -14.21, -16.95, -19.04, -21.54, -24.16
)
starboard_lamps = (
    -11.53, -14.21, -16.95, -19.04,
    -21.54, -26.16, -29.14
)

# Longitudinal wiring and mounting channels.
for x, y0, y1, ztop, zbottom in (
    (0.0, -30.08, -20.158, -0.237, -0.373),
    (0.0, -19.942, -15.858, -0.237, -0.373),
    (0.0, -15.642, -10.220, -0.237, -0.373),
    (1.77, -25.50, -10.220, -0.237, -0.338),
    (-1.77, -30.08, -10.220, -0.237, -0.338),
):
    box(
        (x, (y0 + y1) * 0.5, (ztop + zbottom) * 0.5),
        (0.046, y1 - y0, ztop - zbottom), RIB, 0.23
    )


def work_light(x, y, central):
    length = 1.12 if central else 0.74
    top = -0.370 if central else -0.335
    housing_bottom = -0.447 if central else -0.402
    low = -0.475 if central else -0.425
    dw = 0.090

    profile = (
        (x - dw, top),
        (x + dw, top),
        (x + dw, housing_bottom),
        (x + 0.066, housing_bottom),
        (x + 0.064, low + 0.010),
        (x + 0.052, low),
        (x - 0.052, low),
        (x - 0.064, low + 0.010),
        (x - 0.066, housing_bottom),
        (x - dw, housing_bottom),
    )

    prism(
        'Y', y - length * 0.5, y + length * 0.5,
        profile, LAMP, 0.25,
        edge_mats={
            2: CAGE, 3: GLASS, 4: GLASS,
            5: GLASS, 6: GLASS, 7: GLASS, 8: CAGE
        },
        edge_details={
            3: 0.30, 4: 0.30, 5: 0.30, 6: 0.30, 7: 0.30
        },
        cap_mat=LAMP, cap_detail=0.25
    )

    guard_count = 4 if central else 3
    for i in range(guard_count):
        t = i / (guard_count - 1)
        gy = y + (t - 0.5) * (length - 0.036)
        end_guard = i == 0 or i == guard_count - 1
        gz = low + (0.007 if end_guard else -0.001)
        gh = 0.030 if end_guard else 0.013
        box(
            (x, gy, gz), (0.144, 0.013, gh),
            CAGE, 0.30
        )

    box(
        (x, y, low - 0.006),
        (0.011, length - 0.016, 0.011),
        CAGE, 0.30
    )


for y in central_lamps:
    work_light(0.0, y, True)

for y in port_lamps:
    work_light(1.77, y, False)

for y in starboard_lamps:
    work_light(-1.77, y, False)

# ----------------------------------------------------------------------
# Open folded stair flights
# ----------------------------------------------------------------------

def stair_flight(cx, foot, head, base, landing, width, count):
    run = head - foot
    rise = (landing - base) / count
    going = run / count
    slope = (landing - base) / run
    half = width * 0.5

    def datum(y):
        return base + (y - foot) * slope

    # Each pan is a single closed folded section. Its top, leading edge,
    # trailing edge and side extents are the full walking envelope.
    for i in range(count):
        y0 = foot + run * i / count
        y1 = foot + run * (i + 1) / count
        z = base + (landing - base) * (i + 1) / count

        pan = (
            (y0,         z - 0.052),
            (y0,         z - 0.020),
            (y0,         z - 0.006),
            (y0 + 0.006, z),
            (y0 + 0.042, z),
            (y1 - 0.005, z),
            (y1,         z - 0.005),
            (y1,         z - 0.036),
            (y1 - 0.006, z - 0.036),
            (y1 - 0.006, z - 0.008),
            (y0 + 0.009, z - 0.008),
            (y0 + 0.009, z - 0.052),
        )

        prism(
            'X', cx - half, cx + half,
            pan, STAIR, 0.5,
            edge_mats={
                0: STAIR,
                1: NOSE,
                2: NOSE,
                3: NOSE,
                4: CHECK,
                5: ANGLE,
                6: STAIR,
                9: STAIR,
            },
            edge_details={
                0: 1.0, 1: 1.0, 2: 1.0, 3: 1.0,
                4: 1.0, 5: 1.0, 6: 0.5,
                7: 0.3, 8: 0.3, 9: 0.3, 10: 0.5, 11: 0.5
            },
            cap_mat=STAIR, cap_detail=0.5
        )

        # Folded side cleats and external hexagonal tread fasteners.
        for sign in (-1, 1):
            x = cx + sign * half
            box(
                (x - sign * 0.006,
                 (y0 + y1) * 0.5,
                 z - 0.030),
                (0.014, going - 0.014, 0.048),
                STAIR, 0.5
            )
            by = y0 + going * 0.53
            bolt(
                (x + sign * 0.006, by, z - 0.031),
                (x + sign * 0.024, by, z - 0.031),
                0.019, 1.0
            )

    for sign in (-1, 1):
        x = cx + sign * half
        inner = x - sign * 0.002
        outer = x + sign * 0.013
        xlo, xhi = sorted((inner, outer))

        # Sloped web with a horizontal heel cut at the lower deck.
        clip = foot + 0.146 / slope

        web = (
            (foot, base + 0.006),
            (clip, base + 0.006),
            (head, landing - 0.140),
            (head, landing + 0.151),
            (foot, base + 0.151),
        )
        prism('X', xlo, xhi, web, DARK, 0.5,
              edge_mats={3: BUFF}, cap_detail=0.5)

        fl0, fl1 = sorted((
            x + sign * 0.003,
            x + sign * 0.064
        ))

        top_flange = (
            (foot, base + 0.137),
            (head, landing + 0.137),
            (head, landing + 0.154),
            (foot, base + 0.154),
        )
        prism('X', fl0, fl1, top_flange, BUFF, 0.5,
              edge_details={2: 1.0})

        bottom_flange = (
            (clip, base + 0.003),
            (head, landing - 0.143),
            (head, landing - 0.126),
            (clip, base + 0.020),
        )
        prism('X', fl0, fl1, bottom_flange, DARK, 0.5)

        # Welded deck shoes and landing connection plates.
        box(
            (x + sign * 0.026, foot + 0.086, base + 0.009),
            (0.105, 0.172, 0.018), DARK, 0.5
        )
        box(
            (x + sign * 0.025, head - 0.052, landing - 0.018),
            (0.101, 0.104, 0.032), DARK, 0.5
        )

        rail_x = x + sign * 0.036
        start = foot + 0.081
        end = head - 0.064
        rail_height = 1.050
        top_level = landing + 0.975

        def rail_z(y):
            return datum(y) + rail_height

        def post_base(y):
            return datum(y) + 0.108

        # Continuous hand tube with radiused bends at both returns.
        # All bends lie in the longitudinal vertical plane.
        b0 = start + 0.068
        b1 = end - 0.181
        b2 = end - 0.082
        z0 = rail_z(start)
        z1 = rail_z(b1)

        def quadratic(a, control, b, t):
            t1 = 1.0 - t
            return (
                t1 * t1 * a[0] + 2.0 * t1 * t * control[0]
                + t * t * b[0],
                t1 * t1 * a[1] + 2.0 * t1 * t * control[1]
                + t * t * b[1]
            )

        lower_a = (start, z0 - 0.086)
        lower_c = (start, z0)
        lower_b = (b0, rail_z(b0))

        upper_a = (b1, z1)
        upper_c = (b1 + 0.055, top_level)
        upper_b = (b2, top_level)

        rail_profile = [
            (start, post_base(start)),
            lower_a,
            quadratic(lower_a, lower_c, lower_b, 0.50),
            lower_b,
            upper_a,
            quadratic(upper_a, upper_c, upper_b, 0.50),
            upper_b,
        ]

        bend_radius = end - b2
        bend_cz = top_level - bend_radius

        for angle in (60.0, 30.0, 0.0):
            a = math.radians(angle)
            rail_profile.append((
                b2 + bend_radius * math.cos(a),
                bend_cz + bend_radius * math.sin(a)
            ))

        rail_profile.append((end, post_base(end)))

        sweep(
            [(rail_x, y, z) for y, z in rail_profile],
            0.025, 10, HAND, 1.0, basis=(1.0, 0.0, 0.0),
            cap_mat=CLAMP, cap_detail=0.5
        )

        post_stations = [
            start,
            start + (end - start) / 3.0,
            start + (end - start) * 2.0 / 3.0,
            end
        ]

        for j, y in enumerate(post_stations):
            if j in (1, 2):
                tube(
                    (rail_x, y, post_base(y)),
                    (rail_x, y, rail_z(y) + 0.006),
                    0.0215, HAND, 1.0, 8
                )

            tube(
                (rail_x, y, datum(y) + 0.127),
                (rail_x, y, datum(y) + 0.204),
                0.033, CLAMP, 0.5, 8
            )

        # Welded intermediate guard rail.
        tube(
            (rail_x, start, datum(start) + 0.564),
            (rail_x, end, datum(end) + 0.564),
            0.0175, HAND, 0.5, 8
        )


for flight in FLIGHTS:
    stair_flight(*flight)

# ----------------------------------------------------------------------
# Final single static mesh, face-density mask and validation
# ----------------------------------------------------------------------

if triangle_count > 12000:
    raise RuntimeError(
        "NorthboundStairs exceeds triangle budget: %d" % triangle_count
    )

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for polygon, mat, detail, smooth in zip(
        mesh.polygons, face_materials, face_details, face_smoothing):
    polygon.material_index = mat
    polygon.use_smooth = smooth

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", face_details)

position_attribute = mesh.attributes.new(
    name="plate_position", type='FLOAT_VECTOR', domain='CORNER'
)
extent_attribute = mesh.attributes.new(
    name="plate_extent", type='FLOAT_VECTOR', domain='CORNER'
)

position_attribute.data.foreach_set(
    "vector", [component for p in corner_positions for component in p]
)
extent_attribute.data.foreach_set(
    "vector", [component for p in corner_extents for component in p]
)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 12000:
    raise RuntimeError(
        "Evaluated triangle budget exceeded: %d" % len(mesh.loop_triangles)
    )

# All components are closed solids. Rechecking the topology without
# welding intersections preserves the separate folded plates and tubes.
check = bmesh.new()
check.from_mesh(mesh)
if any(not edge.is_manifold for edge in check.edges):
    check.free()
    raise RuntimeError("An open or non-manifold component was generated")
check.free()

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = len(mesh.loop_triangles)
obj["texture_set_resolution"] = 2048
obj["coordinate_system"] = "Ship local metres, Z up, bow -Y"
obj["lower_deck_z"] = LOWER
obj["main_deck_z"] = MAIN
obj["flight_1_run"] = [-8.885, -6.660]
obj["flight_2_run"] = [-29.790, -27.050]
obj["reconstructed_tread_width"] = 1.120
obj["reconstructed_risers_per_flight"] = 13

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
