import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(417263)

# LineControlBox
# Dimensions are in metres. Z is up and the operating face points toward -Y.

W = 0.330
D = 0.130
H = 0.220
BOTTOM = 0.150
TOP = BOTTOM + H
CZ = BOTTOM + H * 0.5
FRONT = D * 0.5
PI = math.pi
TAU = math.tau


# ===========================================================================
# MATERIAL GRAPH UTILITIES
# ===========================================================================

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        tree = self.material.node_tree
        tree.nodes.clear()
        self.nodes = tree.nodes
        self.links = tree.links

        self.output = self.nodes.new("ShaderNodeOutputMaterial")
        self.shader = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.links.new(
            self.shader.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        geometry = self.nodes.new("ShaderNodeNewGeometry")
        self.p = geometry.outputs["Position"]

        separate = self.nodes.new("ShaderNodeSeparateXYZ")
        self.links.new(self.p, separate.inputs[0])
        self.x, self.y, self.z = separate.outputs[:3]

    def put(self, socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None):
        node = self.nodes.new("ShaderNodeMath")
        node.operation = operation
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def abs(self, a):
        return self.op("ABSOLUTE", a)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def inverse(self, a):
        return self.sub(1.0, a)

    def add_all(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.add(result, value)
        return result

    def product(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.mul(result, value)
        return result

    def largest(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.maximum(result, value)
        return result

    def clamp(self, value, low=0.0, high=1.0):
        return self.minimum(high, self.maximum(low, value))

    def centered(self, value, amount=1.0):
        return self.mul(self.sub(value, 0.5), amount)

    def length2(self, a, b):
        return self.op(
            "SQRT",
            self.add(self.mul(a, a), self.mul(b, b))
        )

    def smooth(self, value, low, high):
        if low > high:
            return self.inverse(self.smooth(value, high, low))

        node = self.nodes.new("ShaderNodeMapRange")
        node.data_type = "FLOAT"
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        self.put(node.inputs["Value"], value)
        node.inputs["From Min"].default_value = low
        node.inputs["From Max"].default_value = high
        node.inputs["To Min"].default_value = 0.0
        node.inputs["To Max"].default_value = 1.0
        return node.outputs[0]

    def mix(self, factor, a, b):
        node = self.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.clamp_factor = True
        self.put(node.inputs[0], factor)
        self.put(node.inputs[6], a)
        self.put(node.inputs[7], b)
        return node.outputs[2]

    def vec(self, operation, a, b):
        node = self.nodes.new("ShaderNodeVectorMath")
        node.operation = operation
        self.put(node.inputs[0], a)
        self.put(node.inputs[1], b)
        return node.outputs[0]

    def distance(self, point, stretch=(1.0, 1.0, 1.0)):
        vector = self.vec("SUBTRACT", self.p, point)
        if stretch != (1.0, 1.0, 1.0):
            vector = self.vec("MULTIPLY", vector, stretch)
        node = self.nodes.new("ShaderNodeVectorMath")
        node.operation = "LENGTH"
        self.links.new(vector, node.inputs[0])
        return node.outputs["Value"]

    def patch(self, point, radii, warp=None, softness=0.30):
        distance = self.distance(
            point,
            tuple(1.0 / max(0.0001, r) for r in radii)
        )
        if warp is not None:
            distance = self.add(distance, warp)
        return self.smooth(
            distance,
            1.0 + softness,
            1.0 - softness
        )

    def noise(self, scale, detail=2.0, roughness=0.58,
              stretch=None, offset=None, distortion=0.0):
        coord = self.p
        if offset is not None:
            coord = self.vec("ADD", coord, offset)
        if stretch is not None:
            coord = self.vec("MULTIPLY", coord, stretch)

        node = self.nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = "3D"
        self.links.new(coord, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = roughness
        node.inputs["Distortion"].default_value = distortion
        return node.outputs["Fac"]

    def abrasion(self, u, v, u0, v0, extent, slope, bend,
                 width, waviness, breakup):
        # A broad, curved scrape with irregular shoulders and tapered ends.
        # The continuous core prevents discontinuous dashed scratches.
        du = self.sub(u, u0)
        centre = self.add_all(
            v0,
            self.mul(du, self.add(slope, self.mul(du, bend))),
            self.centered(waviness, 0.0032)
        )
        across = self.abs(self.sub(v, centre))
        across = self.add(across, self.centered(breakup, 0.00125))

        core = self.smooth(across, width + 0.00165, width * 0.52)
        ends = self.smooth(self.abs(du), extent, extent * 0.48)
        return self.product(
            core, ends,
            self.add(0.70, self.mul(breakup, 0.30))
        )

    def strokes(self, scale, offset, width, reach, keep=0.7):
        # One slightly curved scratch per random cell of the x-z plane, each with its own direction, length and strength.
        flat = self.nodes.new("ShaderNodeCombineXYZ")
        self.put(flat.inputs[0], self.add(self.x, offset))
        self.put(flat.inputs[1], self.add(self.z, offset * 0.37))
        cell = self.nodes.new("ShaderNodeTexVoronoi")
        cell.voronoi_dimensions = "2D"
        self.links.new(flat.outputs[0], cell.inputs["Vector"])
        cell.inputs["Scale"].default_value = scale
        cell.inputs["Randomness"].default_value = 0.85
        dice = self.nodes.new("ShaderNodeSeparateXYZ")
        self.links.new(cell.outputs["Color"], dice.inputs[0])
        r0, r1, r2 = dice.outputs[:3]
        turn = self.nodes.new("ShaderNodeVectorRotate")
        turn.rotation_type = "Z_AXIS"
        self.put(turn.inputs["Vector"], self.vec("SUBTRACT", flat.outputs[0], cell.outputs["Position"]))
        self.put(turn.inputs["Angle"], self.mul(r0, TAU))
        local = self.nodes.new("ShaderNodeSeparateXYZ")
        self.links.new(turn.outputs[0], local.inputs[0])
        u, v = local.outputs[0], local.outputs[1]
        half = self.mul(self.add(0.2, self.mul(self.mul(r1, r1), 0.8)), reach / scale)
        v = self.add(v, self.mul(self.mul(u, u), self.centered(r2, 14.0)))
        return self.product(
            self.smooth(self.op("DIVIDE", self.abs(u), half), 1.0, 0.4),
            self.smooth(self.abs(v), width, width * 0.15),
            self.smooth(r2, 1.0 - keep, 1.02 - keep),
            self.add(0.35, self.mul(r1, 0.65))
        )

    def finish(self, color, metallic, roughness, height=None,
               bump_distance=0.0002, bump_strength=0.32):
        self.put(self.shader.inputs["Base Color"], color)
        self.put(self.shader.inputs["Metallic"], metallic)
        self.put(self.shader.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.nodes.new("ShaderNodeBump")
            bump.inputs["Distance"].default_value = bump_distance
            bump.inputs["Strength"].default_value = bump_strength
            self.put(bump.inputs["Height"], height)
            self.links.new(bump.outputs["Normal"], self.shader.inputs["Normal"])

        # Arrange nodes by dependency depth.
        parents = {}
        for link in self.links:
            parents.setdefault(
                link.to_node.as_pointer(), []
            ).append(link.from_node)

        depths = {}

        def depth(node):
            key = node.as_pointer()
            if key not in depths:
                previous = parents.get(key, [])
                depths[key] = (
                    1 + max(depth(parent) for parent in previous)
                    if previous else 0
                )
            return depths[key]

        columns = {}
        for node in self.nodes:
            columns.setdefault(depth(node), []).append(node)

        last = max(columns)
        for column, nodes in columns.items():
            cursor = 0
            for node in nodes:
                node.location = ((column - last) * 240, -cursor)
                cursor += 560 if node == self.shader else 265

        return self.material


# ===========================================================================
# MARINE ENAMEL, EXPOSED GALVANISING AND LOCAL CONTAMINATION
# ===========================================================================

def make_enamel():
    s = Surface("LCB | Worn Atlantic blue enamel")

    broad = s.noise(
        7.8, 3.0, 0.61,
        offset=(1.38, 0.63, -2.7)
    )
    broken = s.noise(
        30.0, 2.8, 0.62,
        offset=(-0.54, 2.8, 0.14),
        distortion=0.28
    )
    grain = s.noise(
        87.0, 2.1, 0.57,
        offset=(0.22, -1.5, 3.4)
    )
    fine = s.noise(
        225.0, 1.5, 0.54,
        offset=(0.8, 1.2, 0.5)
    )
    runoff = s.noise(
        66.0, 2.3, 0.61,
        stretch=(1.0, 1.0, 0.175),
        offset=(-2.0, 0.7, 1.0),
        distortion=0.30
    )
    wetfield = s.noise(
        16.0, 2.8, 0.64,
        stretch=(1.0, 0.92, 0.47),
        offset=(2.8, 1.73, -1.2),
        distortion=0.21
    )

    warp = s.add(
        s.centered(broken, 1.12),
        s.centered(grain, 0.83)
    )

    ax = s.abs(s.x)
    az = s.abs(s.sub(s.z, CZ))
    ay = s.abs(s.y)

    # Analytic edge susceptibility follows the actual casting dimensions.
    rx = s.maximum(0.0, s.sub(ax, 0.145))
    rz = s.maximum(0.0, s.sub(az, 0.090))
    perimeter = s.length2(rx, rz)
    rim = s.smooth(perimeter, 0.008, 0.020)
    face_edge = s.smooth(ay, 0.050, 0.065)
    joint = s.smooth(s.abs(s.add(s.y, 0.046)), 0.012, 0.0012)

    corner = s.mul(
        s.smooth(ax, 0.141, 0.164),
        s.smooth(az, 0.083, 0.109)
    )
    edge = s.maximum(
        s.mul(rim, s.maximum(face_edge, joint)),
        corner
    )

    front = s.smooth(s.y, -0.053, -0.064)
    right = s.smooth(s.x, 0.151, 0.164)
    left = s.smooth(s.x, -0.151, -0.164)
    roof = s.smooth(s.z, TOP - 0.013, TOP - 0.001)

    # Different handling patterns on the lid, side walls and top lip.
    impact_a = s.patch(
        (-0.144, -0.061, 0.350),
        (0.034, 0.019, 0.016), warp, 0.36
    )
    impact_b = s.patch(
        (0.157, -0.039, 0.211),
        (0.013, 0.025, 0.039), warp, 0.40
    )
    impact_c = s.patch(
        (0.064, -0.061, 0.154),
        (0.047, 0.013, 0.010), warp, 0.35
    )
    impact_d = s.patch(
        (-0.162, 0.016, 0.243),
        (0.010, 0.038, 0.025), warp, 0.32
    )
    impact_e = s.patch(
        (0.116, -0.018, TOP),
        (0.039, 0.023, 0.010), warp, 0.45
    )

    handling = s.largest(
        impact_a,
        s.mul(impact_b, 0.91),
        s.mul(impact_c, 0.85),
        s.mul(impact_d, 0.74),
        s.mul(impact_e, 0.58)
    )

    weld_distance = s.length2(
        s.sub(ax, 0.1585), s.sub(s.y, 0.0633)
    )
    weld_zone = s.smooth(weld_distance, 0.016, 0.003)

    port_distance = s.length2(
        s.sub(ax, 0.086), s.sub(s.y, 0.003)
    )
    port_zone = s.mul(
        s.smooth(port_distance, 0.041, 0.018),
        s.smooth(s.z, BOTTOM + 0.016, BOTTOM - 0.001)
    )

    corrosion_zone = s.maximum(weld_zone, port_zone)

    # Paint breaks off in ragged flakes at edges, guards, bolts and the lever, with whole stretches between.
    ragged = s.noise(95.0, 8.0, 0.74, offset=(3.1, 0.4, 1.9))
    lumps = s.noise(31.0, 4.0, 0.62, offset=(-1.7, 2.2, 0.8))
    spared = s.smooth(s.noise(10.5, 2.0, 0.5, offset=(5.3, -0.9, 2.6)), 0.40, 0.60)
    guard_d = s.length2(s.minimum(ax, s.abs(s.sub(ax, 0.100))), s.sub(s.z, CZ))
    screw_d = s.length2(s.minimum(ax, s.abs(s.sub(ax, 0.140))), s.sub(az, 0.083))
    guard_hit = s.product(front, s.smooth(guard_d, 0.0540, 0.0455), 0.66)
    screw_hit = s.product(front, s.smooth(screw_d, 0.0165, 0.0085), 0.78)
    lever_hit = s.product(roof, s.smooth(ax, 0.085, 0.045), 0.58)
    where = s.largest(s.mul(edge, 0.92), s.mul(corner, 1.0), guard_hit, screw_hit, lever_hit,
                      s.mul(handling, 0.60), s.mul(corrosion_zone, 0.95))
    where = s.mul(where, s.add(0.45, s.mul(spared, 0.55)))
    attack = s.add_all(
        s.mul(ragged, 0.62), s.mul(lumps, 0.38),
        s.mul(where, 0.205)
    )
    chips = s.smooth(attack, 0.655, 0.667)
    rubbed = s.smooth(attack, 0.565, 0.655)

    # Isolated grazing damage grows out of worn edges.
    # Each scrape has a different bend, length, flow and surface exposure.
    scrape_a = s.abrasion(
        s.x, s.z, -0.121, 0.352,
        0.025, -0.16, 4.8, 0.00165, broken, grain
    )
    scrape_b = s.abrasion(
        s.x, s.z, 0.122, 0.167,
        0.017, 0.41, -7.2, 0.00145, grain, broken
    )
    scrape_c = s.abrasion(
        s.y, s.z, -0.031, 0.217,
        0.023, 0.79, -5.6, 0.0016, broken, grain
    )
    scrape_d = s.abrasion(
        s.y, s.z, 0.019, 0.247,
        0.019, -0.32, 8.3, 0.00185, grain, broken
    )

    scrapes = s.largest(
        s.mul(front, s.maximum(scrape_a, scrape_b)),
        s.mul(right, scrape_c),
        s.mul(left, scrape_d)
    )

    scrapes = s.mul(scrapes, 0.0)
    fine_marks = s.largest(s.strokes(17.0, 3.3, 0.0008, 0.55, 0.6),
                           s.strokes(38.0, 8.1, 0.0007, 0.55, 0.6),
                           s.strokes(66.0, 5.7, 0.0006, 0.55, 0.5))
    fine_marks = s.mul(fine_marks, s.smooth(guard_d, 0.085, 0.045))

    blue = s.mix(
        s.smooth(broad, 0.12, 0.87),
        (0.008, 0.050, 0.102, 1.0),
        (0.016, 0.119, 0.205, 1.0)
    )
    blue = s.mix(
        s.mul(s.smooth(broken, 0.27, 0.76), 0.14),
        blue,
        (0.029, 0.111, 0.173, 1.0)
    )
    blue = s.mix(
        s.mul(rubbed, 0.44),
        blue,
        (0.056, 0.149, 0.204, 1.0)
    )

    # Sun-bleached toward the top, with pale scuffs where gloves search for the buttons.
    blue = s.mix(
        s.product(s.smooth(s.z, 0.215, 0.372), s.smooth(broad, 0.25, 0.70), 0.62),
        blue, (0.066, 0.190, 0.262, 1.0)
    )
    blue = s.mix(s.mul(fine_marks, 0.55), blue, (0.150, 0.265, 0.320, 1.0))

    # A narrow, subdued oxidised primer transition borders exposed zinc.
    primer = s.mul(
        s.smooth(attack, 0.622, 0.632),
        s.inverse(chips)
    )
    blue = s.mix(
        s.mul(primer, 0.88),
        blue,
        (0.225, 0.240, 0.232, 1.0)
    )

    zinc = s.mix(
        s.smooth(
            s.add(s.mul(grain, 0.66), s.mul(broken, 0.34)),
            0.29, 0.72
        ),
        (0.150, 0.172, 0.181, 1.0),
        (0.376, 0.405, 0.414, 1.0)
    )
    color = s.mix(chips, blue, zinc)

    rust_field = s.add_all(
        s.mul(broken, 0.57),
        s.mul(grain, 0.43),
        s.mul(corrosion_zone, 0.35),
        s.mul(s.smooth(s.z, 0.197, 0.150), 0.095)
    )
    rust = s.product(chips, s.smooth(attack, 0.672, 0.715), s.smooth(rust_field, 0.42, 0.62))
    rust_color = s.mix(
        s.smooth(grain, 0.24, 0.77),
        (0.037, 0.012, 0.005, 1.0),
        (0.225, 0.063, 0.015, 1.0)
    )
    color = s.mix(rust, color, rust_color)

    # Contact grime under button guards and around lid fasteners.
    button_dx = s.minimum(ax, s.abs(s.sub(ax, 0.100)))
    button_d = s.length2(button_dx, s.sub(s.z, CZ))
    button_shadow = s.product(
        front,
        s.smooth(button_d, 0.0535, 0.0440),
        s.add(0.56, s.mul(broken, 0.44))
    )
    button_bottom = s.product(
        button_shadow,
        s.smooth(s.z, CZ + 0.003, CZ - 0.040),
        s.smooth(s.add(grain, s.centered(broken, 0.52)), 0.32, 0.71)
    )

    bolt_dx = s.minimum(ax, s.abs(s.sub(ax, 0.140)))
    bolt_d = s.length2(bolt_dx, s.sub(az, 0.083))
    bolt_shadow = s.product(
        front,
        s.smooth(bolt_d, 0.014, 0.0078),
        s.add(0.48, s.mul(grain, 0.52))
    )

    contact = s.maximum(button_shadow, bolt_shadow)
    color = s.mix(
        s.mul(contact, 0.55),
        color,
        (0.009, 0.017, 0.019, 1.0)
    )
    color = s.mix(
        s.mul(button_bottom, 0.55),
        color,
        (0.075, 0.045, 0.020, 1.0)
    )

    # Greasy hand film around the guards, dirt along the edges, thin runs below the screws.
    grease = s.product(front, s.smooth(guard_d, 0.082, 0.046),
                       s.smooth(s.add(s.mul(lumps, 0.6), s.mul(ragged, 0.4)), 0.40, 0.60))
    color = s.mix(s.mul(grease, 0.42), color, (0.022, 0.026, 0.022, 1.0))
    hidden = s.product(s.smooth(perimeter, 0.0, 0.012), s.smooth(ragged, 0.42, 0.60), s.inverse(chips))
    color = s.mix(s.mul(hidden, 0.45), color, (0.020, 0.030, 0.032, 1.0))
    thread = s.noise(150.0, 3.0, 0.6, stretch=(1.0, 1.0, 0.10), offset=(0.9, 2.4, 0.3))
    pick = s.noise(11.0, 1.0, 0.5, stretch=(1.0, 0.0, 1.0), offset=(2.9, 0.0, 7.4))
    side_x = s.abs(s.add(s.minimum(ax, s.abs(s.sub(ax, 0.140))), s.centered(thread, 0.0035)))
    runs = None
    for top_z, reach in ((CZ + 0.076, 0.052), (CZ - 0.090, 0.022)):
        fall = s.sub(top_z, s.z)
        part = s.product(s.smooth(fall, -0.002, 0.003), s.smooth(s.mul(fall, s.add(0.55, pick)), reach, reach * 0.15))
        runs = part if runs is None else s.maximum(runs, part)
    runs = s.product(runs, front, s.smooth(side_x, 0.0042, 0.0008), s.smooth(thread, 0.36, 0.58))
    color = s.mix(s.mul(runs, 0.66), color, (0.120, 0.042, 0.014, 1.0))
    splash = s.product(s.smooth(thread, 0.555, 0.665), s.smooth(lumps, 0.47, 0.62), s.inverse(chips))
    color = s.mix(s.mul(splash, 0.17), color, (0.330, 0.365, 0.350, 1.0))

    # A few long rain tracks have formed under particular fasteners.
    trail_a = s.patch(
        (-0.140, -0.065, 0.321),
        (0.0078, 0.0048, 0.026), warp, 0.40
    )
    trail_b = s.patch(
        (0.002, -0.065, 0.330),
        (0.0048, 0.0048, 0.018), warp, 0.45
    )
    trail_c = s.patch(
        (0.138, -0.065, 0.167),
        (0.0090, 0.0050, 0.014), warp, 0.40
    )
    trails = s.product(
        s.largest(trail_a, s.mul(trail_b, 0.52), trail_c),
        s.smooth(runoff, 0.28, 0.72)
    )
    color = s.mix(
        s.mul(trails, 0.0),
        color,
        (0.135, 0.045, 0.014, 1.0)
    )

    # Local salt crust, drainage and tide marks.
    salt_a = s.patch(
        (-0.085, -0.065, 0.195),
        (0.037, 0.006, 0.018), warp, 0.50
    )
    salt_b = s.patch(
        (0.130, -0.065, 0.315),
        (0.019, 0.006, 0.032), warp, 0.52
    )
    salt_c = s.patch(
        (-0.159, -0.019, 0.307),
        (0.012, 0.035, 0.036), warp, 0.58
    )
    salt_d = s.patch(
        (0.058, 0.022, TOP),
        (0.022, 0.025, 0.007), warp, 0.52
    )
    salt_focus = s.largest(salt_a, salt_b, salt_c, salt_d)

    salt_field = s.add_all(
        s.mul(runoff, 0.43),
        s.mul(broad, 0.23),
        s.mul(grain, 0.34),
        s.mul(joint, 0.075),
        s.mul(s.smooth(s.z, 0.194, 0.150), 0.085),
        s.mul(salt_focus, 0.0),
        s.mul(button_bottom, 0.081),
        s.mul(roof, 0.018)
    )
    salt = s.smooth(salt_field, 0.648, 0.778)
    salt_tint = s.mix(
        grain,
        (0.250, 0.281, 0.264, 1.0),
        (0.547, 0.558, 0.505, 1.0)
    )
    color = s.mix(s.mul(salt, 0.49), color, salt_tint)

    # Dried bait collects beside the lower screws and in the boot flange.
    residue_a = s.patch(
        (-0.128, -0.065, 0.174),
        (0.015, 0.005, 0.008), warp, 0.42
    )
    residue_b = s.patch(
        (0.146, -0.064, 0.190),
        (0.007, 0.006, 0.012), warp, 0.43
    )
    residue_c = s.patch(
        (-0.050, 0.030, TOP),
        (0.013, 0.010, 0.0045), warp, 0.35
    )
    residue_d = s.patch(
        (-0.085, -0.065, 0.216),
        (0.011, 0.004, 0.0055), warp, 0.42
    )
    residue_zone = s.largest(
        residue_a, residue_b, residue_c, residue_d
    )

    bait = s.smooth(
        s.add_all(
            s.mul(residue_zone, 0.0),
            s.mul(broken, 0.24),
            s.mul(grain, 0.46),
            s.mul(fine, 0.12)
        ),
        0.780, 0.938
    )
    bait_color = s.mix(
        s.smooth(grain, 0.27, 0.75),
        (0.055, 0.026, 0.010, 1.0),
        (0.251, 0.144, 0.056, 1.0)
    )
    color = s.mix(s.mul(bait, 0.89), color, bait_color)

    # Small embedded scale fragments with irregular, feathered silhouettes.
    scale_warp = s.centered(grain, 0.53)
    scale_a = s.patch(
        (-0.124, -0.065, 0.1755),
        (0.0038, 0.0025, 0.0026), scale_warp, 0.43
    )
    scale_b = s.patch(
        (-0.130, -0.065, 0.1705),
        (0.0021, 0.0025, 0.0030), scale_warp, 0.49
    )
    scale_c = s.patch(
        (0.145, -0.065, 0.194),
        (0.0026, 0.0026, 0.0035), scale_warp, 0.43
    )
    scale_d = s.patch(
        (-0.052, 0.032, TOP),
        (0.0037, 0.0023, 0.0027), scale_warp, 0.41
    )
    scales = s.mul(0.0, scale_a)

    scale_color = s.mix(
        grain,
        (0.218, 0.283, 0.284, 1.0),
        (0.573, 0.608, 0.568, 1.0)
    )
    color = s.mix(s.mul(scales, 0.88), color, scale_color)

    wet = s.smooth(
        s.add_all(wetfield, s.centered(runoff, 0.31),
                  s.centered(broken, 0.24)),
        0.391, 0.632
    )

    metallic = s.mul(
        s.mul(chips, 0.92),
        s.inverse(s.largest(rust, salt, bait, contact))
    )
    metallic = s.maximum(metallic, s.mul(scales, 0.58))

    roughness = s.add_all(
        0.375,
        s.mul(grease, 0.05),
        s.mul(splash, 0.16),
        s.mul(runs, 0.16),
        s.mul(fine_marks, 0.10),
        s.mul(fine, 0.051),
        s.mul(broken, 0.036),
        s.mul(wet, -0.166),
        s.mul(rubbed, 0.041),
        s.mul(rust, 0.216),
        s.mul(salt, 0.178),
        s.mul(bait, 0.173),
        s.mul(scales, -0.082)
    )

    height = s.add_all(
        s.mul(fine, 0.109),
        s.mul(grain, 0.087),
        s.mul(s.inverse(chips), 0.43),
        s.mul(rust, 0.27),
        s.mul(salt, 0.16),
        s.mul(bait, 0.43),
        s.mul(scales, 0.18),
        s.mul(scrapes, -0.12)
    )
    return s.finish(
        color, metallic, s.clamp(roughness, 0.115, 0.81),
        height, 0.00034, 0.41
    )


# ===========================================================================
# METALS
# ===========================================================================

def make_metal(name, low, high, salt_amount, oxide_amount,
               base_roughness, seed, polished=False):
    s = Surface(name)

    cloud = s.noise(
        13.2, 2.7, 0.61,
        offset=(0.356 + seed, 1.7, -0.85)
    )
    zinc = s.noise(
        54.0, 2.2, 0.58,
        offset=(0.73, -0.42 + seed, 2.04)
    )
    grain = s.noise(
        199.0, 1.6, 0.54,
        offset=(3.26, 0.17, -1.4 + seed)
    )
    streak = s.noise(
        47.0, 2.5, 0.61,
        stretch=(1.0, 1.0, 0.27),
        offset=(1.74, 0.6 + seed, 1.35)
    )
    wet = s.noise(
        23.0, 2.2, 0.61,
        offset=(seed, 1.31, -2.2)
    )

    variation = s.add(
        s.mul(zinc, 0.48),
        s.mul(cloud, 0.52)
    )
    color = s.mix(s.smooth(variation, 0.13, 0.86), low, high)

    lower = s.smooth(s.z, BOTTOM + 0.030, BOTTOM - 0.035)
    rear = s.smooth(s.y, 0.040, 0.070)
    field = s.add_all(
        s.mul(cloud, 0.45),
        s.mul(zinc, 0.35),
        s.mul(grain, 0.20),
        s.mul(lower, 0.062),
        s.mul(rear, 0.062)
    )

    oxide = s.mul(s.smooth(field, 0.617, 0.779), oxide_amount)
    rust_color = s.mix(
        zinc,
        (0.042, 0.014, 0.005, 1.0),
        (0.227, 0.066, 0.016, 1.0)
    )
    color = s.mix(oxide, color, rust_color)

    deposits = s.mul(
        s.smooth(
            s.add(s.mul(streak, 0.61), s.mul(zinc, 0.39)),
            0.627, 0.781
        ),
        salt_amount
    )
    color = s.mix(
        s.mul(deposits, 0.48),
        color,
        (0.425, 0.447, 0.415, 1.0)
    )

    grime = s.smooth(s.noise(44.0, 6.0, 0.70, offset=(seed, 3.7, 1.1)), 0.46, 0.64)
    marks = s.maximum(s.strokes(52.0, 1.9 + seed, 0.0007, 0.55), s.strokes(95.0, 6.3 + seed, 0.0006, 0.55))
    color = s.mix(s.mul(grime, 0.50), color, (0.060, 0.055, 0.042, 1.0))
    color = s.mix(s.mul(marks, 0.55), color, (0.560, 0.575, 0.565, 1.0))
    metallic = s.mul(0.946, s.inverse(s.largest(oxide, deposits, s.mul(grime, 0.45))))
    roughness = s.add_all(
        base_roughness + 0.13,
        s.mul(grime, 0.16),
        s.mul(marks, -0.08),
        s.mul(cloud, 0.066),
        s.mul(grain, 0.063),
        s.mul(s.smooth(wet, 0.34, 0.66), -0.063),
        s.mul(oxide, 0.302),
        s.mul(deposits, 0.175)
    )

    height = s.add_all(
        s.mul(grain, 0.21 if polished else 0.30),
        s.mul(zinc, 0.083),
        s.mul(oxide, 0.34),
        s.mul(deposits, 0.14)
    )

    return s.finish(
        color, metallic, s.clamp(roughness, 0.095, 0.78),
        height, 0.00011 if polished else 0.00017, 0.28
    )


def make_mounting_steel():
    s = Surface("LCB | Rear bracket | weathered galvanised plate")

    broad = s.noise(
        6.7, 2.8, 0.58,
        offset=(1.8, 2.0, 0.1)
    )
    mid = s.noise(
        32.0, 2.4, 0.60,
        offset=(2.3, 0.5, -1.5),
        distortion=0.22
    )
    fine = s.noise(
        166.0, 1.7, 0.54,
        offset=(-0.8, 1.3, 0.94)
    )
    drainage = s.noise(
        47.0, 2.7, 0.62,
        stretch=(1.0, 1.0, 0.17),
        offset=(0.4, 2.1, -0.8),
        distortion=0.32
    )
    brushing = s.noise(
        42.0, 2.1, 0.58,
        stretch=(0.19, 0.6, 1.0),
        offset=(2.1, -0.1, 3.7)
    )

    ax = s.abs(s.x)
    az = s.abs(s.sub(s.z, CZ))
    warp = s.add(s.centered(mid, 1.15), s.centered(fine, 0.55))

    outer_ear = s.smooth(ax, 0.174, 0.204)
    waist = s.product(
        s.smooth(ax, 0.140, 0.158),
        s.smooth(az, 0.061, 0.037)
    )
    upper_lower = s.smooth(az, 0.081, 0.100)
    edge = s.largest(outer_ear, waist, upper_lower)

    bolt_d = s.length2(s.sub(ax, 0.185), s.sub(az, 0.077))
    clamped = s.smooth(bolt_d, 0.024, 0.008)

    wet_corner = s.patch(
        (-0.149, 0.073, 0.177),
        (0.052, 0.022, 0.031), warp, 0.39
    )
    upper_rust = s.patch(
        (0.112, 0.075, 0.354),
        (0.045, 0.015, 0.015), warp, 0.43
    )
    rubbing = s.patch(
        (-0.039, 0.076, 0.269),
        (0.121, 0.009, 0.056), warp, 0.58
    )

    base = s.mix(
        s.smooth(broad, 0.13, 0.87),
        (0.097, 0.117, 0.125, 1.0),
        (0.201, 0.226, 0.232, 1.0)
    )
    base = s.mix(
        s.mul(mid, 0.18),
        base,
        (0.222, 0.239, 0.238, 1.0)
    )
    base = s.mix(
        s.product(rubbing, brushing, 0.42),
        base,
        (0.272, 0.289, 0.289, 1.0)
    )

    oxide_field = s.add_all(
        s.mul(mid, 0.42),
        s.mul(drainage, 0.34),
        s.mul(fine, 0.24),
        s.mul(edge, 0.156),
        s.mul(wet_corner, 0.157),
        s.mul(upper_rust, 0.145),
        s.mul(clamped, 0.109)
    )
    oxide = s.smooth(oxide_field, 0.704, 0.836)
    rust_color = s.mix(
        mid,
        (0.041, 0.014, 0.006, 1.0),
        (0.223, 0.069, 0.017, 1.0)
    )
    color = s.mix(oxide, base, rust_color)

    salt = s.smooth(
        s.add_all(
            s.mul(drainage, 0.53),
            s.mul(broad, 0.21),
            s.mul(fine, 0.26),
            s.mul(edge, 0.069)
        ),
        0.655, 0.790
    )
    color = s.mix(
        s.mul(salt, 0.39),
        color,
        (0.362, 0.389, 0.367, 1.0)
    )

    pressure = s.product(clamped, s.inverse(oxide), 0.34)
    color = s.mix(
        pressure, color, (0.282, 0.295, 0.286, 1.0)
    )

    metallic = s.mul(0.89, s.inverse(s.maximum(oxide, salt)))
    roughness = s.add_all(
        0.266,
        s.mul(broad, 0.095),
        s.mul(fine, 0.055),
        s.mul(s.smooth(drainage, 0.39, 0.66), -0.099),
        s.mul(oxide, 0.228),
        s.mul(salt, 0.145),
        s.mul(pressure, -0.105)
    )

    height = s.add_all(
        s.mul(fine, 0.22),
        s.mul(brushing, 0.075),
        s.mul(oxide, 0.39),
        s.mul(salt, 0.13)
    )
    return s.finish(
        color, metallic, s.clamp(roughness, 0.15, 0.78),
        height, 0.00019, 0.29
    )


# ===========================================================================
# RUBBER AND CONTROLS
# ===========================================================================

def make_rubber(name, low, high, rough, contamination, seed):
    s = Surface(name)

    cloud = s.noise(
        15.0, 2.6, 0.60,
        offset=(0.78 + seed, -2.17, 0.65)
    )
    grain = s.noise(
        110.0, 2.0, 0.58,
        offset=(0.50, 0.80 + seed, 2.16)
    )
    fine = s.noise(
        234.0, 1.5, 0.52,
        offset=(1.4, seed, 0.52)
    )
    wet = s.noise(
        24.0, 2.2, 0.60,
        stretch=(1.0, 1.0, 0.43),
        offset=(2.67, 1.63, 0.35 + seed)
    )

    color = s.mix(s.smooth(cloud, 0.14, 0.87), low, high)
    dirt = s.mul(
        s.smooth(
            s.add(s.mul(cloud, 0.48), s.mul(grain, 0.52)),
            0.500, 0.680
        ),
        min(1.0, contamination * 1.8)
    )
    color = s.mix(dirt, color, (0.128, 0.122, 0.100, 1.0))

    roughness = s.add_all(
        rough,
        s.mul(s.smooth(wet, 0.36, 0.69), -0.116),
        s.mul(fine, 0.061),
        s.mul(dirt, 0.183)
    )
    height = s.add(s.mul(fine, 0.46), s.mul(grain, 0.23))

    return s.finish(
        color, 0.0, s.clamp(roughness, 0.15, 0.80),
        height, 0.000135, 0.32
    )


def make_button(name, dark, bright, aged, cx, seed,
                thumb_x, thumb_z, wear_x, wear_z):
    s = Surface(name)

    cloud = s.noise(
        18.0, 2.7, 0.59,
        offset=(seed, 1.7 - seed, 0.48 + seed)
    )
    medium = s.noise(
        47.0, 2.4, 0.62,
        offset=(2.0, seed + 0.15, -1.6),
        distortion=0.31
    )
    grain = s.noise(
        112.0, 2.0, 0.59,
        offset=(1.5, seed, 2.4)
    )
    fine = s.noise(
        238.0, 1.5, 0.52,
        offset=(seed, 0.63, 0.91)
    )

    warp = s.add(
        s.centered(medium, 0.96),
        s.centered(grain, 0.55)
    )

    face = s.smooth(s.y, -0.085, -0.0945)
    radial = s.length2(s.sub(s.x, cx), s.sub(s.z, CZ))
    shoulder = s.smooth(radial, 0.026, 0.036)

    color = s.mix(s.smooth(cloud, 0.11, 0.87), dark, bright)

    # Broad, smooth thumb polishing is primarily a roughness change.
    thumb = s.patch(
        (cx + thumb_x, -0.095, CZ + thumb_z),
        (0.020, 0.008, 0.017), warp, 0.58
    )
    thumb = s.mul(face, thumb)

    local_wear = s.patch(
        (cx + wear_x, -0.092, CZ + wear_z),
        (0.012, 0.0065, 0.009), warp, 0.43
    )

    bloom = s.smooth(
        s.add_all(
            s.mul(cloud, 0.40),
            s.mul(medium, 0.30),
            s.mul(grain, 0.30),
            s.mul(shoulder, 0.082),
            s.mul(local_wear, 0.151)
        ),
        0.609, 0.764
    )
    color = s.mix(s.mul(bloom, 0.39), color, aged)
    color = s.mix(s.mul(thumb, 0.075), color, aged)

    # Years of wet gloves: uneven fading, a paler rubbed middle, fine curved scratches, nicked shoulder.
    pale = tuple(min(0.85, c * 0.78 + 0.105) for c in aged[:3]) + (1.0,)
    blot = s.noise(27.0, 6.0, 0.70, offset=(seed, 0.2, seed * 1.7))
    chipped = s.noise(120.0, 7.0, 0.74, offset=(0.4, seed, 3.8))
    color = s.mix(s.mul(s.smooth(blot, 0.40, 0.66), 0.40), color, aged)
    middle = s.length2(s.sub(s.x, cx + thumb_x), s.sub(s.z, CZ + thumb_z))
    middle = s.product(face, s.smooth(s.add(middle, s.centered(s.add(s.mul(blot, 0.6), s.mul(chipped, 0.4)), 0.110)), 0.030, 0.010))
    color = s.mix(s.mul(middle, 0.30), color, pale)
    marks = s.product(face, s.largest(s.mul(s.strokes(23.0, seed, 0.0007, 0.60, 0.65), 0.9), s.mul(s.strokes(61.0, seed + 2.1, 0.0006, 0.58, 0.35), 0.6),
                                      s.mul(s.strokes(130.0, seed + 4.4, 0.0006, 0.58, 0.55), 0.45)))
    color = s.mix(s.product(marks, s.smooth(blot, 0.36, 0.58), 0.55), color, pale)
    dark_marks = s.product(face, s.strokes(34.0, seed + 7.2, 0.0006, 0.58, 0.45))
    color = s.mix(s.mul(dark_marks, 0.45), color, (0.045, 0.036, 0.026, 1.0))
    nick = s.product(s.smooth(radial, 0.0285, 0.0325), s.smooth(chipped, 0.590, 0.605))
    color = s.mix(s.mul(nick, 0.80), color, (0.070, 0.055, 0.040, 1.0))
    gap_dirt = s.product(s.smooth(s.y, -0.0935, -0.0840), s.smooth(s.add(s.mul(blot, 0.6), s.mul(chipped, 0.4)), 0.34, 0.56))
    color = s.mix(s.mul(gap_dirt, 0.80), color, (0.040, 0.030, 0.018, 1.0))
    film = s.product(s.smooth(radial, 0.018, 0.034), s.smooth(blot, 0.46, 0.62))
    color = s.mix(s.mul(film, 0.38), color, (0.085, 0.060, 0.034, 1.0))

    # Water and grime remain in the sheltered lower parts of the cap.
    trapped = s.product(
        s.smooth(s.z, CZ + 0.003, CZ - 0.030),
        s.smooth(s.y, -0.093, -0.080),
        s.smooth(
            s.add(s.mul(medium, 0.59), s.mul(grain, 0.41)),
            0.32, 0.72
        )
    )
    color = s.mix(
        s.mul(trapped, 0.57),
        color,
        (0.025, 0.023, 0.016, 1.0)
    )

    salt = s.product(
        shoulder,
        s.smooth(
            s.add(s.mul(grain, 0.48), s.mul(medium, 0.52)),
            0.634, 0.787
        ),
        0.43
    )
    color = s.mix(
        salt, color, (0.305, 0.317, 0.281, 1.0)
    )

    # No decorative stroke is repeated across the three operating faces.
    roughness = s.add_all(
        0.400,
        s.mul(middle, -0.06),
        s.mul(marks, 0.10),
        s.mul(gap_dirt, 0.18),
        s.mul(film, 0.10),
        s.mul(cloud, 0.087),
        s.mul(fine, 0.064),
        s.mul(bloom, 0.071),
        s.mul(thumb, -0.120),
        s.mul(trapped, -0.107),
        s.mul(salt, 0.13)
    )
    height = s.add_all(
        s.mul(fine, 0.37),
        s.mul(grain, 0.15),
        s.mul(bloom, 0.095),
        s.mul(marks, -0.40),
        s.mul(nick, -1.0),
        s.mul(salt, 0.15)
    )

    return s.finish(
        color, 0.0, s.clamp(roughness, 0.16, 0.74),
        height, 0.00014, 0.31
    )


paint = make_enamel()
mounting = make_mounting_steel()

zinc = make_metal(
    "LCB | Galvanised guard steel",
    (0.168, 0.188, 0.197, 1.0),
    (0.374, 0.399, 0.403, 1.0),
    0.53, 0.37, 0.191, 0.31
)

stainless = make_metal(
    "LCB | Burnished stainless steel",
    (0.240, 0.253, 0.257, 1.0),
    (0.480, 0.497, 0.488, 1.0),
    0.31, 0.18, 0.154, 0.76, True
)

dark_steel = make_metal(
    "LCB | Sheltered steel and fastener seats",
    (0.039, 0.047, 0.048, 1.0),
    (0.139, 0.151, 0.151, 1.0),
    0.45, 0.54, 0.231, 1.14
)

hydraulic = make_metal(
    "LCB | Zinc plated hydraulic unions",
    (0.136, 0.138, 0.117, 1.0),
    (0.347, 0.338, 0.287, 1.0),
    0.58, 0.63, 0.198, 1.73
)

weld = make_metal(
    "LCB | Oxidised weld fillets",
    (0.039, 0.019, 0.009, 1.0),
    (0.161, 0.077, 0.028, 1.0),
    0.52, 1.0, 0.307, 2.28
)

gasket = make_rubber(
    "LCB | Compressed weather seal",
    (0.003, 0.004, 0.005, 1.0),
    (0.017, 0.021, 0.022, 1.0),
    0.395, 0.25, 0.23
)

boot = make_rubber(
    "LCB | EPDM lever gaiter",
    (0.005, 0.007, 0.008, 1.0),
    (0.029, 0.035, 0.037, 1.0),
    0.365, 0.37, 1.24
)

hose = make_rubber(
    "LCB | Hydraulic hose jacket",
    (0.0035, 0.0045, 0.0050, 1.0),
    (0.019, 0.024, 0.025, 1.0),
    0.437, 0.48, 2.17
)

recess = make_rubber(
    "LCB | Deep recesses and rubber lining",
    (0.0012, 0.0016, 0.0018, 1.0),
    (0.006, 0.008, 0.009, 1.0),
    0.491, 0.035, 3.10
)

red = make_button(
    "LCB | Aged stop red",
    (0.241, 0.006, 0.004, 1.0),
    (0.514, 0.019, 0.010, 1.0),
    (0.557, 0.083, 0.054, 1.0),
    -0.100, 1.23,
    -0.004, 0.003, 0.022, 0.014
)

yellow = make_button(
    "LCB | Aged safety yellow",
    (0.401, 0.178, 0.004, 1.0),
    (0.757, 0.417, 0.012, 1.0),
    (0.748, 0.530, 0.097, 1.0),
    0.0, 3.74,
    0.003, -0.003, -0.013, -0.023
)

green = make_button(
    "LCB | Aged operating green",
    (0.004, 0.095, 0.025, 1.0),
    (0.013, 0.289, 0.071, 1.0),
    (0.074, 0.328, 0.131, 1.0),
    0.100, 5.54,
    -0.002, 0.005, -0.021, 0.017
)

materials = [
    paint, mounting, zinc, stainless, dark_steel, hydraulic,
    weld, gasket, boot, hose, recess, red, yellow, green
]
material_ids = {m.name: i for i, m in enumerate(materials)}


# ===========================================================================
# CLOSED-SHELL GEOMETRY
# ===========================================================================

verts = []
polygons = []
polygon_materials = []
polygon_smoothing = []
sharp_edges = set()

FRONT_FRAME = (
    Vector((1.0, 0.0, 0.0)),
    Vector((0.0, 0.0, 1.0)),
    Vector((0.0, -1.0, 0.0))
)
UP_FRAME = (
    Vector((1.0, 0.0, 0.0)),
    Vector((0.0, 1.0, 0.0)),
    Vector((0.0, 0.0, 1.0))
)
DOWN_FRAME = (
    Vector((1.0, 0.0, 0.0)),
    Vector((0.0, -1.0, 0.0)),
    Vector((0.0, 0.0, -1.0))
)


def face(indices, material, smooth=False):
    polygons.append(tuple(indices))
    polygon_materials.append(material_ids[material.name])
    polygon_smoothing.append(smooth)


def sharp_loop(indices):
    for i, a in enumerate(indices):
        b = indices[(i + 1) % len(indices)]
        sharp_edges.add((min(a, b), max(a, b)))


def circle(radius, count, phase=0.0, du=0.0, dv=0.0):
    return [
        (
            du + radius * math.cos(phase + TAU * i / count),
            dv + radius * math.sin(phase + TAU * i / count)
        )
        for i in range(count)
    ]


def rounded_rect(hx, hy, radius, segments):
    radius = min(radius, hx, hy)
    points = []
    centres = (
        (hx - radius, hy - radius),
        (-hx + radius, hy - radius),
        (-hx + radius, -hy + radius),
        (hx - radius, -hy + radius)
    )
    for corner, (cx, cy) in enumerate(centres):
        for j in range(segments + 1):
            angle = (corner + j / segments) * PI * 0.5
            points.append((
                cx + radius * math.cos(angle),
                cy + radius * math.sin(angle)
            ))
    return points


def loft(origin, frame, sections, side_materials,
         cap_start=None, cap_end=None, faceted=False,
         sharp=(), flat_spans=()):
    origin = Vector(origin)
    u, v, axis = frame
    size = len(sections[0][1])
    loops = []

    if not isinstance(side_materials, (list, tuple)):
        side_materials = [side_materials] * (len(sections) - 1)

    assert len(side_materials) == len(sections) - 1

    for t, points in sections:
        assert len(points) == size
        loop = []

        for a, b in points:
            position = origin + u * a + v * b + axis * t
            loop.append(len(verts))
            verts.append(tuple(position))

        loops.append(loop)

    if cap_start is None:
        cap_start = side_materials[0]
    if cap_end is None:
        cap_end = side_materials[-1]

    face(reversed(loops[0]), cap_start, False)
    face(loops[-1], cap_end, False)

    sharp_loop(loops[0])
    sharp_loop(loops[-1])

    for index in sharp:
        sharp_loop(loops[index])

    for j in range(len(loops) - 1):
        a = loops[j]
        b = loops[j + 1]
        planar = abs(sections[j][0] - sections[j + 1][0]) < 1.0e-9
        smooth = not faceted and not planar and j not in flat_spans

        if planar or j in flat_spans:
            sharp_loop(a)
            sharp_loop(b)

        for i in range(size):
            k = (i + 1) % size
            face(
                (a[i], a[k], b[k], b[i]),
                side_materials[j],
                smooth
            )

    return loops


def turned(origin, frame, profile, segments, material,
           phase=0.0, **options):
    sections = [
        (t, circle(radius, segments, phase))
        for t, radius in profile
    ]
    return loft(origin, frame, sections, material, **options)


# ===========================================================================
# CAST WEATHERPROOF ENCLOSURE
# ===========================================================================

body_origin = (0.0, 0.0, CZ)


def casting_section(inset, corner_segments):
    return rounded_rect(
        W * 0.5 - inset,
        H * 0.5 - inset,
        0.020 - inset,
        corner_segments
    )


# The outer envelope of the casting and lid is exactly 330 x 130 x 220 mm.
body_profile = [
    (-0.0650, 0.0070),
    (-0.0632, 0.0032),
    (-0.0590, 0.0000),
    (0.0338, 0.0000),
    (0.0360, 0.00125),
    (0.0374, 0.0000),
    (0.0425, 0.0000),
    (0.0440, 0.00145)
]

loft(
    body_origin, FRONT_FRAME,
    [(t, casting_section(inset, 5)) for t, inset in body_profile],
    paint,
    sharp=(3, 4, 5)
)

# A compressed rubber gasket with a visible dark edge and real thickness.
loft(
    body_origin, FRONT_FRAME,
    [
        (0.04375, casting_section(0.00120, 4)),
        (0.04825, casting_section(0.00120, 4))
    ],
    gasket
)

lid_profile = [
    (0.0480, 0.00145),
    (0.0495, 0.0000),
    (0.0560, 0.0000),
    (0.0600, 0.00065),
    (0.0630, 0.00245),
    (0.0645, 0.00510),
    (0.0650, 0.00800)
]

loft(
    body_origin, FRONT_FRAME,
    [(t, casting_section(inset, 5)) for t, inset in lid_profile],
    paint
)


# ===========================================================================
# REAR BRACKET AND FOUR THROUGH FASTENERS
# ===========================================================================

def arc(cx, cy, radius, start, end, count):
    return [
        (
            cx + radius * math.cos(start + (end - start) * i / (count - 1)),
            cy + radius * math.sin(start + (end - start) * i / (count - 1))
        )
        for i in range(count)
    ]


def bracket_outline(inset):
    quarter = []

    quarter.extend(arc(
        0.169, 0.042, 0.012 + inset, PI, PI * 0.5, 3
    ))
    quarter.extend(arc(
        0.193, 0.065, 0.011 - inset, -PI * 0.5, 0.0, 3
    ))
    quarter.extend(arc(
        0.192, 0.088, 0.012 - inset, 0.0, PI * 0.5, 4
    ))

    return (
        quarter
        + [(-x, z) for x, z in reversed(quarter)]
        + [(-x, -z) for x, z in quarter]
        + [(x, -z) for x, z in reversed(quarter)]
    )


loft(
    body_origin, FRONT_FRAME,
    [
        (-0.0760, bracket_outline(0.0016)),
        (-0.0744, bracket_outline(0.0000)),
        (-0.0661, bracket_outline(0.0000)),
        (-0.0645, bracket_outline(0.0016))
    ],
    mounting
)

for sx in (-1.0, 1.0):
    # Oxidised weld toes connect the plate to the rear of the casting.
    sections = []
    for z, radius in (
        (BOTTOM + 0.024, 0.0024),
        (BOTTOM + 0.070, 0.00415),
        (TOP - 0.025, 0.0032)
    ):
        shape = [
            (x * 1.14, y * 0.90)
            for x, y in circle(radius, 8, PI / 8)
        ]
        sections.append((z, shape))

    loft(
        (sx * 0.1585, 0.0633, 0.0),
        UP_FRAME, sections, weld
    )

    for sz in (-1.0, 1.0):
        origin = (sx * 0.185, 0.0645, CZ + sz * 0.077)

        # Shank ends sit just proud of the table-facing mounting surface.
        turned(
            origin, FRONT_FRAME,
            [
                (-0.01225, 0.00585),
                (-0.01155, 0.00665),
                (0.00305, 0.00665)
            ],
            9,
            [stainless, dark_steel],
            phase=PI / 9,
            cap_start=dark_steel,
            cap_end=dark_steel,
            sharp=(1,)
        )

        turned(
            origin, FRONT_FRAME,
            [
                (-0.0003, 0.0134),
                (0.0018, 0.0134),
                (0.0026, 0.0125)
            ],
            12, dark_steel,
            phase=PI / 12
        )

        turned(
            origin, FRONT_FRAME,
            [
                (0.00235, 0.0100),
                (0.00335, 0.0111),
                (0.01010, 0.0111),
                (0.01140, 0.0095)
            ],
            6, stainless,
            phase=random.uniform(-0.40, 0.40),
            faceted=True
        )


# ===========================================================================
# FLANGED SOCKET-HEAD LID SCREWS
# ===========================================================================

def socket_outline(radius, phase):
    points = []
    for i in range(6):
        a = phase + TAU * i / 6.0
        for delta in (-0.055, 0.055):
            points.append((
                radius * math.cos(a + delta),
                radius * math.sin(a + delta)
            ))
    return points


def lid_screw(x, z):
    phase = random.uniform(-0.44, 0.44)
    outer_phase = phase - PI / 12

    sections = [
        (-0.00030, circle(0.0084, 12, outer_phase)),
        (0.00115, circle(0.0084, 12, outer_phase)),
        (0.00165, circle(0.00615, 12, outer_phase)),
        (0.00545, circle(0.00595, 12, outer_phase)),
        (0.00645, circle(0.00505, 12, outer_phase)),
        (0.00645, socket_outline(0.00265, phase)),
        (0.00335, socket_outline(0.00243, phase))
    ]

    loft(
        (x, -FRONT, z), FRONT_FRAME, sections,
        [
            dark_steel, zinc, stainless,
            stainless, stainless, dark_steel
        ],
        cap_start=dark_steel,
        cap_end=recess,
        sharp=(1, 2, 4, 5),
        flat_spans=(5,)
    )


for x in (-0.140, 0.0, 0.140):
    for dz in (-0.083, 0.083):
        lid_screw(x, CZ + dz)


# ===========================================================================
# GUARDED PUSH BUTTONS
# ===========================================================================

def push_button(cx, material):
    origin = (cx, -FRONT, CZ)

    # The metal guard has a broad burnished lip and a deep inner return.
    # The gasket and the recess are physically closed below the cap.
    guard_profile = [
        (-0.00035, 0.04490),
        (0.00250, 0.04490),
        (0.00250, 0.04385),
        (0.00415, 0.04385),
        (0.01565, 0.04325),
        (0.01730, 0.04185),
        (0.01730, 0.03935),
        (0.01585, 0.03800),
        (0.00510, 0.03800)
    ]

    turned(
        origin, FRONT_FRAME, guard_profile, 32,
        [
            gasket, gasket, zinc, zinc,
            stainless, stainless, zinc, dark_steel
        ],
        phase=PI / 32,
        cap_start=gasket,
        cap_end=gasket,
        sharp=(1, 2, 5, 6, 8)
    )

    # Industrial elastomer plungers have flatter operating faces,
    # short shoulders and a precise 72 mm maximum diameter.
    cap_profile = [
        (0.00485, 0.0337),
        (0.01485, 0.0341),
        (0.01840, 0.0355),
        (0.02400, 0.0360),
        (0.02780, 0.0354),
        (0.02955, 0.0336),
        (0.03000, 0.0310)
    ]

    turned(
        origin, FRONT_FRAME, cap_profile, 32,
        material,
        phase=PI / 32
    )


push_button(-0.100, red)
push_button(0.000, yellow)
push_button(0.100, green)


# ===========================================================================
# TOP LEVER GAITER AND EMPTY SLOT
# ===========================================================================

boot_origin = (0.0, 0.0, TOP)

loft(
    boot_origin, UP_FRAME,
    [
        (-0.0004, rounded_rect(0.0530, 0.0380, 0.0090, 3)),
        (0.0018, rounded_rect(0.0530, 0.0380, 0.0090, 3)),
        (0.0048, rounded_rect(0.0518, 0.0368, 0.0080, 3)),
        (0.0061, rounded_rect(0.0505, 0.0355, 0.0070, 3))
    ],
    [gasket, dark_steel, zinc],
    cap_start=gasket,
    cap_end=zinc,
    sharp=(1,)
)

for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        turned(
            (sx * 0.0430, sy * 0.0260, TOP),
            UP_FRAME,
            [
                (0.0059, 0.0048),
                (0.0085, 0.0048),
                (0.0093, 0.0040)
            ],
            6, stainless,
            phase=random.uniform(-0.35, 0.35),
            faceted=True
        )

boot_profile = [
    (0.0058, 0.0350, 0.0320, 0.0130),
    (0.0100, 0.0350, 0.0320, 0.0130),
    (0.0130, 0.0305, 0.0290, 0.0120),
    (0.0151, 0.0285, 0.0278, 0.0110),
    (0.0178, 0.0310, 0.0298, 0.0120),
    (0.0210, 0.0307, 0.0295, 0.0120),
    (0.0251, 0.0240, 0.0277, 0.0110),
    (0.0308, 0.0215, 0.0270, 0.0100),
    (0.0330, 0.0190, 0.0260, 0.0090),
    (0.0330, 0.0085, 0.0230, 0.0075),
    (0.0070, 0.0085, 0.0230, 0.0075)
]

loft(
    boot_origin, UP_FRAME,
    [
        (t, rounded_rect(hx, hy, radius, 3))
        for t, hx, hy, radius in boot_profile
    ],
    [boot] * 9 + [recess],
    cap_start=boot,
    cap_end=recess,
    sharp=(3, 8, 9)
)


# ===========================================================================
# HYDRAULIC FITTINGS AND HOSE STUBS
# ===========================================================================

def hydraulic_connection(sx):
    origin = (sx * 0.086, 0.003, BOTTOM)
    hex_angle = random.uniform(-0.38, 0.38)

    # Cast mounting boss and compressed sealing washer.
    turned(
        origin, DOWN_FRAME,
        [
            (-0.0006, 0.0240),
            (0.0048, 0.0240),
            (0.0070, 0.0218),
            (0.0087, 0.0200)
        ],
        16,
        [paint, paint, gasket],
        phase=PI / 16,
        cap_end=gasket,
        sharp=(2,)
    )

    turned(
        origin, DOWN_FRAME,
        [
            (0.0084, 0.0193),
            (0.0105, 0.0216),
            (0.0234, 0.0216),
            (0.0257, 0.0192)
        ],
        6, hydraulic,
        phase=hex_angle,
        faceted=True
    )

    turned(
        origin, DOWN_FRAME,
        [
            (0.0252, 0.0152),
            (0.0276, 0.0139),
            (0.0360, 0.0139),
            (0.0385, 0.0152)
        ],
        12,
        [zinc, dark_steel, zinc],
        phase=hex_angle,
        sharp=(1, 2)
    )

    # Independent swivel orientation avoids identical mirrored hardware.
    turned(
        origin, DOWN_FRAME,
        [
            (0.0373, 0.0181),
            (0.0398, 0.0202),
            (0.0554, 0.0202),
            (0.0580, 0.0178)
        ],
        6, hydraulic,
        phase=hex_angle + (0.39 if sx < 0.0 else 0.68),
        faceted=True
    )

    # Pressed ferrule with short shoulders and subtle crimp flats.
    sleeve_phase = random.uniform(0.0, 0.33)
    sleeve_sections = []

    sleeve_profile = [
        (0.0575, 0.0159, 0.0000),
        (0.0601, 0.0167, 0.0000),
        (0.0637, 0.0167, 0.0000),
        (0.0670, 0.0156, 0.0003),
        (0.0851, 0.0156, 0.0003),
        (0.0890, 0.0162, 0.0000),
        (0.0910, 0.0148, 0.0000)
    ]

    for t, radius, pressing in sleeve_profile:
        points = []
        for i in range(12):
            angle = sleeve_phase + TAU * i / 12
            r = radius - (pressing if i % 2 == 0 else 0.0)
            points.append((
                r * math.cos(angle),
                r * math.sin(angle)
            ))
        sleeve_sections.append((t, points))

    loft(
        origin, DOWN_FRAME, sleeve_sections,
        [zinc, zinc, zinc, zinc, zinc, stainless],
        sharp=(2, 3, 4, 5),
        flat_spans=(3,)
    )

    # Both hoses bend gently with different relaxed centreline shapes.
    # Returning sections give the exposed ends a real rubber wall and bore.
    def offset(t):
        q = max(0.0, min(1.0, (t - 0.090) / 0.060))
        ease = q * q * (3.0 - 2.0 * q)

        if sx < 0.0:
            return (
                -0.0090 * ease + 0.0020 * math.sin(PI * q),
                0.0068 * ease
            )

        return (
            0.0055 * ease,
            -0.0100 * ease + 0.0017 * math.sin(PI * q)
        )

    hose_profile = [
        (0.0885, 0.01215),
        (0.0960, 0.01260),
        (0.1110, 0.01265),
        (0.1280, 0.01255),
        (0.1430, 0.01255),
        (0.1500, 0.01235),
        (0.1500, 0.00865),
        (0.1360, 0.00865),
        (0.1010, 0.00865)
    ]

    sections = []
    for t, radius in hose_profile:
        du, dv = offset(t)
        sections.append((
            t, circle(radius, 16, PI / 16, du, dv)
        ))

    loft(
        origin, DOWN_FRAME, sections,
        [hose, hose, hose, hose, hose, boot, recess, recess],
        cap_start=hose,
        cap_end=recess,
        sharp=(5, 6)
    )


hydraulic_connection(-1.0)
hydraulic_connection(1.0)


# ===========================================================================
# SINGLE-MESH ASSEMBLY AND VALIDATION
# ===========================================================================

mesh = bpy.data.meshes.new("LineControlBox")
mesh.from_pydata(verts, [], polygons)

for material in materials:
    mesh.materials.append(material)

for polygon, material_id, smooth in zip(
        mesh.polygons, polygon_materials, polygon_smoothing):
    polygon.material_index = material_id
    polygon.use_smooth = smooth

mesh.update(calc_edges=True)

for edge in mesh.edges:
    a, b = edge.vertices
    key = (min(a, b), max(a, b))
    if key in sharp_edges:
        edge.use_edge_sharp = True

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(edge.is_manifold for edge in bm.edges), (
    "Non-manifold component detected"
)
assert all(face.calc_area() > 1.0e-12 for face in bm.faces), (
    "Degenerate face detected"
)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Verify each connected shell has positive signed volume.
unvisited = set(bm.faces)
while unvisited:
    start = unvisited.pop()
    component = [start]
    stack = [start]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    component.append(neighbour)
                    stack.append(neighbour)

    reference = component[0].verts[0].co.copy()
    volume = 0.0

    for polygon in component:
        points = [v.co - reference for v in polygon.verts]
        for i in range(1, len(points) - 1):
            volume += points[0].dot(points[i].cross(points[i + 1])) / 6.0

    assert abs(volume) > 1.0e-13, "Zero-volume shell detected"

    if volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 8000, (
    "Triangle budget exceeded: %d" % triangle_count
)

minimum_z = min(vertex.co.z for vertex in mesh.vertices)
maximum_z = max(vertex.co.z for vertex in mesh.vertices)

assert abs(minimum_z) < 0.000001
assert abs(maximum_z - 0.403) < 0.000001
assert len(mesh.uv_layers) == 0

assert all(
    0 <= polygon.material_index < len(mesh.materials)
    for polygon in mesh.polygons
)

obj = bpy.data.objects.new("LineControlBox", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
