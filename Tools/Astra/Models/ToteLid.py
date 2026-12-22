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

# Geometry uses metres. Material coordinates use millimetres.
# Narrow scratches have a minimum 2.2 mm continuous central profile
# and a soft transition beyond that profile.
MIN_RADIUS = 1.65


# --------------------------------------------------------------------
# Procedural PBR material construction
# --------------------------------------------------------------------

def rgb(value):
    h = value.lstrip("#")
    values = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045
        else ((v + 0.055) / 1.055) ** 2.4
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

        tex = self.node("ShaderNodeTexCoord", "Object-space coordinates")
        self.p = self.scale(tex.outputs["Object"], 1000.0)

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

    def add(self, a, *values):
        for value in values:
            a = self.op("ADD", a, value)
        return a

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, *values):
        for value in values:
            a = self.op("MULTIPLY", a, value)
        return a

    def mad(self, a, b, c):
        return self.op("MULTIPLY_ADD", a, b, c)

    def abs(self, a):
        return self.op("ABSOLUTE", a)

    def reduce(self, operation, values):
        level = list(values)
        while len(level) > 1:
            level = [
                self.op(operation, level[i], level[i + 1])
                if i + 1 < len(level) else level[i]
                for i in range(0, len(level), 2)
            ]
        return level[0]

    def maximum(self, *values):
        return self.reduce("MAXIMUM", values)

    def minimum(self, *values):
        return self.reduce("MINIMUM", values)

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

    def interval(self, a, lo, hi, fade):
        return self.mul(
            self.ramp(a, lo - fade, lo),
            self.fall(a, hi, hi + fade)
        )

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

    def rotate(self, p, angle):
        n = self.node("ShaderNodeVectorRotate")
        n.rotation_type = 'Z_AXIS'
        self.put(n, "Vector", p)
        self.put(n, "Angle", angle)
        return n.outputs["Vector"]

    def noise(self, p, scale, detail=2.0, roughness=0.52,
              distortion=0.0, label=""):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", roughness)
        self.put(n, "Distortion", distortion)
        return n.outputs["Fac"]

    def white(self, p, label=""):
        n = self.node("ShaderNodeTexWhiteNoise", label)
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        return n.outputs["Color"]

    def warp(self, p, scale, amplitude, detail=1.5):
        n = self.node("ShaderNodeTexNoise", "Small profile irregularity")
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", 0.52)
        self.put(n, "Distortion", 0.12)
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

    def rounded_box(self, x, y, cx, cy, hx, hy, radius):
        dx = self.sub(self.abs(self.sub(x, cx)), hx - radius)
        dy = self.sub(self.abs(self.sub(y, cy)), hy - radius)
        px = self.maximum(dx, 0.0)
        py = self.maximum(dy, 0.0)
        outside = self.op("SQRT", self.mad(px, px, self.mul(py, py)))
        inside = self.minimum(self.maximum(dx, dy), 0.0)
        return self.sub(self.add(outside, inside), radius)

    def stroke_coordinates(self, p, x0, y0, x1, y1, bow, skew=0.0):
        dx, dy = x1 - x0, y1 - y0
        length = sqrt(dx * dx + dy * dy)
        tx, ty = dx / length, dy / length

        q = self.vec(
            "SUBTRACT", p,
            ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.0)
        )
        u = self.dot(q, (2.0 * tx / length, 2.0 * ty / length, 0.0))
        v = self.dot(q, (-ty, tx, 0.0))
        bend = self.mul(
            self.sub(1.0, self.mul(u, u)),
            self.mad(u, skew, bow)
        )
        return u, self.sub(v, bend)

    def abrasion(self, p, x0, y0, x1, y1, radius, bow,
                 taper=0.0, skew=0.0):
        radius = max(MIN_RADIUS, radius)
        u, v = self.stroke_coordinates(p, x0, y0, x1, y1, bow, skew)
        width = self.fall(self.abs(v), radius * 0.67, radius)
        start = self.ramp(u, -1.0, -0.65 + taper)
        finish = self.fall(u, 0.57 - taper, 1.0)
        return self.mul(width, start, finish)

    def abrasions(self, p, items):
        return self.maximum(*(self.abrasion(p, *item) for item in items))

    def scratch_layer(self, p, length, breadth, angle, seed,
                      extra_width, angular_range, threshold):
        # Independently positioned marks with continuously curved
        # profiles and separately varied length, pressure and width.
        q = self.rotate(p, math.radians(angle))
        q = self.vec("MULTIPLY", q, (1.0 / length, 1.0 / breadth, 0.0))
        q = self.vec(
            "ADD", q,
            (seed * 0.731 + 0.271, seed * 0.417 - 0.132, seed + 0.37)
        )

        cell = self.vec("FLOOR", q)
        local = self.vec("SUBTRACT", q, cell)

        a = self.white(cell, "Individual scrape positions")
        b = self.white(
            self.vec("ADD", cell, (17.23, -9.52, 41.71)),
            "Individual scrape angles and pressure"
        )
        c = self.white(
            self.vec("ADD", cell, (-32.51, 23.27, 11.93)),
            "Individual scrape profiles"
        )

        ar, ag, ab = self.xyz(a)
        br, bg, bb = self.xyz(b)
        cr, cg, cb = self.xyz(c)

        centre = self.combine(
            self.mad(ar, 0.218, 0.391),
            self.mad(ag, 0.218, 0.391),
            0.0
        )
        local = self.vec("SUBTRACT", local, centre)

        angle_offset = self.mad(br, angular_range * 2.0, -angular_range)
        local = self.rotate(local, angle_offset)
        lx, ly, unused = self.xyz(local)

        half_length = self.mad(ab, 0.185, 0.127)
        u = self.op("DIVIDE", lx, half_length)
        u2 = self.mul(u, u)

        curvature = self.mad(cr, 0.104, -0.052)
        skew = self.mad(cb, 0.062, -0.031)
        bend = self.mul(
            self.sub(1.0, u2),
            self.mad(u, skew, curvature)
        )
        d = self.mul(self.abs(self.sub(ly, bend)), breadth)

        width = self.mad(cg, extra_width, MIN_RADIUS)
        normalized_width = self.op("DIVIDE", d, width)
        cross_section = self.fall(normalized_width, 0.67, 1.0)

        end_start = self.mad(cb, 0.30, 0.45)
        ends = self.ramp(self.abs(u), end_start, 1.0, 1.0, 0.0)
        pressure = s_pressure = self.ramp(bg, threshold, 0.87)
        pressure = self.mul(s_pressure, self.mad(bb, 0.48, 0.52))

        return self.mul(cross_section, ends, pressure)

    def gouge(self, p, x0, y0, x1, y1, radius,
              bow, skew, fracture, pressure):
        u, v = self.stroke_coordinates(p, x0, y0, x1, y1, bow, skew)
        av = self.abs(v)

        ends = self.mul(
            self.ramp(u, -1.0, -0.63),
            self.fall(u, 0.40, 1.0)
        )
        uneven = self.mad(fracture, 0.80, -0.40)
        varying_radius = self.mad(pressure, 0.72, radius - 0.36)
        distance = self.add(av, uneven)
        normalized = self.op("DIVIDE", distance, varying_radius)

        channel = self.mul(
            self.fall(normalized, 0.53, 1.0), ends
        )
        floor = self.mul(
            self.fall(normalized, 0.41, 0.84),
            ends,
            self.ramp(pressure, 0.27, 0.67, 0.48, 1.0)
        )

        shoulder_distance = self.sub(distance, varying_radius)
        shoulder = self.mul(
            self.band(shoulder_distance, 0.83, 1.07, 2.27),
            self.ramp(u, -0.94, -0.56),
            self.fall(u, 0.34, 0.91)
        )
        torn = self.mul(
            shoulder,
            self.ramp(fracture, 0.32, 0.64, 0.18, 1.0),
            self.ramp(v, -2.4, 2.4, 0.32, 1.0)
        )

        return channel, floor, torn

    def finish(self, roughness, metallic, height=None,
               distance=0.00025, strength=0.42):
        shader = self.node("ShaderNodeBsdfPrincipled", "Baked PBR surface")
        self.put(shader, "Base Color", self.color)
        self.put(shader, "Roughness", roughness)
        self.put(shader, "Metallic", metallic)

        if height is not None:
            bump = self.node("ShaderNodeBump", "Shallow surface relief")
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
            node.location = (d * 218.0, -row * 286.0)
            rows[d] = row + 1

        materials.append(self.material)
        return len(materials) - 1


# --------------------------------------------------------------------
# Warm ivory moulded polyethylene
# --------------------------------------------------------------------

def make_lid_material():
    s = Surface("ToteLid | Working ivory HDPE", "#E1E6D4")
    p = s.p
    x, y, z = s.xyz(p)
    ax, ay = s.abs(x), s.abs(y)
    plane = s.combine(x, y, 0.0)

    top = s.ramp(z, 47.4, 49.92)
    deck = s.mul(top, s.fall(z, 52.0, 54.0))
    guide = s.ramp(z, 51.95, 55.5)
    guide_top = s.ramp(z, 59.7, 61.95)
    underside = s.fall(z, 34.1, 36.4)
    bottom_return = s.fall(z, 22.3, 25.5)

    edge_distance = s.rounded_box(
        x, y, 0.0, 0.0, 330.0, 270.0, 10.0
    )
    edge = s.ramp(edge_distance, -9.0, -1.0)
    skirt = s.mul(
        s.ramp(edge_distance, -10.5, -4.5),
        s.fall(z, 34.3, 43.0)
    )

    grain = s.noise(
        p, 0.48, 1.1, 0.48, 0.0, "Fine injection-moulded grain"
    )
    fine = s.noise(
        p, 0.285, 1.4, 0.51, 0.0, "Fine polyethylene surface"
    )
    fracture = s.noise(
        p, 0.165, 2.0, 0.57, 0.10, "Torn polymer fibres"
    )
    grit = s.noise(
        p, 0.091, 2.3, 0.56, 0.10, "Sheltered surface deposits"
    )
    pressure = s.noise(
        plane, 0.015, 2.0, 0.54, 0.12, "Unequal contact pressure"
    )
    local_wear = s.noise(
        plane, 0.043, 1.8, 0.56, 0.08, "Interrupted rubbing"
    )

    # Smooth pigment gradient resulting from directional sun exposure.
    sun_axis = s.add(s.mul(x, 1.10), s.mul(y, 0.51))
    sunlight = s.ramp(sun_axis, -415.0, 402.0)
    exposure = s.mul(
        sunlight, s.ramp(z, 24.0, 50.0, 0.38, 1.0)
    )

    s.paint("#E5E0CB", 0.30, 1.0, "Warm ivory resin")
    s.paint("#DECF9E", exposure, 0.48, "Directional yellowing")
    s.paint("#EAE6D6", grain, 0.022, "Fine resin grain")

    # --------------------------------------------------------------
    # Physical contact areas
    # --------------------------------------------------------------

    horizontal = s.rounded_box(
        x, ay, 0.0, 220.0, 230.0, 9.35, 6.0
    )
    vertical = s.rounded_box(
        ax, y, 278.0, 0.0, 8.90, 158.0, 6.0
    )
    strip_distance = s.minimum(horizontal, vertical)

    lug_upright = s.rounded_box(
        ax, ay, 315.0, 218.25, 7.50, 44.25, 6.4
    )
    lug_crossbar = s.rounded_box(
        ax, ay, 274.75, 255.0, 47.75, 7.50, 6.4
    )
    lug_distance = s.minimum(lug_upright, lug_crossbar)

    lx = s.abs(s.sub(ax, 210.0))
    latch_distance = s.rounded_box(
        lx, ay, 0.0, 270.0, 20.65, 6.55, 1.5
    )

    dx, dy = 233.0, 180.0
    length = sqrt(dx * dx + dy * dy)
    tx, ty = dx / length, dy / length

    qx = s.sub(ax, 21.0)
    qy = s.sub(ay, 16.0)
    diagonal_u = s.add(s.mul(qx, tx), s.mul(qy, ty))
    diagonal_v = s.sub(s.mul(qy, tx), s.mul(qx, ty))
    diagonal_distance = s.rounded_box(
        diagonal_u, diagonal_v,
        length * 0.5, 0.0,
        length * 0.5, 12.65, 8.0
    )

    contact_p = s.warp(plane, 0.021, 11.0, 1.9)
    contact_p = s.warp(contact_p, 0.071, 2.2, 1.2)

    bearing_patches = s.patches(contact_p, [
        (-205, -219, 68, 17,   4, 0.22),
        (-136, -215, 29, 10, -14, 0.11),
        ( -32, -222, 39, 10,   3, 0.04),
        ( 101, -218, 79, 16,  -3, 0.28),
        ( 196, -225, 24,  9,  12, 0.08),
        ( 277, -101, 74, 15,  86, 0.23),
        ( 281,   11, 26,  9,  97, 0.05),
        ( 276,  117, 49, 14,  79, 0.12),
        ( 177,  221, 82, 17,  -3, 0.19),
        (  47,  217, 37,  9,   9, 0.06),
        ( -77,  220, 58, 12,  -4, 0.16),
        (-201,  217, 40, 15, -11, 0.20),
        (-277,   96, 88, 14,  91, 0.24),
        (-280,  -17, 25, 10,  78, 0.08),
        (-279, -111, 49, 17,  97, 0.18),
    ])

    corner_patches = s.patches(contact_p, [
        (-282, -219, 40, 23,  34, 0.23),
        (-294, -174, 38, 13,  82, 0.12),
        ( 270, -226, 47, 15,  -8, 0.17),
        ( 294, -195, 30, 12,  75, 0.07),
        ( 290,  205, 49, 19,  57, 0.26),
        ( 241,  235, 33, 13,   3, 0.12),
        (-282,  222, 45, 19, -31, 0.16),
        (-298,  180, 21, 10,  78, 0.08),
    ])

    diagonal_patches = s.patches(contact_p, [
        (-177, -133, 62, 19,  36, 0.13),
        ( 141, -111, 39, 14, -34, 0.09),
        ( 212,  163, 54, 17,  38, 0.10),
        (-101,   83, 33, 12, -37, 0.07),
    ])

    strip_contact = s.fall(strip_distance, 2.0, 17.0)

    inner_guide_x = s.mul(
        s.band(ax, 295.5, 8.0, 22.0),
        s.interval(ay, 176.0, 243.0, 18.0)
    )
    inner_guide_y = s.mul(
        s.band(ay, 235.5, 7.0, 20.0),
        s.interval(ax, 229.0, 303.0, 16.0)
    )
    guide_contact = s.maximum(inner_guide_x, inner_guide_y)

    contact_region = s.maximum(
        s.mul(strip_contact, s.mad(bearing_patches, 0.67, 0.33)),
        s.mul(guide_contact, s.mad(corner_patches, 0.75, 0.25)),
        s.mul(diagonal_patches, 0.42)
    )

    concentrated_contact = s.maximum(
        s.mul(bearing_patches, s.fall(strip_distance, 0.0, 12.0)),
        s.mul(corner_patches, guide_contact),
        s.mul(diagonal_patches, 0.36)
    )

    contact_pressure = s.add(
        s.mul(pressure, 0.56), s.mul(local_wear, 0.44)
    )

    worn_land = s.mul(
        deck, concentrated_contact,
        s.ramp(contact_pressure, 0.32, 0.66, 0.43, 1.0)
    )

    polished_high = s.mul(
        deck,
        s.ramp(z, 50.04, 51.22),
        s.maximum(bearing_patches, diagonal_patches),
        s.ramp(local_wear, 0.29, 0.62)
    )

    s.paint("#AFAFA1", worn_land, 0.44, "Ground-down contact patches")
    s.paint("#EEE9D6", polished_high, 0.46, "Rubbed moulding crests")

    # --------------------------------------------------------------
    # Interlocking layers of irregular short drag damage
    # --------------------------------------------------------------

    scratch_p = s.warp(plane, 0.018, 2.1, 1.2)
    scratch_p = s.warp(scratch_p, 0.063, 0.75, 1.0)

    short_a = s.scratch_layer(
        scratch_p, 24.0, 24.0, 13.0, 7.0, 0.25, PI, 0.12
    )
    short_b = s.scratch_layer(
        scratch_p, 30.0, 30.0, -37.0, 13.0, 0.33, PI, 0.17
    )
    short_c = s.scratch_layer(
        scratch_p, 37.0, 37.0, 64.0, 19.0, 0.47, PI, 0.19
    )
    short_d = s.scratch_layer(
        scratch_p, 43.0, 43.0, -21.0, 23.0, 0.39, PI, 0.25
    )

    drag_a = s.scratch_layer(
        scratch_p, 62.0, 20.5, 7.0, 29.0, 0.36, 0.73, 0.15
    )
    drag_b = s.scratch_layer(
        scratch_p, 81.0, 22.0, 101.0, 37.0, 0.45, 0.75, 0.18
    )
    drag_c = s.scratch_layer(
        scratch_p, 109.0, 25.0, -32.0, 43.0, 0.48, 0.65, 0.25
    )
    drag_d = s.scratch_layer(
        scratch_p, 137.0, 28.0, 47.0, 53.0, 0.54, 0.66, 0.33
    )

    density = s.mul(
        deck,
        s.maximum(
            contact_region,
            s.mul(concentrated_contact, 1.15),
            s.mul(edge, 0.19)
        ),
        s.ramp(contact_pressure, 0.27, 0.67, 0.73, 1.0)
    )

    pale_scratches = s.mul(
        density,
        s.maximum(short_a, short_c, drag_b, drag_d)
    )
    dirty_scratches = s.mul(
        density,
        s.maximum(short_b, short_d, drag_a, drag_c)
    )

    pressure_scrapes = s.mul(
        deck,
        concentrated_contact,
        s.maximum(short_a, short_b, short_c, short_d),
        s.ramp(fracture, 0.28, 0.68, 0.51, 1.0)
    )

    s.paint("#999D92", pressure_scrapes, 0.51, "Rough scraped resin")
    s.paint("#686E65", dirty_scratches, 0.58, "Embedded abrasion dirt")
    s.paint("#F5F1E2", pale_scratches, 0.68, "Exposed polymer fibres")

    # Broad scuff transfers occupy only portions of the bearing lands.
    scrub_p = s.warp(plane, 0.038, 4.0, 1.5)
    scrub = s.abrasions(scrub_p, [
        (-242, -226, -167, -211, 4.3,  1.7, 0.10, -0.7),
        (-288, -147, -273,  -91, 3.6, -1.7, 0.04,  0.5),
        (  76, -215,  132, -225, 4.6, -1.5, 0.12,  0.8),
        ( 269,  -81,  286,  -34, 3.5,  2.2, 0.07, -0.6),
        ( 191,  216,  235,  228, 3.0, -1.3, 0.08,  0.7),
        (-295,  202, -266,  231, 4.1,  1.9, 0.11, -0.9),
    ])
    scrub = s.mul(
        deck, scrub,
        s.ramp(grit, 0.27, 0.65, 0.35, 1.0)
    )
    s.paint("#93968B", scrub, 0.39, "Dragged rough polymer scuffs")

    # The open panel carries only a few low-contrast handling marks.
    isolated_dark = s.abrasions(scratch_p, [
        (-281, -190, -209, -159, 1.82,  2.4, 0.07, -1.2),
        (-236, -222, -198, -182, 1.70, -1.5, 0.11,  0.8),
        ( 113, -141,  165, -116, 1.74, -2.2, 0.13, -0.8),
        ( 229,  159,  264,  110, 1.78,  1.5, 0.05,  1.1),
        (-240,  181, -193,  184, 1.72, -1.3, 0.08, -0.5),
        ( -62,   71,  -15,   53, 1.68,  1.6, 0.12,  0.9),
        (  44,  -64,   69,  -83, 1.70, -1.0, 0.06, -0.4),
    ])
    isolated_pale = s.abrasions(scratch_p, [
        (-267, -117, -212, -155, 1.79, -2.3, 0.08,  0.9),
        (-158, -126, -112, -130, 1.69,  1.4, 0.12, -0.5),
        ( 143, -163,  202, -133, 1.77,  2.0, 0.11,  0.7),
        ( 210,  191,  259,  154, 1.82, -2.1, 0.09, -0.8),
        (-288,   83, -265,  133, 1.77,  1.8, 0.05,  0.8),
        ( -89,  -38,  -42,  -22, 1.69, -1.2, 0.12,  0.5),
    ])

    isolated_dark = s.mul(
        deck, isolated_dark,
        s.ramp(local_wear, 0.26, 0.65, 0.63, 1.0)
    )
    isolated_pale = s.mul(
        deck, isolated_pale,
        s.ramp(grit, 0.29, 0.66, 0.64, 1.0)
    )

    s.paint("#85877A", isolated_dark, 0.34, "Long shallow scrape")
    s.paint("#F2EFDF", isolated_pale, 0.58, "Shallow whitened scar")

    # --------------------------------------------------------------
    # Unequal deep gouges with fractured shoulders
    # --------------------------------------------------------------

    gouge_p = s.warp(plane, 0.043, 2.2, 1.4)
    gouge_p = s.warp(gouge_p, 0.109, 0.85, 1.0)

    gouges = [
        s.gouge(
            gouge_p, -275, -215, -211, -194,
            2.51, 2.6, -1.6, fracture, grit
        ),
        s.gouge(
            gouge_p, 263, 61, 285, 119,
            2.32, -2.5, 1.4, fracture, local_wear
        ),
        s.gouge(
            gouge_p, 89, -223, 137, -214,
            2.71, -1.5, -0.9, fracture, grit
        ),
        s.gouge(
            gouge_p, -117, 213, -92, 229,
            2.21, 1.2, 0.6, fracture, local_wear
        ),
    ]

    channels = s.mul(deck, s.maximum(*(g[0] for g in gouges)))
    floors = s.mul(deck, s.maximum(*(g[1] for g in gouges)))
    raised_lips = s.mul(deck, s.maximum(*(g[2] for g in gouges)))

    side_tears = s.abrasions(gouge_p, [
        (-249, -207, -238, -197, 1.68, -0.6, 0.09,  0.4),
        (-226, -200, -214, -199, 1.68,  0.5, 0.04, -0.3),
        ( 274,   85,  281,   99, 1.68, -0.9, 0.11,  0.3),
        ( 108, -222,  119, -216, 1.67,  0.6, 0.08, -0.3),
    ])
    side_tears = s.mul(deck, side_tears)

    packed_dirt = s.mul(
        floors, s.ramp(grit, 0.28, 0.68, 0.67, 1.0)
    )

    s.paint("#909083", channels, 0.65, "Compressed polymer channels")
    s.paint("#514D40", packed_dirt, 0.78, "Dirt retained in deep scores")
    s.paint("#F0EBD9", raised_lips, 0.81, "Displaced polyethylene lips")
    s.paint("#EDE9D7", side_tears, 0.69, "Torn gouge margins")

    # --------------------------------------------------------------
    # Broken, narrow accumulations of grey-brown grime
    # --------------------------------------------------------------

    variance = s.mad(grit, 1.28, -0.64)

    seam_pressure = s.ramp(
        s.add(s.mul(grit, 0.54), s.mul(local_wear, 0.46)),
        0.36, 0.65, 0.08, 1.0
    )
    accumulated = s.ramp(
        pressure, 0.35, 0.63, 0.17, 1.0
    )

    strip_seam = s.mul(
        deck,
        s.band(s.add(strip_distance, variance), 0.75, 1.10, 2.35),
        seam_pressure,
        accumulated
    )

    guide_seam = s.mul(
        deck,
        s.band(s.add(lug_distance, variance), 1.05, 1.10, 2.85),
        s.ramp(grit, 0.27, 0.65, 0.26, 1.0),
        s.ramp(pressure, 0.32, 0.61, 0.41, 1.0)
    )

    diagonal_seam = s.mul(
        deck,
        s.band(s.add(diagonal_distance, variance), 0.6, 1.10, 2.30),
        s.ramp(pressure, 0.43, 0.64),
        seam_pressure
    )

    latch_seam = s.mul(
        s.band(s.add(latch_distance, variance), 1.0, 1.23, 3.45),
        s.ramp(z, 33.0, 41.0),
        s.ramp(grit, 0.25, 0.66, 0.48, 1.0)
    )

    latch_sides = s.mul(
        s.band(lx, 21.2, 1.20, 3.35),
        s.ramp(ay, 259.5, 267.7),
        s.interval(z, 33.0, 49.8, 4.0),
        seam_pressure
    )

    s.paint("#837C69", strip_seam, 0.55, "Dirt beside bearing lands")
    s.paint("#8C8571", diagonal_seam, 0.35, "Stiffener sediment")
    s.paint("#736B58", guide_seam, 0.68, "Corner guide deposits")
    s.paint("#665E4D", latch_seam, 0.78, "Latch shoe contamination")
    s.paint("#776D58", latch_sides, 0.68, "Dirty latch margins")

    salt = s.mul(
        s.maximum(strip_seam, guide_seam, latch_seam),
        s.ramp(fracture, 0.46, 0.67)
    )
    s.paint("#F1EDDC", salt, 0.50, "Salt lodged in surface seams")

    # --------------------------------------------------------------
    # One irregular, incomplete water tide line
    # --------------------------------------------------------------

    water_p = s.warp(plane, 0.013, 19.0, 2.0)
    water_p = s.warp(water_p, 0.048, 3.8, 1.3)
    wx, wy, unused = s.xyz(water_p)
    water_u = s.sub(wx, 104.0)

    water_height = s.add(
        95.0,
        s.mul(water_u, -0.206),
        s.mul(water_u, water_u, -0.00173)
    )
    water_distance = s.sub(wy, water_height)

    tide_extent = s.mul(
        s.interval(wx, 32.0, 190.0, 25.0),
        s.ramp(local_wear, 0.28, 0.62, 0.30, 1.0),
        deck
    )
    tide = s.mul(
        s.band(water_distance, 0.0, 1.10, 2.65),
        tide_extent
    )
    dry_side = s.mul(
        s.interval(water_distance, -6.0, -1.0, 6.0),
        tide_extent
    )

    s.paint("#B6AB8D", dry_side, 0.11, "Drying residue")
    s.paint("#95886C", tide, 0.29, "Faint irregular water edge")

    # --------------------------------------------------------------
    # Two brown drips turning over the front edge
    # --------------------------------------------------------------

    front_distance = s.add(
        s.sub(-270.0, y),
        s.sub(50.0, z)
    )
    front_only = s.mul(
        s.fall(y, -261.0, -247.0),
        s.ramp(z, 22.5, 26.0)
    )

    drip_p = s.combine(x, front_distance, 0.0)
    drip_p = s.warp(drip_p, 0.043, 2.9, 1.4)

    drip_a = s.abrasion(
        drip_p, -143.5, -13.5, -137.5, 19.8,
        2.03, -1.6, 0.045, 0.75
    )
    drip_b = s.abrasion(
        drip_p, 65.4, -8.2, 61.5, 13.5,
        1.77, 1.1, 0.025, -0.6
    )

    drop_a = s.ellipse(
        drip_p, -137.7, 17.2, 3.2, 4.3, -10.0, 0.25
    )
    drop_b = s.ellipse(
        drip_p, 61.7, 11.9, 2.55, 3.4, 14.0, 0.19
    )
    drips = s.mul(
        front_only,
        s.maximum(drip_a, drip_b, drop_a, drop_b),
        s.ramp(grit, 0.24, 0.66, 0.63, 1.0)
    )

    s.paint("#94734D", drips, 0.56, "Two dried brown runoff trails")
    s.paint(
        "#775737",
        s.mul(front_only, s.maximum(drop_a, drop_b)),
        0.35, "Dried drip ends"
    )

    # --------------------------------------------------------------
    # Partial rubber glove transfer
    # --------------------------------------------------------------

    glove_p = s.warp(plane, 0.022, 6.8, 1.8)
    glove_fingers = s.abrasions(glove_p, [
        (-185, -85, -137, -55, 5.2,  3.7, 0.10, -1.8),
        (-174, -99, -124, -74, 6.2, -2.3, 0.05,  1.1),
        (-155, -109, -116, -87, 5.1, 2.1, 0.12, -0.7),
        (-137, -115, -110, -102, 4.1, -1.8, 0.06, 0.8),
        (-188, -69, -163, -58, 4.3, -1.7, 0.07, -0.5),
    ])

    palm_drag = s.abrasions(glove_p, [
        (-204, -116, -160, -83, 11.2,  4.5, 0.08, -2.1),
        (-197, -130, -166, -110, 8.8, -2.3, 0.13,  1.4),
        (-177, -136, -149, -120, 6.6,  2.0, 0.06, -0.7),
    ])

    glove_u = s.dot(glove_p, (0.850, 0.527, 0.0))
    glove_v = s.dot(glove_p, (-0.527, 0.850, 0.0))
    glove_coords = s.combine(
        s.mul(glove_u, 0.48), s.mul(glove_v, 2.10), 0.0
    )
    streak_noise = s.noise(
        glove_coords, 0.060, 1.8, 0.54, 0.19,
        "Interrupted rubber streaks"
    )
    glove_breakup = s.mul(
        s.ramp(streak_noise, 0.40, 0.60),
        s.ramp(local_wear, 0.34, 0.59, 0.05, 1.0),
        s.ramp(grit, 0.26, 0.65, 0.53, 1.0)
    )
    glove = s.mul(
        deck,
        s.maximum(glove_fingers, s.mul(palm_drag, 0.84)),
        glove_breakup
    )

    s.paint("#64665C", glove, 0.61, "Partial rubber glove transfer")

    # --------------------------------------------------------------
    # Rim impacts, nicks and stress whitening
    # --------------------------------------------------------------

    corner_region = s.mul(
        s.ramp(ax, 253.0, 311.0),
        s.ramp(ay, 189.0, 250.0)
    )

    rim_region = s.maximum(
        s.mul(edge, s.ramp(z, 34.0, 48.0)),
        s.mul(guide, 0.86)
    )
    stress_region = s.mul(
        corner_region, rim_region,
        s.ramp(local_wear, 0.33, 0.63, 0.12, 1.0)
    )
    stress = s.mul(
        stress_region,
        s.ramp(fracture, 0.29, 0.65, 0.45, 1.0)
    )
    s.paint("#F6F1E0", stress, 0.81, "Cold-worked corner whitening")

    rim_v = s.add(edge_distance, s.sub(50.0, z))
    corner_u = s.add(
        s.sub(ax, ay),
        s.mul(s.ramp(x, -10.0, 10.0), 193.0),
        s.mul(s.ramp(y, -10.0, 10.0), 357.0)
    )
    rim_p = s.combine(corner_u, rim_v, 0.0)

    edge_nicks = s.scratch_layer(
        rim_p, 21.0, 21.0, 28.0, 68.0, 0.62, PI, 0.15
    )
    edge_nicks = s.mul(
        edge_nicks,
        corner_region,
        s.ramp(edge_distance, -12.0, -2.0),
        s.ramp(z, 25.0, 40.0)
    )

    dent_p = s.warp(plane, 0.038, 3.5, 1.5)
    dents = s.patches(dent_p, [
        (-318, -258, 7.0, 3.8,  39, 0.09),
        (-305, -261, 4.4, 3.4, -11, 0.13),
        ( 319, -251, 5.4, 3.5,  64, 0.11),
        ( 326, -230, 3.5, 6.6,  18, 0.10),
        ( 311,  256, 8.1, 3.9, -18, 0.14),
        (-316,  252, 4.2, 6.0,  48, 0.11),
        (-325,  220, 3.5, 4.9, -13, 0.17),
    ])
    dents = s.mul(dents, s.ramp(z, 43.0, 50.0))

    guide_damage = s.mul(
        guide,
        s.maximum(short_a, drag_b, short_c),
        s.ramp(fracture, 0.24, 0.63, 0.45, 1.0)
    )

    s.paint("#ACA99B", dents, 0.56, "Small impact depressions")
    s.paint("#F9F6E8", edge_nicks, 0.87, "Nicked exposed edge")
    s.paint("#FAF5E3", guide_damage, 0.84, "Damaged guide edges")
    s.paint("#F1ECD8", guide_top, 0.26, "Rubbed guide crowns")

    # Localized lateral handling damage on the exposed vertical wall.
    front_wall_p = s.combine(x, z, 0.0)
    side_wall_p = s.combine(y, z, 0.0)

    front_scuffs = s.abrasions(front_wall_p, [
        (-309, 40, -278, 34, 1.79,  1.1, 0.09, -0.5),
        (-243, 32, -220, 38, 1.72, -0.8, 0.07,  0.4),
        ( -87, 43,  -54, 40, 1.74,  1.0, 0.10, -0.5),
        ( 181, 37,  195, 33, 1.72, -0.6, 0.08,  0.3),
        ( 267, 33,  302, 40, 1.85,  1.1, 0.05, -0.7),
    ])
    rear_scuffs = s.abrasions(front_wall_p, [
        (-302, 36, -272, 41, 1.73,  1.2, 0.08, -0.5),
        (-191, 43, -174, 38, 1.74, -0.7, 0.12,  0.4),
        ( 207, 34,  237, 39, 1.80, -1.1, 0.07, -0.5),
    ])
    side_scuffs = s.abrasions(side_wall_p, [
        (-239, 39, -191, 33, 1.86, -1.4, 0.04,  0.7),
        (-155, 34, -134, 39, 1.70,  0.9, 0.10, -0.4),
        (  70, 41,  108, 36, 1.76,  1.2, 0.07,  0.6),
        ( 190, 36,  224, 41, 1.74, -0.9, 0.12, -0.5),
    ])

    wall_damage = s.mul(
        s.maximum(
            s.mul(front_scuffs, s.fall(y, -269.0, -265.0)),
            s.mul(rear_scuffs, s.ramp(y, 265.0, 269.0)),
            s.mul(side_scuffs, s.ramp(ax, 325.0, 329.0))
        ),
        s.interval(z, 27.0, 45.0, 3.0),
        s.ramp(grit, 0.23, 0.65, 0.54, 1.0)
    )
    s.paint("#96958A", wall_damage, 0.40, "Sidewall handling scars")

    # --------------------------------------------------------------
    # Damp underside, clean central panel and skirt film
    # --------------------------------------------------------------

    side_selection = s.ramp(
        s.sub(ax, ay), 54.0, 66.0
    )
    along_wall = s.add(
        s.mul(x, s.sub(1.0, side_selection)),
        s.mul(y, side_selection)
    )
    wall_offset = s.add(
        s.mul(s.ramp(x, -10.0, 10.0), 401.0),
        s.mul(s.ramp(y, -10.0, 10.0), 783.0)
    )
    along_wall = s.add(along_wall, wall_offset)

    skirt_p = s.combine(
        along_wall, s.mul(z, 0.24), 137.0
    )
    runoff = s.noise(
        skirt_p, 0.077, 1.5, 0.50, 0.07,
        "Short vertical runoff traces"
    )

    film_p = s.combine(
        s.mul(along_wall, 0.54),
        s.mul(z, 2.25),
        723.0
    )
    film_detail = s.noise(
        film_p, 0.042, 1.8, 0.51, 0.13,
        "Thin residue along skirt"
    )

    inner_wall = s.mul(
        s.band(edge_distance, -5.6, 1.3, 4.3),
        underside
    )
    underside_drips = s.mul(
        s.maximum(skirt, inner_wall),
        s.ramp(runoff, 0.50, 0.66),
        s.fall(z, 26.0, 37.5)
    )
    slime = s.mul(
        s.maximum(inner_wall, s.mul(skirt, 0.64)),
        s.ramp(film_detail, 0.36, 0.61, 0.12, 1.0),
        s.fall(z, 25.0, 35.0)
    )

    s.paint("#DBDECF", underside, 0.26, "Sheltered underside resin")
    s.paint("#999D86", underside_drips, 0.30, "Damp underside traces")
    s.paint("#9B9F79", slime, 0.25, "Thin organic skirt film")
    s.paint(
        "#8B8874",
        s.mul(bottom_return, s.ramp(grit, 0.41, 0.64)),
        0.35, "Contaminated lower return"
    )

    # --------------------------------------------------------------
    # Polyethylene roughness and shallow normal relief
    # --------------------------------------------------------------

    rough = s.mad(grain, 0.049, 0.485)
    rough = s.mad(fine, 0.022, rough)
    rough = s.mad(exposure, 0.025, rough)
    rough = s.mad(worn_land, 0.075, rough)
    rough = s.mad(polished_high, -0.065, rough)
    rough = s.mad(pressure_scrapes, 0.074, rough)
    rough = s.mad(pale_scratches, 0.090, rough)
    rough = s.mad(dirty_scratches, 0.115, rough)
    rough = s.mad(scrub, 0.083, rough)
    rough = s.mad(isolated_dark, 0.084, rough)
    rough = s.mad(isolated_pale, 0.065, rough)
    rough = s.mad(channels, 0.124, rough)
    rough = s.mad(raised_lips, 0.114, rough)
    rough = s.mad(strip_seam, 0.082, rough)
    rough = s.mad(guide_seam, 0.092, rough)
    rough = s.mad(latch_seam, 0.061, rough)
    rough = s.mad(salt, 0.134, rough)
    rough = s.mad(tide, 0.072, rough)
    rough = s.mad(drips, 0.085, rough)
    rough = s.mad(glove, 0.102, rough)
    rough = s.mad(stress, 0.045, rough)
    rough = s.mad(edge_nicks, 0.103, rough)
    rough = s.mad(guide_damage, 0.082, rough)
    rough = s.mad(wall_damage, 0.073, rough)
    rough = s.mad(underside, -0.139, rough)
    rough = s.mad(underside_drips, -0.075, rough)
    rough = s.mad(slime, -0.161, rough)
    rough = s.clamp(rough, 0.205, 0.83)

    height = s.mad(grain, 0.067, 0.49)
    height = s.mad(fine, 0.030, height)
    height = s.mad(pressure_scrapes, -0.045, height)
    height = s.mad(pale_scratches, -0.124, height)
    height = s.mad(dirty_scratches, -0.184, height)
    height = s.mad(scrub, -0.071, height)
    height = s.mad(isolated_dark, -0.175, height)
    height = s.mad(isolated_pale, -0.126, height)
    height = s.mad(channels, -0.398, height)
    height = s.mad(floors, -0.198, height)
    height = s.mad(raised_lips, 0.293, height)
    height = s.mad(side_tears, 0.108, height)
    height = s.mad(edge_nicks, -0.330, height)
    height = s.mad(dents, -0.465, height)
    height = s.mad(guide_damage, -0.180, height)
    height = s.mad(wall_damage, -0.155, height)
    height = s.mad(strip_seam, 0.030, height)
    height = s.mad(guide_seam, 0.046, height)
    height = s.mad(salt, 0.050, height)
    height = s.mad(tide, 0.022, height)
    height = s.mad(drips, 0.033, height)
    height = s.mad(glove, 0.018, height)
    height = s.mad(slime, 0.029, height)

    return s.finish(rough, 0.0, height, 0.00061, 0.55)


# --------------------------------------------------------------------
# Red-orange moulded latch polymer
# --------------------------------------------------------------------

def make_latch_material():
    s = Surface("ToteLid | Faded red-orange latch plastic", "#DA4B20")
    p = s.p
    x, y, z = s.xyz(p)
    ax, ay = s.abs(x), s.abs(y)
    lx = s.abs(s.sub(ax, 210.0))

    grain = s.noise(
        p, 0.465, 1.0, 0.48, 0.0, "Fine moulded polymer grain"
    )
    grit = s.noise(
        p, 0.115, 1.9, 0.55, 0.08, "Dirt retained in recesses"
    )
    wear = s.noise(
        p, 0.072, 1.7, 0.53, 0.08, "Unequal handling pressure"
    )

    top_fade = s.ramp(z, 27.0, 52.2)
    sun_side = s.ramp(
        s.add(s.mul(x, 0.72), s.mul(y, 0.48)),
        -300.0, 300.0, 0.76, 1.0
    )
    exposed = s.mul(top_fade, sun_side)

    s.paint("#F47853", exposed, 0.75, "Sun-faded upper orange")
    s.paint(
        "#FA9A78", s.ramp(z, 47.0, 52.3), 0.68,
        "Pink-orange exposed shoe"
    )
    s.paint("#ED7547", grain, 0.024, "Fine plastic grain")

    recess_distance = s.rounded_box(
        lx, z, 0.0, 17.35, 15.0, 10.9, 2.85
    )
    recess_edge = s.mul(
        s.band(recess_distance, 0.1, 1.10, 2.55),
        s.interval(ay, 277.2, 279.0, 0.65)
    )
    recess_floor = s.mul(
        s.fall(recess_distance, -2.0, 0.3),
        s.band(ay, 277.65, 0.28, 1.10)
    )

    rib_a = s.rounded_box(
        lx, z, 0.0, 13.0, 11.65, 2.12, 1.2
    )
    rib_b = s.rounded_box(
        lx, z, 0.0, 21.4, 10.85, 2.12, 1.2
    )
    rib_roots = s.mul(
        s.band(s.minimum(rib_a, rib_b), 0.6, 1.05, 2.1),
        s.band(ay, 277.65, 0.45, 1.35)
    )

    hinge_z = s.band(z, 42.2, 4.6, 8.2)
    hinge_gaps = s.mul(
        hinge_z,
        s.band(lx, 12.46, 1.10, 2.75)
    )
    hinge_back = s.mul(
        hinge_z,
        s.fall(ay, 270.0, 274.3)
    )
    tongue_seat = s.mul(
        s.band(z, 33.7, 1.2, 3.5),
        s.fall(lx, 11.4, 14.1),
        s.fall(ay, 277.0, 279.4)
    )
    interior = s.mul(
        s.fall(ay, 265.0, 272.2),
        s.fall(z, 40.0, 50.0)
    )

    grime = s.mul(
        s.maximum(
            recess_edge,
            rib_roots,
            hinge_gaps,
            hinge_back,
            tongue_seat,
            s.mul(interior, 0.59)
        ),
        s.ramp(grit, 0.25, 0.67, 0.39, 1.0)
    )

    s.paint("#A94223", recess_floor, 0.29, "Sheltered thumb field")
    s.paint("#594332", grime, 0.72, "Embedded hinge and recess dirt")

    finger_edge = s.maximum(
        s.mul(
            s.fall(z, 1.1, 8.1),
            s.ramp(ay, 273.0, 278.7)
        ),
        s.mul(
            s.ramp(lx, 17.0, 21.1),
            s.ramp(ay, 274.0, 279.0)
        ),
        s.mul(
            s.ramp(ay, 278.8, 279.5),
            s.fall(z, 24.0, 33.0)
        )
    )

    finger_wear = s.mul(
        finger_edge,
        s.ramp(wear, 0.32, 0.66, 0.18, 1.0)
    )
    s.paint("#F39869", finger_wear, 0.56, "Finger-polished orange")

    front_p = s.combine(x, z, 0.0)
    back_p = s.combine(s.add(x, 132.0), z, 0.0)

    small_front = s.scratch_layer(
        front_p, 20.5, 20.5, -19.0, 83.0, 0.29, PI, 0.14
    )
    small_back = s.scratch_layer(
        back_p, 24.0, 24.0, 43.0, 89.0, 0.31, PI, 0.17
    )

    front = s.abrasions(front_p, [
        (-228,  9, -204, 19, 1.77,  1.6, 0.03, -0.6),
        (-220,  4, -204,  7, 1.66, -1.1, 0.08,  0.3),
        (-198, 15, -193, 26, 1.68,  0.8, 0.04, -0.3),
        ( 195, 28,  223, 22, 1.81, -1.6, 0.06,  0.5),
        ( 210,  4,  228, 11, 1.76,  1.2, 0.05, -0.4),
        ( 193, 10,  205, 15, 1.65, -1.0, 0.07,  0.3),
    ])
    back = s.abrasions(front_p, [
        (-218, 29, -194, 13, 1.83, -1.7, 0.06,  0.5),
        (-224,  6, -210, 12, 1.70,  1.1, 0.07, -0.3),
        ( 192, 16,  214, 10, 1.75,  1.5, 0.04,  0.5),
        ( 218,  7,  226, 21, 1.66, -0.9, 0.08, -0.4),
    ])

    front_mask = s.fall(y, -276.0, -267.0)
    back_mask = s.ramp(y, 267.0, 276.0)

    random_marks = s.mul(
        finger_edge,
        s.maximum(
            s.mul(small_front, front_mask),
            s.mul(small_back, back_mask)
        )
    )
    marks = s.mul(
        s.maximum(
            s.mul(front, front_mask),
            s.mul(back, back_mask)
        ),
        s.ramp(ay, 274.0, 278.0)
    )

    s.paint("#F8B78A", random_marks, 0.71, "Finger edge scratches")
    s.paint("#F8BD95", marks, 0.77, "Repeated release damage")

    catch_wear = s.mul(
        s.fall(z, 0.6, 4.5),
        s.ramp(grit, 0.31, 0.65)
    )
    s.paint("#8D4229", catch_wear, 0.53, "Contaminated catch ends")

    salt_trace = s.mul(
        grime,
        s.ramp(grit, 0.54, 0.71),
        s.ramp(z, 20.0, 46.0)
    )
    s.paint("#E5C6A5", salt_trace, 0.35, "Salt at hinge margins")

    rough = s.mad(grain, 0.045, 0.330)
    rough = s.mad(exposed, 0.041, rough)
    rough = s.mad(grime, 0.184, rough)
    rough = s.mad(recess_floor, 0.036, rough)
    rough = s.mad(finger_wear, -0.057, rough)
    rough = s.mad(random_marks, 0.136, rough)
    rough = s.mad(marks, 0.151, rough)
    rough = s.mad(catch_wear, 0.099, rough)
    rough = s.mad(salt_trace, 0.101, rough)
    rough = s.clamp(rough, 0.245, 0.74)

    height = s.mad(grain, 0.063, 0.48)
    height = s.mad(grime, 0.043, height)
    height = s.mad(random_marks, -0.24, height)
    height = s.mad(marks, -0.34, height)
    height = s.mad(catch_wear, -0.105, height)
    height = s.mad(salt_trace, 0.041, height)

    return s.finish(rough, 0.0, height, 0.00039, 0.52)


# --------------------------------------------------------------------
# Stainless hinge pins
# --------------------------------------------------------------------

def make_steel_material():
    s = Surface("ToteLid | Marine stainless pivot pins", "#9BA5A4")
    p = s.p
    x, y, z = s.xyz(p)
    lx = s.abs(s.sub(s.abs(x), 210.0))

    grain = s.noise(
        p, 0.385, 1.2, 0.48, 0.0, "Fine steel finish"
    )
    corrosion = s.noise(
        p, 0.117, 2.0, 0.55, 0.16, "Localized marine oxidation"
    )

    end = s.ramp(lx, 19.5, 21.35)
    knuckle = s.band(lx, 12.45, 1.15, 3.0)
    lower = s.fall(z, 40.6, 43.7)

    rust = s.mul(
        s.maximum(
            s.mul(end, lower),
            s.mul(knuckle, 0.75)
        ),
        s.ramp(corrosion, 0.43, 0.64)
    )
    old_rust = s.mul(rust, s.ramp(grain, 0.39, 0.65))

    s.paint("#6C7777", knuckle, 0.57, "Dark sheltered steel")
    s.paint("#C0C8C7", end, 0.43, "Rubbed axle ends")
    s.paint("#965632", rust, 0.76, "Small marine rust deposits")
    s.paint("#633F29", old_rust, 0.53, "Dark corrosion pits")

    rough = s.mad(grain, 0.085, 0.209)
    rough = s.mad(knuckle, 0.094, rough)
    rough = s.mad(rust, 0.284, rough)
    metallic = s.mad(rust, -0.77, 0.97)
    height = s.mad(grain, 0.11, 0.47)
    height = s.mad(rust, 0.16, height)
    height = s.mad(old_rust, -0.26, height)

    return s.finish(rough, metallic, height, 0.00016, 0.40)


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
# Original one-piece shell
# --------------------------------------------------------------------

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
# Original rounded L-shaped corner stacking guides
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
# Original shallow bearing strips and diagonal stiffeners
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
# Original external flip latches and stainless hinge pins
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

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        raise RuntimeError("ToteLid contains an open or non-manifold edge.")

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

    if abs(volume6) < 1.0e-15:
        raise RuntimeError("ToteLid contains a zero-volume component.")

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
