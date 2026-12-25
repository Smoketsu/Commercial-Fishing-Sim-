import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(18473)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
V = Vector

Z = V((0.0, 0.0, 1.0))
yaw = -math.atan(0.05 / 0.72)
X = V((cos(yaw), sin(yaw), 0.0))
Y = V((-sin(yaw), cos(yaw), 0.0))
C = V((0.09, 0.345, 1.43))

FLOOR = 0.650
HOSE_RADIUS = 0.025
PITCH = 0.051
EXIT_ANGLE = -0.345
CRANK_ANGLE = 2.760
FOOT_TOP = 0.685


def P(x, y, z):
    return C + X * x + Y * y + Z * z


def F(x, y, h):
    return P(x, y, h - C.z)


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Bakeable object-space materials
# ---------------------------------------------------------------------------

materials = []


class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        tree = self.material.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.count = 0

        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 1900, 100)
        output = self.node("ShaderNodeOutputMaterial", 2220, 100)
        self.links.new(self.bsdf.outputs["BSDF"], output.inputs["Surface"])

        tc = self.node("ShaderNodeTexCoord", -2300, 100)
        self.coord = tc.outputs["Object"]

        sep = self.node("ShaderNodeSeparateXYZ", -2070, -120)
        self.put(self.coord, sep.inputs[0])
        self.x = sep.outputs[0]
        self.y = sep.outputs[1]
        self.z = sep.outputs[2]

        self.index = len(materials)
        materials.append(self.material)

    def node(self, kind, x=None, y=None):
        n = self.nodes.new(kind)
        if x is None:
            x = -1750 + 245 * (self.count % 14)
            y = 1550 - 270 * (self.count // 14)
            self.count += 1
        n.location = (x, y)
        return n

    def put(self, value, socket):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(a, n.inputs[0])
        if b is not None:
            self.put(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def abs(self, a):
        return self.op("ABSOLUTE", a)

    def inv(self, a):
        return self.sub(1.0, a)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def ramp(self, value, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        self.put(value, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs[0]

    def band(self, value, center, inner, outer):
        return self.inv(self.ramp(
            self.abs(self.sub(value, center)), inner, outer))

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(a, n.inputs[0])
        self.put(b, n.inputs[1])
        if operation == "DOT_PRODUCT":
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def local(self, axis):
        return self.sub(
            self.vector("DOT_PRODUCT", self.coord, tuple(axis)),
            C.dot(axis))

    def scaled(self, xyz):
        return self.vector("MULTIPLY", self.coord, xyz)

    def noise(self, scale, detail=3.0, roughness=0.67,
              distortion=0.0, vector=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        self.put(self.coord if vector is None else vector,
                 n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, scale, feature="F1", vector=None):
        n = self.node("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = "3D"
        n.feature = feature
        self.put(self.coord if vector is None else vector,
                 n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 0.95
        return n

    def mix(self, a, b, f):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        self.put(f, n.inputs[0])
        self.put(a, n.inputs[1])
        self.put(b, n.inputs[2])
        return n.outputs[0]

    def blend(self, a, b, f):
        return self.add(self.mul(a, self.inv(f)), self.mul(b, f))

    def weighted(self, *pairs):
        result = 0.0
        for value, weight in pairs:
            result = self.add(result, self.mul(value, weight))
        return result

    def finish(self, color, metallic, roughness, height,
               strength=0.28, distance=0.001):
        self.put(color, self.bsdf.inputs["Base Color"])
        self.put(metallic, self.bsdf.inputs["Metallic"])
        self.put(roughness, self.bsdf.inputs["Roughness"])

        bump = self.node("ShaderNodeBump", 1630, -200)
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.put(height, bump.inputs["Height"])
        self.put(bump.outputs["Normal"], self.bsdf.inputs["Normal"])
        return self.index


def metal_material(name, kind):
    s = Surface(name)

    broad = s.noise(3.73, 4.0, 0.68, 0.35)
    patch = s.noise(13.7, 4.5, 0.70, 0.43)
    grain = s.noise(47.0, 4.0, 0.72, 0.27)
    grit = s.noise(137.0, 3.0, 0.71, 0.17)
    fine = s.noise(384.0, 2.0, 0.65)

    runs = s.noise(1.0, 3.4, 0.72, 0.28,
                   s.scaled((113.0, 139.0, 5.4)))
    scratches = s.noise(1.0, 2.6, 0.68, 0.23,
                        s.scaled((315.0, 36.0, 224.0)))

    signed_x = s.local(X)
    lx = s.abs(signed_x)
    ly = s.local(Y)
    lz = s.sub(s.z, C.z)
    radius = s.op("SQRT", s.add(s.mul(ly, ly), s.mul(lz, lz)))

    low = s.inv(s.ramp(s.z, 0.69, 1.02))
    wet = s.ramp(s.add(broad, s.mul(0.19, runs)), 0.55, 0.79)

    rust = 0.0
    bare = 0.0
    extra_height = 0.0
    salt_strength = 0.18

    if kind == "zinc":
        vor = s.voronoi(116.0)
        bw = s.node("ShaderNodeRGBToBW")
        s.put(vor.outputs["Color"], bw.inputs["Color"])
        flake = bw.outputs[0]

        base = s.mix((0.091, 0.109, 0.113, 1.0),
                     (0.225, 0.246, 0.246, 1.0),
                     s.ramp(broad, 0.23, 0.79))

        base = s.mix(base, (0.285, 0.307, 0.304, 1.0),
                     s.mul(0.115, flake))

        axial = s.abs(s.sub(lx, 0.462))
        depth = s.abs(s.sub(ly, 0.014))

        foot = s.band(s.z, 0.678, 0.017, 0.049)
        foot_end = s.band(depth, 0.420, 0.004, 0.036)
        foot_edge = s.band(axial, 0.083, 0.003, 0.014)
        lower_cut = s.band(s.z, FLOOR, 0.003, 0.021)

        leg_at_foot = s.band(depth, 0.298, 0.029, 0.068)
        weld = s.mul(s.band(s.z, FOOT_TOP, 0.009, 0.041),
                     leg_at_foot)

        bolt_dx = s.sub(lx, 0.462)
        bolt_dy = s.sub(depth, 0.374)
        bolt_dist = s.op("SQRT", s.add(
            s.mul(bolt_dx, bolt_dx), s.mul(bolt_dy, bolt_dy)))

        bolt_bleed = s.mul(
            s.inv(s.ramp(bolt_dist, 0.014, 0.059)),
            foot)

        saddle = s.band(s.z, 1.331, 0.013, 0.049)
        leg_edge = s.band(axial, 0.044, 0.002, 0.011)

        channel_depth = s.add(
            0.054,
            s.mul(0.374, s.sub(1.336, s.z)))

        channel_corner = s.band(
            s.abs(s.sub(depth, channel_depth)), 0.031, 0.003, 0.016)

        joint = s.maximum(weld, bolt_bleed)
        joint = s.maximum(joint, s.mul(0.86, saddle))
        cut = s.maximum(foot_end, foot_edge)
        cut = s.mul(cut, foot)
        cut = s.maximum(cut, lower_cut)

        drip = s.mul(
            s.ramp(runs, 0.529, 0.638),
            s.band(s.z, 1.196, 0.062, 0.188))
        drip = s.mul(drip, s.maximum(0.27, leg_edge))

        field = s.weighted(
            (patch, 0.31), (grain, 0.28),
            (grit, 0.19), (runs, 0.22))

        field = s.add(field, s.mul(0.181, joint))
        field = s.add(field, s.mul(0.145, cut))
        field = s.add(field, s.mul(0.057, leg_edge))
        field = s.add(field, s.mul(0.047, low))
        field = s.add(field, s.mul(0.104, drip))

        rust = s.ramp(field, 0.643, 0.674)
        stain = s.ramp(field, 0.560, 0.660)

        bloom_field = s.weighted(
            (patch, 0.21), (grain, 0.48),
            (grit, 0.23), (fine, 0.08))

        bloom = s.ramp(bloom_field, 0.477, 0.628)

        color = s.mix(base, (0.411, 0.430, 0.405, 1.0),
                      s.mul(0.62, bloom))

        color = s.mix(color, (0.117, 0.062, 0.028, 1.0),
                      s.mul(0.61, stain))

        corner = s.mul(
            s.maximum(channel_corner, leg_at_foot),
            s.inv(s.ramp(s.z, 0.707, 0.925)))

        mud_field = s.weighted(
            (broad, 0.28), (patch, 0.34),
            (grain, 0.23), (grit, 0.15))

        mud = s.mul(
            s.maximum(foot, s.mul(0.74, corner)),
            s.ramp(mud_field, 0.465, 0.610))

        mud_color = s.mix((0.026, 0.022, 0.014, 1.0),
                          (0.094, 0.067, 0.040, 1.0), grain)

        color = s.mix(color, mud_color, s.mul(0.77, mud))

        moss = s.mul(
            corner,
            s.ramp(s.add(grain, s.mul(0.36, patch)), 0.595, 0.782))

        color = s.mix(color, (0.017, 0.041, 0.022, 1.0),
                      s.mul(0.73, moss))

        color = s.mix(color, (0.032, 0.032, 0.024, 1.0),
                      s.mul(0.40, joint))

        metal = s.blend(0.56, 0.14, bloom)
        metal = s.blend(metal, 0.025, mud)

        rough = s.add(0.535, s.mul(0.174, bloom))
        rough = s.blend(rough, 0.828, mud)
        rough = s.blend(rough, 0.434, moss)

        weld_bead = s.mul(
            s.band(s.z, FOOT_TOP + 0.006, 0.004, 0.012),
            s.band(depth, 0.334, 0.005, 0.017))

        ripple = s.abs(s.op("SINE", s.add(
            s.mul(857.0, signed_x), s.mul(2.1, grain))))

        extra_height = s.weighted(
            (flake, 0.042), (mud, 0.230),
            (bloom, 0.103), (s.mul(weld_bead, ripple), 0.33))

        salt_strength = 0.39

    elif kind == "blue":
        base = s.mix((0.016, 0.052, 0.083, 1.0),
                     (0.065, 0.159, 0.213, 1.0),
                     s.ramp(broad, 0.23, 0.76))

        repaint = s.ramp(s.add(patch, s.mul(0.22, grain)),
                         0.624, 0.656)

        base = s.mix(base, (0.023, 0.078, 0.123, 1.0),
                     s.mul(0.59, repaint))

        top = s.ramp(s.z, 1.17, 1.91)

        chalk = s.ramp(s.weighted(
            (patch, 0.50), (grain, 0.31),
            (grit, 0.19)), 0.356, 0.657)

        chalk = s.clamp(s.add(s.mul(0.70, chalk), s.mul(0.32, top)))

        base = s.mix(base, (0.165, 0.249, 0.285, 1.0),
                     s.mul(0.58, chalk))

        rim = s.ramp(radius, 0.469, 0.486)
        outer = s.ramp(radius, 0.500, 0.529)

        sheltered = s.inv(s.ramp(lx, 0.325, 0.367))
        exposed = s.ramp(lx, 0.355, 0.381)

        hand_height = s.ramp(s.z, 1.26, 1.70)
        hand_side = s.inv(s.ramp(ly, -0.25, 0.29))

        hand = s.mul(rim, s.add(s.mul(0.55, hand_height),
                                 s.mul(0.45, hand_side)))

        hand = s.mul(hand, s.ramp(
            s.add(broad, s.mul(0.33, patch)), 0.487, 0.749))

        hand = s.mul(hand, s.maximum(outer, exposed))

        angle = s.op("ARCTAN2", lz, ly)
        left = s.inv(s.ramp(signed_x, -0.10, 0.10))

        phase = s.sub(angle, CRANK_ANGLE - PI / 6.0)
        phase = s.sub(phase, s.mul(0.097, left))

        spoke_sine = s.abs(s.op("SINE", s.mul(3.0, phase)))
        nearest_angle = s.mul(
            s.op("ARCSINE", s.minimum(1.0, spoke_sine)), 1.0 / 3.0)

        spoke_distance = s.mul(radius, s.op("SINE", nearest_angle))
        spoke_width = s.sub(0.04457, s.mul(0.04353, radius))

        spoke_edge = s.inv(s.ramp(
            s.abs(s.sub(spoke_distance, spoke_width)),
            0.002, 0.012))

        spoke_edge = s.mul(
            spoke_edge,
            s.mul(s.inv(rim), s.ramp(radius, 0.072, 0.119)))

        spoke_center = s.inv(s.ramp(
            spoke_distance, 0.013, 0.053))

        root = s.band(radius, 0.105, 0.013, 0.051)
        outer_weld = s.band(radius, 0.490, 0.008, 0.044)

        weld = s.mul(spoke_center, s.maximum(root, outer_weld))
        weld = s.maximum(weld,
                         s.mul(0.61, s.band(radius, 0.085, 0.009, 0.039)))

        vertical_rust = s.mul(
            s.ramp(runs, 0.531, 0.671),
            s.mul(spoke_center,
                  s.maximum(s.band(radius, 0.428, 0.038, 0.113),
                            s.band(radius, 0.139, 0.015, 0.076))))

        flakes = s.voronoi(78.0, "DISTANCE_TO_EDGE")
        scale_edges = s.inv(s.ramp(
            flakes.outputs["Distance"], 0.009, 0.079))

        damage = s.weighted(
            (broad, 0.18), (patch, 0.30),
            (grain, 0.27), (grit, 0.19), (fine, 0.06))

        damage = s.add(damage, s.mul(0.054, rim))
        damage = s.add(damage, s.mul(0.036, outer))
        damage = s.add(damage, s.mul(0.037, exposed))
        damage = s.add(damage, s.mul(0.103, spoke_edge))
        damage = s.add(damage, s.mul(0.143, weld))
        damage = s.add(damage, s.mul(0.049, vertical_rust))
        damage = s.add(damage, s.mul(0.024, scale_edges))
        damage = s.sub(damage, s.mul(0.081, sheltered))

        chips = s.ramp(damage, 0.538, 0.552)
        primer = s.ramp(damage, 0.519, 0.542)

        cuts = s.mul(
            s.ramp(scratches, 0.651, 0.706),
            s.add(0.28, s.mul(0.63, rim)))

        bare = s.maximum(chips, cuts)

        lifted = s.band(damage, 0.539, 0.003, 0.015)
        lifted = s.mul(lifted, s.ramp(grit, 0.28, 0.67))

        base = s.mix(base, (0.060, 0.078, 0.080, 1.0),
                     s.mul(0.75, primer))

        base = s.mix(base, (0.196, 0.258, 0.272, 1.0),
                     s.mul(0.48, lifted))

        steel = s.mix((0.057, 0.066, 0.065, 1.0),
                      (0.285, 0.309, 0.300, 1.0), grain)

        color = s.mix(base, steel, bare)

        rubbed = s.mul(hand, s.ramp(
            s.weighted((patch, 0.45), (grain, 0.38), (grit, 0.17)),
            0.355, 0.603))

        oxidation = s.ramp(
            s.weighted((patch, 0.29), (grain, 0.32),
                       (grit, 0.25), (runs, 0.14)),
            0.310, 0.527)

        rust = s.mul(bare, s.add(0.70, s.mul(0.30, oxidation)))
        rust = s.maximum(rust, s.mul(weld, s.ramp(
            s.add(grain, s.mul(0.35, patch)), 0.475, 0.687)))

        rust = s.mul(rust, s.inv(s.mul(0.985, rubbed)))

        color = s.mix(color, (0.055, 0.025, 0.011, 1.0),
                      s.mul(0.57, vertical_rust))

        polished = s.mul(bare, rubbed)

        color = s.mix(color, (0.326, 0.350, 0.338, 1.0),
                      s.mul(0.87, polished))

        metal = s.blend(0.017, 0.81, bare)
        metal = s.blend(metal, 0.91, polished)

        rough = s.add(0.501, s.mul(0.208, chalk))
        rough = s.blend(rough, 0.268, polished)

        pits = s.ramp(s.weighted(
            (grit, 0.59), (fine, 0.41)), 0.577, 0.706)

        scale = s.mul(rust, s.add(
            s.mul(0.19, scale_edges), s.mul(0.28, grain)))

        extra_height = s.weighted(
            (bare, -0.247), (lifted, 0.335),
            (scale, 0.89), (s.mul(pits, rust), -0.44))

        salt_strength = 0.15

    elif kind == "brass":
        base = s.mix((0.037, 0.020, 0.009, 1.0),
                     (0.155, 0.079, 0.026, 1.0),
                     s.ramp(broad, 0.20, 0.75))

        tarnish = s.ramp(s.weighted(
            (patch, 0.49), (grain, 0.33), (grit, 0.18)),
            0.322, 0.594)

        patina = s.ramp(s.weighted(
            (patch, 0.46), (grain, 0.34), (grit, 0.20)),
            0.445, 0.611)

        patina = s.mul(patina, s.ramp(grit, 0.25, 0.58))

        base = s.mix(base, (0.054, 0.043, 0.023, 1.0),
                     s.mul(0.73, tarnish))

        green = s.mix((0.013, 0.045, 0.034, 1.0),
                      (0.047, 0.148, 0.109, 1.0), grain)

        base = s.mix(base, green, s.mul(0.91, patina))

        nozzle = s.inv(s.ramp(s.y, -0.71, -0.54))
        axial = s.add(s.mul(-0.990342, s.add(s.x, 0.455)),
                      s.mul(0.138648, s.sub(s.z, 0.680)))

        coupling = s.mul(nozzle,
                         s.band(axial, 0.044, 0.008, 0.015))

        thread_zone = s.mul(s.inv(nozzle),
                            s.band(ly, -0.110, 0.007, 0.017))

        thread_phase = s.add(s.mul(2055.0, ly),
                             s.mul(0.72, s.op(
                                 "ARCTAN2", lz, s.add(signed_x, 0.538))))

        thread = s.mul(thread_zone,
                       s.ramp(s.op("SINE", thread_phase), 0.05, 0.76))

        lever = s.mul(s.inv(nozzle),
                      s.band(lz, 0.054, 0.008, 0.026))

        edge = s.maximum(thread, s.mul(0.79, lever))
        edge = s.maximum(edge, s.mul(
            0.32, s.mul(coupling,
                        s.band(axial, 0.055, 0.001, 0.004))))

        polish = s.mul(edge, s.ramp(grain, 0.24, 0.62))

        color = s.mix(base, (0.349, 0.191, 0.056, 1.0),
                      s.mul(0.82, polish))

        metal = s.blend(0.62, 0.13, patina)
        metal = s.blend(metal, 0.86, polish)

        rough = s.add(0.489, s.mul(0.153, tarnish))
        rough = s.add(rough, s.mul(0.104, patina))
        rough = s.sub(rough, s.mul(0.224, polish))

        dy = s.add(s.y, 0.840)
        dz = s.sub(s.z, s.add(0.680, s.mul(0.14, axial)))
        theta = s.op("ARCTAN2", dz, dy)

        knurl_zone = s.mul(nozzle,
                           s.band(axial, 0.073, 0.011, 0.015))

        a = s.add(s.mul(21.0, theta), s.mul(1150.0, axial))
        b = s.sub(s.mul(21.0, theta), s.mul(1150.0, axial))

        diamond = s.mul(s.abs(s.op("SINE", a)),
                        s.abs(s.op("SINE", b)))

        knurl = s.mul(knurl_zone, diamond)

        color = s.mix(color, (0.029, 0.020, 0.011, 1.0),
                      s.mul(0.55, knurl))

        dents = s.ramp(grain, 0.621, 0.763)

        extra_height = s.weighted(
            (knurl, 0.64), (dents, -0.29),
            (thread, 0.37), (patina, 0.116))

        salt_strength = 0.12

    elif kind == "red":
        base = s.mix((0.092, 0.011, 0.006, 1.0),
                     (0.275, 0.042, 0.018, 1.0),
                     s.ramp(patch, 0.22, 0.75))

        bare = s.ramp(s.weighted(
            (grain, 0.55), (grit, 0.45)), 0.563, 0.601)

        color = s.mix(base, (0.201, 0.172, 0.106, 1.0), bare)

        rust = s.mul(bare, s.ramp(broad, 0.51, 0.75))
        metal = s.blend(0.019, 0.76, bare)
        rough = s.add(0.479, s.mul(0.16, grain))
        extra_height = s.mul(-0.19, bare)

    elif kind == "disc":
        right = s.ramp(signed_x, -0.07, 0.07)
        rim_radius = s.blend(0.347, 0.394, right)
        step_radius = s.blend(0.319, 0.366, right)

        rim = s.inv(s.ramp(
            s.abs(s.sub(radius, rim_radius)), 0.004, 0.033))

        pressed = s.inv(s.ramp(
            s.abs(s.sub(radius, step_radius)), 0.002, 0.016))

        base = s.mix((0.021, 0.031, 0.036, 1.0),
                     (0.084, 0.111, 0.120, 1.0),
                     s.ramp(broad, 0.21, 0.77))

        sweep = s.add(s.mul(731.0, radius),
                      s.add(s.mul(4.4, patch), s.mul(1.3, grain)))

        concentric = s.abs(s.op("SINE", sweep))

        scrape_zone = s.mul(s.ramp(radius, 0.133, 0.235),
                            s.inv(s.ramp(
                                s.sub(radius, rim_radius),
                                -0.015, 0.002)))

        scuff = s.mul(scrape_zone, s.ramp(
            s.weighted((concentric, 0.39), (grain, 0.36),
                       (patch, 0.25)), 0.536, 0.728))

        color = s.mix(base, (0.178, 0.193, 0.187, 1.0),
                      s.mul(0.64, scuff))

        color = s.mix(color, (0.012, 0.017, 0.019, 1.0),
                      s.mul(0.52, pressed))

        hub_grime = s.band(radius, 0.125, 0.007, 0.053)

        color = s.mix(color, (0.014, 0.018, 0.016, 1.0),
                      s.mul(0.57, hub_grime))

        field = s.weighted((patch, 0.34), (grain, 0.35),
                           (grit, 0.22), (runs, 0.09))

        field = s.add(field, s.mul(0.176, rim))
        field = s.add(field, s.mul(0.074, pressed))
        field = s.add(field, s.mul(0.076, hub_grime))

        rust = s.ramp(field, 0.605, 0.642)

        metal = s.blend(0.48, 0.79, scuff)
        rough = s.sub(s.add(0.544, s.mul(0.137, grain)),
                      s.mul(0.192, scuff))

        extra_height = s.weighted(
            (s.mul(scrape_zone, concentric), 0.095),
            (pressed, -0.19), (scuff, -0.092))

        salt_strength = 0.14

    else:
        cast = kind == "cast"

        if cast:
            a = (0.018, 0.024, 0.027, 1.0)
            b = (0.084, 0.097, 0.103, 1.0)
        else:
            a = (0.073, 0.084, 0.088, 1.0)
            b = (0.246, 0.268, 0.260, 1.0)

        color = s.mix(a, b, s.ramp(broad, 0.22, 0.78))

        polish = s.ramp(scratches, 0.611, 0.751)

        color = s.mix(color, (0.333, 0.348, 0.326, 1.0),
                      s.mul(0.25, polish))

        field = s.weighted(
            (grain, 0.39), (runs, 0.28),
            (grit, 0.23), (patch, 0.10))

        field = s.add(field, s.mul(0.089, low))

        rust = s.ramp(field, 0.605 if cast else 0.647, 0.693)

        metal = 0.65 if cast else 0.81
        rough = s.add(0.449 if cast else 0.372,
                      s.mul(0.187, grain))

        grease = s.mul(s.band(lx, 0.522, 0.006, 0.021),
                       s.band(radius, 0.026, 0.004, 0.014))

        grease = s.mul(grease, s.ramp(
            s.add(grain, s.mul(0.28, patch)), 0.34, 0.69))

        color = s.mix(color, (0.009, 0.012, 0.010, 1.0),
                      s.mul(0.92, grease))

        rough = s.blend(rough, 0.211, grease)
        extra_height = s.mul(0.19, grease)

        if not cast:
            anchor = s.mul(
                s.band(s.z, 0.706, 0.005, 0.012),
                s.band(s.abs(s.sub(ly, 0.014)),
                       0.374, 0.009, 0.022))

            screw = s.mul(anchor, s.abs(s.op(
                "SINE", s.add(s.mul(2230.0, s.z),
                              s.mul(0.45, grain)))))

            extra_height = s.add(extra_height, s.mul(0.23, screw))

    oxide_field = s.weighted(
        (patch, 0.29), (grain, 0.40),
        (grit, 0.23), (fine, 0.08))

    oxide = s.mix((0.018, 0.007, 0.003, 1.0),
                  (0.105, 0.033, 0.011, 1.0),
                  s.ramp(oxide_field, 0.339, 0.625))

    oxide = s.mix(oxide, (0.175, 0.061, 0.021, 1.0),
                  s.mul(0.53, s.ramp(grit, 0.585, 0.692)))

    color = s.mix(color, oxide, rust)
    metal = s.blend(metal, 0.025, rust)
    rough = s.blend(rough, 0.814, rust)

    salt_field = s.weighted(
        (grain, 0.38), (grit, 0.35),
        (runs, 0.19), (fine, 0.08))

    salt = s.mul(s.ramp(salt_field, 0.603, 0.690), salt_strength)

    color = s.mix(color, (0.463, 0.478, 0.437, 1.0), salt)
    metal = s.blend(metal, 0.049, salt)
    rough = s.blend(rough, 0.754, salt)

    rough = s.sub(rough, s.mul(
        0.046 if kind == "zinc" else 0.066, wet))

    height = s.weighted(
        (grit, 0.22), (fine, 0.14),
        (rust, 0.29), (salt, 0.19), (extra_height, 1.0))

    height = s.sub(height, s.mul(0.074, s.ramp(
        scratches, 0.64, 0.78)))

    if kind == "blue":
        strength = 0.55
        distance = 0.00165
    elif kind == "zinc":
        strength = 0.40
        distance = 0.00135
    elif kind == "brass":
        strength = 0.37
        distance = 0.00105
    else:
        strength = 0.31
        distance = 0.00108

    return s.finish(color, metal, s.clamp(rough), height,
                    strength, distance)


def rubber_material(name, hose=False, dark=False):
    s = Surface(name)

    broad = s.noise(4.3, 4.0, 0.69, 0.32)
    dirt = s.noise(22.0, 3.8, 0.72, 0.37)
    grain = s.noise(139.0, 3.0, 0.71)
    pore = s.noise(422.0, 2.0, 0.67)

    marks = s.noise(1.0, 2.6, 0.69, 0.21,
                    s.scaled((289.0, 48.0, 143.0)))

    if dark:
        color = s.mix((0.0012, 0.0016, 0.0017, 1.0),
                      (0.006, 0.008, 0.008, 1.0), dirt)
        return s.finish(color, 0.06, 0.82, pore, 0.12, 0.0004)

    color = s.mix((0.008, 0.010, 0.011, 1.0),
                  (0.039, 0.044, 0.044, 1.0),
                  s.ramp(broad, 0.21, 0.79))

    dust = s.ramp(s.weighted(
        (dirt, 0.68), (grain, 0.32)), 0.396, 0.704)

    color = s.mix(color, (0.104, 0.105, 0.095, 1.0),
                  s.mul(0.42 if hose else 0.16, dust))

    scuff = s.ramp(s.weighted(
        (marks, 0.64), (grain, 0.36)), 0.572, 0.695)

    color = s.mix(color, (0.154, 0.159, 0.147, 1.0),
                  s.mul(0.38, scuff))

    rough = s.add(0.514, s.mul(0.178, dirt))
    rough = s.add(rough, s.mul(0.113, dust))

    damp = s.ramp(broad, 0.508, 0.763)
    rough = s.sub(rough, s.mul(0.114, damp))

    height = s.weighted(
        (grain, 0.18), (pore, 0.14), (scuff, -0.14))

    if hose:
        lx = s.local(X)
        ly = s.local(Y)
        lz = s.sub(s.z, C.z)

        theta = s.op("ARCTAN2", s.mul(-1.0, lz), s.mul(-1.0, ly))
        radial = s.op("SQRT", s.add(s.mul(ly, ly), s.mul(lz, lz)))

        helical = s.add(s.mul(TAU * 12.0 / PITCH, lx),
                        s.mul(12.0, theta))
        helical = s.add(helical, s.mul(83.0, radial))
        helical = s.add(helical, s.mul(1.55, dirt))

        coil_ribs = s.abs(s.op("SINE", helical))

        falling_ribs = s.abs(s.op("SINE", s.add(
            s.mul(1540.0, s.x),
            s.add(s.mul(92.0, s.z), s.mul(2.4, dirt)))))

        floor_ribs = s.abs(s.op("SINE", s.add(
            s.mul(1535.0, s.z),
            s.add(s.mul(89.0, s.y), s.mul(2.0, dirt)))))

        free = s.inv(s.ramp(s.y, -0.129, -0.043))
        floor_mask = s.inv(s.ramp(s.z, 0.730, 0.901))

        free_ribs = s.blend(falling_ribs, floor_ribs, floor_mask)
        ribs = s.blend(coil_ribs, free_ribs, free)

        weave = s.noise(1.0, 2.1, 0.64, 0.20,
                        s.scaled((403.0, 229.0, 357.0)))

        height = s.add(height, s.mul(0.153, ribs))
        height = s.add(height, s.mul(0.093, weave))

        band_field = s.noise(
            1.0, 3.1, 0.67, 0.20,
            s.scaled((31.0, 5.3, 6.2)))

        band_phase = s.add(
            s.mul(29.0, lx),
            s.add(s.mul(3.7, broad), s.mul(0.75, dirt)))

        rubbed_bands = s.ramp(
            s.abs(s.op("SINE", band_phase)), 0.79, 0.956)

        rubbed_bands = s.mul(
            rubbed_bands, s.ramp(band_field, 0.385, 0.643))

        loose_band = s.ramp(
            s.abs(s.op("SINE", s.add(
                s.mul(14.0, s.z),
                s.add(s.mul(9.3, s.y), s.mul(1.3, dirt))))),
            0.84, 0.973)

        loose_band = s.mul(loose_band, s.ramp(dirt, 0.38, 0.65))

        abrasion = s.blend(rubbed_bands, loose_band, free)

        color = s.mix(color, (0.128, 0.134, 0.126, 1.0),
                      s.mul(0.43, abrasion))

        rough = s.blend(rough, 0.536, s.mul(0.67, abrasion))

        crack_node = s.voronoi(
            37.0, "DISTANCE_TO_EDGE",
            s.scaled((1.1, 1.0, 1.8)))

        cracks = s.inv(s.ramp(
            crack_node.outputs["Distance"], 0.004, 0.031))

        cracks = s.mul(cracks, s.ramp(dirt, 0.568, 0.711))
        cracks = s.mul(cracks, s.ramp(grain, 0.35, 0.66))

        color = s.mix(color, (0.003, 0.004, 0.004, 1.0),
                      s.mul(0.87, cracks))

        height = s.sub(height, s.mul(0.31, cracks))

        cuts_field = s.noise(
            1.0, 2.3, 0.66, 0.18,
            s.scaled((79.0, 15.0, 118.0)))

        cuts = s.mul(
            s.band(cuts_field, 0.545, 0.003, 0.015),
            s.ramp(s.add(dirt, s.mul(0.38, broad)), 0.812, 0.937))

        color = s.mix(color, (0.004, 0.005, 0.005, 1.0), cuts)
        height = s.sub(height, s.mul(0.42, cuts))

        salt_field = s.weighted(
            (broad, 0.30), (dirt, 0.54), (grain, 0.16))

        tide_line = s.band(salt_field, 0.554, 0.002, 0.012)
        tide_line = s.mul(tide_line, s.ramp(dirt, 0.445, 0.657))

        salt = s.ramp(s.weighted(
            (dirt, 0.47), (grain, 0.53)), 0.594, 0.703)

        salt = s.maximum(s.mul(0.53, salt), s.mul(0.76, tide_line))

        color = s.mix(color, (0.302, 0.320, 0.293, 1.0),
                      s.mul(0.48, salt))

        height = s.add(height, s.mul(0.145, salt))

        slime = s.mul(s.inv(s.ramp(s.z, 0.679, 0.819)),
                      s.ramp(s.add(dirt, s.mul(0.28, broad)),
                             0.575, 0.795))

        color = s.mix(color, (0.014, 0.034, 0.020, 1.0),
                      s.mul(0.52, slime))

        rough = s.blend(rough, 0.353, s.mul(0.67, slime))

        # One cloth-backed repair on the hanging length.
        skew = s.add(s.z, s.mul(0.168, s.x))
        skew = s.add(skew, s.mul(0.087, s.y))

        ragged = s.add(skew, s.mul(0.0038, dirt))
        zone = s.band(ragged, 1.106, 0.059, 0.064)

        front = s.inv(s.ramp(s.y, -0.143, -0.093))
        side = s.band(s.x, 0.044, 0.068, 0.098)
        tape = s.mul(zone, s.mul(front, side))

        wrap = s.op("FRACT", s.mul(skew, 52.3))
        overlap = s.inv(s.ramp(wrap, 0.022, 0.136))

        adhesive = s.mix((0.051, 0.061, 0.058, 1.0),
                         (0.194, 0.205, 0.178, 1.0), weave)

        adhesive = s.mix(adhesive, (0.021, 0.027, 0.024, 1.0),
                         s.mul(0.67, overlap))

        adhesive = s.mix(adhesive, (0.100, 0.077, 0.046, 1.0),
                         s.mul(0.42, dust))

        color = s.mix(color, adhesive, tape)
        rough = s.blend(rough, s.add(0.432, s.mul(0.18, weave)), tape)

        tape_height = s.add(s.mul(0.30, weave),
                            s.mul(0.31, overlap))

        height = s.add(height, s.mul(tape, tape_height))

    else:
        rough = s.sub(rough, s.mul(0.121, broad))

        nozzle = s.inv(s.ramp(s.y, -0.718, -0.590))
        axial = s.add(s.mul(-0.990342, s.add(s.x, 0.455)),
                      s.mul(0.138648, s.sub(s.z, 0.680)))

        edges = s.maximum(
            s.band(axial, 0.165, 0.002, 0.009),
            s.band(axial, 0.189, 0.002, 0.011))

        chips = s.mul(nozzle, s.mul(edges, s.ramp(
            s.weighted((dirt, 0.40), (grain, 0.42), (pore, 0.18)),
            0.511, 0.565)))

        color = s.mix(color, (0.004, 0.005, 0.005, 1.0),
                      s.mul(0.91, chips))

        height = s.sub(height, s.mul(0.64, chips))

        exposed = s.mul(chips, s.ramp(grain, 0.526, 0.672))

        color = s.mix(color, (0.105, 0.107, 0.094, 1.0),
                      s.mul(0.49, exposed))

        hand = s.mul(s.inv(nozzle),
                     s.ramp(s.local(X), 0.412, 0.488))

        rough = s.blend(rough, 0.349, s.mul(0.80, hand))

    return s.finish(color, 0.008, s.clamp(rough), height,
                    0.36 if hose else 0.32, 0.00095)


ZINC = metal_material("Weathered zinc, salt bloom and corroded cuts", "zinc")
BLUE = metal_material("Decades-old marine blue, flaking scale and hand wear", "blue")
STEEL = metal_material("Machined steel, wet grease and oxidised hardware", "steel")
CAST = metal_material("Salt-weathered bearing iron", "cast")
DISC = metal_material("Pressed steel cheeks, hose abrasion and rim corrosion", "disc")
BRASS = metal_material("Brown marine brass and green verdigris", "brass")
RED = metal_material("Worn red shutoff enamel", "red")
RUBBER = rubber_material("50 mm reinforced grey hose and cloth repair", True)
GRIP = rubber_material("Weathered rubber grips and chipped nozzle bumper")
DARK = rubber_material("Recessed fitting bores", False, True)


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_mats = []
face_details = []
face_smooth = []
sharp_edges = set()


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat, detail=1.0, smooth=False):
    indices = tuple(indices)
    assert len(indices) >= 3
    assert len(set(indices)) == len(indices)

    faces.append(indices)
    face_mats.append(mat)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))


def sharp(a, b):
    sharp_edges.add(tuple(sorted((a, b))))


def sharp_ring(ring):
    for i in range(len(ring)):
        sharp(ring[i], ring[(i + 1) % len(ring)])


def join_rings(a, b, mat, detail=1.0, smooth=True):
    assert len(a) == len(b)

    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, detail, smooth)


def prism(section_a, section_b, mat, detail=1.0, end_detail=None):
    a = [vertex(p) for p in section_a]
    b = [vertex(p) for p in section_b]

    join_rings(a, b, mat, detail, False)

    d = detail if end_detail is None else end_detail
    face(a[::-1], mat, d, False)
    face(b, mat, d, False)

    return a, b


def basis(axis):
    d = axis.normalized()
    ref = Z if abs(d.z) < 0.94 else X
    u = (ref - d * ref.dot(d)).normalized()
    v = d.cross(u).normalized()
    return d, u, v


def lathe(origin, axis, profile, sides, mat, detail=1.0,
          smooth=True, phase=0.0, band_mats=None, caps=None,
          cap_detail=None, hard=()):
    d, u, v = basis(axis)
    rings = []

    for offset, radius in profile:
        center = origin + d * offset
        ring = []

        for i in range(sides):
            a = phase + TAU * i / sides
            ring.append(vertex(center + radius * (
                u * cos(a) + v * sin(a))))

        rings.append(ring)

    for k in range(len(rings) - 1):
        m = mat if band_mats is None else band_mats[k]
        join_rings(rings[k], rings[k + 1], m, detail, smooth)

    cm = (mat, mat) if caps is None else caps
    cd = (detail, detail) if cap_detail is None else cap_detail

    face(rings[0][::-1], cm[0], cd[0], False)
    face(rings[-1], cm[1], cd[1], False)

    sharp_ring(rings[0])
    sharp_ring(rings[-1])

    for index in hard:
        sharp_ring(rings[index])

    return rings


def rolled_rim(center, phase):
    rings = []

    for i in range(40):
        a = TAU * i / 40.0 + phase
        radial = Y * cos(a) + Z * sin(a)

        ring = []

        for j in range(6):
            b = TAU * j / 6.0
            p = center + radial * (0.5065 + 0.0285 * cos(b))
            p += X * (0.0285 * sin(b))
            ring.append(vertex(p))

        rings.append(ring)

    for i in range(40):
        a = TAU * (i + 0.5) / 40.0 + phase

        detail = 1.0 if sin(a) > -0.60 or cos(a) < -0.12 else 0.67

        join_rings(rings[i], rings[(i + 1) % 40],
                   BLUE, detail, True)


# ---------------------------------------------------------------------------
# Shortened galvanised channel feet and welded A-frame stand
# ---------------------------------------------------------------------------

for side in (-1, 1):
    cx = side * 0.462
    cy = 0.014

    foot_profile = [
        (-0.088, FLOOR),
        (-0.088, 0.679),
        (-0.082, FOOT_TOP),
        ( 0.082, FOOT_TOP),
        ( 0.088, 0.679),
        ( 0.088, FLOOR),
        ( 0.075, FLOOR),
        ( 0.075, 0.672),
        (-0.075, 0.672),
        (-0.075, FLOOR),
    ]

    prism([F(cx + dx, cy - 0.420, h) for dx, h in foot_profile],
          [F(cx + dx, cy + 0.420, h) for dx, h in foot_profile],
          ZINC, 0.54, 0.72)

    for direction in (-1, 1):
        anchor_y = cy + direction * 0.374
        anchor_x = cx + random.uniform(-0.003, 0.003)
        anchor = F(anchor_x, anchor_y, FOOT_TOP)

        # Flat washer, 18 mm across-flats hex nut and protruding stud.
        lathe(anchor, Z,
              [(-0.0012, 0.0155),
               ( 0.0032, 0.0155)],
              8, STEEL, 0.89, True,
              random.uniform(0.0, PI / 4.0),
              cap_detail=(0.17, 0.92))

        lathe(anchor, Z,
              [(0.0026, 0.009 / cos(PI / 6.0)),
               (0.0130, 0.009 / cos(PI / 6.0))],
              6, STEEL, 0.95, False,
              random.uniform(0.0, PI / 3.0),
              cap_detail=(0.17, 0.97))

        lathe(anchor, Z,
              [(0.0123, 0.0058),
               (0.0190, 0.0058)],
              8, STEEL, 0.93, True,
              random.uniform(0.0, PI / 4.0),
              cap_detail=(0.17, 0.94))

        leg_profile = [
            ( 0.046, -0.040),
            ( 0.046,  0.040),
            (-0.046,  0.040),
            (-0.046,  0.028),
            ( 0.033,  0.028),
            ( 0.033, -0.028),
            (-0.046, -0.028),
            (-0.046, -0.040),
        ]

        def leg_section(h, y):
            return [F(cx + side * dx, y + dy, h)
                    for dx, dy in leg_profile]

        prism(leg_section(0.678, cy + direction * 0.298),
              leg_section(1.336, direction * 0.054),
              ZINC, 0.90 if direction < 0 else 0.71, 0.22)

        weld_y = cy + direction * 0.334

        weld_profile = [
            (-0.007, 0.682),
            ( 0.012, 0.682),
            ( 0.009, 0.691),
            (-0.007, 0.702),
        ]

        def weld_section(dx, drift):
            return [F(cx + dx, weld_y + direction * (dy + drift), h)
                    for dy, h in weld_profile]

        prism(weld_section(-0.047, random.uniform(-0.0015, 0.0015)),
              weld_section(0.047, random.uniform(-0.0015, 0.0015)),
              ZINC, 0.85, 0.56)

    saddle_outline = [
        (-0.123, 1.350),
        ( 0.123, 1.350),
        ( 0.123, 1.328),
        ( 0.000, 1.311),
        (-0.123, 1.328),
    ]

    prism([F(side * 0.405, y, h) for y, h in saddle_outline],
          [F(side * 0.518, y, h) for y, h in saddle_outline],
          ZINC, 0.92, 0.97)


# ---------------------------------------------------------------------------
# Pillow blocks, axle, locking collars and grease fittings
# ---------------------------------------------------------------------------

bearing_outline = [
    (-0.117, -0.087),
    ( 0.117, -0.087),
    ( 0.117, -0.050),
    ( 0.078, -0.027),
    ( 0.069,  0.026),
    ( 0.042,  0.062),
    ( 0.000,  0.074),
    (-0.042,  0.062),
    (-0.069,  0.026),
    (-0.078, -0.027),
    (-0.117, -0.050),
]

for side in (-1, 1):
    prism([P(side * 0.413, y, z) for y, z in bearing_outline],
          [P(side * 0.507, y, z) for y, z in bearing_outline],
          CAST, 0.96, 1.0)

    lathe(C, side * X,
          [(0.502, 0.049), (0.526, 0.043)],
          24, STEEL, 1.0, True, 0.09,
          cap_detail=(0.20, 1.0))

    for direction in (-1, 1):
        bolt = P(side * 0.502, direction * 0.088, -0.063)

        lathe(bolt, side * X,
              [(0.0, 0.0145), (0.019, 0.0145)],
              6, STEEL, 1.0, False, random.uniform(0.0, 0.9),
              cap_detail=(0.20, 1.0))

    lathe(C, side * X,
          [(0.292, 0.135), (0.418, 0.064)],
          24, BLUE, 0.98, True, 0.11,
          cap_detail=(0.25, 1.0))

lathe(C, X,
      [(0.519, 0.0175), (0.553, 0.0175)],
      16, STEEL, 1.0, True, 0.12,
      cap_detail=(0.21, 1.0))

set_direction = (Z * 0.82 - Y * 0.572).normalized()

lathe(P(0.514, 0.0, 0.0), set_direction,
      [(0.036, 0.0085), (0.052, 0.0085)],
      6, STEEL, 1.0, False, 0.18,
      cap_detail=(0.19, 1.0))

grease_axis = (Z - Y * 0.21).normalized()

lathe(P(0.461, -0.008, 0.061), grease_axis,
      [(0.000, 0.0095),
       (0.015, 0.0095),
       (0.021, 0.0050),
       (0.028, 0.0070)],
      6, STEEL, 1.0, True, 0.26,
      cap_detail=(0.18, 1.0), hard=(1, 2))


# ---------------------------------------------------------------------------
# Rolled tube rims and tapered steel spokes
# ---------------------------------------------------------------------------

for side in (-1, 1):
    rolled_rim(P(side * 0.360, 0.0, 0.0),
               0.013 if side > 0 else 0.059)

    spoke_phase = CRANK_ANGLE - PI / 6.0

    if side < 0:
        spoke_phase += 0.097

    for i in range(6):
        angle = spoke_phase + TAU * i / 6.0

        radial = Y * cos(angle) + Z * sin(angle)
        tangent = -Y * sin(angle) + Z * cos(angle)

        def spoke_section(radius, width, root):
            inner_x = 0.319 if root else 0.331
            outer_x = 0.382 if root else 0.380
            shoulder = width * 0.73

            section = [
                (inner_x, -width),
                (outer_x - 0.009, -width),
                (outer_x, -shoulder),
                (outer_x,  shoulder),
                (outer_x - 0.009, width),
                (inner_x, width),
            ]

            return [C + X * (side * axial) +
                    radial * radius + tangent * w
                    for axial, w in section]

        prism(spoke_section(0.082, 0.041, True),
              spoke_section(0.507, 0.0225, False),
              BLUE, 1.0 if sin(angle) > -0.40 else 0.77, 0.32)


# ---------------------------------------------------------------------------
# Continuous wound hose surface
#
# The contacting windings share their valley vertices. The hidden part of the
# lower course, the upper course and the drum cheeks form one closed shell.
# No separate overlapping tubes are used at the contact valleys.
# ---------------------------------------------------------------------------

STEPS = 24
LOWER_STEPS = 126
UPPER_STEPS = 147


def radial_at(angle):
    return -Y * cos(angle) - Z * sin(angle)


def winding_data(i, upper):
    count = UPPER_STEPS if upper else LOWER_STEPS
    q = i / float(STEPS)

    if upper:
        theta = EXIT_ANGLE + TAU * (i - count) / STEPS
        x = 0.280 - PITCH * q

        lift = math.exp(-((q - 2.88) / 0.57) ** 2)
        lift *= 0.84 + 0.16 * cos(theta + 0.43)

        radius = 0.3990 + 0.0250 * lift
        x += 0.0075 * lift

        irregular = smoothstep(i / 8.0)
        irregular *= 1.0 - smoothstep((i - count + 30) / 30.0)

        x += irregular * (
            0.00155 * sin(1.72 * q + 0.15) +
            0.00092 * sin(theta + 0.32 * q) +
            0.00058 * sin(3.25 * q + 0.73))

        radius += irregular * (
            0.0021 * sin(1.63 * q + 0.72) +
            0.00135 * sin(2.0 * theta - 0.31 * q))

        radius += 0.0070 * smoothstep((i - count + 15) / 15.0)

    else:
        theta = EXIT_ANGLE - TAU * (i - count) / STEPS
        x = -0.279 + PITCH * q
        radius = 0.3480

        irregular = smoothstep(i / 8.0)
        irregular *= 1.0 - smoothstep((i - count + 28) / 28.0)

        x += irregular * (
            0.0016 * sin(1.91 * q + 0.37) +
            0.00085 * sin(theta - 0.41 * q) +
            0.00052 * sin(3.1 * q + 0.29))

        radius += irregular * (
            0.0018 * sin(1.77 * q + 0.83) +
            0.0011 * sin(3.0 * theta + 0.43 * q))

    return x, radius, theta


def winding_point(i, upper, section):
    x, radius, theta = winding_data(i, upper)
    sign = 1.0 if upper else -1.0

    if upper:
        a = PI / 12.0 + section * PI / 6.0
    else:
        a = PI / 12.0 + section * (5.0 * PI / 24.0)

    return (C + X * (x + sign * HOSE_RADIUS * cos(a)) +
            radial_at(theta) * (radius + HOSE_RADIUS * sin(a)))


def valley_point(i, upper):
    x0, r0, theta = winding_data(i, upper)
    x1, r1, unused = winding_data(i + STEPS, upper)

    gap = 0.0030 + 0.0015 * (
        0.5 + 0.5 * sin(0.219 * i + 0.93 * sin(0.137 * i)))

    r = min(r0, r1) + gap + 0.22 * abs(r0 - r1)

    return C + X * ((x0 + x1) * 0.5) + radial_at(theta) * r


def first_shoulder(i, upper):
    x, radius, theta = winding_data(i, upper)
    sign = 1.0 if upper else -1.0

    reach = 0.0247
    r = radius + 0.0035

    return C + X * (x + sign * reach) + radial_at(theta) * r


def course_point(i, upper, j, m):
    if j == 0:
        p = first_shoulder(i, upper)
    elif j == m:
        p = valley_point(i, upper)
    else:
        p = winding_point(i, upper, j)

    if i >= 8:
        return p

    x, radius, theta = winding_data(i, upper)
    radial = radial_at(theta)

    a = first_shoulder(i, upper)
    b = valley_point(i, upper)

    t = j / float(m)

    root = a.lerp(b, t)
    root += radial * (0.0019 * sin(PI * t))

    return root.lerp(p, smoothstep(i / 8.0))


def make_courses(upper):
    count = UPPER_STEPS if upper else LOWER_STEPS
    m = 5 if upper else 4
    rows = []

    for i in range(count + 1):
        row = []

        if i >= STEPS:
            row.append(rows[i - STEPS][m])
        else:
            row.append(vertex(course_point(i, upper, 0, m)))

        for j in range(1, m):
            row.append(vertex(course_point(i, upper, j, m)))

        if upper and i == count - STEPS:
            row.append(vertex(winding_point(count, True, 0)))
        elif i <= count - STEPS:
            row.append(vertex(course_point(i, upper, m, m)))
        elif upper:
            row.append(vertex(winding_point(i, True, m)))
        else:
            x, radius, theta = winding_data(i, False)
            row.append(vertex(
                C + X * (x + 0.0255) +
                radial_at(theta) * (radius + 0.0035)))

        rows.append(row)

    for i in range(count):
        unused_x, unused_r, theta = winding_data(i, upper)

        detail = 1.0

        if sin(theta) > 0.55 and cos(theta) < 0.10:
            detail = 0.64

        if not upper and i > count - 25:
            detail = 0.74

        for j in range(m):
            face((rows[i][j], rows[i][j + 1],
                  rows[i + 1][j + 1], rows[i + 1][j]),
                 RUBBER, detail, True)

        if i < count - STEPS:
            sharp(rows[i][m], rows[i + 1][m])

    return rows


def pressed_cheek(rows, upper):
    side = 1.0 if upper else -1.0
    outer_radius = 0.394 if upper else 0.347
    inner_radius = 0.366 if upper else 0.319
    unused_x, unused_r, initial_theta = winding_data(0, upper)
    direction = 1.0 if upper else -1.0

    outer = []
    inner = []

    for k in range(40):
        theta = initial_theta + direction * TAU * k / 40.0
        radial = radial_at(theta)

        outer.append(vertex(
            C + X * (side * 0.3090) + radial * outer_radius))

        inner.append(vertex(
            C + X * (side * 0.2985) + radial * inner_radius))

    # The drawn shoulder slopes into the recessed flat centre.
    join_rings(outer, inner, DISC, 0.98, True)
    face(inner, DISC, 0.91, False)

    sharp_ring(inner)
    sharp_ring(outer)

    # Stitch the 24-station hose shoulder to the 40-station steel lip.
    i = 0
    k = 0

    while i < STEPS - 1 or k < 39:
        if i == STEPS - 1:
            advance_hose = False
        elif k == 39:
            advance_hose = True
        else:
            advance_hose = (i + 1) * 40 <= (k + 1) * STEPS

        if advance_hose:
            face((rows[i][0], rows[i + 1][0], outer[k]),
                 RUBBER, 0.92, True)
            i += 1
        else:
            face((rows[i][0], outer[k + 1], outer[k]),
                 RUBBER, 0.90, True)
            k += 1

    face((rows[STEPS - 1][0], rows[STEPS][0], outer[39]),
         RUBBER, 0.89, True)

    first = rows[0]

    for j in range(len(first) - 1, 0, -1):
        face((first[j], first[j - 1], outer[39]),
             RUBBER, 0.76, True)

    face((first[0], outer[0], outer[39]),
         RUBBER, 0.83, True)


lower_rows = make_courses(False)
upper_rows = make_courses(True)

pressed_cheek(lower_rows, False)
pressed_cheek(upper_rows, True)


# ---------------------------------------------------------------------------
# Underside of the releasing upper winding
# ---------------------------------------------------------------------------

n = UPPER_STEPS
last_start = n - STEPS

end_x, end_radius, end_theta = winding_data(n, True)
end_radial = radial_at(end_theta)

return_rows = []

for k in range(STEPS + 1):
    i = last_start + k
    row = [upper_rows[i][5]]

    if k == 0:
        row.append(vertex(winding_point(n, True, 11)))

        row.append(vertex(
            C + X * (end_x + 0.0340) +
            end_radial * (end_radius - 0.0170)))

        row.append(vertex(
            C + X * (end_x + 0.0470) +
            end_radial * (end_radius - 0.0290)))

    else:
        for j in (6, 7, 8):
            row.append(vertex(winding_point(i, True, j)))

    return_rows.append(row)

for k in range(STEPS):
    for j in range(3):
        face((return_rows[k][j], return_rows[k][j + 1],
              return_rows[k + 1][j + 1], return_rows[k + 1][j]),
             RUBBER, 0.96 if j < 2 else 0.74, True)

# The two layers meet along a continuous recessed contact strip.
# Its boundary is shared with both windings, eliminating crossed faces.
for k in range(STEPS):
    a = lower_rows[LOWER_STEPS - k][4]
    b = lower_rows[LOWER_STEPS - k - 1][4]
    c = return_rows[k + 1][3]
    d = return_rows[k][3]

    face((a, b, c, d), RUBBER, 0.58, True)
    sharp(a, b)

last_j = vertex(winding_point(n, True, 9))
last_k = vertex(winding_point(n, True, 10))
last_l = return_rows[0][1]

# Close the narrow radial transition underneath the releasing end.
lo = lower_rows[-1]
hi = [
    return_rows[-1][3],
    last_j,
    last_k,
    last_l,
    return_rows[0][2],
    return_rows[0][3],
]

face((lo[0], lo[1], hi[0]), RUBBER, 0.48, True)
face((lo[1], hi[1], hi[0]), RUBBER, 0.48, True)
face((lo[1], lo[2], hi[1]), RUBBER, 0.48, True)
face((lo[2], hi[2], hi[1]), RUBBER, 0.48, True)
face((lo[2], hi[3], hi[2]), RUBBER, 0.48, True)
face((lo[2], hi[4], hi[3]), RUBBER, 0.48, True)
face((lo[2], lo[3], hi[4]), RUBBER, 0.48, True)
face((lo[3], hi[5], hi[4]), RUBBER, 0.48, True)
face((lo[3], lo[4], hi[5]), RUBBER, 0.48, True)

exit_ring = list(upper_rows[-1])
exit_ring.extend(return_rows[-1][1:])
exit_ring.extend((last_j, last_k, last_l))

assert len(exit_ring) == 12

exit_center = C + X * end_x + end_radial * end_radius


# ---------------------------------------------------------------------------
# Hanging hose and soft floor bend
# ---------------------------------------------------------------------------

nozzle_axis = V((-1.0, 0.0, 0.140)).normalized()

# The lower edge of the rubber bumper meets the same dock plane as the feet.
nozzle_base_height = (
    FLOOR + 0.0535 * math.sqrt(1.0 - nozzle_axis.z ** 2)
    - 0.166 * nozzle_axis.z
)

nozzle_base = V((-0.455, -0.840, nozzle_base_height))

p0 = exit_center
p1 = V((0.045, -0.333, 0.925))
p2 = V((-0.040, -0.574, FLOOR + HOSE_RADIUS))
p3 = nozzle_base + nozzle_axis * 0.016

t_initial = (
    -X * (PITCH / TAU) +
    Y * (end_radius * sin(EXIT_ANGLE)) -
    Z * (end_radius * cos(EXIT_ANGLE))
).normalized()


def cubic(a, b, c, d, t):
    k = 1.0 - t

    return (a * (k ** 3) +
            b * (3.0 * k * k * t) +
            c * (3.0 * k * t * t) +
            d * (t ** 3))


free_points = [p0]
free_guides = [0.0]
free_details = [1.0]
free_rotation = [0.0]


def append_curve(a, b, c, d, count, stage):
    for i in range(1, count + 1):
        t = i / float(count)
        p = cubic(a, b, c, d, t)

        if stage == 0:
            guide = smoothstep(t * 1.25)
            detail = 1.0
            rotation = 0.0

        elif stage == 1:
            guide = 1.0
            detail = 0.97 - 0.16 * t
            rotation = smoothstep(t) * PI / 12.0

        else:
            guide = 1.0
            detail = 0.81 + 0.15 * t
            rotation = PI / 12.0

            p.z = FLOOR + HOSE_RADIUS + (
                p3.z - FLOOR - HOSE_RADIUS) * t ** 9

        free_points.append(p)
        free_guides.append(guide)
        free_details.append(detail)
        free_rotation.append(rotation)


append_curve(
    p0,
    p0 + t_initial * 0.221,
    V((0.066, -0.233, 1.135)),
    p1, 6, 0
)

append_curve(
    p1,
    V((0.031, -0.399, 0.788)),
    V((0.013, -0.473, FLOOR + HOSE_RADIUS)),
    p2, 14, 1
)

append_curve(
    p2,
    V((-0.122, -0.733, FLOOR + HOSE_RADIUS)),
    V((-0.284, -0.840, FLOOR + HOSE_RADIUS)),
    p3, 6, 2
)

previous_ring = exit_ring

for i in range(1, len(free_points)):
    p = free_points[i]

    if i == len(free_points) - 1:
        tangent = nozzle_axis
    else:
        before = (p - free_points[i - 1]).normalized()
        after = (free_points[i + 1] - p).normalized()
        tangent = (before + after).normalized()

    horizontal = Z.cross(tangent)

    if horizontal.length < 0.0001:
        horizontal = X.copy()
    else:
        horizontal.normalize()

    guide = X * (1.0 - free_guides[i]) + horizontal * free_guides[i]

    u = (guide - tangent * guide.dot(tangent)).normalized()
    v = tangent.cross(u).normalized()

    ring = []

    for j in range(12):
        a = PI / 12.0 + TAU * j / 12.0 + free_rotation[i]

        q = p + HOSE_RADIUS * (u * cos(a) + v * sin(a))
        q.z = max(q.z, FLOOR)

        ring.append(vertex(q))

    join_rings(previous_ring, ring, RUBBER, free_details[i], True)
    previous_ring = ring

face(previous_ring, RUBBER, 0.15, False)
sharp_ring(previous_ring)


# ---------------------------------------------------------------------------
# Forged winding crank and turned handle
# ---------------------------------------------------------------------------

crank_radial = Y * cos(CRANK_ANGLE) + Z * sin(CRANK_ANGLE)
crank_tangent = -Y * sin(CRANK_ANGLE) + Z * cos(CRANK_ANGLE)

crank_outline = [
    (0.039, -0.020),
    (0.060, -0.029),
    (0.110, -0.029),
    (0.326, -0.023),
    (0.344, -0.016),
    (0.352,  0.000),
    (0.344,  0.016),
    (0.326,  0.023),
    (0.110,  0.029),
    (0.039,  0.020),
]


def arm_ring(axial, inset):
    ring = []

    for r, w in crank_outline:
        rr = 0.194 + (r - 0.194) * (1.0 - inset * 0.035)
        ww = w * (1.0 - inset * 0.22)

        ring.append(vertex(
            C + X * axial + crank_radial * rr + crank_tangent * ww))

    return ring


arm_rings = [
    arm_ring(0.352, 1.0),
    arm_ring(0.358, 0.0),
    arm_ring(0.386, 0.0),
    arm_ring(0.392, 1.0),
]

for i in range(3):
    join_rings(arm_rings[i], arm_rings[i + 1],
               STEEL, 1.0, True)

face(arm_rings[0][::-1], STEEL, 1.0, False)
face(arm_rings[-1], STEEL, 1.0, False)

sharp_ring(arm_rings[0])
sharp_ring(arm_rings[-1])

grip_center = C + crank_radial * 0.329

lathe(grip_center, X,
      [(0.384, 0.0140),
       (0.405, 0.0140),
       (0.416, 0.0255),
       (0.445, 0.0225),
       (0.505, 0.0265),
       (0.521, 0.0170)],
      15, GRIP, 1.0, True, 0.10,
      band_mats=[STEEL, GRIP, GRIP, GRIP, GRIP],
      caps=(STEEL, GRIP),
      cap_detail=(0.20, 1.0),
      hard=(1,))


# ---------------------------------------------------------------------------
# Brass swivel inlet and shutoff valve
# ---------------------------------------------------------------------------

lathe(C, -X,
      [(0.517, 0.046), (0.567, 0.046)],
      10, BRASS, 1.0, True, 0.14,
      cap_detail=(0.30, 1.0))

valve_center = P(-0.538, 0.0, 0.0)

lathe(valve_center, -Y,
      [(0.000, 0.036),
       (0.064, 0.036),
       (0.073, 0.044),
       (0.120, 0.044),
       (0.120, 0.029),
       (0.101, 0.026)],
      10, BRASS, 1.0, True, 0.0,
      band_mats=[BRASS, BRASS, BRASS, BRASS, DARK],
      caps=(BRASS, DARK),
      cap_detail=(0.22, 0.68),
      hard=(1, 2, 3, 4, 5))

stem_center = valve_center - Y * 0.036

lathe(stem_center, Z,
      [(0.020, 0.0175), (0.067, 0.0175)],
      6, BRASS, 1.0, False, 0.25,
      cap_detail=(0.20, 0.92))

lever_outline = [
    (-0.017, -0.018),
    ( 0.017, -0.018),
    ( 0.019,  0.012),
    ( 0.014,  0.123),
    ( 0.009,  0.133),
    (-0.009,  0.133),
    (-0.014,  0.123),
    (-0.019,  0.012),
]

lever_axis = (Y * 0.972 - X * 0.235).normalized()
lever_width = (X * 0.972 + Y * 0.235).normalized()


def lever_section(h):
    return [stem_center + lever_width * dx +
            lever_axis * dy + Z * h
            for dx, dy in lever_outline]


prism(lever_section(0.057), lever_section(0.070),
      RED, 1.0, 1.0)

lathe(stem_center, Z,
      [(0.068, 0.0115), (0.080, 0.0115)],
      6, STEEL, 1.0, False, 0.33,
      cap_detail=(0.22, 1.0))


# ---------------------------------------------------------------------------
# Fire-pattern nozzle, hose clamp and swivel coupling
# ---------------------------------------------------------------------------

nozzle_profile = [
    (0.000, 0.0267),
    (0.021, 0.0267),
    (0.024, 0.0290),
    (0.031, 0.0330),
    (0.055, 0.0330),
    (0.061, 0.0305),
    (0.087, 0.0305),
    (0.094, 0.0260),
    (0.139, 0.0195),
    (0.151, 0.0420),
    (0.166, 0.0535),
    (0.188, 0.0535),
    (0.200, 0.0430),
    (0.200, 0.0240),
    (0.177, 0.0150),
]

lathe(nozzle_base, nozzle_axis, nozzle_profile, 12,
      BRASS, 1.0, True, 0.0,
      band_mats=[
          STEEL,
          STEEL,
          BRASS,
          BRASS,
          BRASS,
          BRASS,
          BRASS,
          BRASS,
          BRASS,
          GRIP,
          GRIP,
          GRIP,
          BRASS,
          DARK,
      ],
      caps=(STEEL, DARK),
      cap_detail=(0.20, 0.71),
      hard=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14))

nozzle_up = (Z - nozzle_axis * Z.dot(nozzle_axis)).normalized()
nozzle_side = nozzle_axis.cross(nozzle_up).normalized()

for sign in (-1, 1):
    side_axis = nozzle_side * sign

    def lug_section(height):
        outline = [
            (0.030, 0.027),
            (0.035, 0.044),
            (0.051, 0.044),
            (0.056, 0.027),
        ]

        return [nozzle_base + nozzle_axis * t +
                side_axis * r + nozzle_up * height
                for t, r in outline]

    prism(lug_section(-0.009), lug_section(0.009),
          BRASS, 1.0, 1.0)

clamp_center = nozzle_base + nozzle_axis * 0.011 + nozzle_up * 0.026

lathe(clamp_center, nozzle_side,
      [(-0.014, 0.0065),
       ( 0.008, 0.0065),
       ( 0.015, 0.0080)],
      6, STEEL, 1.0, False, 0.19,
      cap_detail=(0.68, 1.0), hard=(1,))


# ---------------------------------------------------------------------------
# Single static asset and per-face texture allocation
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

assert triangle_count <= 7000, (
    "HoseReel triangle budget exceeded: %d" % triangle_count)

mesh = bpy.data.meshes.new("HoseReel")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

detail_attribute = mesh.attributes.new(
    name="detail", type="FLOAT", domain="FACE")

for index, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_mats[index]
    polygon.use_smooth = face_smooth[index]
    detail_attribute.data[index].value = face_details[index]

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bm.verts.index_update()
bm.faces.index_update()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Check signed volume separately for every closed component.
for f in bm.faces:
    f.tag = False

for seed_face in bm.faces:
    if seed_face.tag:
        continue

    component = []
    stack = [seed_face]
    seed_face.tag = True

    while stack:
        current = stack.pop()
        component.append(current)

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if not neighbor.tag:
                    neighbor.tag = True
                    stack.append(neighbor)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]
        a = points[0]

        for j in range(1, len(points) - 1):
            volume6 += a.dot(points[j].cross(points[j + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for edge in bm.edges:
    key = tuple(sorted((edge.verts[0].index, edge.verts[1].index)))

    assert len(edge.link_faces) == 2, (
        "Unexpected open or non-manifold edge in HoseReel")

    if key in sharp_edges or not all(f.smooth for f in edge.link_faces):
        edge.smooth = False

    elif all(f.material_index == RUBBER for f in edge.link_faces):
        edge.smooth = True

    elif all(f.material_index == BLUE for f in edge.link_faces):
        edge.smooth = True

    else:
        edge.smooth = edge.calc_face_angle(0.0) < 1.20

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 7000
assert mesh.attributes.get("detail") is not None
assert mesh.attributes["detail"].domain == "FACE"
assert mesh.attributes["detail"].data_type == "FLOAT"

minimum_z = min(v.co.z for v in mesh.vertices)
assert abs(minimum_z - FLOOR) < 0.000001

obj = bpy.data.objects.new("HoseReel", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-1.66, -6.9, 1.2), (1.66, -1.3, 2.7), 1), ((-6.66, -0.9, 1.2), (-1.06, 0.9, 2.7), 1), ((-1.66, 1.3, 1.2), (1.66, 6.9, 2.7), 1), ((1.06, -0.9, 1.2), (6.66, 0.9, 2.7), 1), ((-2.66, -2.9, 6.5), (2.66, 2.9, 8), 0.7)]
