import bpy
import bmesh
import math
import random
from mathutils import Vector

# NetControlStand
# Blender 5.3
# Construction dimensions are in millimetres.
# Mesh coordinates are converted to metres at creation.
# Z up, front facing -Y, deck contact at Z = 0.
# All weathering, scratches, dents and deposits are procedural materials.

random.seed(17423)

PI = math.pi
TAU = 2.0 * PI

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))
O = Vector((0.0, 0.0, 0.0))

verts = []
faces = []
face_materials = []
face_smooth = []
abrasion = []
materials = []

cab_y = -18.0
cab_hx = 103.0
cab_hy = 102.0
cab_r = 9.0

front_y = cab_y - cab_hy
back_y = cab_y + cab_hy

angle = math.radians(5.0)
ca = math.cos(angle)
sa = math.sin(angle)

stop_x = 76.0
stop_y = -62.0

mushroom_profile = [
    (15.0, 40.0, 0.10),
    (17.5, 43.5, 0.23),
    (26.5, 46.5, 0.45),
    (30.6, 49.5, 0.62),
    (32.0, 53.5, 0.78),
    (32.0, 64.7, 0.82),
    (31.0, 69.5, 0.75),
    (28.8, 73.0, 0.68),
    (24.5, 75.7, 0.42),
    (17.0, 77.6, 0.25),
    (8.5, 78.5, 0.15)
]

highest_stop = max(
    z * ca + r * sa for r, z, wear in mushroom_profile
)

deck_z = 1080.0 - stop_y * sa - highest_stop


# ---------------------------------------------------------------------------
# Procedural shader construction
# ---------------------------------------------------------------------------

def rgb(value):
    value = value.lstrip("#")
    result = []

    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        result.append(
            c / 12.92 if c <= 0.04045
            else ((c + 0.055) / 1.055) ** 2.4
        )

    return tuple(result) + (1.0,)


class Field:
    """Scalar shader field with arithmetic expressed as Blender math nodes."""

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
        if isinstance(other, (int, float)):
            return self * (1.0 / other)
        return self.s.math("DIVIDE", self, other)

    def __neg__(self):
        return self * -1.0

    def __abs__(self):
        return self.s.math("ABSOLUTE", self)

    def maximum(self, other):
        return self.s.math("MAXIMUM", self, other)

    def minimum(self, other):
        return self.s.math("MINIMUM", self, other)

    def mad(self, scale, bias):
        return self.s.math("MULTIPLY_ADD", self, scale, bias)

    def ramp(self, low, high):
        return self.s.math(
            "MULTIPLY_ADD",
            self,
            1.0 / (high - low),
            -low / (high - low),
            clamp=True
        )

    def sat(self):
        return self.s.math("MULTIPLY", self, 1.0, clamp=True)

    def square(self):
        return self * self

    def smooth(self):
        t = self.sat()
        return t * t * (3.0 - 2.0 * t)


class Surface:
    def __init__(self, name, preview, metallic, roughness):
        self.mat = bpy.data.materials.new(name)

        if self.mat.node_tree is None:
            self.mat.use_nodes = True

        self.mat.diffuse_color = rgb(preview)
        self.mat.metallic = metallic
        self.mat.roughness = roughness

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.created = []
        self.depths = {}

        tex = self.node("ShaderNodeTexCoord")
        self.p = tex.outputs["Object"]

        coords = self.node("ShaderNodeVectorMath")
        coords.operation = 'MULTIPLY'
        self.connect(self.p, coords.inputs[0])
        coords.inputs[1].default_value = (1000.0, 1000.0, 1000.0)
        self.mm = coords.outputs[0]

        sep = self.node("ShaderNodeSeparateXYZ")
        self.connect(self.mm, sep.inputs[0])

        self.x = Field(self, sep.outputs[0])
        self.y = Field(self, sep.outputs[1])
        self.z = Field(self, sep.outputs[2])

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_type = 'GEOMETRY'
        attr.attribute_name = "Wear"
        self.wear = Field(self, attr.outputs["Fac"])

        self._normal = None
        self._top = None

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        if label:
            n.label = label
        self.created.append(n)
        self.depths[n.name] = 0
        return n

    def connect(self, source, destination):
        if isinstance(source, Field):
            source = source.socket

        if isinstance(source, str):
            source = rgb(source)

        if isinstance(source, (int, float, tuple, list)):
            destination.default_value = source
        else:
            self.links.new(source, destination)
            a = source.node.name
            b = destination.node.name
            self.depths[b] = max(
                self.depths.get(b, 0),
                self.depths.get(a, 0) + 1
            )

    def math(self, operation, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp

        self.connect(a, n.inputs[0])

        if b is not None:
            self.connect(b, n.inputs[1])

        if c is not None:
            self.connect(c, n.inputs[2])

        return Field(self, n.outputs[0])

    def mix(self, factor, a, b, label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True

        self.connect(factor, n.inputs[0])
        self.connect(a, n.inputs[6])
        self.connect(b, n.inputs[7])

        return n.outputs[2]

    def multiply_color(self, factor, color, tint, label=""):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = 'MULTIPLY'
        n.clamp_factor = True

        self.connect(factor, n.inputs[0])
        self.connect(color, n.inputs[6])
        self.connect(tint, n.inputs[7])

        return n.outputs[2]

    def scaled_vector(self, scale):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        self.connect(self.p, n.inputs[0])
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def noise(self, scale, detail=3.0, roughness=0.63,
              distortion=0.0, label=""):

        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'

        if isinstance(scale, (tuple, list)):
            self.connect(self.scaled_vector(scale), n.inputs["Vector"])
            n.inputs["Scale"].default_value = 1.0
        else:
            self.connect(self.p, n.inputs["Vector"])
            n.inputs["Scale"].default_value = scale

        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        if hasattr(n, "normalize"):
            n.normalize = True

        return Field(self, n.outputs["Fac"])

    def normal(self):
        if self._normal is None:
            geo = self.node("ShaderNodeNewGeometry")
            sep = self.node("ShaderNodeSeparateXYZ")
            self.connect(geo.outputs["Normal"], sep.inputs[0])

            self._normal = (
                Field(self, sep.outputs[0]),
                Field(self, sep.outputs[1]),
                Field(self, sep.outputs[2])
            )

        return self._normal

    def top_coords(self):
        if self._top is None:
            v = self.y * ca + (self.z - deck_z) * sa
            h = (self.z - deck_z) * ca - self.y * sa
            self._top = (self.x, v, h)

        return self._top

    def layout(self):
        rows = {}

        for n in self.created:
            depth = self.depths.get(n.name, 0)
            row = rows.get(depth, 0)

            n.location = (
                depth * 205.0 - 1700.0,
                950.0 - row * 245.0
            )

            rows[depth] = row + 1

            if n.bl_idname == "ShaderNodeMath":
                n.width = 145.0
                n.hide = True

    def finish(self, color, metallic, roughness,
               height=None, strength=0.25, distance=0.00018):

        bsdf = self.node("ShaderNodeBsdfPrincipled")
        out = self.node("ShaderNodeOutputMaterial")

        self.connect(color, bsdf.inputs["Base Color"])
        self.connect(metallic, bsdf.inputs["Metallic"])
        self.connect(roughness, bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump")

            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance

            self.connect(height, bump.inputs["Height"])
            self.connect(bump.outputs["Normal"], bsdf.inputs["Normal"])

        self.connect(bsdf.outputs["BSDF"], out.inputs["Surface"])

        self.layout()

        materials.append(self.mat)
        return len(materials) - 1


def largest(*fields):
    result = fields[0]

    for value in fields[1:]:
        result = result.maximum(value)

    return result


def field_mix(factor, a, b):
    return a + (b - a) * factor


def ellipse(u, v, cx, cy, rx, ry):
    return (
        ((u - cx) / rx).square()
        + ((v - cy) / ry).square()
    )


def rounded_distance(x, y, hx, hy, radius):
    # Signed distance to a rounded rectangle in millimetres.
    qx = abs(x) - (hx - radius)
    qy = abs(y) - (hy - radius)

    outside = (
        qx.maximum(0.0).square()
        + qy.maximum(0.0).square()
    )

    outside = x.s.math("SQRT", outside)

    return outside + qx.maximum(qy).minimum(0.0) - radius


def runoff_fields(s, style, clouds, grain):
    # Gravity-aligned deposits anchored at actual seams and fasteners.
    x, y, z = s.x, s.y, s.z
    nx, ny, nz = s.normal()

    side = abs(nx).ramp(0.42, 0.90)
    front = (-ny).ramp(0.45, 0.92)
    rear = ny.ramp(0.45, 0.92)
    vertical = abs(nz).ramp(0.72, 0.18)

    u = field_mix(side, x, y - cab_y)

    long_noise = s.noise(
        (95.0, 95.0, 3.1), 3.5, 0.64, 0.19,
        "Long salt runoff"
    )

    thread = s.noise(
        (340.0, 340.0, 7.0), 3.0, 0.65, 0.12,
        "Fine mineral trails"
    )

    wandering = s.noise(
        (23.0, 23.0, 10.0), 2.5, 0.61, 0.22
    )

    drift = (wandering - 0.5) * 5.2 + (grain - 0.5) * 0.70
    broken = (clouds * 0.58 + thread * 0.42).ramp(0.27, 0.57)

    salt_tracks = []
    rust_tracks = []

    def trail(dx, down, length, width, gate, strength=1.0):
        # The broad salt deposit borders a narrower oxidized centre.
        phase = down.ramp(0.0, length)
        start = down.ramp(-2.4, 2.0)

        reach = down.ramp(length * 1.14, length * 0.43)
        reach = reach * start * gate * strength

        shift = drift * (0.28 + phase * 0.95)
        spread = 1.0 + phase * 0.90
        d = abs(dx + shift) * spread

        salt_outer = d.ramp(width * 1.75, width * 0.46)
        salt_inner = d.ramp(width * 0.76, width * 0.15)

        salt = (
            salt_outer * (1.0 - salt_inner * 0.76)
            * reach * (0.60 + broken * 0.40)
        )

        rust = (
            d.ramp(width * 0.58, width * 0.12)
            * reach * (0.60 + broken * 0.40)
        )

        salt_tracks.append(salt)
        rust_tracks.append(rust)

    # Runoff hanging beneath the folded drip lip.
    lip_z = deck_z + y * math.tan(angle) - 26.0 / ca
    down = lip_z - z

    lip_reach = (
        down.ramp(-3.0, 5.0)
        * down.ramp(360.0, 64.0)
        * vertical
    )

    salt_curtain = (
        (long_noise * 0.76 + thread * 0.24).ramp(0.505, 0.667)
        * lip_reach * (0.46 + broken * 0.54)
    )

    rust_curtain = (
        (long_noise * 0.55 + thread * 0.45).ramp(0.588, 0.718)
        * lip_reach
    )

    salt_tracks.append(salt_curtain * 0.83)
    rust_tracks.append(rust_curtain * 0.82)

    # Runoff from the four top fasteners and rolled corners.
    trail(
        abs(x) - 93.0, down, 310.0, 5.1,
        (front + rear).sat() * vertical, 0.94
    )

    trail(
        abs(y - cab_y) - 92.0, down, 267.0, 4.7,
        side * vertical, 0.92
    )

    trail(u + 56.0, down, 226.0, 4.6, vertical, 0.76)
    trail(u - 21.0, down, 184.0, 3.8, vertical, 0.68)
    trail(u - 69.0, down, 334.0, 3.6, vertical, 0.75)

    if style in ("body", "cover"):
        # Captive access-cover fasteners.
        right = nx.ramp(0.36, 0.88) * x.ramp(92.0, 102.0)

        for dy, upper_length, lower_length in (
            (-66.0, 265.0, 221.0),
            (66.0, 309.0, 256.0)
        ):
            dx = y - (cab_y + dy)

            trail(dx, 745.0 - z, upper_length, 5.0, right)
            trail(dx, 355.0 - z, lower_length, 5.3, right)

        # Deposits below the lower access-panel seam.
        cover_line = (
            (y - cab_y).__abs__().ramp(91.0, 79.0)
            * right
            * z.ramp(338.0, 330.0)
            * z.ramp(159.0, 312.0)
        )

        salt_tracks.append(
            cover_line * long_noise.ramp(0.49, 0.68) * 0.82
        )

        rust_tracks.append(
            cover_line * thread.ramp(0.57, 0.73) * 0.72
        )

        # Four bolts on the rear hydraulic manifold.
        for sx, length_a, length_b in (
            (-66.0, 163.0, 175.0),
            (66.0, 137.0, 193.0)
        ):
            trail(x - sx, 322.0 - z, length_a, 4.2, rear)
            trail(x - sx, 230.0 - z, length_b, 4.8, rear)

        # Two hydraulic unions and the manifold service nipple.
        trail(x + 37.0, 255.0 - z, 204.0, 6.4, rear, 0.93)
        trail(x - 37.0, 297.0 - z, 221.0, 6.1, rear, 0.93)
        trail(x, 297.0 - z, 148.0, 3.4, rear, 0.76)

        manifold_seam = (
            rear * abs(x).ramp(86.0, 76.0)
            * z.ramp(219.0, 211.0)
            * z.ramp(42.0, 188.0)
        )

        salt_tracks.append(
            manifold_seam * long_noise.ramp(0.48, 0.66) * 0.92
        )

        rust_tracks.append(
            manifold_seam * thread.ramp(0.55, 0.69) * 0.87
        )

    if style == "body":
        # Dark mineral trails below the four deck anchor washers.
        foot = z.ramp(22.0, 16.0)

        trail(
            abs(x) - 109.0, 18.0 - z, 25.0, 7.5,
            foot * (front + rear).sat(), 0.96
        )

        trail(
            abs(y) - 134.0, 18.0 - z, 24.0, 7.4,
            foot * side, 0.90
        )

        # Drainage on the inclined top sheet.
        tx, tv, th = s.top_coords()

        top_gate = (
            th.ramp(-25.0, -7.0)
            * th.ramp(8.0, 2.0)
            * nz.ramp(0.18, 0.75)
        )

        for by in (-117.0, 117.0):
            trail(
                abs(tx) - 100.5, by - tv,
                63.0 if by > 0.0 else 34.0,
                4.4, top_gate, 0.88
            )

        trail(tx, 95.0 - tv, 58.0, 3.0, top_gate, 0.75)
        trail(tx, -95.0 - tv, 43.0, 3.0, top_gate, 0.77)
        trail(tx + 68.0, 83.0 - tv, 72.0, 3.4, top_gate, 0.76)

    salt = largest(*salt_tracks).sat()
    rust = largest(*rust_tracks).sat()

    return salt, rust


def panel_marks(s, clouds, grain, chips):
    # Projected scuffs and shallow impacts on the broad sheet faces.
    x, y, z = s.x, s.y, s.z
    nx, ny, nz = s.normal()

    front = (-ny).ramp(0.54, 0.93) * y.ramp(-93.0, -114.0)
    back = ny.ramp(0.52, 0.92) * y.ramp(65.0, 81.0)
    right = nx.ramp(0.50, 0.92) * x.ramp(89.0, 102.0)
    left = (-nx).ramp(0.50, 0.92) * x.ramp(-89.0, -102.0)
    sides = (right + left).sat()

    panel_height = (
        z.ramp(52.0, 122.0)
        * z.ramp(971.0, 913.0)
    )

    u = field_mix(sides, x, y - cab_y)

    scratch_warp = (
        (s.noise((31.0, 31.0, 26.0), 2.0, 0.61) - 0.5) * 3.4
        + (grain - 0.5) * 0.61
    )

    scratch_breakup = (
        chips * 0.58 + grain * 0.27 + clouds * 0.15
    ).ramp(0.31, 0.53)

    lines = []

    def scratch(cx, cz, half_length, slope, width, gate,
                strength=1.0, bend=0.0):

        du = u - cx
        curve = (du / half_length).square() * bend

        d = abs(
            z - cz - du * slope
            + scratch_warp + curve
        )

        taper = abs(du).ramp(half_length, half_length * 0.73)
        cut = d.ramp(width * 1.65, width * 0.30)

        mask = cut * taper * gate * strength
        lines.append(mask * (0.45 + scratch_breakup * 0.55))

    # Long dragged marks on the front.
    scratch(-9.0, 669.0, 79.0, -0.32, 0.86, front, 1.00, 1.7)
    scratch(-18.0, 664.9, 63.0, -0.315, 0.39, front, 0.86, 1.4)
    scratch(14.0, 588.0, 62.0, 0.43, 0.72, front, 0.95, -2.5)
    scratch(-23.0, 390.0, 64.0, 0.13, 1.12, front, 0.99, 2.0)
    scratch(30.0, 782.0, 53.0, -0.67, 0.55, front, 0.90, 0.9)
    scratch(-5.0, 276.0, 73.0, -0.22, 0.64, front, 0.85, -1.3)
    scratch(11.0, 480.0, 66.0, 0.08, 0.46, front, 0.86, 2.6)

    # Service-cover scratches and marks on the opposite side.
    scratch(-10.0, 603.0, 63.0, -0.56, 0.88, right, 1.0, 1.5)
    scratch(-7.0, 608.0, 58.0, -0.55, 0.46, right, 0.85, 1.7)
    scratch(15.0, 433.0, 49.0, 0.28, 0.93, right, 0.96, -2.0)
    scratch(-4.0, 851.0, 79.0, 0.18, 0.67, right, 0.91, 2.2)
    scratch(-17.0, 525.0, 67.0, 0.38, 0.99, left, 1.0, -1.6)
    scratch(13.0, 533.0, 56.0, 0.39, 0.45, left, 0.82, -1.3)
    scratch(8.0, 301.0, 72.0, -0.44, 0.73, left, 0.94, 2.1)
    scratch(-13.0, 744.0, 70.0, -0.17, 0.70, left, 0.87, 0.6)

    # Rear handling marks.
    scratch(-2.0, 714.0, 76.0, -0.25, 0.71, back, 0.96, 1.2)
    scratch(12.0, 452.0, 64.0, 0.51, 0.65, back, 0.89, -1.7)
    scratch(-16.0, 568.0, 57.0, 0.09, 0.48, back, 0.82, 2.2)

    scratches = largest(*lines) * panel_height

    # Dense, fine abrasion following repeated dragging across the cabinet.
    hairline = s.noise(
        (8.0, 8.0, 1280.0), 2.0, 0.64, 0.065,
        "Hairline handling scratches"
    )

    hair_patch = s.noise(
        (14.0, 14.0, 29.0), 3.7, 0.65, 0.24
    )

    hair = (
        hairline.ramp(0.646, 0.739)
        * hair_patch.ramp(0.492, 0.652)
        * panel_height
        * abs(nz).ramp(0.53, 0.12)
    )

    # Knee and hip contact on the forward face.
    knee_a = ellipse(x, z, -15.0, 478.0, 61.0, 74.0)
    knee_b = ellipse(x, z, 33.0, 442.0, 37.0, 49.0)

    hip_a = ellipse(x, z, 11.0, 856.0, 77.0, 50.0)
    hip_b = ellipse(x, z, -48.0, 816.0, 37.0, 52.0)

    rub_shape = largest(
        knee_a.ramp(1.24, 0.04),
        knee_b.ramp(1.18, 0.07) * 0.87,
        hip_a.ramp(1.25, 0.04),
        hip_b.ramp(1.15, 0.02) * 0.84
    )

    rub_break = s.noise(
        (32.0, 32.0, 55.0), 4.0, 0.72, 0.33,
        "Broken contact patches"
    )

    rub = (
        rub_shape
        + (rub_break - 0.5) * 1.14
        + (chips - 0.5) * 0.65
        + (grain - 0.5) * 0.25
    )

    rub = rub.ramp(0.28, 0.86) * front * rub_shape.ramp(0.02, 0.33)

    # Elongated shallow dents with a slightly raised displaced rim.
    dent_warp = (clouds - 0.5) * 0.24 + (chips - 0.5) * 0.055
    dents = []
    rims = []

    def dent(cx, cz, rx, rz, tilt, gate, amplitude):
        du = u - cx
        dv = z - cz - du * tilt

        d = (du / rx).square() + (dv / rz).square() + dent_warp
        bowl = d.ramp(1.10, 0.0).smooth()

        rim = (
            d.ramp(0.57, 0.93)
            * d.ramp(1.42, 0.98)
        )

        dents.append(bowl * gate * amplitude)
        rims.append(rim * gate * amplitude)

    dent(-25.0, 560.0, 34.0, 19.0, -0.34, front, 1.00)
    dent(47.0, 315.0, 24.0, 15.0, 0.31, front, 0.75)
    dent(9.0, 702.0, 25.0, 15.0, 0.18, right, 0.83)
    dent(-18.0, 393.0, 32.0, 18.0, -0.22, left, 0.91)
    dent(26.0, 635.0, 24.0, 20.0, 0.16, back, 0.66)

    dent_depth = largest(*dents)
    dent_rim = largest(*rims)

    return scratches, hair, rub, dent_depth, dent_rim


def enamel(name, dark, light, style="body"):
    yellow = style == "warning"
    weld = style == "weld"
    broad_panels = style in ("body", "cover")

    s = Surface(name, dark, 0.08, 0.49)

    x, y, z = s.x, s.y, s.z

    broad = s.noise(
        4.8, 5.0, 0.68, 0.34,
        "Uneven weather exposure"
    )

    clouds = s.noise(
        21.0, 4.5, 0.69, 0.25,
        "Chalk bloom and paint islands"
    )

    chips = s.noise(
        122.0, 3.5, 0.72, 0.31,
        "Broken enamel"
    )

    grain = s.noise(610.0, 2.7, 0.68, 0.09)
    pits = s.noise(1480.0, 2.0, 0.66)

    blister = s.noise(
        53.0, 4.0, 0.72, 0.36,
        "Underfilm corrosion"
    )

    edge_patch = s.noise(
        11.7, 3.5, 0.68, 0.41,
        "Intermittent edge abrasion"
    )

    edge_detail = s.noise(76.0, 3.0, 0.70, 0.22)

    chalk_field = (
        broad * 0.49
        + clouds * 0.34
        + blister * 0.17
    )

    fading = chalk_field.ramp(0.315, 0.673)
    paint = s.mix(fading, dark, light, "Faded marine enamel")

    chalk = (
        (broad * 0.43 + clouds * 0.40 + chips * 0.17)
        .ramp(0.505, 0.649)
    )

    chalk = chalk * (0.61 + 0.39 * grain)

    paint = s.mix(
        chalk * (0.38 if yellow else 0.56),
        paint,
        "e9c96a" if yellow else "819687",
        "Chalky sun-bleached patches"
    )

    # Patchy, dirtier islands remain between faded paint.
    retained = (
        (clouds * 0.46 + broad * 0.54).ramp(0.426, 0.292)
        * 0.42
    )

    paint = s.mix(
        retained, paint,
        "70501b" if yellow else "122d25"
    )

    salt, runoff_rust = runoff_fields(s, style, clouds, grain)

    base_zone = (
        z + (clouds - 0.5) * 61.0
        + (blister - 0.5) * 38.0
    ).ramp(221.0, 18.0)

    splash = s.noise(
        (48.0, 48.0, 22.0), 4.0, 0.71, 0.38,
        "Deck splash grime"
    )

    wet = (
        base_zone
        * (0.61 + splash.ramp(0.25, 0.67) * 0.39)
    )

    foot_rust = (
        z.ramp(101.0, 16.0)
        * (0.38 + blister.ramp(0.35, 0.65) * 0.62)
    )

    if broad_panels:
        scratches, hair, rub, dents, dent_rim = panel_marks(
            s, clouds, grain, chips
        )
    else:
        scratches = s.wear * 0.0
        hair = scratches
        rub = scratches
        dents = scratches
        dent_rim = scratches

    # Strength of abrasion varies over long stretches of every formed edge.
    edge_activity = (
        edge_patch * 0.67 + edge_detail * 0.33
    ).ramp(0.348, 0.634)

    edge_activity = edge_activity.smooth()

    edge = s.wear * (
        0.027
        + edge_activity * (0.435 if yellow else 0.405)
        + (edge_detail - 0.5) * 0.105
    )

    # Isolated chips and larger patches in the middle of flat panels.
    flake = (
        chips * 0.52
        + grain * 0.25
        + blister * 0.23
    )

    flake_cluster = (
        blister * 0.59 + clouds * 0.41
    ).ramp(0.482, 0.653)

    damage = (
        flake
        + edge
        + flake_cluster * 0.078
        + foot_rust * 0.083
        + runoff_rust * 0.050
        + dent_rim * 0.063
    )

    if broad_panels:
        # Long scratches reveal a thin primer boundary and a deeper core.
        scratch_damage = (
            0.494
            + scratches * 0.302
            + (chips - 0.5) * 0.105
            + (grain - 0.5) * 0.065
        )

        rub_damage = (
            0.500 + rub * 0.289
            + (blister - 0.5) * 0.128
            + (grain - 0.5) * 0.074
        )

        damage = largest(
            damage,
            scratch_damage,
            rub_damage,
            0.487 + hair * 0.237
        )

    if weld:
        damage = damage + 0.058 + foot_rust * 0.085

    primer_mask = damage.ramp(0.660, 0.685)
    exposed = damage.ramp(0.706, 0.731)

    primer = s.mix(
        (clouds * 0.65 + grain * 0.35).ramp(0.25, 0.73),
        "505958",
        "a3a49a",
        "Exposed grey primer"
    )

    paint = s.mix(primer_mask, paint, primer)

    oxidation = (
        clouds * 0.51
        + blister * 0.30
        + chips * 0.19
    ).ramp(0.311, 0.670)

    rust = s.mix(
        oxidation,
        "351f16",
        "a45327",
        "Pitted brown corrosion"
    )

    rust = s.mix(
        pits.ramp(0.57, 0.76) * 0.40,
        rust,
        "be7140"
    )

    steel = s.mix(
        grain.ramp(0.24, 0.76),
        "596460",
        "b8c0b9",
        "Rubbed bare steel"
    )

    polish = (
        s.wear * 0.47
        + edge_activity * 0.26
        + broad * 0.40
        + rub * 0.87
        + hair * 0.15
        - base_zone * 0.38
        - runoff_rust * 0.31
        - scratches * 0.12
    ).ramp(0.407, 0.877)

    if weld:
        polish = polish * 0.36

    bare = s.mix(polish, rust, steel)
    color = s.mix(exposed, paint, bare)

    # Thin brown trails beneath fasteners, with brighter salt on the margins.
    rust_color = s.mix(
        blister.ramp(0.28, 0.72),
        "4b2918",
        "9d542e"
    )

    color = s.mix(
        runoff_rust * (0.68 + 0.20 * chips),
        color,
        rust_color,
        "Rust carried down from joints"
    )

    salt_color = s.mix(
        grain.ramp(0.20, 0.81),
        "a4aa99",
        "e2e1ce"
    )

    crystalline = (
        salt
        * (0.78 + pits.ramp(0.34, 0.69) * 0.22)
        * (1.0 - runoff_rust * 0.36)
    )

    color = s.mix(
        crystalline * 0.81,
        color,
        salt_color,
        "Dried Atlantic salt"
    )

    # Oxidized weld toes and the tide line above the foot plate.
    weld_oxide = (
        foot_rust
        * (blister * 0.64 + chips * 0.36).ramp(0.405, 0.623)
        * (0.91 if weld else 0.60)
    )

    color = s.mix(
        weld_oxide,
        color,
        rust,
        "Corrosion in lower welds"
    )

    deck_dirt = (
        base_zone
        * (splash * 0.61 + clouds * 0.39).ramp(0.33, 0.63)
    )

    color = s.multiply_color(
        wet * 0.77, color, "536257",
        "Water-darkened lower enamel"
    )

    color = s.mix(
        deck_dirt * 0.48,
        color,
        "20251c",
        "Wet harbour grime"
    )

    # Anchor washer staining and oil around the lever guide.
    grease = s.wear * 0.0
    anchor_oxide = grease

    if style == "body":
        tx, tv, th = s.top_coords()
        nx, ny, nz = s.normal()

        top_gate = (
            th.ramp(-14.0, -3.0)
            * th.ramp(5.0, 0.8)
            * nz.ramp(0.30, 0.84)
        )

        slot_distance = rounded_distance(
            tx, tv, 25.8, 103.8, 9.8
        )

        oil_cloud = s.noise(
            (45.0, 42.0, 29.0), 4.0, 0.73, 0.41,
            "Oil smears around open lever slot"
        )

        greasy_edge = (
            slot_distance
            + (oil_cloud - 0.5) * 29.0
            + (chips - 0.5) * 7.0
        ).ramp(23.0, 0.2)

        smudge_a = ellipse(tx, tv, -31.0, -32.0, 23.0, 47.0)
        smudge_b = ellipse(tx, tv, 30.0, 61.0, 19.0, 36.0)

        smudges = largest(
            smudge_a.ramp(1.30, 0.12),
            smudge_b.ramp(1.22, 0.11)
        )

        grease = largest(
            greasy_edge * 0.94,
            smudges * oil_cloud.ramp(0.31, 0.62) * 0.83
        ) * top_gate

        oil = s.mix(oil_cloud, "0c100d", "34362a")
        color = s.mix(grease * 0.90, color, oil, "Hydraulic grease")

        # Oxide rings on the top plate below each fixing washer.
        top_anchor = (
            ((abs(tx) - 100.5) / 13.0).square()
            + ((abs(tv) - 117.0) / 13.0).square()
        )

        top_ring = (
            top_anchor.ramp(2.19, 0.52)
            * top_gate * blister.ramp(0.25, 0.63)
        )

        lower_anchor = (
            ((abs(x) - 109.0) / 18.2).square()
            + ((abs(y) - 134.0) / 18.2).square()
        )

        lower_ring = (
            lower_anchor.ramp(2.00, 0.67)
            * z.ramp(23.0, 18.2)
            * nz.ramp(0.36, 0.89)
            * (0.45 + blister * 0.55)
        )

        anchor_oxide = largest(top_ring, lower_ring)

        color = s.mix(
            anchor_oxide * 0.86, color, rust,
            "Oxide deposits below bolt washers"
        )

    if style == "cover":
        nx, ny, nz = s.normal()

        cover_fasteners = (
            ((abs(y - cab_y) - 66.0) / 10.5).square()
            + ((abs(z - 550.0) - 195.0) / 10.5).square()
        )

        rear_fasteners = (
            ((abs(x) - 66.0) / 9.8).square()
            + ((abs(z - 276.0) - 46.0) / 9.8).square()
        )

        screw_halo = largest(
            cover_fasteners.ramp(2.22, 0.45)
            * nx.ramp(0.39, 0.85),

            rear_fasteners.ramp(2.00, 0.39)
            * ny.ramp(0.39, 0.85)
        )

        anchor_oxide = screw_halo * (
            0.49 + blister.ramp(0.29, 0.63) * 0.51
        )

        color = s.mix(anchor_oxide * 0.83, color, rust)

    if yellow:
        # Accumulated dirty water along the lower edge of the safety band.
        lip_dirt = (
            (s.noise((116.0, 116.0, 24.0), 3.0, 0.68) - 0.35)
            .ramp(0.02, 0.32)
        )

        color = s.mix(
            lip_dirt * 0.19, color, "523b1c"
        )

    metal = (
        0.025
        + exposed * (0.065 + polish * 0.875)
    )

    covering = largest(
        crystalline * 0.89,
        runoff_rust * 0.84,
        deck_dirt * 0.56,
        grease,
        anchor_oxide,
        weld_oxide
    )

    metal = metal * (1.0 - covering * 0.95)

    rough = (
        0.354
        + grain * 0.196
        + chalk * 0.133
        + primer_mask * 0.069
        + crystalline * 0.115
        + runoff_rust * 0.092
        + weld_oxide * 0.068
        - exposed * polish * 0.267
        - wet * 0.258
        - grease * 0.307
        - rub * 0.055
    )

    rough = rough.maximum(0.135).minimum(0.89)

    # Bump is scaled in metres. The bowls carry most of the amplitude.
    # Fine paint texture and chips remain shallow at one metre viewing range.
    height = (
        grain * 0.022
        + pits * 0.014
        + chips * 0.017
        + blister * 0.014
        - primer_mask * 0.055
        - exposed * 0.048
        - scratches * 0.034
        - hair * 0.008
        + crystalline * 0.018
        + weld_oxide * 0.034
        + grease * 0.016
        - dents * 0.94
        + dent_rim * 0.109
    )

    if weld:
        seam = (
            (x + y + z * 0.82) * 1.93
            + clouds * 4.6
        )

        ripple = s.math("SINE", seam).mad(0.5, 0.5)

        height = height + ripple * 0.29

        color = s.mix(
            ripple * 0.080,
            color,
            "a8a185",
            "Weld bead ripple"
        )

    return s.finish(
        color, metal, rough, height,
        0.75 if broad_panels else 0.63,
        0.00245 if broad_panels else 0.00165
    )


def metal_surface(name, dark, light, base_rough,
                  oxidation=0.22, bright=False, greased=False):

    s = Surface(name, light, 0.90, base_rough)

    broad = s.noise(22.0, 4.0, 0.68, 0.15)
    patina = s.noise(185.0, 3.5, 0.72, 0.18)
    fine = s.noise(1250.0, 2.0, 0.62)

    brushing = s.noise(
        (95.0, 130.0, 1850.0), 3.0, 0.58, 0.12,
        "Machining and polishing grain"
    )

    shade = (broad * 0.45 + patina * 0.55).ramp(0.24, 0.77)
    color = s.mix(shade, dark, light)

    wet = (
        s.z + (broad - 0.5) * 53.0
    ).ramp(214.0, 17.0)

    oxide_field = (
        patina * 0.64
        + broad * 0.36
        + wet * 0.083
        - s.wear * 0.055
    )

    oxide = oxide_field.ramp(0.498, 0.695) * oxidation

    rust = s.mix(fine, "392418", "9c552d")
    color = s.mix(oxide, color, rust)

    color = s.mix(
        s.wear * (0.22 if bright else 0.15),
        color,
        "d9ded8"
    )

    # Grease lodged in shoulder transitions and around the guide.
    cavity = (
        (1.0 - s.wear)
        * (broad * 0.63 + patina * 0.37).ramp(0.38, 0.64)
    )

    grease = cavity * (0.52 if greased else 0.22)

    tx, tv, th = s.top_coords()

    guide = (
        abs(tx).ramp(30.0, 24.5)
        * abs(tv).ramp(109.0, 103.0)
        * th.ramp(-10.0, 0.0)
        * th.ramp(10.0, 5.2)
    )

    inner_distance = rounded_distance(tx, tv, 13.4, 84.8, 5.6)

    guide_oil = (
        (inner_distance + (patina - 0.5) * 9.0).ramp(11.0, 0.4)
        * guide * (0.37 + broad * 0.58)
    )

    grease = grease.maximum(guide_oil)

    color = s.mix(
        grease, color, "171d17",
        "Grease held in machined recesses"
    )

    salt = (
        (patina * 0.7 + fine * 0.3).ramp(0.626, 0.735)
        * (1.0 - s.wear) * 0.41
    )

    color = s.mix(salt, color, "bec2b4")
    color = s.multiply_color(wet * 0.35, color, "778578")

    metal = (
        0.965
        - oxide * 0.86
        - grease * 0.79
        - salt * 0.69
    ).sat()

    rough = (
        base_rough - 0.08
        + brushing * 0.16
        + oxide * 0.36
        + salt * 0.17
        - wet * 0.072
        - s.wear * 0.048
        - grease * 0.088
    ).maximum(0.115).minimum(0.83)

    height = (
        fine * 0.50
        + brushing * 0.30
        - oxide * 0.33
        + salt * 0.20
    )

    return s.finish(
        color, metal, rough, height, 0.24, 0.000125
    )


def rubber_surface(name, dark, light, roughness, hose=False):
    s = Surface(name, dark, 0.0, roughness)

    grime = s.noise(38.0, 4.0, 0.70, 0.20)
    grain = s.noise(1150.0, 3.0, 0.66)

    shade = grime * 0.67 + grain * 0.33

    color = s.mix(
        shade.ramp(0.20, 0.80), dark, light
    )

    wet = s.z.ramp(310.0, 25.0)

    dirt = (
        grime.ramp(0.505, 0.68)
        * (0.26 + wet * 0.32)
    )

    color = s.mix(dirt, color, "34362b")

    rough = (
        roughness - 0.09
        + grain * 0.185
        - wet * 0.17
    ).maximum(0.16).minimum(0.86)

    height = grain

    if hose:
        along = (
            s.z * 2.55
            + s.x * 0.82
            + grime * 1.3
        )

        cloth = s.math("SINE", along)

        height = grain * 0.70 + cloth * 0.085

        color = s.mix(
            s.wear * 0.18, color, "77796c"
        )

        salt = (
            s.noise((280.0, 280.0, 11.0), 3.0, 0.66)
            .ramp(0.61, 0.75)
            * grime.ramp(0.42, 0.64)
        )

        color = s.mix(salt * 0.28, color, "92968a")

    color = s.multiply_color(wet * 0.42, color, "758478")

    return s.finish(
        color, 0.0, rough, height, 0.27, 0.000145
    )


def stop_material():
    s = Surface(
        "Stop | faded red thermoset",
        "ae3226", 0.0, 0.42
    )

    broad = s.noise(
        38.0, 4.0, 0.66, 0.22,
        "Uneven UV bleaching"
    )

    scuff = s.noise(272.0, 4.0, 0.71, 0.17)
    fine = s.noise(1350.0, 2.0, 0.60)

    tx, tv, th = s.top_coords()

    dx = tx - stop_x
    dy = tv - stop_y

    radius = s.math("SQRT", dx.square() + dy.square())

    shade = (
        broad * 0.68 + scuff * 0.32
    ).ramp(0.24, 0.74)

    color = s.mix(shade, "7d211b", "c84a37")

    sun = (
        th.ramp(53.0, 75.0)
        * (broad * 0.69 + scuff * 0.31).ramp(0.32, 0.68)
    )

    color = s.mix(
        sun * 0.60, color, "de7760",
        "Sun-faded red cap"
    )

    wear = (
        scuff
        + s.wear * 0.191
        + sun * 0.038
    ).ramp(0.664, 0.825)

    cap_grain = s.noise(
        (95.0, 1240.0, 123.0), 2.0, 0.64, 0.12
    )

    cap_scuffs = (
        cap_grain.ramp(0.612, 0.741)
        * broad.ramp(0.394, 0.582)
        * th.ramp(63.0, 74.0)
    )

    drag = (
        abs(dy + dx * 0.41 + (scuff - 0.5) * 1.1)
        .ramp(0.78, 0.10)
        * abs(dx).ramp(24.0, 15.0)
        * th.ramp(66.0, 74.0)
    )

    wear = largest(wear, cap_scuffs * 0.80, drag * 0.93)

    color = s.mix(
        wear * 0.65, color, "e69479",
        "Handling scuffs"
    )

    # A dirty rolled rim and a darker undercut above the bellows.
    rim = (
        radius.ramp(25.5, 30.8)
        * th.ramp(72.0, 63.5)
    )

    rim_line = (
        abs(th - 53.6 + (broad - 0.5) * 2.2)
        .ramp(4.6, 0.55)
        * radius.ramp(24.0, 30.6)
    )

    underside = th.ramp(52.0, 43.0)

    grime = largest(
        rim * (0.27 + scuff * 0.38),
        rim_line * 0.84,
        underside * 0.70
    )

    grime = (
        grime
        * (0.68 + broad.ramp(0.28, 0.66) * 0.32)
    ).sat()

    color = s.mix(
        grime, color, "34251e",
        "Grime around mushroom rim"
    )

    rough = (
        0.285
        + fine * 0.155
        + sun * 0.103
        + wear * 0.135
        + grime * 0.096
    ).minimum(0.79)

    height = (
        fine * 0.37
        - wear * 0.27
        - drag * 0.22
        + grime * 0.15
    )

    return s.finish(
        color, 0.0, rough, height, 0.30, 0.000155
    )


GREEN = enamel(
    "Enamel | weathered Atlantic green",
    "18382e", "486957", "body"
)

COVER = enamel(
    "Enamel | faded service panels",
    "214438", "577361", "cover"
)

YELLOW = enamel(
    "Enamel | worn safety ochre",
    "ad6a12", "edba41", "warning"
)

WELD = enamel(
    "Enamel | corroded welded fillets",
    "203d31", "536953", "weld"
)

STEEL = metal_surface(
    "Steel | galvanized fasteners",
    "59615e", "aeb4ad", 0.34, 0.50
)

BRIGHT = metal_surface(
    "Steel | rubbed stainless",
    "838c8b", "d1d6ce", 0.235, 0.13, True
)

DARKSTEEL = metal_surface(
    "Steel | phosphate and grease",
    "202726", "505955", 0.43, 0.49,
    greased=True
)

FITTING = metal_surface(
    "Steel | hydraulic zinc plating",
    "686b5e", "b7b49b", 0.30, 0.36
)

RUBBER = rubber_surface(
    "Rubber | aged sealing compound",
    "090d0c", "282f2b", 0.60
)

HOSE = rubber_surface(
    "Rubber | reinforced hydraulic hose",
    "101514", "373d37", 0.51, True
)

RECESS = rubber_surface(
    "Recess | oil-darkened interior",
    "050706", "131917", 0.69
)

RED = stop_material()


# ---------------------------------------------------------------------------
# Geometry utilities
# ---------------------------------------------------------------------------

def frame(origin=O, u=X, v=Y, w=Z):
    return (Vector(origin), Vector(u), Vector(v), Vector(w))


WORLD = frame()

TOP = frame(
    (0.0, 0.0, deck_z),
    X,
    (0.0, ca, sa),
    (0.0, -sa, ca)
)


def point(f, x=0.0, y=0.0, z=0.0):
    return f[0] + f[1] * x + f[2] * y + f[3] * z


def offset(f, x=0.0, y=0.0, z=0.0):
    return (point(f, x, y, z), f[1], f[2], f[3])


def spin_frame(f, angle):
    c = math.cos(angle)
    s = math.sin(angle)

    return (
        f[0],
        f[1] * c + f[2] * s,
        -f[1] * s + f[2] * c,
        f[3]
    )


def axis_frame(origin, direction):
    w = Vector(direction).normalized()
    guide = Z if abs(w.dot(Z)) < 0.94 else X

    u = guide.cross(w).normalized()
    v = w.cross(u).normalized()

    return frame(origin, u, v, w)


def vertex(p, wear=0.0):
    verts.append((
        float(p[0]) * 0.001,
        float(p[1]) * 0.001,
        float(p[2]) * 0.001
    ))

    abrasion.append(max(0.0, min(1.0, float(wear))))
    return len(verts) - 1


def face(indices, material, smooth=False):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)


def bridge(a, b, material, smooth=True):
    assert len(a) == len(b)
    n = len(a)

    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), material, smooth)


def band_material(material, index):
    if isinstance(material, (list, tuple)):
        return material[min(index, len(material) - 1)]

    return material


def close_loft(rings, material, smooth=True, cyclic=False,
               cap_material=None, flat_bands=()):

    count = len(rings) if cyclic else len(rings) - 1

    for i in range(count):
        bridge(
            rings[i],
            rings[(i + 1) % len(rings)],
            band_material(material, i),
            smooth and i not in flat_bands
        )

    if not cyclic:
        m0 = (
            band_material(material, 0)
            if cap_material is None else cap_material
        )

        m1 = (
            band_material(material, count - 1)
            if cap_material is None else cap_material
        )

        face(reversed(rings[0]), m0, False)
        face(rings[-1], m1, False)


def rounded_rectangle(hx, hy, radius, segments=3):
    radius = min(radius, hx * 0.999, hy * 0.999)
    result = []

    for quadrant in range(4):
        a = quadrant * PI * 0.5

        cx = (hx - radius) * (
            1 if quadrant in (0, 3) else -1
        )

        cy = (hy - radius) * (
            1 if quadrant in (0, 1) else -1
        )

        for j in range(segments + 1):
            t = a + PI * 0.5 * j / segments

            result.append((
                cx + radius * math.cos(t),
                cy + radius * math.sin(t)
            ))

    return result


def rect_loft(f, profile, material, segments=3, cyclic=False,
              smooth=True, cap_material=None):

    rings = []

    for hx, hy, r, z, wear in profile:
        ring = [
            vertex(point(f, x, y, z), wear)
            for x, y in rounded_rectangle(hx, hy, r, segments)
        ]
        rings.append(ring)

    flat = []
    count = len(profile) if cyclic else len(profile) - 1

    for i in range(count):
        z0 = profile[i][3]
        z1 = profile[(i + 1) % len(profile)][3]

        if abs(z0 - z1) < 1e-8:
            flat.append(i)

    close_loft(
        rings, material, smooth, cyclic,
        cap_material, flat
    )

    return rings


def box(f, hx, hy, z0, z1, radius, bevel, material,
        segments=2, wear=0.6):

    b = min(bevel, (z1 - z0) * 0.43, radius * 0.80)

    if b > 0.001:
        profile = [
            (hx - b, hy - b, radius - b, z0, 0.15),
            (hx, hy, radius, z0 + b, wear * 0.72),
            (hx, hy, radius, z1 - b, wear),
            (hx - b, hy - b, radius - b, z1, 0.10)
        ]
    else:
        profile = [
            (hx, hy, radius, z0, 0.08),
            (hx, hy, radius, z1, wear)
        ]

    return rect_loft(f, profile, material, segments)


def lathe(f, profile, material, sides=16, phase=0.0,
          cyclic=False, smooth=True, cap_material=None):

    rings = []

    for row in profile:
        r, z = row[0], row[1]
        wear = row[2] if len(row) > 2 else 0.10

        ring = []

        for j in range(sides):
            a = phase + TAU * j / sides

            ring.append(vertex(
                point(f, r * math.cos(a), r * math.sin(a), z),
                wear
            ))

        rings.append(ring)

    flat = []
    count = len(profile) if cyclic else len(profile) - 1

    for i in range(count):
        z0 = profile[i][1]
        z1 = profile[(i + 1) % len(profile)][1]

        if abs(z0 - z1) < 1e-8:
            flat.append(i)

    close_loft(
        rings, material, smooth, cyclic,
        cap_material, flat
    )

    return rings


def cylinder(f, radius, z0, z1, material, sides=12,
             bevel=0.0, wear=0.3, smooth=True, phase=0.0):

    b = min(bevel, 0.45 * (z1 - z0), radius * 0.4)

    if b > 0.001:
        profile = [
            (radius - b, z0, 0.08),
            (radius, z0 + b, wear * 0.65),
            (radius, z1 - b, wear),
            (radius - b, z1, 0.12)
        ]
    else:
        profile = [
            (radius, z0, 0.12),
            (radius, z1, wear)
        ]

    return lathe(
        f, profile, material, sides, phase,
        smooth=smooth
    )


def tube_between(a, b, radius, material, sides=8,
                 bevel=0.0, wear=0.35):

    a = Vector(a)
    b = Vector(b)

    return cylinder(
        axis_frame(a, b - a),
        radius, 0.0, (b - a).length,
        material, sides, bevel, wear
    )


def sweep(path, radii, material, sides=10, wear=0.12):
    path = [Vector(p) for p in path]

    rings = []
    last_u = None

    for i, p in enumerate(path):
        if i == 0:
            tangent = (path[1] - p).normalized()

        elif i == len(path) - 1:
            tangent = (p - path[i - 1]).normalized()

        else:
            tangent = (
                (p - path[i - 1]).normalized()
                + (path[i + 1] - p).normalized()
            ).normalized()

        if last_u is None:
            guide = X if abs(tangent.dot(X)) < 0.88 else Y

            u = (
                guide - tangent * tangent.dot(guide)
            ).normalized()
        else:
            u = (
                last_u - tangent * last_u.dot(tangent)
            ).normalized()

        v = tangent.cross(u).normalized()
        last_u = u

        r = radii[i] if isinstance(radii, (tuple, list)) else radii

        ring = []

        for j in range(sides):
            a = TAU * j / sides

            ring.append(vertex(
                p + (u * math.cos(a) + v * math.sin(a)) * r,
                wear
            ))

        rings.append(ring)

    close_loft(rings, material, True)


def hex_head(f, radius, z0, z1, material=STEEL, phase=None):
    if phase is None:
        phase = random.uniform(0.0, PI / 3.0)

    b = min(radius * 0.145, (z1 - z0) * 0.21)

    lathe(f, [
        (radius * 0.91, z0, 0.28),
        (radius, z0 + b, 0.60),
        (radius, z1 - b, 0.76),
        (radius * 0.85, z1, 0.32)
    ], material, 6, phase, smooth=False)


def washer(f, radius, z0, z1, material=STEEL, sides=10):
    lathe(f, [
        (radius, z0, 0.22),
        (radius * 0.985, z1, 0.53)
    ], material, sides)


def bolt(f, radius=9.0, washer_radius=None, stud=False,
         material=STEEL, phase=None):

    wr = (
        washer_radius
        if washer_radius is not None
        else radius * 1.37
    )

    h = radius * 0.20

    washer(
        f, wr, -0.24, h,
        DARKSTEEL if stud else material,
        12 if stud else 10
    )

    hex_head(
        f, radius, h - 0.12,
        h + radius * 0.69,
        material, phase
    )

    if stud:
        z = h + radius * 0.69

        lathe(f, [
            (radius * 0.54, z - 0.2, 0.20),
            (radius * 0.54, z + radius * 0.20, 0.59),
            (radius * 0.45, z + radius * 0.28, 0.25)
        ], STEEL, 8)


def slotted_screw(f, radius=5.5, with_washer=True,
                   half_count=6):

    f = spin_frame(f, random.uniform(-1.45, 1.45))
    base = 0.0

    if with_washer:
        washer(
            f, radius * 1.31,
            -0.18, radius * 0.18,
            STEEL, 10
        )

        base = radius * 0.14

    z0 = base - 0.15
    z1 = base + radius * 0.29
    z2 = base + radius * 0.50
    z3 = base + radius * 0.61

    gap = radius * 0.118

    def half_coords(r, upper):
        alpha = math.asin(gap / r)
        result = []

        for k in range(half_count):
            a = alpha + (PI - 2.0 * alpha) * k / (half_count - 1)

            if not upper:
                a += PI

            result.append((r * math.cos(a), r * math.sin(a)))

        return result

    outline = (
        half_coords(radius, True)
        + half_coords(radius, False)
    )

    bottom = [
        vertex(point(f, x, y, z0), 0.12)
        for x, y in outline
    ]

    rim = [
        vertex(point(f, x, y, z1), 0.28)
        for x, y in outline
    ]

    bridge(bottom, rim, STEEL, True)
    face(reversed(bottom), STEEL)

    face(
        (rim[0], rim[half_count - 1], rim[half_count], rim[-1]),
        DARKSTEEL
    )

    for side_index in range(2):
        upper = side_index == 0

        lo = rim[
            side_index * half_count:
            (side_index + 1) * half_count
        ]

        mid = [
            vertex(point(f, x, y, z2), 0.72)
            for x, y in half_coords(radius * 0.94, upper)
        ]

        top = [
            vertex(point(f, x, y, z3), 0.35)
            for x, y in half_coords(radius * 0.78, upper)
        ]

        for lower, higher in ((lo, mid), (mid, top)):
            for i in range(half_count):
                j = (i + 1) % half_count

                face(
                    (lower[i], lower[j], higher[j], higher[i]),
                    DARKSTEEL if j == 0 else STEEL,
                    j != 0
                )

        face(top, STEEL)


def torus(f, major_radius, minor_radius, z, material,
          major_segments=32, minor_segments=8):

    profile = []

    for i in range(minor_segments):
        a = TAU * i / minor_segments

        profile.append((
            major_radius + minor_radius * math.cos(a),
            z + minor_radius * math.sin(a),
            0.55 + 0.36 * max(0.0, math.sin(a))
        ))

    lathe(
        f, profile, material,
        major_segments, cyclic=True
    )


def grease_nipple(f, size=1.0):
    hex_head(
        f, 6.1 * size,
        -0.3 * size, 4.4 * size,
        FITTING
    )

    profile = [
        (3.75, 4.0, 0.25),
        (3.65, 6.0, 0.44),
        (2.75, 7.6, 0.34),
        (2.75, 9.0, 0.38),
        (4.05, 10.3, 0.72),
        (3.85, 12.0, 0.78),
        (2.25, 13.8, 0.44)
    ]

    lathe(
        f,
        [(r * size, z * size, w) for r, z, w in profile],
        FITTING, 8
    )

    cylinder(
        f, 1.3 * size,
        13.65 * size, 14.15 * size,
        DARKSTEEL, 8
    )


# ---------------------------------------------------------------------------
# Base flange and four deck anchors
# ---------------------------------------------------------------------------

rect_loft(WORLD, [
    (133.0, 158.0, 10.0, 0.0, 0.40),
    (135.0, 160.0, 12.0, 2.0, 0.95),
    (135.0, 160.0, 12.0, 15.4, 0.86),
    (133.0, 158.0, 10.0, 17.5, 0.96),
    (124.0, 149.0, 8.0, 18.0, 0.12)
], GREEN, 3)

for sx in (-1, 1):
    for sy in (-1, 1):
        bolt(
            offset(WORLD, sx * 109.0, sy * 134.0, 18.0),
            11.7, 16.2, True, STEEL
        )


# ---------------------------------------------------------------------------
# Folded cabinet with pressed front stiffening channels
# ---------------------------------------------------------------------------

def deck_height(y, normal_offset=0.0):
    return (
        deck_z
        + y * math.tan(angle)
        + normal_offset / ca
    )


def cabinet_outline(depth_factor):
    pts = []

    hw = cab_hx
    hd = cab_hy
    r = cab_r

    def add(x, y, wear):
        pts.append((x, cab_y + y, wear))

    def corner(cx, cy, a0):
        for j in range(4):
            a = a0 + (PI * 0.5) * j / 3.0

            add(
                cx + r * math.cos(a),
                cy + r * math.sin(a),
                0.58 + 0.18 * math.sin(PI * j / 3.0)
            )

    corner(hw - r, hd - r, 0.0)

    add(hw - r - 10.0, hd, 0.06)
    add(-hw + r + 10.0, hd, 0.07)

    corner(-hw + r, hd - r, PI * 0.5)

    add(-hw, hd - r - 11.0, 0.08)
    add(-hw, -hd + r + 11.0, 0.07)

    corner(-hw + r, -hd + r, PI)

    add(-hw + r + 10.0, -hd, 0.06)

    for center in (-52.0, 52.0):
        for dx, dz, wear in [
            (-19.0, 0.0, 0.03),
            (-15.5, 0.3, 0.24),
            (-12.5, 2.7, 0.35),
            (-9.0, 4.3, 0.07),
            (9.0, 4.3, 0.06),
            (12.5, 2.7, 0.31),
            (15.5, 0.3, 0.22),
            (19.0, 0.0, 0.03)
        ]:
            add(
                center + dx,
                -hd + dz * depth_factor,
                wear * depth_factor + 0.015
            )

    add(hw - r - 10.0, -hd, 0.06)

    corner(hw - r, -hd + r, 1.5 * PI)

    add(hw, -hd + r + 11.0, 0.09)
    add(hw, hd - r - 11.0, 0.08)

    return pts


cabinet_sections = [
    (16.3, 0.0, 0.38),
    (26.0, 0.0, 0.35),
    (46.0, 0.0, 0.04),
    (147.0, 0.0, 0.00),
    (152.0, 0.18, 0.00),
    (158.0, 0.76, 0.00),
    (165.0, 1.0, 0.00),
    (836.0, 1.0, 0.00),
    (843.0, 0.76, 0.00),
    (849.0, 0.18, 0.00),
    (854.0, 0.0, 0.00),
    (912.0, 0.0, 0.03),
    (None, 0.0, 0.17)
]

cab_rings = []

for z, depth, extra_wear in cabinet_sections:
    ring = []

    for x, y, wear in cabinet_outline(depth):
        height = (
            z if z is not None
            else deck_height(y, -26.0)
        )

        ring.append(vertex(
            (x, y, height),
            wear + extra_wear
        ))

    cab_rings.append(ring)

close_loft(cab_rings, GREEN, True)


# Continuous convex weld toe around the cabinet foot.

cab_base = offset(WORLD, 0, cab_y, 0)

rect_loft(cab_base, [
    (109.8, 108.8, 14.5, 17.5, 0.27),
    (109.4, 108.4, 14.0, 19.2, 0.47),
    (107.0, 106.0, 12.0, 22.5, 0.58),
    (103.9, 102.9, 9.8, 24.8, 0.43),
    (102.4, 101.4, 8.0, 25.6, 0.18)
], WELD, 3)


# ---------------------------------------------------------------------------
# Welded base gussets
# ---------------------------------------------------------------------------

def gusset(x, front):
    sign = -1.0 if front else 1.0
    y0 = front_y if front else back_y

    length = 28.0 if front else 38.0
    h = 86.0 if front else 75.0

    outline = [
        (-1.2, 17.4),
        (length, 17.4),
        (length, 24.2),
        (5.2, h),
        (-1.2, h)
    ]

    rings = []

    for dx, shrink, wear in [
        (-4.7, 0.8, 0.56),
        (-3.8, 0.0, 0.71),
        (3.8, 0.0, 0.74),
        (4.7, 0.8, 0.48)
    ]:
        ring = []

        for d, z in outline:
            d2 = d + (length * 0.38 - d) * shrink / length
            z2 = z + (38.0 - z) * shrink / h

            ring.append(vertex(
                (x + dx, y0 + sign * d2, z2),
                wear
            ))

        if front:
            ring.reverse()

        rings.append(ring)

    close_loft(rings, GREEN, False)

    for dx in (-4.7, 4.7):
        tube_between(
            (x + dx, y0, 20.0),
            (x + dx, y0, h - 3.0),
            2.15, WELD, 6
        )

        tube_between(
            (x + dx, y0 + sign * 2.0, 19.0),
            (x + dx, y0 + sign * (length - 2.0), 19.0),
            2.1, WELD, 6
        )


for side_x in (-67.0, 67.0):
    gusset(side_x, True)
    gusset(side_x, False)


# ---------------------------------------------------------------------------
# Side access cover with four captive slotted screws
# ---------------------------------------------------------------------------

SIDE = frame((cab_hx, cab_y, 550.0), Y, Z, X)

box(
    SIDE,
    87.5, 218.0,
    -0.45, 2.3,
    13.0, 0.0,
    RUBBER, 2, 0.15
)

rect_loft(SIDE, [
    (85.2, 215.8, 11.0, 1.8, 0.24),
    (86.0, 216.6, 11.8, 2.8, 0.77),
    (86.0, 216.6, 11.8, 6.9, 0.84),
    (84.7, 215.3, 10.5, 8.3, 0.78),
    (79.0, 209.6, 9.5, 8.8, 0.13),
    (72.5, 203.1, 8.0, 8.8, 0.02)
], COVER, 3)

for dy in (-66.0, 66.0):
    for dz in (-195.0, 195.0):
        slotted_screw(
            offset(SIDE, dy, dz, 8.85),
            6.65
        )


# Narrow folded return seam along the rear.

REAR = frame((0, back_y, 0), -X, Z, Y)

box(
    offset(REAR, 89.7, 508.0, 0),
    5.8, 445.0,
    -0.5, 1.5,
    2.2, 0.0,
    GREEN, 2, 0.42
)


# ---------------------------------------------------------------------------
# Upper collar and sloped overhanging drip apron
# ---------------------------------------------------------------------------

COLLAR = offset(TOP, 0.0, cab_y / ca, 0.0)

rect_loft(COLLAR, [
    (103.0, 102.7, 9.0, -61.0, 0.26),
    (106.8, 106.5, 11.8, -58.0, 0.55),
    (108.0, 107.7, 13.0, -55.0, 0.73),
    (108.0, 107.7, 13.0, -23.0, 0.22),
    (106.7, 106.4, 11.7, -21.5, 0.21)
], GREEN, 3)

rect_loft(COLLAR, [
    (105.8, 105.4, 11.3, -61.8, 0.25),
    (107.0, 106.7, 12.0, -61.0, 0.48),
    (107.3, 107.0, 12.3, -59.3, 0.53),
    (106.4, 106.1, 11.4, -57.5, 0.27)
], WELD, 2)

rect_loft(COLLAR, [
    (110.0, 109.0, 12.5, -22.0, 0.08),
    (110.0, 109.0, 12.5, -9.0, 0.14),
    (99.0, 98.0, 9.0, -9.0, 0.05),
    (99.0, 98.0, 9.0, -22.0, 0.05)
], RUBBER, 2, cyclic=True)

# Solid folded sheet with a continuous central opening.

drip_profile = [
    (131.0, 147.0, 15.0, -27.5, 0.64),
    (133.5, 149.5, 17.5, -25.5, 0.97),
    (134.0, 150.0, 18.0, -20.5, 0.84),
    (133.5, 149.5, 17.5, -16.0, 0.78),
    (131.0, 147.0, 16.0, -11.5, 0.69),
    (124.0, 140.0, 13.0, -3.1, 0.82),
    (120.8, 136.8, 11.8, -0.6, 0.84),
    (117.0, 133.0, 10.5, 0.0, 0.41),
    (109.0, 125.0, 9.0, 0.0, 0.06),
    (32.0, 108.0, 8.0, 0.0, 0.10),
    (14.7, 86.0, 6.9, 0.0, 0.64),
    (14.7, 86.0, 6.9, -10.0, 0.43),
    (118.7, 134.7, 11.0, -10.0, 0.09),
    (127.2, 143.2, 14.2, -19.3, 0.32),
    (128.0, 144.0, 14.0, -26.8, 0.58)
]

drip_materials = [
    GREEN, GREEN, YELLOW, YELLOW, YELLOW,
    GREEN, GREEN, GREEN, GREEN, GREEN,
    DARKSTEEL, GREEN, GREEN, GREEN, GREEN
]

rect_loft(
    TOP, drip_profile,
    drip_materials, 3, cyclic=True
)

for bx in (-100.5, 100.5):
    for by in (-117.0, 117.0):
        bolt(
            offset(TOP, bx, by, 0.1),
            7.2, 10.35, False, STEEL
        )


# ---------------------------------------------------------------------------
# Empty central lever guide and split rubber seal
# ---------------------------------------------------------------------------

rect_loft(TOP, [
    (26.8, 104.8, 10.4, -0.3, 0.08),
    (26.8, 104.8, 10.4, 1.8, 0.10),
    (13.7, 84.4, 6.1, 1.8, 0.12),
    (13.7, 84.4, 6.1, -0.3, 0.08)
], RUBBER, 3, cyclic=True)

rect_loft(TOP, [
    (25.8, 103.8, 9.8, 1.4, 0.15),
    (25.8, 103.8, 9.8, 4.1, 0.52),
    (24.6, 102.6, 8.6, 5.3, 0.64),
    (20.3, 95.0, 8.0, 5.3, 0.32),
    (15.4, 86.8, 7.6, 5.3, 0.81),
    (13.4, 84.8, 5.6, 3.4, 0.98),
    (13.4, 84.8, 5.6, 1.4, 0.65)
], [
    STEEL, BRIGHT, STEEL, BRIGHT,
    BRIGHT, BRIGHT, STEEL
], 3, cyclic=True)

rect_loft(TOP, [
    (14.0, 85.3, 6.4, -20.5, 0.02),
    (14.0, 85.3, 6.4, 1.9, 0.04),
    (12.7, 84.0, 5.1, 1.9, 0.06),
    (12.7, 84.0, 5.1, -20.5, 0.02)
], DARKSTEEL, 2, cyclic=True)

box(
    TOP,
    14.2, 85.5,
    -21.8, -19.8,
    6.2, 0.0,
    RECESS, 2, 0.05
)

for sign in (-1, 1):
    seal = offset(TOP, sign * 8.2, 0, 0)

    box(
        seal,
        4.9, 81.8,
        -8.0, -2.8,
        3.6, 0.85,
        RUBBER, 2, 0.20
    )

for sy in (-1, 1):
    slotted_screw(
        offset(TOP, 0, sy * 95.0, 5.38),
        4.55, False
    )


# ---------------------------------------------------------------------------
# Emergency mushroom stop and stainless guard ring
# ---------------------------------------------------------------------------

STOP = offset(TOP, stop_x, stop_y, 0.0)

lathe(STOP, [
    (43.0, -0.3, 0.10),
    (44.0, 1.2, 0.18),
    (42.7, 3.3, 0.12)
], RUBBER, 16)

lathe(STOP, [
    (43.0, 2.8, 0.32),
    (44.7, 4.2, 0.76),
    (44.7, 7.2, 0.89),
    (43.2, 8.7, 0.75),
    (37.0, 9.0, 0.15),
    (23.0, 9.0, 0.07)
], YELLOW, 20)

lathe(STOP, [
    (22.8, 8.6, 0.15),
    (23.7, 10.1, 0.61),
    (23.7, 14.8, 0.72),
    (21.8, 16.6, 0.50),
    (19.6, 16.8, 0.24)
], DARKSTEEL, 16)

lathe(STOP, [
    (17.5, 16.2, 0.06),
    (19.1, 18.1, 0.17),
    (19.1, 20.7, 0.18),
    (16.1, 22.3, 0.11),
    (17.5, 24.0, 0.14),
    (17.5, 26.0, 0.13),
    (13.6, 31.5, 0.08)
], RUBBER, 12)

cylinder(
    STOP,
    13.5, 29.0, 43.4,
    BRIGHT, 12, 0.0, 0.57
)

lathe(STOP, mushroom_profile, RED, 32)

guard_radius = 41.2
guard_z = 49.3

for i in range(3):
    a = PI * 0.5 + i * TAU / 3.0

    gx = guard_radius * math.cos(a)
    gy = guard_radius * math.sin(a)

    post = offset(STOP, gx, gy, 0)

    lathe(post, [
        (5.3, 8.1, 0.31),
        (5.1, 10.1, 0.63),
        (3.55, 12.7, 0.62),
        (3.55, guard_z, 0.72)
    ], [STEEL, BRIGHT, BRIGHT], 8)

    b = a + PI / 3.0

    slotted_screw(
        offset(
            STOP,
            34.0 * math.cos(b),
            34.0 * math.sin(b),
            9.05
        ),
        3.55, False, 5
    )

torus(
    STOP,
    guard_radius, 3.55,
    guard_z,
    BRIGHT, 32, 8
)


# ---------------------------------------------------------------------------
# Rear hydraulic manifold
# ---------------------------------------------------------------------------

MANIFOLD = offset(REAR, 0, 276.0, 0)

box(
    MANIFOLD,
    83.0, 63.0,
    -0.4, 1.8,
    9.0, 0.0,
    RUBBER, 2, 0.09
)

rect_loft(MANIFOLD, [
    (80.0, 60.0, 7.0, 1.4, 0.18),
    (81.5, 61.5, 8.5, 2.9, 0.62),
    (81.5, 61.5, 8.5, 9.8, 0.79),
    (80.0, 60.0, 7.0, 11.3, 0.65),
    (74.0, 54.0, 5.0, 11.3, 0.10)
], COVER, 2)

for sx in (-1, 1):
    for sz in (-1, 1):
        hex_head(
            offset(
                MANIFOLD,
                sx * 66.0,
                sz * 46.0,
                11.3
            ),
            5.6,
            -0.2, 4.1,
            STEEL
        )

grease_nipple(
    offset(MANIFOLD, 0.0, 21.0, 11.4),
    0.86
)

TOP_NIPPLE = offset(TOP, -68.0, 83.0, 0)

washer(
    TOP_NIPPLE,
    8.8, -0.2, 1.8,
    DARKSTEEL, 10
)

grease_nipple(
    offset(TOP_NIPPLE, 0, 0, 1.6),
    0.88
)


# ---------------------------------------------------------------------------
# Flexible hydraulic hoses, crimp sleeves and rigid elbows
# ---------------------------------------------------------------------------

def bezier(a, b, c, d, t):
    q = 1.0 - t

    return (
        a * (q * q * q)
        + b * (3.0 * q * q * t)
        + c * (3.0 * q * t * t)
        + d * (t * t * t)
    )


for sign in (-1, 1):
    x_port = sign * 37.0
    z_port = 255.0 if sign < 0 else 297.0

    x_base = sign * 47.5
    y_base = 126.0
    y_hose = 137.0

    bend_r = 22.0

    elbow_bottom = z_port - bend_r
    crimp_top = elbow_bottom - 19.0
    crimp_bottom = crimp_top - 46.0

    boot = offset(WORLD, x_base, y_base, 0)

    lathe(boot, [
        (17.5, 17.7, 0.16),
        (18.4, 21.5, 0.35),
        (16.3, 25.2, 0.24)
    ], DARKSTEEL, 10)

    lathe(boot, [
        (15.4, 24.2, 0.10),
        (15.6, 27.0, 0.19),
        (14.5, 31.0, 0.16),
        (12.2, 36.0, 0.12),
        (11.3, 41.5, 0.08)
    ], RUBBER, 10)

    a = Vector((x_base, y_base, 32.0))
    b = Vector((x_base, y_base, 84.0))

    c = Vector((
        x_port,
        y_hose,
        crimp_bottom - 59.0
    ))

    d = Vector((
        x_port,
        y_hose,
        crimp_bottom + 5.0
    ))

    hose_path = [
        bezier(a, b, c, d, i / 8.0)
        for i in range(9)
    ]

    sweep(hose_path, 10.7, HOSE, 12, 0.13)

    ferrule = offset(
        WORLD, x_port, y_hose, crimp_bottom
    )

    lathe(ferrule, [
        (11.5, -2.0, 0.25),
        (13.0, 0.0, 0.61),
        (13.0, 4.0, 0.76),
        (12.2, 5.2, 0.32),
        (12.2, 11.8, 0.26),
        (12.9, 12.8, 0.70),
        (12.9, 16.4, 0.70),
        (12.2, 17.5, 0.32),
        (12.2, 28.5, 0.28),
        (12.9, 29.6, 0.69),
        (12.9, 33.4, 0.73),
        (12.2, 34.5, 0.28),
        (12.2, 43.7, 0.45),
        (11.1, 46.0, 0.52)
    ], FITTING, 12)

    cylinder(
        ferrule,
        11.4,
        45.5, 48.2,
        RUBBER, 10
    )

    hex_head(
        ferrule,
        14.3,
        47.8, 61.3,
        FITTING
    )

    cylinder(
        ferrule,
        10.0,
        60.8, 66.0,
        BRIGHT, 10, 0.0, 0.65
    )

    bend = [
        (x_port, y_hose, elbow_bottom - 4.0)
    ]

    for j in range(6):
        t = (PI * 0.5) * j / 5.0

        bend.append((
            x_port,
            y_hose - bend_r * (1.0 - math.cos(t)),
            elbow_bottom + bend_r * math.sin(t)
        ))

    bend.append((x_port, 108.4, z_port))

    sweep(bend, 8.2, FITTING, 10, 0.55)

    port = frame(
        (x_port, back_y + 11.3, z_port),
        -X, Z, Y
    )

    washer(
        port,
        17.1, -0.25, 2.8,
        DARKSTEEL, 12
    )

    cylinder(
        port,
        14.4,
        2.4, 5.1,
        FITTING, 10, 0.0, 0.53
    )

    hex_head(
        port,
        15.6,
        4.6, 15.5,
        FITTING
    )

    lathe(port, [
        (11.5, 15.0, 0.36),
        (11.5, 17.5, 0.61),
        (9.1, 19.3, 0.65)
    ], BRIGHT, 12)


# ---------------------------------------------------------------------------
# Assemble and validate the finished mesh
# ---------------------------------------------------------------------------

planned_triangles = sum(len(poly) - 2 for poly in faces)

assert planned_triangles <= 12000, (
    "NetControlStand planned triangle count is %d"
    % planned_triangles
)

assert len(verts) == len(abrasion)
assert len(faces) == len(face_materials)
assert len(faces) == len(face_smooth)

mesh = bpy.data.meshes.new("NetControlStand")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for poly, material, smoothing in zip(
    mesh.polygons,
    face_materials,
    face_smooth
):
    poly.material_index = material
    poly.use_smooth = smoothing

wear_attribute = mesh.attributes.new(
    name="Wear",
    type='FLOAT',
    domain='POINT'
)

wear_attribute.data.foreach_set("value", abrasion)

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

assert all(edge.is_manifold for edge in bm.edges), (
    "Unexpected open edge in NetControlStand"
)

# Orient each closed connected solid independently.

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bm.normal_update()

# Verify signed volume for every connected component, including annular parts.

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    stack = [first]
    component = []

    while stack:
        current = stack.pop()
        component.append(current)

        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)

    reference = component[0].verts[0].co.copy()
    signed_volume_six = 0.0

    for poly in component:
        coordinates = [v.co - reference for v in poly.verts]
        root = coordinates[0]

        for i in range(1, len(coordinates) - 1):
            signed_volume_six += root.dot(
                coordinates[i].cross(coordinates[i + 1])
            )

    if signed_volume_six < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

# Retain crisp machined boundaries and smooth cylindrical silhouettes.

crease_limit = math.cos(math.radians(47.0))

for edge in bm.edges:
    if not edge.is_manifold:
        edge.smooth = False
        continue

    f0, f1 = edge.link_faces

    edge.smooth = (
        f0.smooth
        and f1.smooth
        and f0.normal.dot(f1.normal) > crease_limit
    )

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

triangles = len(mesh.loop_triangles)

assert triangles <= 12000, (
    "NetControlStand triangle count is %d" % triangles
)

assert triangles == planned_triangles

assert "Wear" in mesh.attributes
assert len(mesh.uv_layers) == 0

for material in materials:
    principled_nodes = [
        n for n in material.node_tree.nodes
        if n.bl_idname == "ShaderNodeBsdfPrincipled"
    ]

    assert len(principled_nodes) == 1

bounds_min = [
    min(v.co[i] for v in mesh.vertices)
    for i in range(3)
]

bounds_max = [
    max(v.co[i] for v in mesh.vertices)
    for i in range(3)
]

assert abs(bounds_min[2]) < 0.00001
assert abs(bounds_max[2] - 1.080) < 0.00001

assert abs(bounds_min[0] + 0.135) < 0.00001
assert abs(bounds_max[0] - 0.135) < 0.00001

assert abs(bounds_min[1] + 0.160) < 0.00001
assert abs(bounds_max[1] - 0.160) < 0.00001

obj = bpy.data.objects.new("NetControlStand", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = triangles
obj["planned_triangle_count"] = planned_triangles
obj["weathering_seed"] = 17423

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
