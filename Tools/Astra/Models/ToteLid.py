import bpy
import bmesh
import mathutils
import math
import random

random.seed(71403)

V = mathutils.Vector
PI = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

bm = bmesh.new()
materials = []


# --------------------------------------------------------------------
# Procedural PBR materials
# --------------------------------------------------------------------

def rgb(value):
    h = value.lstrip("#")
    values = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        for v in values
    ) + (1.0,)


class Surface:
    def __init__(self, name, base):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.material.diffuse_color = rgb(base)
        self.nodes = self.material.node_tree.nodes
        self.links = self.material.node_tree.links
        self.nodes.clear()
        self.depth = {}
        self.color = rgb(base)

        coordinates = self.node("ShaderNodeTexCoord", "Metric coordinates")
        self.p = coordinates.outputs["Object"]

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        n.label = label
        self.depth[n.as_pointer()] = 0
        return n

    def put(self, n, key, value):
        socket = n.inputs[key]
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
            ptr = n.as_pointer()
            self.depth[ptr] = max(
                self.depth[ptr],
                self.depth.get(value.node.as_pointer(), 0) + 1
            )
        else:
            socket.default_value = value

    def op(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        if c is not None:
            self.put(n, 2, c)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op("MULTIPLY", result, value)
        return result

    def mad(self, a, b, c):
        return self.op("MULTIPLY_ADD", a, b, c)

    def abs(self, a):
        return self.op("ABSOLUTE", a)

    def maximum(self, *values):
        level = list(values)
        while len(level) > 1:
            level = [
                self.op("MAXIMUM", level[i], level[i + 1])
                if i + 1 < len(level) else level[i]
                for i in range(0, len(level), 2)
            ]
        return level[0]

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def clamp(self, a, lo=0.0, hi=1.0):
        return self.maximum(lo, self.minimum(hi, a))

    def ramp(self, a, lo, hi, v0=0.0, v1=1.0, label=""):
        n = self.node("ShaderNodeMapRange", label)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for i, value in enumerate((a, lo, hi, v0, v1)):
            self.put(n, i, value)
        return n.outputs[0]

    def fall(self, a, lo, hi):
        return self.ramp(a, lo, hi, 1.0, 0.0)

    def band(self, a, centre, core, extent):
        return self.fall(self.abs(self.sub(a, centre)), core, extent)

    def vec(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        if operation in {'DOT_PRODUCT', 'LENGTH', 'DISTANCE'}:
            return n.outputs["Value"]
        return n.outputs["Vector"]

    def scale(self, a, factor):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'SCALE'
        self.put(n, 0, a)
        self.put(n, "Scale", factor)
        return n.outputs["Vector"]

    def xyz(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n, 0, vector)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n, 0, x)
        self.put(n, 1, y)
        self.put(n, 2, z)
        return n.outputs[0]

    def dot(self, p, axis):
        return self.vec("DOT_PRODUCT", p, axis)

    def noise(self, p, scale, detail=3.0, roughness=0.57,
              distortion=0.0, label=""):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", roughness)
        self.put(n, "Distortion", distortion)
        return n.outputs["Fac"]

    def warp(self, p, scale, amplitude, detail=2.0):
        n = self.node("ShaderNodeTexNoise", "Irregular deposit boundaries")
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", 0.55)
        self.put(n, "Distortion", 0.20)
        delta = self.vec("SUBTRACT", n.outputs["Color"], (0.5, 0.5, 0.5))
        return self.vec("ADD", p, self.scale(delta, amplitude))

    def paint(self, color, mask, strength=1.0, label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n, 0, mask if strength == 1.0 else self.mul(mask, strength))
        self.put(n, 6, self.color)
        self.put(n, 7, rgb(color) if isinstance(color, str) else color)
        self.color = n.outputs[2]

    def ellipse(self, p, cx, cy, rx, ry, degrees, core=0.16):
        a = math.radians(degrees)
        ca, sa = cos(a), sin(a)
        q = self.vec("SUBTRACT", p, (cx, cy, 0.0))
        u = self.dot(q, (ca / rx, sa / rx, 0.0))
        v = self.dot(q, (-sa / ry, ca / ry, 0.0))
        return self.fall(self.mad(u, u, self.mul(v, v)), core, 1.0)

    def patches(self, p, items):
        return self.maximum(*(self.ellipse(p, *item) for item in items))

    def abrasion(self, p, x0, y0, x1, y1, radius, bow, taper):
        # Slightly curved finite wear marks with independent edge and
        # longitudinal falloffs. The axial coordinate is in metres.
        dx, dy = x1 - x0, y1 - y0
        length = sqrt(dx * dx + dy * dy)
        tx, ty = dx / length, dy / length
        q = self.vec("SUBTRACT", p, (x0, y0, 0.0))
        u = self.dot(q, (tx / length, ty / length, 0.0))
        v = self.dot(q, (-ty, tx, 0.0))

        bend = self.mul(u, self.sub(1.0, u), 4.0 * bow)
        across = self.abs(self.sub(v, bend))
        width = self.fall(across, radius * 0.41, radius)
        start = self.ramp(u, -0.045, 0.12 + taper)
        finish = self.fall(u, 0.77 - taper, 1.05)

        return self.mul(width, start, finish)

    def abrasions(self, p, items):
        return self.maximum(*(self.abrasion(p, *item) for item in items))

    def finish(self, roughness, metallic, height=None, distance=0.00025,
               strength=0.42):
        shader = self.node("ShaderNodeBsdfPrincipled", "PBR surface")
        self.put(shader, "Base Color", self.color)
        self.put(shader, "Roughness", roughness)
        self.put(shader, "Metallic", metallic)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Shallow polymer relief")
            self.put(bump, "Strength", strength)
            self.put(bump, "Distance", distance)
            self.put(bump, "Height", height)
            self.put(shader, "Normal", bump.outputs["Normal"])

        out = self.node("ShaderNodeOutputMaterial")
        self.put(out, "Surface", shader.outputs["BSDF"])

        rows = {}
        for node in self.nodes:
            d = self.depth.get(node.as_pointer(), 0)
            row = rows.get(d, 0)
            node.location = (d * 218.0, -row * 302.0)
            rows[d] = row + 1

        materials.append(self.material)
        return len(materials) - 1


def make_lid_material():
    s = Surface("ToteLid | Weathered ivory HDPE", "#E1E6D4")
    p = s.p
    x, y, z = s.xyz(p)
    ax, ay = s.abs(x), s.abs(y)

    age = s.noise(p, 4.7, 3.6, 0.61, 0.32, "Uneven sun exposure")
    wash = s.noise(p, 13.5, 4.0, 0.60, 0.37, "Weathering and runoff")
    grime = s.noise(p, 36.0, 3.2, 0.62, 0.29, "Embedded deck dirt")
    breakup = s.noise(p, 84.0, 2.5, 0.55, 0.18, "Abraded deposits")
    grain = s.noise(p, 235.0, 1.7, 0.53, 0.0, "Moulded HDPE grain")
    micro = s.noise(p, 425.0, 1.0, 0.48, 0.0, "Fine surface texture")

    q = s.warp(p, 8.6, 0.071, 3.0)
    q = s.warp(q, 38.0, 0.015, 1.8)
    contact_q = s.warp(p, 18.0, 0.022, 2.6)
    scratch_q = s.warp(p, 12.0, 0.0055, 1.5)

    top = s.ramp(z, 0.0458, 0.0498)
    deck = s.mul(top, s.fall(z, 0.0519, 0.0550))
    lower = s.fall(z, 0.0340, 0.0450)
    bottom = s.fall(z, 0.0222, 0.0290)
    guides = s.ramp(z, 0.0519, 0.0570)
    crests = s.mul(s.ramp(z, 0.05005, 0.05122), deck)

    edge_distance = s.maximum(s.sub(ax, 0.330), s.sub(ay, 0.270))
    outer_rim = s.ramp(edge_distance, -0.024, -0.003)
    edge = s.ramp(edge_distance, -0.0080, -0.0006)

    dirt_field = s.ramp(
        s.add(s.mul(grime, 0.68), s.mul(breakup, 0.32)),
        0.33, 0.67
    )
    age_field = s.ramp(age, 0.24, 0.76)

    s.paint("#C8C296", age_field, 0.40, "Yellowed exposed polymer")
    s.paint("#B7B79D", s.ramp(wash, 0.30, 0.71), 0.19,
            "Retained grey staining")
    s.paint("#D1CDB5", s.ramp(grime, 0.29, 0.69), 0.13,
            "Fine surface discolouration")
    s.paint("#F1EFD9", grain, 0.065, "Moulded material variation")

    # Concentrate old grime around the four supports and orange hinges.
    latch_x = s.abs(s.sub(ax, 0.210))
    latch_shoulders = s.mul(
        s.fall(latch_x, 0.013, 0.049),
        s.ramp(ay, 0.231, 0.265)
    )
    latch_seat = s.mul(
        s.fall(latch_x, 0.018, 0.030),
        s.ramp(ay, 0.249, 0.265)
    )
    hinge_soil = s.mul(
        latch_shoulders,
        s.ramp(s.add(grime, s.mul(wash, 0.40)), 0.40, 0.86)
    )
    s.paint("#7E6D4B", hinge_soil, 0.68, "Dirty latch shoulders")
    s.paint("#494739", s.mul(latch_seat, s.mad(dirt_field, 0.53, 0.47)),
            0.67, "Grease beneath the latch shoes")

    hinge_smears = s.patches(q, [
        (-0.220, -0.246, 0.044, 0.018, -23.0),
        ( 0.199, -0.247, 0.032, 0.015, 31.0),
        ( 0.228,  0.253, 0.044, 0.012, 7.0),
        (-0.201,  0.241, 0.027, 0.019, 57.0),
    ])
    s.paint("#8C7953", s.mul(hinge_smears, dirt_field, deck), 0.49,
            "Handling residue beyond the hinges")

    # Fine shadow-coloured residue gathered at the moulded guide roots.
    vertical_lug = s.maximum(
        s.sub(s.abs(s.sub(ax, 0.3150)), 0.0075),
        s.sub(s.abs(s.sub(ay, 0.2170)), 0.0430)
    )
    horizontal_lug = s.maximum(
        s.sub(s.abs(s.sub(ax, 0.2735)), 0.0465),
        s.sub(s.abs(s.sub(ay, 0.2550)), 0.0075)
    )
    root_distance = s.minimum(vertical_lug, horizontal_lug)
    roots = s.mul(
        deck,
        s.fall(z, 0.0504, 0.0530),
        s.fall(root_distance, 0.0003, 0.0083),
        s.mad(dirt_field, 0.70, 0.30)
    )
    s.paint("#82795D", roots, 0.52, "Salt and dirt at guide feet")

    # Broad rubbing strips left by the feet of other stacked totes.
    # The contact areas have unequal lengths and missing sections.
    contact = s.patches(contact_q, [
        (-0.201, -0.220, 0.096, 0.021, 3.0),
        (-0.087, -0.220, 0.035, 0.010, -8.0),
        ( 0.097, -0.219, 0.102, 0.017, 1.0),
        ( 0.240, -0.215, 0.048, 0.018, 11.0),
        ( 0.279, -0.093, 0.098, 0.016, 88.0),
        ( 0.278,  0.106, 0.060, 0.011, 94.0),
        ( 0.158,  0.220, 0.112, 0.019, -2.0),
        (-0.068,  0.220, 0.072, 0.012, 5.0),
        (-0.231,  0.215, 0.055, 0.018, -14.0),
        (-0.278,  0.095, 0.100, 0.015, 89.0),
        (-0.278, -0.109, 0.048, 0.021, 96.0),
    ])
    contact = s.mul(
        contact,
        deck,
        s.ramp(breakup, 0.27, 0.64, 0.52, 1.0)
    )

    worn_ribs = s.patches(contact_q, [
        (-0.177, -0.133, 0.069, 0.026, 36.0),
        ( 0.141, -0.111, 0.049, 0.019, -34.0),
        ( 0.212,  0.163, 0.066, 0.021, 37.0),
        (-0.101,  0.083, 0.036, 0.017, -38.0),
    ])
    rib_wear = s.mul(
        deck, worn_ribs,
        s.ramp(grime, 0.23, 0.61, 0.34, 1.0)
    )
    s.paint("#F5F0D9", contact, 0.83, "Polished stacking lands")
    s.paint("#F0ECD3", rib_wear, 0.67, "Flattened rib surfaces")
    s.paint("#ECEBD4", s.mul(crests, s.ramp(wash, 0.38, 0.70)),
            0.35, "Exposed rib crests")

    # Accumulation beside a few sections of the shallow moulding.
    diagonal = s.abs(s.sub(s.mul(ay, 0.791), s.mul(ax, 0.612)))
    diagonal_roots = s.mul(
        s.band(diagonal, 0.0125, 0.0014, 0.0054),
        s.ramp(ax, 0.028, 0.075),
        s.fall(ax, 0.225, 0.261)
    )
    horizontal_roots = s.mul(
        s.band(s.abs(s.sub(ay, 0.220)), 0.0094, 0.0013, 0.0050),
        s.fall(ax, 0.207, 0.236)
    )
    vertical_roots = s.mul(
        s.band(s.abs(s.sub(ax, 0.278)), 0.0090, 0.0013, 0.0050),
        s.fall(ay, 0.138, 0.165)
    )
    moulding_soil = s.mul(
        deck,
        s.maximum(diagonal_roots, horizontal_roots, vertical_roots),
        s.ramp(wash, 0.41, 0.67),
        s.ramp(grime, 0.35, 0.67)
    )
    s.paint("#938B6D", moulding_soil, 0.35,
            "Sediment alongside raised moulding")

    # Hand and rope wear is biased towards the front and the exposed
    # corners, with a few isolated patches on the rear edge.
    handling = s.patches(q, [
        (-0.261, -0.254, 0.104, 0.034, 6.0),
        ( 0.203, -0.257, 0.065, 0.034, -11.0),
        ( 0.316,  0.144, 0.096, 0.031, 81.0),
        (-0.319, -0.064, 0.056, 0.024, 102.0),
        ( 0.036,  0.264, 0.104, 0.018, 3.0),
        (-0.205,  0.254, 0.040, 0.022, 19.0),
    ])
    polished_edge = s.maximum(
        s.mul(handling, outer_rim, s.ramp(grime, 0.24, 0.60)),
        s.mul(guides, s.ramp(wash, 0.32, 0.66))
    )
    s.paint("#F1EBD1", polished_edge, 0.77, "Rope and hand polishing")

    # Sidewall deposits are stretched along the moulded skirt.
    side_coordinates = s.vec("MULTIPLY", p, (0.66, 0.66, 2.5))
    side_stain = s.noise(
        side_coordinates, 31.0, 3.0, 0.61, 0.26, "Skirt runoff"
    )
    side_soil = s.mul(
        lower,
        s.ramp(s.add(side_stain, s.mul(age, 0.28)), 0.32, 0.81)
    )
    s.paint("#8E896F", side_soil, 0.45, "Weathered underside and skirt")
    s.paint("#72694F", s.mul(bottom, dirt_field), 0.52,
            "Contaminated bottom return")
    s.paint("#E8E5CE", s.mul(edge, handling, breakup), 0.68,
            "Polished skirt edges")

    # A partial worn deck-boot transfer. Local coordinates follow the
    # boot axis. The pressure pattern breaks up across the sole.
    boot_q = s.warp(p, 26.0, 0.016, 2.1)
    boot_q = s.vec("SUBTRACT", boot_q, (-0.070, -0.007, 0.0))
    u = s.dot(boot_q, (0.8660254, -0.5, 0.0))
    v = s.dot(boot_q, (0.5, 0.8660254, 0.0))
    au = s.abs(u)

    heel_envelope = s.mul(
        s.fall(au, 0.032, 0.049),
        s.band(v, -0.083, 0.022, 0.038)
    )
    heel_angle = s.mad(au, 0.29, v)
    heel_lands = s.maximum(
        s.band(heel_angle, -0.103, 0.0037, 0.0090),
        s.band(heel_angle, -0.084, 0.0046, 0.0100),
        s.band(s.mad(u, -0.17, v), -0.062, 0.0035, 0.0095)
    )
    heel = s.mul(heel_envelope, heel_lands)

    forefoot_envelope = s.mul(
        s.fall(au, 0.033, 0.052),
        s.band(v, 0.059, 0.034, 0.068)
    )
    forefoot_angle = s.sub(v, s.mul(au, 0.44))
    forefoot_lands = s.maximum(
        s.band(forefoot_angle, 0.009, 0.0033, 0.0088),
        s.band(forefoot_angle, 0.030, 0.0041, 0.0105),
        s.band(forefoot_angle, 0.055, 0.0039, 0.0096),
        s.band(s.mad(u, 0.19, v), 0.093, 0.0045, 0.0120)
    )

    sole_gap = s.ramp(au, 0.0020, 0.0090, 0.12, 1.0)
    sole = s.maximum(
        heel, s.mul(forefoot_envelope, forefoot_lands, sole_gap)
    )
    rubber_transfer = s.mul(
        deck,
        sole,
        s.ramp(s.add(grime, s.mul(breakup, 0.42)), 0.52, 0.89),
        s.ramp(wash, 0.25, 0.66, 0.30, 1.0)
    )
    rubber_haze = s.mul(
        deck,
        s.maximum(heel_envelope, forefoot_envelope),
        s.ramp(grime, 0.36, 0.65)
    )
    s.paint("#77796A", rubber_haze, 0.17, "Dragged rubber haze")
    s.paint("#434A42", rubber_transfer, 0.56, "Partial boot tread transfer")

    # Localised, low-contrast scratches. Abrasion width stays independent
    # of mark length. Each narrow groove has a soft, continuous core.
    cuts = s.abrasions(scratch_q, [
        (-0.292, -0.182, -0.164, -0.131, 0.0030,  0.0031, 0.08),
        (-0.231, -0.208, -0.191, -0.154, 0.0028, -0.0017, 0.02),
        (-0.199, -0.143, -0.174, -0.119, 0.0034,  0.0011, 0.04),
        ( 0.112, -0.139,  0.174, -0.107, 0.0031, -0.0024, 0.10),
        ( 0.267,  0.029,  0.253,  0.105, 0.0028,  0.0024, 0.05),
        (-0.246,  0.170, -0.192,  0.182, 0.0033, -0.0017, 0.13),
    ])
    cuts = s.mul(
        cuts, deck,
        s.ramp(wash, 0.24, 0.68, 0.52, 1.0)
    )
    light_scars = s.abrasions(scratch_q, [
        (-0.277, -0.112, -0.215, -0.166, 0.0033, -0.0025, 0.04),
        (-0.165, -0.120, -0.117, -0.127, 0.0045,  0.0014, 0.11),
        ( 0.141, -0.158,  0.208, -0.118, 0.0034,  0.0021, 0.07),
        ( 0.221,  0.170,  0.259,  0.133, 0.0036, -0.0019, 0.13),
        (-0.283,  0.077, -0.254,  0.135, 0.0031,  0.0027, 0.07),
    ])
    light_scars = s.mul(
        light_scars, deck,
        s.ramp(grime, 0.26, 0.62, 0.56, 1.0)
    )
    s.paint("#79735E", cuts, 0.27, "Dirt embedded in shallow cuts")
    s.paint("#F6F0D7", light_scars, 0.56, "Stress-whitened plastic")

    dragged_rubber = s.abrasions(scratch_q, [
        (-0.162, -0.110, -0.087, -0.092, 0.0073,  0.0034, 0.08),
        (-0.063,  0.043, -0.008,  0.079, 0.0065, -0.0030, 0.04),
        ( 0.102, -0.166,  0.157, -0.151, 0.0056,  0.0018, 0.14),
    ])
    dragged_rubber = s.mul(
        deck, dragged_rubber,
        s.ramp(grime, 0.31, 0.67, 0.24, 1.0)
    )
    s.paint("#596054", dragged_rubber, 0.28, "Smeared boot rubber")

    # Thin organic films follow a dragged direction. Irregular flow
    # boundaries and selective gloss keep these deposits shallow.
    film_u = s.dot(q, (0.884, -0.468, 0.0))
    film_v = s.dot(q, (0.468, 0.884, 0.0))
    film_p = s.combine(s.mul(film_u, 0.46), s.mul(film_v, 1.88), z)
    film_noise = s.noise(
        film_p, 22.0, 3.3, 0.60, 0.48, "Dragged fish residue"
    )
    film_area = s.patches(q, [
        ( 0.099,  0.070, 0.129, 0.050, -29.0),
        ( 0.175,  0.016, 0.075, 0.022, -21.0),
        ( 0.038,  0.116, 0.050, 0.022, -16.0),
        (-0.230,  0.058, 0.066, 0.031, 66.0),
        ( 0.235, -0.206, 0.046, 0.020, -14.0),
    ])
    film = s.mul(
        deck, film_area,
        s.ramp(s.add(film_noise, s.mul(grime, 0.30)), 0.46, 0.81)
    )
    old_film = s.mul(
        film,
        s.ramp(s.add(breakup, s.mul(wash, 0.50)), 0.62, 0.94)
    )
    s.paint("#A7A67B", film, 0.28, "Thin fish slime")
    s.paint("#777B53", old_film, 0.32, "Dried organic material")

    salt_area = s.maximum(
        s.mul(outer_rim, s.ramp(age, 0.32, 0.68)),
        s.patches(q, [
            (-0.253,  0.187, 0.079, 0.033, -22.0),
            ( 0.179, -0.207, 0.071, 0.026, 13.0),
            ( 0.281,  0.055, 0.078, 0.023, 87.0),
            (-0.117, -0.230, 0.086, 0.022, -5.0),
        ])
    )
    salt = s.mul(
        salt_area,
        s.ramp(s.add(breakup, s.mul(grime, 0.47)), 0.66, 0.95)
    )
    s.paint("#F1EEDB", salt, 0.71, "Dried sea salt")

    wet = s.mul(
        s.ramp(age, 0.29, 0.68),
        s.ramp(wash, 0.25, 0.64)
    )
    rough = s.mad(grain, 0.105, 0.405)
    rough = s.mad(wet, -0.165, rough)
    rough = s.mad(contact, -0.115, rough)
    rough = s.mad(rib_wear, -0.062, rough)
    rough = s.mad(polished_edge, -0.105, rough)
    rough = s.mad(film, -0.205, rough)
    rough = s.mad(old_film, 0.075, rough)
    rough = s.mad(salt, 0.175, rough)
    rough = s.mad(rubber_transfer, 0.125, rough)
    rough = s.mad(hinge_soil, 0.10, rough)
    rough = s.mad(cuts, 0.085, rough)
    rough = s.clamp(rough, 0.165, 0.85)

    height = s.mad(grain, 0.27, 0.27)
    height = s.mad(micro, 0.12, height)
    height = s.mad(salt, 0.23, height)
    height = s.mad(old_film, 0.085, height)
    height = s.mad(cuts, -0.48, height)
    height = s.mad(light_scars, -0.29, height)
    height = s.mad(rubber_transfer, 0.055, height)

    return s.finish(rough, 0.0, height, 0.00034, 0.43)


def make_latch_material():
    s = Surface("ToteLid | Worn orange latch polymer", "#C95217")
    p = s.p
    x, y, z = s.xyz(p)
    ax, ay = s.abs(x), s.abs(y)
    lx = s.abs(s.sub(ax, 0.210))

    faded = s.noise(p, 15.0, 3.5, 0.61, 0.34, "UV pigment fading")
    grime = s.noise(p, 48.0, 3.2, 0.61, 0.28, "Hinge contamination")
    wear = s.noise(p, 107.0, 2.3, 0.55, 0.14, "Contact damage")
    grain = s.noise(p, 285.0, 1.6, 0.54, 0.0, "Polymer grain")

    s.paint("#E88740", s.ramp(faded, 0.26, 0.72), 0.64,
            "Faded orange pigment")
    s.paint("#9C3718", s.ramp(grime, 0.31, 0.72), 0.34,
            "Stained polymer")

    hinge = s.mul(
        s.band(z, 0.0422, 0.0038, 0.0125),
        s.fall(ay, 0.270, 0.279)
    )
    recess = s.mul(
        s.fall(lx, 0.010, 0.016),
        s.ramp(z, 0.004, 0.009),
        s.fall(z, 0.025, 0.033),
        s.fall(ay, 0.27745, 0.27930)
    )
    interior = s.fall(ay, 0.2655, 0.275)
    soil = s.mul(
        s.maximum(hinge, s.mul(interior, 0.83), s.mul(recess, 0.76)),
        s.ramp(s.add(grime, s.mul(wear, 0.45)), 0.40, 0.87)
    )
    s.paint("#493A29", soil, 0.79, "Dark sheltered hinge grime")
    s.paint("#79391D", recess, 0.19, "Dirty thumb field")

    edges = s.maximum(
        s.ramp(lx, 0.0158, 0.0213),
        s.fall(z, 0.0004, 0.0082),
        s.ramp(ay, 0.2778, 0.2796),
        s.ramp(z, 0.0485, 0.0525)
    )
    polished = s.mul(
        edges,
        s.ramp(s.add(wear, s.mul(faded, 0.37)), 0.54, 0.88)
    )
    s.paint("#F1A362", polished, 0.78, "Worn latch corners")

    impact = s.mul(
        s.fall(z, 0.001, 0.012),
        s.ramp(grime, 0.29, 0.66)
    )
    s.paint("#6E391F", impact, 0.52, "Dirty catch ends")

    salt = s.mul(
        s.ramp(wear, 0.51, 0.72),
        s.ramp(faded, 0.42, 0.69),
        edges
    )
    s.paint("#E9C595", salt, 0.50, "Salt on worn polymer")

    front_p = s.combine(x, z, y)
    front = s.abrasions(front_p, [
        (-0.226, 0.009, -0.203, 0.021, 0.0028,  0.0014, 0.03),
        ( 0.198, 0.028,  0.223, 0.022, 0.0027, -0.0011, 0.06),
        ( 0.211, 0.005,  0.227, 0.011, 0.0026,  0.0010, 0.05),
    ])
    back = s.abrasions(front_p, [
        (-0.218, 0.029, -0.194, 0.013, 0.0028, -0.0017, 0.06),
        ( 0.192, 0.016,  0.214, 0.010, 0.0027,  0.0015, 0.04),
    ])
    marks = s.mul(
        s.maximum(
            s.mul(front, s.fall(y, -0.276, -0.267)),
            s.mul(back, s.ramp(y, 0.267, 0.276))
        ),
        s.ramp(ay, 0.274, 0.278)
    )
    s.paint("#F1B680", marks, 0.57, "Repeated release damage")

    rough = s.mad(grain, 0.12, 0.326)
    rough = s.mad(faded, -0.09, rough)
    rough = s.mad(soil, 0.21, rough)
    rough = s.mad(polished, 0.054, rough)
    rough = s.mad(salt, 0.18, rough)

    height = s.mad(grain, 0.34, 0.25)
    height = s.mad(wear, 0.13, height)
    height = s.mad(polished, -0.12, height)
    height = s.mad(marks, -0.42, height)
    height = s.mad(salt, 0.18, height)
    return s.finish(rough, 0.0, height, 0.00025, 0.46)


def make_steel_material():
    s = Surface("ToteLid | Marine stainless pivot pins", "#929B98")
    p = s.p
    x, y, z = s.xyz(p)
    lx = s.abs(s.sub(s.abs(x), 0.210))
    tarnish = s.noise(p, 69.0, 3.0, 0.57, 0.21, "Marine tarnish")
    grain = s.noise(p, 325.0, 1.8, 0.51, 0.0, "Steel surface grain")
    end = s.ramp(lx, 0.0193, 0.0214)
    deposit = s.mul(
        s.ramp(tarnish, 0.42, 0.73),
        s.ramp(grain, 0.30, 0.65)
    )

    s.paint("#485452", s.ramp(tarnish, 0.24, 0.70), 0.71,
            "Darkened stainless steel")
    s.paint("#C5CBC3", end, 0.48, "Exposed axle ends")
    s.paint("#795331", deposit, 0.45, "Marine tea staining")

    rough = s.mad(grain, 0.14, 0.18)
    rough = s.mad(deposit, 0.21, rough)
    metallic = s.mad(deposit, -0.35, 0.96)
    return s.finish(rough, metallic, grain, 0.00008, 0.27)


PLASTIC = make_lid_material()
ORANGE = make_latch_material()
STEEL = make_steel_material()


# --------------------------------------------------------------------
# Closed mesh construction
# --------------------------------------------------------------------

def make_face(vertices, material_index, smooth=False):
    f = bm.faces.new(vertices)
    f.material_index = material_index
    f.smooth = smooth
    return f


def loft(rings, material_index, smooth=True):
    count = len(rings[0])
    assert count >= 3
    assert all(len(ring) == count for ring in rings)

    loops = [[bm.verts.new(co) for co in ring] for ring in rings]

    make_face(list(reversed(loops[0])), material_index, False)

    for a, b in zip(loops, loops[1:]):
        for i in range(count):
            j = (i + 1) % count
            make_face([a[i], a[j], b[j], b[i]], material_index, smooth)

    make_face(loops[-1], material_index, False)
    return loops


def rounded_rectangle(hx, hy, radius, segments):
    result = []
    corners = (
        ( hx - radius, -hy + radius, -0.5 * PI),
        ( hx - radius,  hy - radius,  0.0),
        (-hx + radius,  hy - radius,  0.5 * PI),
        (-hx + radius, -hy + radius,  PI),
    )
    for cx, cy, start in corners:
        for i in range(segments + 1):
            a = start + 0.5 * PI * i / segments
            result.append((cx + radius * cos(a), cy + radius * sin(a)))
    return result


def horizontal_ring(hx, hy, radius, z, segments=7):
    return [
        (x, y, z)
        for x, y in rounded_rectangle(hx, hy, radius, segments)
    ]


# --------------------------------------------------------------------
# One-piece lid shell
# --------------------------------------------------------------------

# The first cap is the uninterrupted underside at 34 mm.
# The straight inner walls are at 324.5 mm and 264.5 mm.
# Their corner radius also clears the required rectangular opening.
# The profile descends around the 22 mm skirt return and rises to
# the horizontal 50 mm top surface.

shell_profile = (
    (0.32450, 0.26450, 0.00420, 0.03400),
    (0.32450, 0.26450, 0.00420, 0.02325),
    (0.32487, 0.26487, 0.00457, 0.02237),
    (0.32575, 0.26575, 0.00545, 0.02200),
    (0.32870, 0.26870, 0.00870, 0.02200),
    (0.32962, 0.26962, 0.00962, 0.02238),
    (0.33000, 0.27000, 0.01000, 0.02330),
    (0.33000, 0.27000, 0.01000, 0.04680),
    (0.32957, 0.26957, 0.00957, 0.04840),
    (0.32840, 0.26840, 0.00840, 0.04957),
    (0.32680, 0.26680, 0.00680, 0.05000),
)

loft(
    [horizontal_ring(hx, hy, r, z) for hx, hy, r, z in shell_profile],
    PLASTIC
)


# --------------------------------------------------------------------
# Rounded L-shaped corner stacking guides
# --------------------------------------------------------------------

def lug_outline(inset):
    xi = 0.3075 + max(0.0, inset)
    yi = 0.2475 + max(0.0, inset)
    xo = 0.3225 - inset
    yo = 0.2625 - inset
    x0 = 0.227 + inset
    y0 = 0.174 + inset

    end_radius = 0.0064 - inset
    outer_radius = 0.0100 - inset
    points = [(xi, yi)]

    def arc(cx, cy, r, start, segments):
        for i in range(segments + 1):
            a = start + 0.5 * PI * i / segments
            points.append((cx + r * cos(a), cy + r * sin(a)))

    arc(xi + end_radius, y0 + end_radius, end_radius, PI, 3)
    arc(xo - end_radius, y0 + end_radius, end_radius, 1.5 * PI, 3)
    arc(xo - outer_radius, yo - outer_radius, outer_radius, 0.0, 5)
    arc(x0 + end_radius, yo - end_radius, end_radius, 0.5 * PI, 3)
    arc(x0 + end_radius, yi + end_radius, end_radius, PI, 3)

    return points


for sx in (-1, 1):
    for sy in (-1, 1):
        rings = []
        for inset, z in (
            (-0.00105, 0.04965),
            ( 0.00000, 0.05142),
            ( 0.00000, 0.05945),
            ( 0.00077, 0.06125),
            ( 0.00250, 0.06200),
        ):
            rings.append([
                (sx * x, sy * y, z)
                for x, y in lug_outline(inset)
            ])
        loft(rings, PLASTIC)


# --------------------------------------------------------------------
# Shallow moulded bearing strips and diagonal stiffeners
# --------------------------------------------------------------------

wear_spots = (
    (-0.177, -0.133, 0.044, 0.97),
    ( 0.141, -0.111, 0.030, 0.88),
    ( 0.212,  0.163, 0.043, 0.91),
    (-0.101,  0.083, 0.024, 0.80),
    (-0.221, -0.220, 0.039, 0.91),
    ( 0.109, -0.218, 0.044, 0.96),
    ( 0.168,  0.222, 0.057, 0.85),
    (-0.063,  0.219, 0.028, 0.73),
    ( 0.281, -0.104, 0.041, 0.90),
    (-0.277,  0.100, 0.049, 0.94),
    (-0.279, -0.098, 0.025, 0.80),
)


def crest_factor(x, y):
    worn = 0.0
    for cx, cy, radius, amount in wear_spots:
        d2 = (x - cx) ** 2 + (y - cy) ** 2
        worn = max(worn, amount * math.exp(-d2 / (radius * radius)))
    return max(0.035, 1.0 - worn)


def moulded_rib(start, end, half_width, height, middle_stations):
    x0, y0 = start
    x1, y1 = end
    dx, dy = x1 - x0, y1 - y0
    length = sqrt(dx * dx + dy * dy)
    tx, ty = dx / length, dy / length
    nx, ny = -ty, tx

    first = 0.0034 / length
    second = 0.0090 / length

    stations = [
        (0.0,    0.48, 0.065),
        (first,  0.88, 0.52),
        (second, 1.00, 1.00),
    ]
    stations.extend((t, 1.0, 1.0) for t in middle_stations)
    stations.extend([
        (1.0 - second, 1.00, 1.00),
        (1.0 - first,  0.88, 0.52),
        (1.0,          0.48, 0.065),
    ])

    rings = []
    for t, width_factor, rise_factor in stations:
        cx = x0 + dx * t
        cy = y0 + dy * t
        taper = 0.94 + 0.06 * sin(PI * t)
        w = half_width * width_factor * taper

        h = height * rise_factor * crest_factor(cx, cy)
        h = max(0.000045, min(0.00185, h))

        section = (
            (-w,        0.04980),
            (-w * 0.86, 0.05000 + h * 0.54),
            (-w * 0.61, 0.05000 + h),
            ( w * 0.61, 0.05000 + h),
            ( w * 0.86, 0.05000 + h * 0.54),
            ( w,        0.04980),
        )
        rings.append([
            (cx + nx * offset, cy + ny * offset, z)
            for offset, z in section
        ])

    loft(rings, PLASTIC)


for sx, sy, stations in (
    (-1, -1, (0.21, 0.44, 0.68, 0.83)),
    ( 1, -1, (0.18, 0.39, 0.53, 0.79)),
    ( 1,  1, (0.24, 0.52, 0.71, 0.84)),
    (-1,  1, (0.19, 0.36, 0.56, 0.81)),
):
    moulded_rib(
        (sx * 0.021, sy * 0.016),
        (sx * 0.254, sy * 0.196),
        0.0130, 0.00182, stations
    )

moulded_rib(
    (-0.230, -0.220), (0.230, -0.220),
    0.0095, 0.00155, (0.12, 0.30, 0.57, 0.74)
)
moulded_rib(
    (-0.230, 0.220), (0.230, 0.220),
    0.0095, 0.00155, (0.20, 0.36, 0.61, 0.86)
)
moulded_rib(
    (-0.278, -0.158), (-0.278, 0.158),
    0.0090, 0.00150, (0.19, 0.41, 0.65, 0.82)
)
moulded_rib(
    (0.278, -0.158), (0.278, 0.158),
    0.0090, 0.00150, (0.17, 0.35, 0.61, 0.83)
)


# --------------------------------------------------------------------
# External orange flip latches and stainless hinge pins
# --------------------------------------------------------------------

def inset_outline(points, distance):
    points = [V(p) for p in points]
    count = len(points)

    area = sum(
        points[i].x * points[(i + 1) % count].y
        - points[(i + 1) % count].x * points[i].y
        for i in range(count)
    )
    sign = 1.0 if area > 0.0 else -1.0
    result = []

    for i in range(count):
        a = points[(i - 1) % count]
        b = points[i]
        c = points[(i + 1) % count]

        e0 = (b - a).normalized()
        e1 = (c - b).normalized()
        n0 = V((-e0.y * sign, e0.x * sign))
        n1 = V((-e1.y * sign, e1.x * sign))

        denominator = 1.0 + n0.dot(n1)
        if denominator < 0.05:
            delta = n0 * distance
        else:
            delta = (n0 + n1) * (distance / denominator)

        point = b + delta
        result.append((point.x, point.y))

    return result


def clip_profile(cx, side, half_width, outline, bevel, material_index):
    inner = inset_outline(outline, bevel)
    rings = []

    for offset, path in (
        (-half_width,         inner),
        (-half_width + bevel, outline),
        ( half_width - bevel, outline),
        ( half_width,         inner),
    ):
        rings.append([
            (cx + offset, side * depth, z)
            for depth, z in path
        ])

    loft(rings, material_index, False)


def axial_cylinder(cx, side, x0, x1, depth, z, radius,
                   end_bevel, segments, material_index):
    rings = []

    for offset, r in (
        (x0,             radius - end_bevel),
        (x0 + end_bevel, radius),
        (x1 - end_bevel, radius),
        (x1,             radius - end_bevel),
    ):
        ring = []
        for k in range(segments):
            a = 2.0 * PI * k / segments
            ring.append((
                cx + offset,
                side * (depth + r * cos(a)),
                z + r * sin(a)
            ))
        rings.append(ring)

    loft(rings, material_index)


def clip_face_ring(cx, side, depth, cz, half_x, half_z, radius,
                   segments=3):
    return [
        (cx + x, side * depth, cz + zz)
        for x, zz in rounded_rectangle(half_x, half_z, radius, segments)
    ]


def make_latch(cx, side):
    # Fixed shoe over the top edge, entirely beyond the clear opening.
    shoe = [
        (0.26345, 0.04982),
        (0.26685, 0.04982),
        (0.26972, 0.04695),
        (0.26972, 0.03470),
        (0.27172, 0.03470),
        (0.27172, 0.04700),
        (0.27405, 0.04933),
        (0.27405, 0.05265),
        (0.26455, 0.05265),
        (0.26345, 0.05155),
    ]
    clip_profile(cx, side, 0.02065, shoe, 0.00038, ORANGE)

    # Rounded 43 mm-wide paddle with a recessed thumb field.
    centre_z = 0.01735
    paddle = []

    for depth, hx, hz, radius in (
        (0.27235, 0.02045, 0.01630, 0.00410),
        (0.27340, 0.02150, 0.01735, 0.00515),
        (0.27760, 0.02150, 0.01735, 0.00515),
        (0.27894, 0.02104, 0.01689, 0.00469),
        (0.27955, 0.01983, 0.01568, 0.00385),
        (0.27955, 0.01706, 0.01284, 0.00342),
        (0.27868, 0.01583, 0.01161, 0.00312),
        (0.27765, 0.01478, 0.01056, 0.00277),
    ):
        paddle.append(clip_face_ring(
            cx, side, depth, centre_z, hx, hz, radius, 3
        ))

    loft(paddle, ORANGE)

    for cz, half_x in ((0.0130, 0.01165), (0.0214, 0.01085)):
        ribs = []

        for depth, inset in (
            (0.27738, 0.00000),
            (0.27874, 0.00017),
            (0.27958, 0.00082),
        ):
            ribs.append(clip_face_ring(
                cx, side, depth, cz,
                half_x - inset,
                0.00212 - inset,
                0.00124 - 0.50 * inset,
                1
            ))

        loft(ribs, ORANGE)

    # Return hook under the external tote flange.
    catch = [
        (0.26355, 0.00105),
        (0.26430, 0.00038),
        (0.27355, 0.00038),
        (0.27410, 0.00212),
        (0.27345, 0.00620),
        (0.26610, 0.00620),
        (0.26355, 0.00418),
    ]
    clip_profile(cx, side, 0.01795, catch, 0.00033, ORANGE)

    tongue = [
        (0.27292, 0.03210),
        (0.27782, 0.03210),
        (0.27812, 0.03870),
        (0.27570, 0.04255),
        (0.27292, 0.04105),
    ]
    clip_profile(cx, side, 0.01175, tongue, 0.00048, ORANGE)

    hinge_depth = 0.27425
    hinge_z = 0.04220

    for x0, x1, radius in (
        (-0.02085, -0.01285, 0.00542),
        (-0.01208,  0.01208, 0.00550),
        ( 0.01285,  0.02085, 0.00542),
    ):
        axial_cylinder(
            cx, side, x0, x1,
            hinge_depth, hinge_z,
            radius, 0.00056, 12, ORANGE
        )

    axial_cylinder(
        cx, side, -0.02150, 0.02150,
        hinge_depth, hinge_z,
        0.00303, 0.00036, 10, STEEL
    )


for side in (-1, 1):
    for cx in (-0.210, 0.210):
        make_latch(cx, side)


# --------------------------------------------------------------------
# Orientation, manifold checks and final mesh
# --------------------------------------------------------------------

bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

for e in bm.edges:
    if len(e.link_faces) != 2:
        raise RuntimeError("ToteLid contains an open or non-manifold edge.")

# Check the signed volume of every separate closed component.
bm.faces.ensure_lookup_table()
visited = set()

for root in bm.faces:
    if root in visited:
        continue

    stack = [root]
    visited.add(root)
    component = []

    while stack:
        current = stack.pop()
        component.append(current)

        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour not in visited:
                    visited.add(neighbour)
                    stack.append(neighbour)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - origin for v in f.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            volume6 += a.dot(points[i].cross(points[i + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for edge in bm.edges:
    f0, f1 = edge.link_faces
    edge.smooth = (
        f0.smooth and f1.smooth
        and edge.calc_face_angle(0.0) < math.radians(51.0)
    )

triangle_count = sum(len(f.verts) - 2 for f in bm.faces)

if triangle_count > 6000:
    raise RuntimeError("Triangle budget exceeded: %d" % triangle_count)

coords = [v.co for v in bm.verts]
xmin = min(v.x for v in coords)
xmax = max(v.x for v in coords)
ymin = min(v.y for v in coords)
ymax = max(v.y for v in coords)
zmin = min(v.z for v in coords)
zmax = max(v.z for v in coords)

assert abs(xmin + 0.330) < 0.000001
assert abs(xmax - 0.330) < 0.000001
assert abs(ymin + ymax) < 0.000001
assert ymax <= 0.280001
assert abs(zmin) < 0.000001
assert abs(zmax - 0.062) < 0.000001

mesh = bpy.data.meshes.new("ToteLid")

for material in materials:
    mesh.materials.append(material)

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 6000:
    raise RuntimeError("Final mesh exceeds 6000 triangles.")

obj = bpy.data.objects.new("ToteLid", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
