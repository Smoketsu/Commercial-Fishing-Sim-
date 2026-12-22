import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(741932)
rng = random.Random(741932)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
V = Vector
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def linear_color(h):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in rgb
    ) + (1.0,)


# ---------------------------------------------------------------------------
# Procedural materials, using physical object dimensions throughout.
# ---------------------------------------------------------------------------

materials = []


class Finish:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = linear_color(preview)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        geo = self.node("ShaderNodeNewGeometry")
        self.p = geo.outputs["Position"]
        sep = self.node("ShaderNodeSeparateXYZ")
        self.put(sep.inputs[0], self.p)
        self.x, self.y, self.z = sep.outputs[0], sep.outputs[1], sep.outputs[2]

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        n.location = ((i % 14) * 210 - 2800, -(i // 14) * 420)
        return n

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        elif isinstance(value, str):
            socket.default_value = linear_color(value)
        else:
            socket.default_value = value

    def math(self, op, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def square(self, a):
        return self.mul(a, a)

    def inv(self, a):
        return self.sub(1.0, a)

    def center(self, a):
        return self.sub(a, 0.5)

    def ramp(self, a, low, high):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], low)
        self.put(n.inputs[2], high)
        self.put(n.inputs[3], 0.0)
        self.put(n.inputs[4], 1.0)
        return n.outputs[0]

    def band(self, a, center, inner, outer):
        d = self.absolute(self.sub(a, center))
        return self.inv(self.ramp(d, inner, outer))

    def window(self, a, lo, hi, feather):
        return self.mul(
            self.ramp(a, lo - feather, lo + feather),
            self.inv(self.ramp(a, hi - feather, hi + feather))
        )

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def blend(self, fac, a, b):
        return self.add(a, self.mul(fac, self.sub(b, a)))

    def vector(self, op, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if op in {'DOT_PRODUCT', 'DISTANCE'}:
            return n.outputs[1]
        return n.outputs[0]

    def vadd(self, a, b):
        return self.vector("ADD", a, b)

    def vsub(self, a, b):
        return self.vector("SUBTRACT", a, b)

    def vmul(self, a, b):
        return self.vector("MULTIPLY", a, b)

    def dot(self, a, b):
        return self.vector("DOT_PRODUCT", a, b)

    def distance(self, a, b):
        return self.vector("DISTANCE", a, b)

    def noise(self, scale, detail=3.0, rough=0.60, distortion=0.12,
              vector=None, color=False):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.p if vector is None else vector)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], rough)
        self.put(n.inputs["Distortion"], distortion)
        return n.outputs["Color" if color else "Fac"]

    def warped(self, scale, amount, detail=2.0, vector=None):
        base = self.p if vector is None else vector
        field = self.noise(
            scale, detail, 0.62, 0.24, vector=base, color=True
        )
        offset = self.vsub(field, (0.5, 0.5, 0.5))
        return self.vadd(
            base, self.vmul(offset, (amount, amount, amount))
        )

    def stroke(self, point, tangent, across, half_length, width,
               bend, position=None):
        p = self.p if position is None else position
        q = self.vsub(p, tuple(point))
        a = self.mul(self.dot(q, tuple(tangent)), 1.0 / half_length)
        b = self.dot(q, tuple(across))
        b = self.sub(b, self.mul(self.square(a), bend))
        end = self.inv(self.ramp(self.absolute(a), 0.69, 1.06))
        line = self.inv(self.ramp(
            self.absolute(b), width * 0.32, width
        ))
        gate = self.inv(self.ramp(
            self.distance(p, tuple(point)),
            half_length * 1.08, half_length * 1.43
        ))
        return self.mul(self.mul(line, end), gate)

    def finish(self, color, metallic, roughness, height=None,
               distance=0.0005, strength=0.38):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)

        if height is not None:
            bump = self.node("ShaderNodeBump")
            self.put(bump.inputs["Strength"], strength)
            self.put(bump.inputs["Distance"], distance)
            self.put(bump.inputs["Height"], height)
            self.put(self.bsdf.inputs["Normal"], bump.outputs["Normal"])
            bump.location = (410, -300)

        self.bsdf.location = (680, 50)
        self.out.location = (1020, 50)
        return self.index


# ---------------------------------------------------------------------------
# Egg profile and irregular impact damage
# ---------------------------------------------------------------------------

EGG_K = 0.135
EGG_PEAK_S = (
    1.0 - sqrt(1.0 + 8.0 * EGG_K * EGG_K)
) / (4.0 * EGG_K)
EGG_SCALE = 0.20 / (
    sqrt(1.0 - EGG_PEAK_S ** 2) * (1.0 - EGG_K * EGG_PEAK_S)
)


def egg_base(theta, t):
    s = sin(t)
    r = EGG_SCALE * cos(t) * (1.0 - EGG_K * s)
    return V((r * sin(theta), -r * cos(theta), 0.37 + 0.25 * s))


def egg_frame(theta, t):
    center = egg_base(theta, t)
    east = V((cos(theta), sin(theta), 0.0))
    up = (
        egg_base(theta, t + 0.0001)
        - egg_base(theta, t - 0.0001)
    ).normalized()
    normal = east.cross(up).normalized()
    return center, east, up, normal


# Angle, latitude, rotation, half-length, half-width, depth, curvature.
damage_specs = [
    (-0.62,  0.24, -0.40, 0.062, 0.021, 0.0105,  0.34),
    (-0.44,  0.17,  0.19, 0.029, 0.013, 0.0060, -0.23),
    ( 0.59, -0.37,  0.84, 0.052, 0.020, 0.0090, -0.42),
    ( 0.95, -0.61, -0.14, 0.026, 0.014, 0.0060,  0.19),
    ( 0.18,  0.81, -0.65, 0.037, 0.015, 0.0070,  0.36),
    (-1.48, -0.53,  0.32, 0.062, 0.027, 0.0105, -0.31),
    ( 1.87,  0.38,  1.10, 0.036, 0.017, 0.0060, -0.18),
    ( 2.88, -0.18, -0.47, 0.071, 0.021, 0.0095,  0.27),
    (-2.59,  0.63,  0.15, 0.030, 0.014, 0.0050, -0.36),
]

damage = []
for theta, t, angle, length, width, depth, curve in damage_specs:
    p, e, u, n = egg_frame(theta, t)
    a = e * cos(angle) + u * sin(angle)
    b = -e * sin(angle) + u * cos(angle)
    damage.append((p, a, b, n, length, width, depth, curve))


def damage_coordinate(point, d):
    p, a, b, n, length, width, depth, curve = d
    q = point - p
    x = q.dot(a) / length
    y = q.dot(b) / width - curve * x * x
    z = q.dot(n) / 0.052
    return x * x + y * y + z * z


def egg_surface(theta, t):
    p, e, u, normal = egg_frame(theta, t)
    dent = 0.0
    for d in damage:
        v = damage_coordinate(p, d)
        if v < 1.70:
            dent = max(dent, d[6] * (1.0 - v / 1.70) ** 1.38)

    irregularity = (
        0.00064 * sin(5.0 * theta + 2.6 * t + 0.84)
        + 0.00041 * sin(9.0 * theta - 6.1 * t + 1.75)
        + 0.00027 * cos(13.0 * theta + 8.4 * t)
    ) * cos(t) ** 2

    dent *= 1.0 + 0.22 * sin(29.0 * theta + 13.0 * t)
    return p + normal * (irregularity - dent)


# ---------------------------------------------------------------------------
# Foam coating, torn core and tide-zone growth
# ---------------------------------------------------------------------------

f = Finish("FlagBuoyWhite | abraded closed-cell foam", "#DE6019")

broad = f.noise(5.3, 3.1, 0.62, 0.24)
mottle = f.noise(20.0, 3.2, 0.64, 0.23)
grain = f.noise(175.0, 2.3, 0.61, 0.10)
pores = f.noise(340.0, 1.8, 0.58, 0.08)

sun = f.ramp(
    f.add(broad, f.mul(f.sub(f.z, 0.34), 0.77)),
    0.25, 0.77
)
foam_col = f.mix(sun, "#C8470C", "#ED7625")
foam_col = f.mix(
    f.mul(f.ramp(mottle, 0.39, 0.73), 0.23),
    foam_col, "#F89E49"
)
foam_col = f.mix(
    f.mul(f.ramp(grain, 0.28, 0.72), 0.12),
    foam_col, "#F07B31"
)

shoulder = f.band(f.z, 0.547, 0.012, 0.078)
belly = f.band(f.z, 0.317, 0.034, 0.120)
foot = f.inv(f.ramp(f.z, 0.164, 0.280))
rub_zone = f.maximum(shoulder, f.maximum(f.mul(belly, 0.77), foot))

abrasion = f.mul(
    rub_zone,
    f.ramp(f.add(mottle, f.mul(f.center(broad), 1.02)), 0.52, 0.75)
)
foam_col = f.mix(f.mul(abrasion, 0.58), foam_col, "#E99C53")

# Broad distortion breaks the straight edges of torn coating.
# A second, smaller distortion produces irregular exposed foam margins.
warp_large = f.warped(28.0, 0.034, 2.8)
warp_foam = f.warped(82.0, 0.013, 2.1, vector=warp_large)
tear_noise = f.noise(65.0, 2.6, 0.66, 0.27)

core = 0.0
scuff = 0.0
cavity = 0.0
undercut = 0.0

for i, (p, a, b, n, length, width, depth, curve) in enumerate(damage):
    delta = f.vsub(warp_foam, tuple(p))
    ax = f.mul(f.dot(delta, tuple(a)), 1.0 / length)
    by = f.mul(f.dot(delta, tuple(b)), 1.0 / width)
    by = f.sub(by, f.mul(f.square(ax), curve))
    nz = f.mul(f.dot(delta, tuple(n)), 1.0 / 0.052)

    taper = f.add(1.0, f.mul(ax, 0.31 if i % 2 else -0.28))
    by = f.mul(by, taper)

    radius2 = f.add(f.add(f.square(ax), f.square(by)), f.square(nz))
    radius2 = f.add(radius2, f.mul(f.center(tear_noise), 0.91))
    radius2 = f.add(radius2, f.mul(f.center(grain), 0.41))

    exposed = f.inv(f.ramp(radius2, 0.28, 0.89))
    rubbed = f.inv(f.ramp(radius2, 0.65, 2.12))
    hollow = f.inv(f.ramp(radius2, 0.04, 1.60))
    lip = f.mul(
        f.inv(f.ramp(radius2, 0.68, 1.16)),
        f.ramp(radius2, 0.32, 0.71)
    )
    lip = f.mul(lip, f.ramp(tear_noise, 0.37, 0.61))

    core = f.maximum(core, exposed)
    scuff = f.maximum(scuff, rubbed)
    cavity = f.maximum(cavity, hollow)
    undercut = f.maximum(undercut, lip)

foam_col = f.mix(f.mul(scuff, 0.44), foam_col, "#DC8B47")
foam_col = f.mix(f.mul(undercut, 0.60), foam_col, "#93542B")

pale_core = f.mix(f.ramp(grain, 0.26, 0.74), "#DD9B57", "#FFD89E")
pale_core = f.mix(
    f.mul(f.ramp(pores, 0.57, 0.78), 0.40),
    pale_core, "#B87B43"
)
foam_col = f.mix(core, foam_col, pale_core)

# Secondary flakes extending asymmetrically from larger exposed areas.
flakes = 0.0
for index, along, across, angle, length, width, bend in [
    (0, -0.036,  0.011,  0.27, 0.023, 0.0070,  0.0035),
    (0,  0.022, -0.010, -0.18, 0.020, 0.0060, -0.0028),
    (2,  0.025,  0.010,  0.51, 0.018, 0.0065, -0.0040),
    (5, -0.028, -0.013, -0.26, 0.028, 0.0075,  0.0041),
    (7,  0.041,  0.008,  0.36, 0.018, 0.0058, -0.0023),
    (8, -0.014,  0.007, -0.57, 0.014, 0.0052,  0.0018),
]:
    p, a, b, n, length0, width0, depth0, curve = damage[index]
    tangent = a * cos(angle) + b * sin(angle)
    across_v = -a * sin(angle) + b * cos(angle)
    point = p + a * along + b * across
    mark = f.stroke(
        point, tangent, across_v, length, width, bend, warp_foam
    )
    flakes = f.maximum(flakes, mark)

foam_col = f.mix(f.mul(flakes, 0.79), foam_col, pale_core)
core = f.maximum(core, flakes)

# Connected curved splits emerge from gouged coating.
crack_position = f.warped(52.0, 0.011, 2.1)
cracks = 0.0

for index, along, lateral, rotation, length, width, bend in [
    (0, -0.063,  0.013, -0.29, 0.030, 0.0043,  0.0052),
    (0,  0.062,  0.006,  0.32, 0.025, 0.0041, -0.0045),
    (2,  0.051, -0.006, -0.41, 0.027, 0.0044, -0.0055),
    (2, -0.036, -0.008,  0.50, 0.019, 0.0039,  0.0032),
    (4,  0.033,  0.004,  0.17, 0.018, 0.0039,  0.0031),
    (5, -0.061, -0.012,  0.34, 0.036, 0.0047, -0.0070),
    (7,  0.060,  0.009, -0.35, 0.032, 0.0044,  0.0056),
    (7, -0.050,  0.010,  0.61, 0.026, 0.0040, -0.0042),
]:
    p, a, b, n, length0, width0, depth0, curve = damage[index]
    tangent = a * cos(rotation) + b * sin(rotation)
    across_v = -a * sin(rotation) + b * cos(rotation)
    point = p + a * along + b * lateral
    mark = f.stroke(
        point, tangent, across_v, length, width, bend, crack_position
    )
    cracks = f.maximum(cracks, mark)

foam_col = f.mix(f.mul(cracks, 0.70), foam_col, "#724122")

# The underside has a broken, uneven tide line and spreading green colonies.
growth_field = f.noise(9.2, 3.5, 0.68, 0.37)
growth_detail = f.noise(44.0, 3.1, 0.66, 0.27)

tide_z = f.add(
    f.z,
    f.add(
        f.mul(f.center(growth_field), 0.249),
        f.mul(f.center(growth_detail), 0.068)
    )
)
tide = f.inv(f.ramp(tide_z, 0.193, 0.306))
bio_patch = f.ramp(
    f.add(growth_detail, f.mul(f.center(broad), 0.92)),
    0.29, 0.58
)
growth = f.mul(tide, bio_patch)
growth = f.maximum(
    growth,
    f.mul(
        f.inv(f.ramp(tide_z, 0.267, 0.365)),
        f.ramp(growth_field, 0.575, 0.735)
    )
)

colony = 0.0
for theta, t, radius in [
    (-0.41, -0.77, 0.062),
    (0.82, -0.78, 0.046),
    (-1.32, -0.66, 0.037),
    (2.24, -0.95, 0.065),
    (-2.67, -0.75, 0.035),
]:
    center = egg_base(theta, t)
    q = f.distance(warp_large, tuple(center))
    shape = f.inv(f.ramp(q, radius * 0.27, radius))
    colony = f.maximum(colony, shape)

growth = f.maximum(
    growth,
    f.mul(colony, f.ramp(growth_detail, 0.20, 0.57))
)

foam_col = f.mix(f.mul(tide, 0.41), foam_col, "#85703A")
algae_col = f.mix(
    f.ramp(growth_detail, 0.24, 0.72), "#1D3927", "#738440"
)
algae_col = f.mix(
    f.mul(f.ramp(grain, 0.44, 0.74), 0.29),
    algae_col, "#A1A15B"
)
foam_col = f.mix(f.mul(growth, 0.96), foam_col, algae_col)

salt_vec = f.vmul(f.p, (1.0, 1.0, 0.45))
salt_noise = f.noise(23.0, 3.1, 0.64, 0.28, vector=salt_vec)
salt = f.mul(
    f.ramp(f.add(salt_noise, f.mul(f.center(mottle), 0.42)), 0.625, 0.769),
    f.add(0.24, f.mul(0.62, rub_zone))
)
foam_col = f.mix(f.mul(salt, 0.64), foam_col, "#E3CEAB")

foam_h = f.add(f.mul(grain, 0.40), f.mul(pores, 0.23))
foam_h = f.add(foam_h, f.mul(mottle, 0.11))
foam_h = f.add(foam_h, f.mul(growth, 0.40))
foam_h = f.add(foam_h, f.mul(salt, 0.10))
foam_h = f.sub(foam_h, f.mul(cavity, 0.78))
foam_h = f.sub(foam_h, f.mul(undercut, 0.30))
foam_h = f.sub(foam_h, f.mul(cracks, 0.76))
foam_h = f.sub(
    foam_h,
    f.mul(f.mul(core, f.ramp(pores, 0.47, 0.74)), 0.44)
)

foam_rough = f.add(0.48, f.mul(grain, 0.22))
foam_rough = f.blend(growth, foam_rough, 0.32)
foam_rough = f.blend(core, foam_rough, 0.77)

MAT_FOAM = f.finish(
    foam_col, 0.0, foam_rough, foam_h, 0.00155, 0.48
)


# ---------------------------------------------------------------------------
# Metal and reflective tape
# ---------------------------------------------------------------------------

def metal_finish(name, dark, light, oxide, base_metal, base_rough,
                 kind, scale=38.0):
    s = Finish(name, light)

    large = s.noise(scale * 0.32, 3.3, 0.62, 0.19)
    middle = s.noise(scale, 3.0, 0.66, 0.18)
    fine = s.noise(255.0, 2.0, 0.60, 0.09)
    pits = s.noise(140.0, 2.6, 0.66, 0.15)

    color = s.mix(s.ramp(large, 0.24, 0.76), dark, light)
    color = s.mix(s.mul(fine, 0.10), color, "#C1C2B4")

    if kind == "pole":
        grips = s.maximum(
            s.band(s.z, 0.802, 0.055, 0.158),
            s.band(s.z, 1.151, 0.031, 0.096)
        )
        joints = s.maximum(
            s.band(s.z, 0.633, 0.012, 0.060),
            s.band(s.z, 1.378, 0.009, 0.041)
        )
        exposed = s.mul(
            s.maximum(grips, joints),
            s.ramp(
                s.add(middle, s.mul(s.center(large), 0.72)),
                0.49, 0.73
            )
        )
        color = s.mix(exposed, color, "#505B5D")
        corrosion = s.mul(
            s.add(0.11, s.mul(joints, 0.71)),
            s.ramp(
                s.add(pits, s.mul(s.center(middle), 0.67)),
                0.59, 0.77
            )
        )
        metallic = s.blend(exposed, base_metal, 0.72)
        rough = s.blend(exposed, base_rough, 0.35)

    elif kind == "lead":
        foot = s.inv(s.ramp(s.z, 0.012, 0.048))
        exposed = s.mul(
            s.ramp(middle, 0.41, 0.70),
            s.add(0.30, s.mul(foot, 0.56))
        )
        color = s.mix(exposed, color, "#838983")
        corrosion = s.ramp(
            s.add(pits, s.mul(s.center(large), 0.69)), 0.55, 0.76
        )
        metallic = base_metal
        rough = base_rough

    elif kind == "tape":
        edge = s.maximum(
            s.inv(s.ramp(s.z, 1.254, 1.262)),
            s.ramp(s.z, 1.314, 1.322)
        )
        damage_mask = s.ramp(
            s.add(middle, s.mul(s.center(large), 0.94)),
            0.60, 0.77
        )
        exposed = s.maximum(
            s.mul(damage_mask, 0.79),
            s.mul(edge, s.ramp(pits, 0.30, 0.64))
        )
        color = s.mix(exposed, color, "#707B7F")
        corrosion = s.mul(
            s.ramp(pits, 0.66, 0.79), 0.29
        )
        metallic = s.blend(exposed, base_metal, 0.29)
        rough = s.blend(exposed, base_rough, 0.54)

    else:
        exposed = s.ramp(
            s.add(middle, s.mul(s.center(large), 0.72)), 0.48, 0.69
        )
        corrosion = s.ramp(
            s.add(pits, s.mul(s.center(middle), 0.78)), 0.55, 0.73
        )
        metallic = base_metal
        rough = base_rough

    color = s.mix(corrosion, color, oxide)
    metallic = s.blend(corrosion, metallic, 0.15)
    rough = s.add(rough, s.mul(s.center(fine), 0.19))
    rough = s.blend(corrosion, rough, 0.66)

    scratches = 0.0
    scratch_p = s.warped(38.0, 0.007, 1.8)

    if kind == "lead":
        marks = [
            ((-0.008, -0.033, 0.022), (0.94, 0, 0.34),
             (-0.34, 0, 0.94), 0.020, 0.0040, 0.0040),
            ((0.012, -0.031, 0.078), (0.47, 0, 0.883),
             (-0.883, 0, 0.47), 0.015, 0.0037, -0.0024),
            ((-0.031, -0.007, 0.063), (0, 0.87, -0.493),
             (0, 0.493, 0.87), 0.019, 0.0038, 0.0032),
        ]
    elif kind == "pole":
        marks = [
            ((-0.002, -0.014, 0.779), (0.24, 0, 0.971),
             (-0.971, 0, 0.24), 0.027, 0.0038, 0.0027),
            ((-0.009, -0.010, 1.104), (0.43, 0, 0.903),
             (-0.903, 0, 0.43), 0.018, 0.0036, -0.0028),
            ((-0.006, -0.009, 1.193), (-0.20, 0, 0.980),
             (-0.980, 0, -0.20), 0.030, 0.0037, 0.0031),
        ]
    elif kind == "tape":
        marks = [
            ((-0.013, -0.009, 1.301), (0.69, 0, 0.724),
             (-0.724, 0, 0.69), 0.014, 0.0039, 0.0026),
            ((-0.003, -0.007, 1.278), (0.25, 0, 0.968),
             (-0.968, 0, 0.25), 0.014, 0.0036, -0.0020),
        ]
    else:
        marks = []

    for point, tangent, across, length, width, bend in marks:
        line = s.stroke(
            V(point), V(tangent).normalized(), V(across).normalized(),
            length, width * 0.50, bend * 0.35, scratch_p
        )
        scratches = s.maximum(scratches, line)

    if marks:
        scratch_color = "#9DA6A5" if kind == "pole" else "#B3B4A9"
        if kind == "tape":
            scratch_color = "#707B7A"
        color = s.mix(s.mul(scratches, 0.42), color, scratch_color)
        rough = s.blend(scratches, rough, 0.35)

    salt = s.ramp(
        s.add(middle, s.mul(s.center(fine), 0.44)), 0.68, 0.80
    )
    color = s.mix(s.mul(salt, 0.35), color, "#D0CBB8")
    rough = s.blend(salt, rough, 0.66)
    metallic = s.blend(salt, metallic, 0.16)

    h = s.add(s.mul(fine, 0.39), s.mul(middle, 0.14))
    h = s.sub(h, s.mul(s.ramp(pits, 0.58, 0.77), 0.35))
    h = s.sub(h, s.mul(scratches, 0.51))
    h = s.add(h, s.mul(corrosion, 0.23))

    bump_dist = {
        "pole": 0.00042,
        "tape": 0.00021,
        "lead": 0.00091,
        "washer": 0.00061,
        "pin": 0.00044,
    }[kind]

    return s.finish(color, metallic, rough, h, bump_dist, 0.39)


MAT_POLE = metal_finish(
    "FlagBuoyWhite | weathered grey pole", "#626E70", "#909B9A",
    "#765035", 0.25, 0.46, "pole", 31.0
)
MAT_LEAD = metal_finish(
    "FlagBuoyWhite | oxidised cast lead", "#414748", "#737874",
    "#73796E", 0.57, 0.51, "lead", 46.0
)
MAT_WASHER = metal_finish(
    "FlagBuoyWhite | worn steel washers", "#424D50", "#969F9B",
    "#86522F", 0.78, 0.36, "washer", 62.0
)
MAT_PIN = metal_finish(
    "FlagBuoyWhite | peened steel pin", "#374144", "#889395",
    "#75462E", 0.81, 0.34, "pin", 78.0
)
MAT_TAPE = metal_finish(
    "FlagBuoyWhite | scuffed silver reflective tape", "#BEC8C8",
    "#F0F1E7", "#969D96", 0.49, 0.225, "tape", 68.0
)


# ---------------------------------------------------------------------------
# Cord, sailcloth and shell materials
# ---------------------------------------------------------------------------

def cord_finish(name, dark, light, wet):
    s = Finish(name, light)
    stain = s.noise(33.0, 3.1, 0.70, 0.28)
    fiber = s.noise(310.0, 2.6, 0.64, 0.16)
    grit = s.noise(105.0, 2.1, 0.60, 0.20)

    color = s.mix(s.ramp(stain, 0.29, 0.70), dark, light)
    color = s.mix(s.mul(fiber, 0.29), color, "#B7A984")

    soak = s.mul(
        s.inv(s.ramp(s.z, 0.14, 0.29)),
        s.ramp(grit, 0.27, 0.66)
    )
    color = s.mix(soak, color, wet)
    salt = s.ramp(
        s.add(grit, s.mul(s.center(fiber), 0.57)), 0.64, 0.80
    )
    color = s.mix(s.mul(salt, 0.52), color, "#C8BDA1")

    h = s.add(s.mul(fiber, 0.72), s.mul(grit, 0.37))
    rough = s.blend(
        soak, s.add(0.53, s.mul(fiber, 0.23)), 0.39
    )
    return s.finish(color, 0.0, rough, h, 0.00054, 0.46)


MAT_ROPE = cord_finish(
    "FlagBuoyWhite | soaked laid cord", "#403B29", "#8F8059", "#36432C"
)
MAT_TWINE = cord_finish(
    "FlagBuoyWhite | faded binding twine", "#665435", "#B7A574", "#484832"
)


def fabric_finish(sleeve=False):
    s = Finish(
        "FlagBuoyWhite | " + (
            "reinforced hoist sleeve" if sleeve else "faded off-white sailcloth"
        ),
        "#D6D2C3"
    )

    field = s.noise(8.3, 3.0, 0.62, 0.31)
    mottle = s.noise(32.0, 3.0, 0.60, 0.22)
    thread = s.noise(325.0, 2.0, 0.57, 0.09)
    napped = s.noise(130.0, 2.3, 0.61, 0.12)

    pole_x = s.add(-0.008, s.mul(s.sub(s.z, 1.37), 0.048))
    relx = s.sub(s.sub(s.x, pole_x), 0.011)
    u = s.mul(relx, 1.0 / 0.28)

    fade = s.ramp(
        s.add(field, s.add(s.mul(s.center(mottle), 0.30),
                          s.mul(u, 0.15))),
        0.31, 0.81
    )
    color = s.mix(fade, "#C3BFAF", "#D6D2C3")
    color = s.mix(
        s.mul(s.ramp(field, 0.40, 0.74), 0.56),
        color, "#E2DFD3"
    )

    if not sleeve:
        inset = s.mul(s.math("SINE", s.mul(u, PI)), 0.0045)
        lower = s.sub(s.sub(s.z, 1.37), inset)
        upper = s.sub(s.sub(1.57, s.z), inset)
        edge_dist = s.minimum(lower, upper)

        hem = s.inv(s.ramp(edge_dist, 0.009, 0.014))
        hoist_hem = s.inv(s.ramp(relx, 0.020, 0.028))
        hem = s.maximum(hem, hoist_hem)

        seam = s.maximum(
            s.band(edge_dist, 0.0105, 0.0011, 0.0036),
            s.band(relx, 0.0220, 0.0012, 0.0038)
        )

        edge_wear = s.maximum(
            s.inv(s.ramp(edge_dist, 0.0015, 0.008)),
            s.ramp(
                s.add(u, s.mul(s.center(mottle), 0.14)), 0.82, 1.0
            )
        )

        torn_zone = s.ramp(
            s.add(u, s.mul(s.center(napped), 0.15)), 0.81, 0.993
        )
    else:
        hem = 0.85
        seam = s.maximum(
            s.band(s.z, 1.386, 0.0012, 0.0038),
            s.band(s.z, 1.554, 0.0011, 0.0038)
        )
        edge_wear = s.ramp(mottle, 0.39, 0.72)
        torn_zone = 0.0

    color = s.mix(s.mul(hem, 0.36), color, "#B8B3A1")
    color = s.mix(s.mul(seam, 0.59), color, "#8C8672")

    hoist_dirt = s.inv(s.ramp(relx, 0.001, 0.054))
    corner = s.maximum(
        s.band(s.z, 1.387, 0.004, 0.043),
        s.band(s.z, 1.554, 0.005, 0.035)
    )
    dirt = s.mul(
        s.mul(hoist_dirt, corner),
        s.ramp(s.add(mottle, s.mul(s.center(field), 0.56)), 0.34, 0.69)
    )
    color = s.mix(s.mul(dirt, 0.66), color, "#5F5540")

    salt_vector = s.vmul(s.p, (1.0, 0.85, 0.48))
    salt_field = s.noise(22.0, 3.1, 0.65, 0.32, vector=salt_vector)
    salt = s.ramp(
        s.add(salt_field, s.mul(s.center(napped), 0.39)),
        0.585, 0.745
    )
    salt = s.mul(salt, s.add(0.38, s.mul(edge_wear, 0.52)))
    color = s.mix(salt, color, "#E9E7DE")

    color = s.mix(
        s.mul(s.mul(edge_wear, s.ramp(napped, 0.26, 0.70)), 0.62),
        color, "#E5E2D7"
    )
    color = s.mix(
        s.mul(torn_zone, s.ramp(thread, 0.27, 0.71)),
        color, "#E3DFD1"
    )
    color = s.mix(s.mul(thread, 0.065), color, "#E5E2D7")

    h = s.add(s.mul(thread, 0.43), s.mul(napped, 0.20))
    h = s.add(h, s.mul(hem, 0.26))
    h = s.add(h, s.mul(seam, 0.56))
    h = s.add(h, s.mul(salt, 0.12))
    h = s.add(h, s.mul(torn_zone, s.mul(thread, 0.44)))

    rough = s.add(0.60, s.mul(thread, 0.19))
    rough = s.blend(dirt, rough, 0.48)
    return s.finish(color, 0.0, rough, h, 0.00062, 0.40)


MAT_FLAG = fabric_finish(False)
MAT_SLEEVE = fabric_finish(True)


def shell_finish(name, dark, light, mouth=False):
    s = Finish(name, light)
    stain = s.noise(87.0, 3.0, 0.64, 0.25)
    chalk = s.noise(275.0, 2.2, 0.62, 0.12)
    color = s.mix(s.ramp(stain, 0.24, 0.73), dark, light)
    color = s.mix(
        s.mul(chalk, 0.18), color,
        "#6A634A" if mouth else "#E1D6B8"
    )
    h = s.add(s.mul(chalk, 0.65), s.mul(stain, 0.33))
    rough = s.add(0.40 if mouth else 0.50, s.mul(chalk, 0.19))
    return s.finish(color, 0.0, rough, h, 0.00065, 0.44)


MAT_SHELL = shell_finish(
    "FlagBuoyWhite | barnacle shell plates", "#736B4B", "#D5CBA7"
)
MAT_MOUTH = shell_finish(
    "FlagBuoyWhite | recessed shell apertures", "#20251B", "#5F5940", True
)


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_material = []
face_smooth = []


def vertex(p):
    vertices.append(tuple(p))
    return len(vertices) - 1


def face(indices, mat, smooth=True):
    faces.append(tuple(indices))
    face_material.append(mat)
    face_smooth.append(smooth)


def bridge(a, b, mat, smooth=True):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        face((a[i], a[j], b[j], b[i]), mat, smooth)


def cap(ring, mat, reverse=False, center=None, smooth=False):
    if center is None:
        center = sum(
            (V(vertices[i]) for i in ring), V((0, 0, 0))
        ) / len(ring)
    c = vertex(center)
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        if reverse:
            face((c, ring[j], ring[i]), mat, smooth)
        else:
            face((c, ring[i], ring[j]), mat, smooth)


def solid_rings(rings, mat, smooth=True, cap_smooth=False):
    for a, b in zip(rings[:-1], rings[1:]):
        bridge(a, b, mat, smooth)
    cap(rings[0], mat, reverse=True, smooth=cap_smooth)
    cap(rings[-1], mat, smooth=cap_smooth)


def ring_at(center, axis_x, axis_y, radius, count, phase=0.0):
    return [
        vertex(center + radius * (
            axis_x * cos(phase + TAU * i / count)
            + axis_y * sin(phase + TAU * i / count)
        ))
        for i in range(count)
    ]


def tube(points, radii, sides, mat, initial=None):
    points = [V(p) for p in points]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(points)

    rings = []
    previous = None
    for i, p in enumerate(points):
        if i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            tangent = (points[i + 1] - points[i - 1]).normalized()

        if previous is None:
            ref = V(initial) if initial is not None else Z.copy()
            if abs(ref.dot(tangent)) > 0.94:
                ref = X.copy()
            x = (ref - tangent * ref.dot(tangent)).normalized()
        else:
            x = previous - tangent * previous.dot(tangent)
            if x.length < 0.00001:
                x = tangent.orthogonal()
            x.normalize()

        y = tangent.cross(x).normalized()
        previous = x
        rings.append(ring_at(p, x, y, radii[i], sides))

    solid_rings(rings, mat, True, False)


# ---------------------------------------------------------------------------
# Dented 70 mm cast lead weight and peened through-pin
# ---------------------------------------------------------------------------

lead_profile = [
    (0.0000, 0.0308),
    (0.0027, 0.0341),
    (0.0090, 0.0350),
    (0.0390, 0.0349),
    (0.0765, 0.0350),
    (0.0967, 0.0344),
    (0.1000, 0.0311),
]

lead_rings = []
for z, radius in lead_profile:
    ring = []
    for i in range(18):
        a = TAU * i / 18.0
        x, y = sin(a), -cos(a)

        def dent_angle(target, spread):
            d = math.atan2(sin(a - target), cos(a - target))
            return math.exp(-((d / spread) ** 2))

        dent = (
            0.0040 * dent_angle(-0.70, 0.40)
            * math.exp(-((z - 0.035) / 0.029) ** 2)
            + 0.0029 * dent_angle(1.07, 0.28)
            * math.exp(-((z - 0.079) / 0.021) ** 2)
            + 0.0023 * dent_angle(2.78, 0.47)
            * math.exp(-((z - 0.015) / 0.025) ** 2)
        )
        r = radius - dent + 0.00029 * sin(5 * a + z * 41.0)
        zz = z
        if 0.0 < z < 0.1:
            zz += 0.00044 * sin(3.0 * a + 52.0 * z)
        ring.append(vertex((x * r, y * r, zz)))
    lead_rings.append(ring)

solid_rings(lead_rings, MAT_LEAD)

pin_axis = V((0.285, 0.957, 0.044)).normalized()
pin_x = Z.cross(pin_axis).normalized()
pin_y = pin_axis.cross(pin_x).normalized()
pin_center = V((0.0, 0.0, 0.054))

pin_profile = [
    (-0.0415, 0.0049),
    (-0.0409, 0.0071),
    (-0.0391, 0.0084),
    (-0.0350, 0.0081),
    (-0.0335, 0.0050),
    ( 0.0332, 0.0050),
    ( 0.0353, 0.0067),
    ( 0.0378, 0.0072),
    ( 0.0394, 0.0064),
    ( 0.0400, 0.0042),
]

pin_rings = []
for j, (offset, radius) in enumerate(pin_profile):
    ring = []
    for i in range(10):
        a = TAU * i / 10.0 + 0.16
        variation = 1.0
        if j < 4 or j > 5:
            variation += 0.045 * sin(3 * a + j * 0.7)
        point = pin_center + pin_axis * offset
        point += (
            pin_x * cos(a) + pin_y * sin(a)
        ) * radius * variation
        ring.append(vertex(point))
    pin_rings.append(ring)

solid_rings(pin_rings, MAT_PIN)


# ---------------------------------------------------------------------------
# Continuous, slightly bent 28 mm pole
# ---------------------------------------------------------------------------

def pole_xy(z):
    if z <= 0.62:
        return 0.0, 0.0
    if z < 1.37:
        t = (z - 0.62) / 0.75
        x = -0.008 * t - 0.0062 * sin(PI * t) ** 2
        y = 0.004 * t + 0.0041 * sin(PI * t) ** 2
        return x, y
    return -0.008 + 0.048 * (z - 1.37), 0.004 - 0.036 * (z - 1.37)


def pole_center(z):
    x, y = pole_xy(z)
    return V((x, y, z))


pole_profile = [
    (0.0820, 0.0135),
    (0.1010, 0.0140),
    (0.6200, 0.0140),
    (0.6910, 0.0140),
    (0.8190, 0.0140),
    (0.9560, 0.0140),
    (1.0800, 0.0140),
    (1.2030, 0.0140),
    (1.2900, 0.0140),
    (1.3700, 0.0140),
    (1.4930, 0.0140),
    (1.5960, 0.0140),
    (1.6182, 0.0139),
    (1.6200, 0.0122),
]

pole_rings = [
    ring_at(pole_center(z), X, Y, radius, 14, PI / 14.0)
    for z, radius in pole_profile
]
solid_rings(pole_rings, MAT_POLE)


# ---------------------------------------------------------------------------
# 400 mm by 500 mm egg-shaped foam
# ---------------------------------------------------------------------------

FLOAT_SIDES = 40
FLOAT_RINGS = 26

latitudes = [
    -1.468 + (1.468 + 1.452) * i / (FLOAT_RINGS - 1)
    for i in range(FLOAT_RINGS)
]


def float_longitude(i):
    phi = TAU * i / FLOAT_SIDES
    return phi - 0.175 * sin(phi)


float_grid = []
for t in latitudes:
    float_grid.append([
        vertex(egg_surface(float_longitude(i), t))
        for i in range(FLOAT_SIDES)
    ])

float_tris = []
for j in range(FLOAT_RINGS - 1):
    for i in range(FLOAT_SIDES):
        k = (i + 1) % FLOAT_SIDES
        a = float_grid[j][i]
        b = float_grid[j][k]
        c = float_grid[j + 1][k]
        d = float_grid[j + 1][i]

        th0 = float_longitude(i)
        th1 = float_longitude(i + 1)
        t0 = latitudes[j]
        t1 = latitudes[j + 1]

        if (i + j) % 2 == 0:
            tris = [
                ((a, b, c), (th0 + 2 * th1) / 3, (2 * t0 + t1) / 3),
                ((a, c, d), (2 * th0 + th1) / 3, (t0 + 2 * t1) / 3),
            ]
        else:
            tris = [
                ((a, b, d), (2 * th0 + th1) / 3, (2 * t0 + t1) / 3),
                ((b, c, d), (th0 + 2 * th1) / 3, (t0 + 2 * t1) / 3),
            ]

        for inds, theta, t in tris:
            p = egg_base(theta, t)
            score = min(damage_coordinate(p, item) for item in damage)
            float_tris.append((score, inds, theta, t))

refine = set(
    sorted(range(len(float_tris)), key=lambda i: float_tris[i][0])[:80]
)

for i, (score, inds, theta, t) in enumerate(float_tris):
    if i in refine and score < 3.0:
        center = vertex(egg_surface(theta, t))
        a, b, c = inds
        face((a, b, center), MAT_FOAM)
        face((b, c, center), MAT_FOAM)
        face((c, a, center), MAT_FOAM)
    else:
        face(inds, MAT_FOAM)

cap(
    float_grid[0], MAT_FOAM, reverse=True,
    center=V((0, 0, 0.120)), smooth=True
)
cap(
    float_grid[-1], MAT_FOAM,
    center=V((0, 0, 0.620)), smooth=True
)


# ---------------------------------------------------------------------------
# Worn annular steel washers with bevelled outer edges
# ---------------------------------------------------------------------------

def washer(profile, phase, wear):
    rings = []
    for radius, z in profile:
        ring = []
        for i in range(16):
            a = TAU * i / 16.0 + phase
            edge = clamp((radius - 0.015) / 0.025)
            r = radius + edge * wear * (
                0.00065 * sin(3 * a + 0.54)
                + 0.00041 * sin(7 * a + 1.96)
            )
            zz = z + edge * wear * (
                0.00041 * sin(2 * a + 0.83)
                + 0.00023 * cos(5 * a)
            )
            ring.append(vertex((r * cos(a), r * sin(a), zz)))
        rings.append(ring)

    for j in range(len(rings)):
        bridge(
            rings[j], rings[(j + 1) % len(rings)],
            MAT_WASHER, True
        )


washer([
    (0.0136, 0.1150),
    (0.0374, 0.1150),
    (0.0403, 0.1167),
    (0.0403, 0.1211),
    (0.0381, 0.1233),
    (0.0136, 0.1233),
], 0.11, 0.90)

washer([
    (0.0136, 0.6152),
    (0.0406, 0.6152),
    (0.0432, 0.6173),
    (0.0432, 0.6232),
    (0.0409, 0.6255),
    (0.0136, 0.6255),
], 0.22, 1.0)


# ---------------------------------------------------------------------------
# Secured cord windings and short tucked hitches
# ---------------------------------------------------------------------------

def winding(z0, z1, turns, steps, radius, cord_radius,
            sides, material, phase, wobble=0.00052):
    points = []
    radii = []

    for i in range(steps + 1):
        t = i / steps
        a = phase + TAU * turns * t
        tuck = max(
            1.0 - smoothstep(0.0, 0.075, t),
            smoothstep(0.925, 1.0, t)
        )
        z = z0 + (z1 - z0) * t
        z += wobble * 0.58 * sin(2.0 * a + 0.8)
        r = radius + wobble * sin(1.31 * a + 0.23)
        r -= tuck * cord_radius * 0.91
        p = pole_center(z) + V((r * sin(a), -r * cos(a), 0.0))
        points.append(p)
        radii.append(cord_radius * (
            1.0 + 0.045 * sin(2.66 * a + 0.7) - 0.12 * tuck
        ))

    tube(points, radii, sides, material)


winding(
    0.1028, 0.1130, 2.21, 26, 0.0161, 0.00258,
    5, MAT_ROPE, 2.57, 0.00027
)
winding(
    0.6283, 0.6551, 4.05, 50, 0.0170, 0.00348,
    6, MAT_ROPE, 2.19, 0.00047
)


def tucked_hitch(z, radius, cord_radius, data, sides, mat):
    points = []
    radii = []

    for i, (angle, dz, dr) in enumerate(data):
        r = radius + dr
        p = pole_center(z + dz)
        p += V((r * sin(angle), -r * cos(angle), 0.0))
        points.append(p)
        radii.append(
            cord_radius * (0.82 if i in (0, len(data) - 1) else 1.0)
        )

    tube(points, radii, sides, mat)


tucked_hitch(0.6412, 0.0194, 0.00312, [
    (-0.95, -0.0100, -0.0045),
    (-0.77, -0.0103, -0.0006),
    (-0.52, -0.0086,  0.0011),
    (-0.30, -0.0048,  0.0015),
    (-0.09, -0.0011,  0.0014),
    ( 0.12,  0.0029,  0.0018),
    ( 0.34,  0.0073,  0.0013),
    ( 0.58,  0.0107,  0.0008),
    ( 0.82,  0.0110, -0.0006),
    ( 1.00,  0.0090, -0.0045),
], 6, MAT_ROPE)


# ---------------------------------------------------------------------------
# Single silver reflective tape band with irregular worn edges
# ---------------------------------------------------------------------------

tape_rings = []
for z, radius in [
    (1.2540, 0.01365),
    (1.2550, 0.01525),
    (1.3205, 0.01525),
    (1.3215, 0.01365),
]:
    ring = []
    for i in range(16):
        a = TAU * i / 16.0
        zz = (
            z + 0.00078 * sin(a + 0.7)
            + 0.00038 * sin(3.0 * a + 0.91)
        )
        r = radius + 0.00013 * sin(3.0 * a + z * 22.0)
        ring.append(vertex(
            pole_center(zz) + V((r * cos(a), r * sin(a), 0.0))
        ))
    tape_rings.append(ring)

for i in range(len(tape_rings)):
    bridge(
        tape_rings[i], tape_rings[(i + 1) % len(tape_rings)],
        MAT_TAPE, True
    )


# ---------------------------------------------------------------------------
# Reinforced fabric hoist sleeve
# ---------------------------------------------------------------------------

sleeve_rings = []
for z, radius in [
    (1.3700, 0.0152),
    (1.3730, 0.0170),
    (1.4650, 0.0167),
    (1.5665, 0.0171),
    (1.5700, 0.0153),
]:
    ring = []
    for i in range(14):
        a = TAU * i / 14.0 + 0.07
        r = radius + 0.00050 * sin(3 * a + z * 36.0)
        r += 0.00028 * cos(5 * a - z * 21.0)
        ring.append(vertex(
            pole_center(z) + V((r * cos(a), r * sin(a), 0.0))
        ))
    sleeve_rings.append(ring)

solid_rings(sleeve_rings, MAT_SLEEVE)


# ---------------------------------------------------------------------------
# Four-millimetre cloth with asymmetric wind folds and torn fly
# ---------------------------------------------------------------------------

# Height and missing length in millimetres.
# Narrow surviving tabs break up the longer torn portions of the fly.
fly_profile = [
    (  0.0, 17.0),
    (  6.0,  6.0),
    ( 14.0,  3.5),
    ( 23.0,  5.0),
    ( 27.0, 15.0),
    ( 30.0,  4.0),
    ( 34.0,  6.0),
    ( 37.0,  2.0),
    ( 45.0,  1.0),
    ( 58.0,  5.5),
    ( 63.0,  9.0),
    ( 67.0, 35.0),
    ( 71.0, 18.0),
    ( 74.0,  7.0),
    ( 78.0, 13.0),
    ( 82.0,  4.0),
    ( 94.0,  2.0),
    (108.0,  0.0),
    (121.0,  3.0),
    (128.0,  9.0),
    (132.0,  4.0),
    (143.0,  6.0),
    (151.0, 18.0),
    (155.0, 12.0),
    (159.0, 43.0),
    (164.0, 15.0),
    (169.0,  5.0),
    (181.0,  3.0),
    (194.0,  6.0),
    (200.0, 15.0),
]

flag_cols = [
    0.000, 0.040, 0.095, 0.173,
    0.255, 0.340, 0.425, 0.505,
    0.579, 0.649, 0.714, 0.776,
    0.835, 0.892, 0.947, 1.000
]


def cloth_surface(u, v):
    inset = 0.0045 * sin(PI * u)
    z = 1.370 + 0.200 * v + inset * (1.0 - 2.0 * v)

    x0, y0 = pole_xy(z)
    x = x0 + 0.011 + 0.280 * u

    release = 1.0 - math.exp(-8.8 * max(u, 0.0))
    wind = (
        0.0178 * sin(7.15 * u + 2.38 * v - 0.63)
        + 0.0104 * sin(12.4 * u - 3.57 * v + 0.78)
        + 0.0044 * sin(18.2 * u + 4.90 * v + 0.51)
    )

    bias = 0.0086 * u + 0.0044 * sin(PI * v) * u
    curl = smoothstep(0.68, 1.0, u) * (
        0.0077 * sin(10.2 * v + 0.55)
        + 0.0039 * sin(22.8 * v - 0.18)
    )
    gathering = math.exp(-8.8 * max(u, 0.0)) * (
        0.0026 * sin(12.3 * v + 4.0 * u)
        + 0.0018 * sin(22.6 * v - 5.1 * u)
    )

    y = y0 - 0.0054 + release * wind + bias + curl + gathering
    return V((x, y, z))


def cloth_normal(u, v):
    e = 0.0001
    du = cloth_surface(u + e, v) - cloth_surface(u - e, v)
    dv = cloth_surface(u, v + e) - cloth_surface(u, v - e)
    return du.cross(dv).normalized()


front = []
back = []

for height_mm, loss_mm in fly_profile:
    v = height_mm / 200.0
    loss = loss_mm / 1000.0
    row_f, row_b = [], []

    for u0 in flag_cols:
        taper = smoothstep(0.49, 1.0, u0)
        u = u0 - taper * (loss / 0.280)

        center = cloth_surface(u, v)
        normal = cloth_normal(u, v)
        row_f.append(vertex(center + normal * 0.002))
        row_b.append(vertex(center - normal * 0.002))

    front.append(row_f)
    back.append(row_b)

nr = len(fly_profile)
nc = len(flag_cols)

for j in range(nr - 1):
    for i in range(nc - 1):
        a, b = front[j][i], front[j][i + 1]
        c, d = front[j + 1][i + 1], front[j + 1][i]
        e, g = back[j][i], back[j][i + 1]
        h, k = back[j + 1][i + 1], back[j + 1][i]

        # Use the shorter diagonal around deep tears.
        ac = (V(vertices[a]) - V(vertices[c])).length_squared
        bd = (V(vertices[b]) - V(vertices[d])).length_squared

        if ac <= bd:
            face((a, b, c), MAT_FLAG)
            face((a, c, d), MAT_FLAG)
            face((e, h, g), MAT_FLAG)
            face((e, k, h), MAT_FLAG)
        else:
            face((a, b, d), MAT_FLAG)
            face((b, c, d), MAT_FLAG)
            face((e, k, g), MAT_FLAG)
            face((g, k, h), MAT_FLAG)

for i in range(nc - 1):
    face((
        front[0][i], back[0][i],
        back[0][i + 1], front[0][i + 1]
    ), MAT_FLAG, False)
    face((
        front[-1][i + 1], back[-1][i + 1],
        back[-1][i], front[-1][i]
    ), MAT_FLAG, False)

for j in range(nr - 1):
    face((
        front[j + 1][0], back[j + 1][0],
        back[j][0], front[j][0]
    ), MAT_FLAG, False)
    face((
        front[j][-1], back[j][-1],
        back[j + 1][-1], front[j + 1][-1]
    ), MAT_FLAG, False)


# ---------------------------------------------------------------------------
# Compact upper and lower flag bindings
# ---------------------------------------------------------------------------

for z, phase, handed in [
    (1.3820, 2.46, 1.0),
    (1.5580, -2.17, -1.0),
]:
    winding(
        z - 0.0051, z + 0.0051, 2.19 * handed,
        24, 0.0186, 0.00243, 5, MAT_TWINE, phase, 0.00034
    )

    hitch_data = [
        (-0.85, -0.0046, -0.0033),
        (-0.65, -0.0057,  0.0001),
        (-0.37, -0.0042,  0.0012),
        (-0.13, -0.0016,  0.0016),
        ( 0.06,  0.0015,  0.0016),
        ( 0.29,  0.0040,  0.0013),
        ( 0.58,  0.0052,  0.0002),
        ( 0.80,  0.0045, -0.0032),
    ]
    hitch_data = [
        (handed * a - 0.23, dz, dr) for a, dz, dr in hitch_data
    ]
    tucked_hitch(z, 0.02045, 0.00222, hitch_data, 5, MAT_TWINE)


# ---------------------------------------------------------------------------
# Clustered acorn barnacles with recessed apertures
# ---------------------------------------------------------------------------

def barnacle(theta, t, radius, height, sides, phase):
    p = egg_surface(theta, t)
    dt = 0.0004

    tangent = (
        egg_surface(theta + dt, t) - egg_surface(theta - dt, t)
    ).normalized()
    up = (
        egg_surface(theta, t + dt) - egg_surface(theta, t - dt)
    ).normalized()
    normal = tangent.cross(up).normalized()
    up = normal.cross(tangent).normalized()

    base = p - normal * min(0.0040, radius * 0.34)
    lean = tangent * rng.uniform(-0.15, 0.15) * radius
    lean += up * rng.uniform(-0.12, 0.16) * radius

    footprint = [rng.uniform(0.87, 1.13) for _ in range(sides)]
    rim_variation = [rng.uniform(-0.10, 0.12) for _ in range(sides)]
    rings = []

    for level, (scale, dz) in enumerate([
        (1.00, 0.00),
        (0.64, 0.87),
        (0.36, 1.00),
        (0.26, 0.60),
    ]):
        ring = []
        for i in range(sides):
            a = phase + TAU * i / sides
            a += 0.055 * sin(3 * a + phase)
            r = radius * scale * footprint[i]

            if level == 1:
                r *= 1.0 + 0.07 * sin(i * 2.7 + phase)
            if level >= 2:
                r *= 1.0 + 0.13 * sin(i * 1.87 + phase)

            z = height * dz
            if level in (1, 2):
                z += height * rim_variation[i]

            direction = tangent * cos(a) + up * sin(a)
            point = base + normal * z + direction * r + lean * dz
            ring.append(vertex(point))
        rings.append(ring)

    bridge(rings[0], rings[1], MAT_SHELL, False)
    bridge(rings[1], rings[2], MAT_SHELL, False)
    bridge(rings[2], rings[3], MAT_MOUTH, False)
    cap(rings[0], MAT_SHELL, reverse=True, center=base, smooth=False)
    cap(
        rings[3], MAT_MOUTH,
        center=base + normal * (height * 0.51) + lean * 0.60,
        smooth=False
    )


barnacle_specs = [  # None: up close they read as cartoon eyes.
]

for theta, t, radius, height, sides in barnacle_specs:
    barnacle(
        theta, t, radius, height, sides,
        rng.uniform(0.0, TAU)
    )


# ---------------------------------------------------------------------------
# Single-mesh assembly, winding correction and budget validation
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("FlagBuoyWhite")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for poly, material_index, use_smooth in zip(
        mesh.polygons, face_material, face_smooth):
    poly.material_index = material_index
    poly.use_smooth = use_smooth

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.verts.ensure_lookup_table()

if any(not edge.is_manifold for edge in bm.edges):
    bm.free()
    raise RuntimeError("FlagBuoyWhite contains a non-manifold boundary.")

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

remaining = set(bm.faces)
while remaining:
    first = remaining.pop()
    stack = [first]
    component = [first]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for linked in edge.link_faces:
                if linked in remaining:
                    remaining.remove(linked)
                    stack.append(linked)
                    component.append(linked)

    origin = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for polygon in component:
        coords = [v.co - origin for v in polygon.verts]
        for i in range(1, len(coords) - 1):
            signed_volume += coords[0].dot(
                coords[i].cross(coords[i + 1])
            ) / 6.0

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue

    f1, f2 = edge.link_faces
    angle = edge.calc_face_angle(0.0)
    edge.smooth = (
        f1.smooth and f2.smooth
        and f1.material_index == f2.material_index
        and angle < math.radians(57.0)
    )

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)

if triangle_count > 8000:
    raise RuntimeError(
        "FlagBuoyWhite exceeds its triangle budget: " + str(triangle_count)
    )

if not mesh.polygons:
    raise RuntimeError("FlagBuoyWhite has no faces.")

min_z = min(v.co.z for v in mesh.vertices)
max_z = max(v.co.z for v in mesh.vertices)

if abs(min_z) > 0.00001 or abs(max_z - 1.62) > 0.00001:
    raise RuntimeError("Incorrect height or ground contact.")

obj = bpy.data.objects.new("FlagBuoyWhite", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
