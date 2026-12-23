import bpy
import bmesh
import mathutils
import math
import random

random.seed(81742)

PI = math.pi
LENGTH = 8.5
HALF_LENGTH = LENGTH * 0.5
HINGE = 7.665
HINGE_Y = HINGE - HALF_LENGTH
HINGE_RADIUS = 0.158

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def lerp(a, b, t):
    return a + (b - a) * t

def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)

def bell(x, center, radius):
    return math.exp(-((x - center) / radius) ** 2)

def profile(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    n = len(xs)
    intervals = [xs[i + 1] - xs[i] for i in range(n - 1)]
    slopes = [
        (ys[i + 1] - ys[i]) / intervals[i]
        for i in range(n - 1)
    ]
    tangents = [slopes[0]]
    for i in range(1, n - 1):
        a = slopes[i - 1]
        b = slopes[i]
        if a * b <= 0.0:
            tangents.append(0.0)
        else:
            w1 = 2.0 * intervals[i] + intervals[i - 1]
            w2 = intervals[i] + 2.0 * intervals[i - 1]
            tangents.append((w1 + w2) / (w1 / a + w2 / b))
    tangents.append(slopes[-1])

    def evaluate(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = 0
        while x > xs[i + 1]:
            i += 1
        h = intervals[i]
        t = (x - xs[i]) / h
        t2 = t * t
        t3 = t2 * t
        return (
            (2.0 * t3 - 3.0 * t2 + 1.0) * ys[i]
            + (t3 - 2.0 * t2 + t) * h * tangents[i]
            + (-2.0 * t3 + 3.0 * t2) * ys[i + 1]
            + (t3 - t2) * h * tangents[i + 1]
        )

    return evaluate


# Longitudinal measurements in metres from the tip of the lower jaw.
width_at = profile([
    (0.000, 0.000), (0.034, 0.043), (0.100, 0.085),
    (0.205, 0.139), (0.360, 0.202), (0.560, 0.277),
    (0.770, 0.346), (0.980, 0.410), (1.180, 0.464),
    (1.445, 0.514), (1.636, 0.545), (1.890, 0.581),
    (2.065, 0.605), (2.340, 0.641), (2.720, 0.672),
    (2.905, 0.675), (3.240, 0.670), (3.960, 0.626),
    (4.625, 0.555), (4.900, 0.514), (5.250, 0.456),
    (5.600, 0.392), (6.045, 0.312), (6.480, 0.233),
    (6.950, 0.166), (7.155, 0.144), (7.330, 0.132),
    (7.480, 0.127), (7.585, 0.125), (7.665, 0.124),
])

top_at = profile([
    (0.000, -0.037), (0.034, -0.009), (0.100, 0.033),
    (0.205, 0.074), (0.360, 0.112), (0.560, 0.157),
    (0.770, 0.205), (0.980, 0.255), (1.180, 0.309),
    (1.335, 0.355), (1.445, 0.391), (1.570, 0.431),
    (1.704, 0.468), (1.820, 0.500), (1.970, 0.547),
    (2.190, 0.615), (2.495, 0.683), (2.720, 0.716),
    (2.905, 0.725), (3.240, 0.720), (3.960, 0.681),
    (4.625, 0.616), (4.900, 0.583), (5.090, 0.558),
    (5.430, 0.512), (5.600, 0.486), (5.940, 0.431),
    (6.245, 0.382), (6.710, 0.305), (6.950, 0.265),
    (7.155, 0.228), (7.330, 0.197), (7.480, 0.174),
    (7.585, 0.162), (7.665, 0.158),
])

bottom_at = profile([
    (0.000, 0.037), (0.034, 0.073), (0.100, 0.103),
    (0.205, 0.145), (0.360, 0.202), (0.560, 0.258),
    (0.770, 0.318), (0.980, 0.378), (1.180, 0.432),
    (1.445, 0.493), (1.704, 0.540), (1.970, 0.586),
    (2.340, 0.657), (2.720, 0.715), (2.905, 0.725),
    (3.240, 0.715), (3.960, 0.651), (4.625, 0.558),
    (5.090, 0.494), (5.600, 0.419), (6.045, 0.361),
    (6.480, 0.301), (6.950, 0.249), (7.155, 0.221),
    (7.330, 0.193), (7.480, 0.173), (7.585, 0.162),
    (7.665, 0.158),
])

lip_at = profile([
    (0.000, -0.037), (0.034, -0.033), (0.100, -0.017),
    (0.205, 0.003), (0.360, 0.022), (0.770, 0.047),
    (0.980, 0.049), (1.180, 0.036), (1.335, 0.014),
    (1.445, -0.011), (1.515, -0.034), (1.570, -0.057),
    (1.636, -0.089), (1.704, -0.113), (1.766, -0.108),
    (1.890, -0.090), (2.065, -0.080),
])


class Surface:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.skin = []
        self.heights = []
        self.seams = set()

    def vertex(self, x, s, z, lip=1.0, span=0.0, throat=2.0, height=0.0):
        index = len(self.vertices)
        self.vertices.append((x, s - HALF_LENGTH, z))
        self.skin.append((lip, span, throat))
        self.heights.append(height)
        return index

    def face(self, *indices):
        if len(set(indices)) == len(indices):
            self.faces.append(tuple(indices))

    def bridge(self, a, b):
        assert len(a) == len(b)
        for i in range(len(a)):
            k = (i + 1) % len(a)
            self.face(a[i], a[k], b[k], b[i])

    def cap(self, ring, pole):
        for i in range(len(ring)):
            self.face(ring[i], ring[(i + 1) % len(ring)], pole)

    def seam(self, a, b):
        self.seams.add((min(a, b), max(a, b)))

    def seam_path(self, indices, closed=False):
        for a, b in zip(indices, indices[1:]):
            self.seam(a, b)
        if closed:
            self.seam(indices[-1], indices[0])

    def make_object(self, name, material, origin=(0.0, 0.0, 0.0)):
        used = sorted({i for f in self.faces for i in f})
        remap = {old: new for new, old in enumerate(used)}

        mesh = bpy.data.meshes.new(name + "_Mesh")
        bm = bmesh.new()

        vertices = []
        for old in used:
            co = self.vertices[old]
            vertices.append(bm.verts.new((
                co[0] - origin[0],
                co[1] - origin[1],
                co[2] - origin[2],
            )))

        bm.verts.ensure_lookup_table()
        bm.verts.index_update()

        for face in self.faces:
            bm.faces.new([vertices[remap[i]] for i in face])

        bm.faces.ensure_lookup_table()
        bm.edges.ensure_lookup_table()

        for a, b in self.seams:
            if a in remap and b in remap:
                edge = bm.edges.get((vertices[remap[a]], vertices[remap[b]]))
                if edge is not None:
                    edge.seam = True

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        if bm.calc_volume(signed=True) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
            bm.normal_update()

        assert all(e.is_manifold for e in bm.edges), name + " is not closed"
        assert all(f.calc_area() > 1.0e-13 for f in bm.faces)

        for f in bm.faces:
            f.smooth = True

        bm.verts.index_update()
        bm.to_mesh(mesh)
        bm.free()

        skin = mesh.attributes.new(
            name="SkinData", type='FLOAT_VECTOR', domain='POINT'
        )
        for k, old in enumerate(used):
            skin.data[k].vector = self.skin[old]

        heights = mesh.attributes.new(
            name="BodyHeight", type='FLOAT', domain='POINT'
        )
        for k, old in enumerate(used):
            heights.data[k].value = self.heights[old]

        rest = mesh.attributes.new(
            name="SkinPosition", type='FLOAT_VECTOR', domain='POINT'
        )
        for k, old in enumerate(used):
            rest.data[k].vector = self.vertices[old]

        mesh.materials.append(material)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin
        return obj


# ---------------------------------------------------------------------------
# Single procedural skin material.
# All pattern coordinates remain continuous across the articulated root.
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("MinkeWhale_WetSkin")
material.use_nodes = True
material.diffuse_color = (0.045, 0.061, 0.070, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()
node_number = 0

def node(kind, label=""):
    global node_number
    n = nodes.new(kind)
    if label:
        n.label = label
    n.location = (
        -3800 + (node_number // 20) * 212,
        1700 - (node_number % 20) * 184,
    )
    node_number += 1
    return n

def connect(value, socket):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)

def calc(operation, a, b=None, c=None):
    n = node("ShaderNodeMath")
    n.operation = operation
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    if c is not None:
        connect(c, n.inputs[2])
    return n.outputs[0]

def add(a, b):
    return calc('ADD', a, b)

def sub(a, b):
    return calc('SUBTRACT', a, b)

def mul(a, b):
    return calc('MULTIPLY', a, b)

def div(a, b):
    return calc('DIVIDE', a, b)

def absolute(a):
    return calc('ABSOLUTE', a)

def minimum(a, b):
    return calc('MINIMUM', a, b)

def maximum(a, b):
    return calc('MAXIMUM', a, b)

def sq(a):
    return mul(a, a)

def inv(a):
    return sub(1.0, a)

def sat(a):
    return minimum(1.0, maximum(0.0, a))

def centered(a):
    return sub(a, 0.5)

def ramp(a, lo, hi, low_value=0.0, high_value=1.0, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    connect(a, n.inputs[0])
    connect(lo, n.inputs[1])
    connect(hi, n.inputs[2])
    connect(low_value, n.inputs[3])
    connect(high_value, n.inputs[4])
    return n.outputs[0]

def mix(factor, a, b, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(a, n.inputs[6])
    connect(b, n.inputs[7])
    return n.outputs[2]

def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    connect(x, n.inputs[0])
    connect(y, n.inputs[1])
    connect(z, n.inputs[2])
    return n.outputs[0]

def separate(vector):
    n = node("ShaderNodeSeparateXYZ")
    connect(vector, n.inputs[0])
    return tuple(n.outputs[i] for i in range(3))

def attribute(name):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n

def noise(vector, scale, detail=3.0, roughness=0.55, distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    connect(vector, n.inputs["Vector"])
    connect(scale, n.inputs["Scale"])
    connect(detail, n.inputs["Detail"])
    connect(roughness, n.inputs["Roughness"])
    connect(distortion, n.inputs["Distortion"])
    return n.outputs["Fac"]

def window(value, start, end, feather):
    return mul(
        ramp(value, start - feather, start),
        inv(ramp(value, end, end + feather))
    )

position = attribute("SkinPosition").outputs["Vector"]
X, Y, Z = separate(position)
S = add(Y, HALF_LENGTH)
AX = absolute(X)

lip_distance, flipper_span, throat_coordinate = separate(
    attribute("SkinData").outputs["Vector"]
)
H = attribute("BodyHeight").outputs["Fac"]

large_noise = noise(
    position, 1.23, 3.2, 0.53, 0.30, "Broad pigment variation"
)
cloud_noise = noise(
    position, 3.85, 3.2, 0.56, 0.29, "Clouded skin pigmentation"
)
fine_noise = noise(
    position, 15.8, 2.6, 0.54, 0.16, "Fine organic variation"
)
micro_noise = noise(
    position, 71.0, 2.0, 0.53, 0.0, "Fine wet skin relief"
)

flow_position = combine(mul(X, 2.1), mul(S, 0.70), mul(Z, 2.55))
flow_noise = noise(
    flow_position, 1.44, 3.5, 0.54, 0.54, "Longitudinal pigment flow"
)

flipper_mask = ramp(flipper_span, 0.005, 0.085)
body_mask = inv(flipper_mask)
tail_transition = ramp(S, 7.46, 7.91)

# Slate-grey skin with subdued warm brown areas.
color = mix(
    ramp(large_noise, 0.24, 0.78),
    (0.012, 0.019, 0.024, 1.0),
    (0.025, 0.028, 0.030, 1.0),
    "Dark slate and black-brown back"
)

color = mix(
    mul(ramp(flow_noise, 0.27, 0.76), 0.37),
    color,
    (0.033, 0.042, 0.049, 1.0)
)

side_gradient = mul(
    inv(ramp(H, -0.08, 0.82)),
    ramp(H, -0.86, -0.25)
)
side_gradient = mul(side_gradient, window(S, 1.50, 6.36, 0.77))
side_gradient = mul(side_gradient, body_mask)

color = mix(
    mul(side_gradient, 0.72),
    color,
    (0.082, 0.105, 0.117, 1.0),
    "Blue-grey adjoining flanks"
)

# Pale asymmetric chevron behind the head.
chevron_center = add(
    add(2.115, mul(AX, 1.72)),
    add(mul(X, 0.15), mul(centered(flow_noise), 0.24))
)
chevron_width = add(0.245, mul(AX, 0.41))
chevron_distance = div(
    absolute(sub(S, chevron_center)), chevron_width
)
chevron = inv(ramp(chevron_distance, 0.08, 1.45))
chevron = mul(chevron, ramp(H, -0.12, 0.59))
chevron = mul(chevron, body_mask)
chevron = mul(chevron, add(0.66, mul(centered(cloud_noise), 0.41)))

color = mix(
    mul(chevron, 0.65),
    color,
    (0.164, 0.202, 0.214, 1.0),
    "Soft sweeping shoulder chevron"
)

# A darker saddle nested inside the pale shoulder sweep.
saddle_center = add(
    add(2.65, mul(AX, 1.57)),
    mul(centered(flow_noise), 0.23)
)
saddle = inv(ramp(absolute(sub(S, saddle_center)), 0.09, 0.50))
saddle = mul(saddle, ramp(H, 0.09, 0.80))
color = mix(
    mul(saddle, 0.30),
    color,
    (0.017, 0.028, 0.035, 1.0)
)

# Curved pale flank blaze and a split trailing swirl.
sweep_center = add(
    sub(0.405, mul(sq(sub(S, 3.78)), 0.225)),
    add(mul(centered(flow_noise), 0.24), mul(X, 0.078))
)
sweep_width = add(0.24, mul(centered(large_noise), 0.13))
sweep = inv(ramp(
    div(absolute(sub(H, sweep_center)), sweep_width),
    0.10, 1.62
))
sweep = mul(sweep, window(S, 2.28, 5.30, 0.57))
sweep = mul(sweep, ramp(AX, 0.12, 0.45))
sweep = mul(sweep, body_mask)

color = mix(
    mul(sweep, 0.66),
    color,
    (0.242, 0.286, 0.296, 1.0),
    "Pale trailing flank swirl"
)

return_center = add(
    sub(-0.017, mul(sub(S, 4.12), 0.155)),
    mul(centered(flow_noise), 0.185)
)
return_sweep = inv(ramp(
    absolute(sub(H, return_center)), 0.035, 0.265
))
return_sweep = mul(return_sweep, window(S, 3.08, 5.95, 0.64))
return_sweep = mul(return_sweep, ramp(AX, 0.125, 0.40))
return_sweep = mul(return_sweep, body_mask)

color = mix(
    mul(return_sweep, 0.44),
    color,
    (0.200, 0.248, 0.260, 1.0)
)

# Countershading follows the jaw, chest, abdomen and narrowing peduncle.
boundary = add(
    -0.346,
    add(
        mul(inv(ramp(S, 1.26, 2.36)), 0.287),
        mul(ramp(S, 5.42, 7.43), 0.121)
    )
)
boundary = add(
    boundary,
    mul(window(S, 2.73, 3.89, 0.78), 0.105)
)
boundary = sub(
    boundary,
    mul(window(S, 4.28, 5.30, 0.62), 0.066)
)
boundary = add(
    boundary,
    add(
        mul(centered(flow_noise), 0.119),
        mul(centered(cloud_noise), 0.039)
    )
)

belly = inv(ramp(sub(H, boundary), -0.113, 0.096))
belly = mul(belly, body_mask)

belly_color = mix(
    ramp(large_noise, 0.23, 0.76),
    (0.592, 0.643, 0.637, 1.0),
    (0.822, 0.841, 0.804, 1.0),
    "Warm white ventral skin"
)
color = mix(belly, color, belly_color)

mottle = mul(
    ramp(cloud_noise, 0.44, 0.77),
    ramp(large_noise, 0.28, 0.69)
)
mottle = mul(mottle, inv(mul(belly, 0.76)))
color = mix(
    mul(mottle, 0.115),
    color,
    (0.166, 0.205, 0.214, 1.0),
    "Subtle diffuse skin mottling"
)

# The dorsal fluke surface stays dark through the hinge.
fluke_base = mix(
    ramp(large_noise, 0.20, 0.76),
    (0.020, 0.029, 0.035, 1.0),
    (0.032, 0.037, 0.039, 1.0)
)
fluke_upper = mul(tail_transition, ramp(H, -0.14, 0.15))
color = mix(mul(fluke_upper, 0.68), color, fluke_base)

# Distinct white pectoral bands with gently uneven natural boundaries.
flipper_color = mix(
    ramp(large_noise, 0.23, 0.75),
    (0.015, 0.025, 0.032, 1.0),
    (0.031, 0.040, 0.045, 1.0)
)
color = mix(flipper_mask, color, flipper_color)

band_coordinate = add(
    flipper_span,
    add(mul(centered(cloud_noise), 0.025), mul(X, 0.009))
)
band = mul(
    ramp(band_coordinate, 0.293, 0.327),
    inv(ramp(band_coordinate, 0.624, 0.661))
)
band = mul(band, flipper_mask)

band_color = mix(
    ramp(flow_noise, 0.25, 0.76),
    (0.752, 0.794, 0.782, 1.0),
    (0.903, 0.920, 0.885, 1.0)
)
color = mix(band, color, band_color, "Bright white pectoral bands")

# Soft old healed patches with irregular, filled boundaries.
upper_visible = ramp(H, 0.29, 0.69)
right_visible = mul(ramp(X, 0.12, 0.32), body_mask)
left_visible = mul(inv(ramp(X, -0.32, -0.12)), body_mask)

def old_scar(u, v, cu, cv, ru, rv, rotation, visibility, strength):
    du = sub(u, cu)
    dv = sub(v, cv)
    co = math.cos(rotation)
    si = math.sin(rotation)
    a = div(add(mul(du, co), mul(dv, si)), ru)
    b = div(sub(mul(dv, co), mul(du, si)), rv)
    d = add(sq(a), sq(b))
    d = add(d, mul(centered(fine_noise), 0.46))
    d = add(d, mul(centered(cloud_noise), 0.32))
    mark = inv(ramp(d, 0.05, 1.51))
    mark = mul(mark, visibility)
    mark = mul(mark, add(0.82, mul(centered(fine_noise), 0.42)))
    return mul(mark, strength)

scars = 0.0
for cs, cx, rs, rx, angle, strength in [
    (2.189, -0.244, 0.050, 0.040, 0.58, 0.25),
    (3.612,  0.292, 0.083, 0.063, -0.47, 0.32),
    (3.705,  0.236, 0.028, 0.022, 0.28, 0.17),
    (4.967, -0.119, 0.046, 0.037, 1.05, 0.20),
    (6.355, -0.078, 0.036, 0.029, 0.57, 0.17),
]:
    scars = maximum(
        scars,
        old_scar(S, X, cs, cx, rs, rx, angle, upper_visible, strength)
    )

for cs, cz, rs, rz, angle, visibility, strength in [
    (2.761,  0.106, 0.071, 0.053, 0.19, right_visible, 0.27),
    (3.876,  0.241, 0.047, 0.039, -0.51, left_visible, 0.25),
    (4.798, -0.006, 0.084, 0.061, 0.28, right_visible, 0.23),
    (5.829,  0.097, 0.040, 0.032, -0.34, left_visible, 0.21),
]:
    scars = maximum(
        scars,
        old_scar(S, Z, cs, cz, rs, rz, angle, visibility, strength)
    )

color = mix(
    scars, color, (0.329, 0.360, 0.347, 1.0),
    "Old irregular healed scars"
)

# Long broad healed scratches with soft continuous ends.
def scratch(u, v, u0, v0, u1, v1, bend, radius, visibility, strength):
    dx = u1 - u0
    dy = v1 - v0
    length = math.hypot(dx, dy)
    dx /= length
    dy /= length

    a = sub(u, u0)
    b = sub(v, v0)
    along = add(mul(a, dx), mul(b, dy))
    across = sub(mul(b, dx), mul(a, dy))
    t = sat(div(along, length))
    curve = mul(mul(t, inv(t)), 4.0 * bend)
    across = sub(across, curve)
    across = add(across, mul(centered(fine_noise), 0.005))

    overhang = maximum(
        maximum(mul(along, -1.0), sub(along, length)), 0.0
    )
    d2 = add(sq(across), sq(overhang))
    width = mul(radius, add(0.86, mul(mul(t, inv(t)), 0.56)))
    mark = inv(ramp(div(d2, sq(width)), 0.025, 1.55))
    fade = mul(
        ramp(along, -radius, length * 0.147),
        inv(ramp(along, length * 0.785, length + radius))
    )
    mark = mul(mark, fade)
    mark = mul(mark, visibility)
    return mul(mark, strength)

scratches = 0.0
for s0, x0, s1, x1, bend, radius, strength in [
    (2.697, -0.363, 3.417, -0.160, 0.043, 0.0210, 0.255),
    (4.285,  0.303, 4.849,  0.096, -0.037, 0.0185, 0.193),
    (5.983, -0.145, 6.579, -0.085, 0.016, 0.0180, 0.180),
]:
    scratches = maximum(
        scratches,
        scratch(S, X, s0, x0, s1, x1, bend, radius, upper_visible, strength)
    )

for s0, z0, s1, z1, bend, radius, visibility, strength in [
    (2.276, 0.115, 2.749, 0.222, -0.034, 0.020, left_visible, 0.225),
    (3.839, 0.271, 4.598, 0.099, 0.045, 0.022, right_visible, 0.249),
    (5.031, 0.045, 5.468, 0.171, -0.027, 0.018, left_visible, 0.171),
]:
    scratches = maximum(
        scratches,
        scratch(S, Z, s0, z0, s1, z1, bend, radius, visibility, strength)
    )

color = mix(
    scratches, color, (0.385, 0.417, 0.404, 1.0),
    "Faded continuous healed scratches"
)

# Closed mouth line follows the recessed jaw geometry.
mouth_extent = mul(
    ramp(S, 0.018, 0.084),
    inv(ramp(S, 1.647, 1.777))
)
mouth = mul(
    inv(ramp(absolute(lip_distance), 0.0038, 0.0165)),
    mouth_extent
)
mouth_shadow = mul(
    inv(ramp(absolute(lip_distance), 0.011, 0.043)),
    mouth_extent
)

color = mix(
    mul(mouth_shadow, 0.39), color, (0.039, 0.040, 0.039, 1.0)
)
color = mix(
    mouth, color, (0.0065, 0.0080, 0.0085, 1.0),
    "Long closed jaw crease"
)

# Small dark eyes with a warm iris, raised eyelid and recessed socket.
eye_s = sub(S, 1.862)
eye_z = add(sub(Z, -0.014), mul(eye_s, 0.115))
eye_d = add(sq(div(eye_s, 0.040)), sq(div(eye_z, 0.022)))
eye_side = ramp(AX, 0.40, 0.53)
eye = mul(inv(ramp(eye_d, 0.48, 1.09)), eye_side)
lid = mul(inv(ramp(eye_d, 0.88, 4.10)), eye_side)
lid_edge = mul(
    mul(ramp(eye_d, 0.83, 1.27), inv(ramp(eye_d, 1.27, 2.88))),
    eye_side
)
pupil = mul(inv(ramp(eye_d, 0.08, 0.48)), eye_side)

color = mix(
    mul(lid, 0.72), color, (0.034, 0.040, 0.042, 1.0)
)
color = mix(
    mul(lid_edge, 0.30), color, (0.113, 0.108, 0.090, 1.0)
)
color = mix(
    eye, color, (0.013, 0.010, 0.007, 1.0)
)
color = mix(
    pupil, color, (0.0025, 0.0034, 0.0035, 1.0),
    "Small natural dark eye"
)

# Paired slightly divergent curved nostrils.
nostril_t = div(sub(S, 1.644), 0.119)
nostril_curve = add(
    0.061,
    add(mul(nostril_t, 0.020), mul(sub(1.0, sq(nostril_t)), 0.011))
)
nostril_across = div(sub(AX, nostril_curve), 0.022)
nostril_d = add(sq(nostril_across), sq(nostril_t))
nostril_top = ramp(Z, 0.331, 0.413)
nostril = mul(inv(ramp(nostril_d, 0.23, 1.10)), nostril_top)
nostril_rim = mul(
    mul(
        ramp(nostril_d, 0.66, 1.19),
        inv(ramp(nostril_d, 1.19, 3.10))
    ),
    nostril_top
)
color = mix(
    mul(nostril_rim, 0.23), color, (0.099, 0.112, 0.110, 1.0)
)
color = mix(
    nostril, color, (0.0032, 0.0042, 0.0045, 1.0),
    "Paired recessed blowholes"
)

# Approximately fifty fine longitudinal ventral throat grooves.
# Their spacing, curvature, prominence and termination are deliberately varied.
ventral_coord = absolute(throat_coordinate)
pleat_vector = combine(
    mul(throat_coordinate, 7.75),
    mul(S, 0.68),
    1.387
)
pleat_noise = noise(
    pleat_vector, 1.0, 2.5, 0.54, 0.19, "Irregular throat pleat paths"
)
pleat_end_noise = noise(
    combine(mul(throat_coordinate, 12.7), 2.21, 0.593),
    1.0, 2.0, 0.51, 0.0
)
pleat_phase = add(
    mul(throat_coordinate, 25.25),
    add(
        mul(centered(pleat_noise), 0.62),
        mul(mul(throat_coordinate, centered(flow_noise)), 0.44)
    )
)
pleat_wave = calc('COSINE', mul(pleat_phase, 2.0 * PI))
pleat_wave = calc('POWER', maximum(pleat_wave, 0.0), 2.25)

pleat_limit = sub(1.005, mul(ramp(S, 1.55, 3.82), 0.181))
pleat_end = add(
    sub(3.84, mul(ventral_coord, 0.41)),
    mul(centered(pleat_end_noise), 0.51)
)
pleat_mask = mul(
    ramp(S, 0.119, 0.490),
    inv(ramp(sub(S, pleat_end), -0.29, 0.12))
)
pleat_mask = mul(
    pleat_mask,
    inv(ramp(sub(ventral_coord, pleat_limit), -0.074, 0.040))
)
pleat_mask = mul(pleat_mask, inv(ramp(H, -0.155, -0.018)))
pleat_mask = mul(pleat_mask, body_mask)

pleats = mul(
    mul(pleat_wave, pleat_mask),
    add(0.613, mul(pleat_noise, 0.49))
)

# Broad wet highlights with localized variations in surface roughness.
roughness = add(
    0.225,
    add(
        mul(centered(flow_noise), 0.040),
        mul(centered(fine_noise), 0.018)
    )
)
roughness = add(roughness, mul(belly, 0.024))
roughness = add(roughness, mul(scars, 0.085))
roughness = add(roughness, mul(scratches, 0.066))
roughness = sub(roughness, mul(eye, 0.175))
roughness = add(roughness, mul(nostril, 0.071))
roughness = maximum(0.122, minimum(0.418, roughness))

relief = add(
    mul(centered(micro_noise), 0.043),
    mul(centered(fine_noise), 0.025)
)
relief = sub(relief, mul(pleats, 0.48))
relief = sub(relief, mul(mouth, 0.70))
relief = sub(relief, mul(nostril, 1.0))
relief = add(relief, mul(nostril_rim, 0.26))
relief = add(relief, mul(lid_edge, 0.37))
relief = add(relief, mul(eye, 0.42))
relief = sub(relief, mul(scratches, 0.086))
relief = sub(relief, mul(scars, 0.052))

bump = node("ShaderNodeBump", "Shallow wet skin and throat relief")
bump.inputs["Strength"].default_value = 0.70
bump.inputs["Distance"].default_value = 0.0047
connect(relief, bump.inputs["Height"])

shader = node("ShaderNodeBsdfPrincipled", "Wet minke whale skin")
shader.inputs["Metallic"].default_value = 0.0
connect(color, shader.inputs["Base Color"])
connect(roughness, shader.inputs["Roughness"])
links.new(bump.outputs["Normal"], shader.inputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Single skin surface")
links.new(shader.outputs["BSDF"], output.inputs["Surface"])

shader.location = (node_number // 20 * 212 - 3150, 230)
output.location = (shader.location.x + 330, 230)
bump.location = (shader.location.x - 235, -215)


# ---------------------------------------------------------------------------
# Main continuous anatomical loft.
# ---------------------------------------------------------------------------

body = Surface()

stations = [
    0.034, 0.100, 0.205, 0.360, 0.560, 0.770, 0.980,
    1.180, 1.335, 1.445, 1.515, 1.570, 1.636, 1.704,
    1.766, 1.820, 1.860, 1.890, 1.970, 2.065, 2.190,
    2.340, 2.495, 2.720, 2.905, 3.240, 3.600, 3.960,
    4.310, 4.625, 4.900, 5.090, 5.250, 5.430, 5.600,
    5.780, 5.940, 6.045, 6.245, 6.480, 6.710, 6.950,
    7.155, 7.330, 7.480, 7.585, 7.665, 7.726, 7.778,
    7.810
]

full_indices = list(range(21))
nose_indices = [0, 1, 4, 6, 8, 10, 11, 12, 13, 14, 16, 18, 20]
tail_indices = [0, 1, 3, 5, 7, 9, 10, 11, 13, 15, 17, 19, 20]

mid_x = [
    0.000, 0.146, 0.290, 0.431, 0.562, 0.680, 0.790,
    0.879, 0.946, 0.986, 1.000, 0.993, 0.972, 0.937,
    0.875, 0.780, 0.657, 0.511, 0.350, 0.178, 0.000
]
mid_z = [
    1.000, 0.990, 0.960, 0.911, 0.843, 0.754, 0.643,
    0.510, 0.357, 0.188, 0.012, -0.140, -0.263, -0.373,
    -0.505, -0.638, -0.765, -0.867, -0.942, -0.986, -1.000
]

head_x = [
    0.000, 0.057, 0.126, 0.195, 0.287, 0.416, 0.551,
    0.683, 0.805, 0.897, 0.952, 0.938, 0.984, 1.000,
    0.977, 0.916, 0.811, 0.660, 0.464, 0.238, 0.000
]
head_z = [
    1.000, 0.982, 0.972, 0.962, 0.942, 0.899, 0.824,
    0.710, 0.541, 0.324, 0.073, 0.000, -0.065, -0.171,
    -0.324, -0.481, -0.647, -0.789, -0.904, -0.975, -1.000
]

keel_x = [
    0.000, 0.153, 0.302, 0.446, 0.580, 0.700, 0.803,
    0.888, 0.949, 0.987, 1.000, 0.987, 0.949, 0.888,
    0.803, 0.700, 0.580, 0.446, 0.302, 0.153, 0.000
]
keel_z = [
    1.000, 0.891, 0.793, 0.702, 0.613, 0.516, 0.416,
    0.315, 0.211, 0.105, 0.000, -0.105, -0.211, -0.315,
    -0.416, -0.516, -0.613, -0.702, -0.793, -0.891, -1.000
]

throat_values = [
    2.000, 1.920, 1.840, 1.760, 1.680, 1.600, 1.520,
    1.440, 1.360, 1.280, 1.200, 1.105, 1.015, 0.933,
    0.810, 0.680, 0.550, 0.418, 0.282, 0.142, 0.000
]

def body_point(s, j):
    if s >= HINGE:
        d = (s - HINGE) / HINGE_RADIUS
        radius_factor = math.sqrt(max(0.0, 1.0 - d * d))
        angle = PI * j / 20.0
        return (
            0.124 * radius_factor * math.sin(angle),
            HINGE_RADIUS * radius_factor * math.cos(angle),
            radius_factor * math.cos(angle)
        )

    width = width_at(s)
    top = top_at(s)
    bottom = bottom_at(s)
    lip = lip_at(s)

    head_mix = 1.0 - smooth(1.490, 2.065, s)
    keel_mix = (
        smooth(5.54, 6.96, s)
        * (1.0 - smooth(7.155, 7.665, s))
    )
    round_mix = smooth(7.24, 7.665, s)

    xf = lerp(mid_x[j], keel_x[j], keel_mix)
    hf = lerp(mid_z[j], keel_z[j], keel_mix)

    angle = PI * j / 20.0
    xf = lerp(xf, math.sin(angle), round_mix)
    hf = lerp(hf, math.cos(angle), round_mix)

    trunk_x = width * xf
    trunk_z = hf * (top if hf >= 0.0 else bottom)

    hx = width * head_x[j]
    if j <= 11:
        hz = lip + (top - lip) * head_z[j]
    else:
        hz = lip + (bottom + lip) * head_z[j]

    if j == 10:
        hz = lip + min(0.026, max(0.006, (top - lip) * 0.070))
    elif j == 12:
        hz = lip - min(0.027, max(0.006, (bottom + lip) * 0.062))

    x = lerp(trunk_x, hx, head_mix)
    z = lerp(trunk_z, hz, head_mix)
    h = lerp(hf, head_z[j], head_mix)

    # A single tapered central rostral ridge.
    if j <= 7:
        ridge = (
            0.024
            * smooth(0.070, 0.400, s)
            * (1.0 - smooth(1.335, 1.570, s))
        )
        ridge_shape = [1.0, 0.43, 0.119, 0.028, 0.0, 0.0, 0.0, 0.0]
        z += ridge * ridge_shape[j]

    # Sculpt the nostril beds into the skull.
    if j <= 6 and 1.335 <= s <= 1.970:
        t = (s - 1.644) / 0.119
        nt = clamp(t, -1.0, 1.0)
        nostril_x = 0.061 + 0.020 * nt + 0.011 * (1.0 - nt * nt)
        adaptation = smooth(1.445, 1.570, s) * (1.0 - smooth(1.704, 1.820, s))

        if j == 1:
            x = lerp(x, nostril_x * 0.46, adaptation)
        elif j == 2:
            x = lerp(x, nostril_x, adaptation)
        elif j == 3:
            x = lerp(x, nostril_x + 0.035, adaptation)

        guard = 0.033 * bell(s, 1.528, 0.116) * bell(x, 0.0, 0.178)
        upper_rim = 0.011 * bell(s, 1.754, 0.079) * bell(x, 0.0, 0.140)
        cavity = 0.022 * bell(s, 1.645, 0.094) * bell(x, nostril_x, 0.025)
        z += guard + upper_rim - cavity

    # Gentle orbital recess surrounding a very small embedded eye.
    if 8 <= j <= 13 and 1.636 <= s <= 2.190:
        orbital_mix = bell(s, 1.862, 0.092)
        if j == 9:
            z = lerp(z, 0.067, 0.65 * orbital_mix)
        elif j == 10:
            z = lerp(z, -0.014, 0.95 * orbital_mix)
        elif j == 11:
            z = lerp(z, -0.075, 0.63 * orbital_mix)
        orbital = bell(s, 1.862, 0.104) * bell(z, -0.014, 0.078)
        eyeball = bell(s, 1.862, 0.039) * bell(z, -0.014, 0.032)
        x += -0.0085 * orbital + 0.0105 * eyeball

    # Broaden the dorsal insertion into a muscular, smoothly faired base.
    dorsal_zone = smooth(4.90, 5.25, s) * (1.0 - smooth(5.94, 6.245, s))
    if j == 1:
        x += width * 0.088 * dorsal_zone
        z -= top * 0.015 * dorsal_zone
    elif j == 2:
        x += width * 0.041 * dorsal_zone
        z -= top * 0.012 * dorsal_zone

    return x, z, h


rings = []
indices_by_ring = []

for s in stations:
    if s <= 0.205:
        indices = nose_indices
    elif s >= 6.480:
        indices = tail_indices
    else:
        indices = full_indices

    indices_by_ring.append(indices)
    ring = {}
    sections = {j: body_point(s, j) for j in indices}

    lip_index = indices.index(11)
    distances = {11: 0.0}

    for k in range(lip_index - 1, -1, -1):
        j = indices[k]
        j2 = indices[k + 1]
        a = sections[j]
        b = sections[j2]
        distances[j] = distances[j2] + math.hypot(a[0] - b[0], a[1] - b[1])

    for k in range(lip_index + 1, len(indices)):
        j = indices[k]
        j2 = indices[k - 1]
        a = sections[j]
        b = sections[j2]
        distances[j] = distances[j2] - math.hypot(a[0] - b[0], a[1] - b[1])

    for sign in (1, -1):
        for j in indices:
            if sign == -1 and j in (0, 20):
                ring[(sign, j)] = ring[(1, j)]
                continue

            x, z, h = sections[j]
            if j in (0, 20):
                x = 0.0

            throat = sign * throat_values[j]
            if j == 0:
                throat = 2.0
            elif j == 20:
                throat = 0.0

            ring[(sign, j)] = body.vertex(
                sign * x, s, z,
                lip=distances[j],
                span=0.0,
                throat=throat,
                height=h
            )

    rings.append(ring)

station_index = {s: i for i, s in enumerate(stations)}
dorsal_start = station_index[5.090]
dorsal_end = station_index[6.045]
flipper_start = station_index[2.065]
flipper_end = station_index[2.495]

def omitted_panel(i, j0, j1):
    if dorsal_start <= i < dorsal_end and j0 == 0 and j1 == 1:
        return True
    if flipper_start <= i < flipper_end and j0 >= 11 and j1 <= 13:
        return True
    return False

# Stitch the reduced contours directly into the denser anatomical regions.
for i in range(len(stations) - 1):
    a = rings[i]
    b = rings[i + 1]
    ia = indices_by_ring[i]
    ib = indices_by_ring[i + 1]
    common = sorted(set(ia).intersection(ib))

    for sign in (1, -1):
        for k in range(len(common) - 1):
            j0 = common[k]
            j1 = common[k + 1]

            if omitted_panel(i, j0, j1):
                continue

            aa = [j for j in ia if j0 <= j <= j1]
            bb = [j for j in ib if j0 <= j <= j1]

            if len(aa) == 2 and len(bb) == 2:
                body.face(
                    a[(sign, j0)], a[(sign, j1)],
                    b[(sign, j1)], b[(sign, j0)]
                )

            elif len(aa) > 2:
                middle = len(aa) // 2
                for q in range(middle):
                    body.face(
                        a[(sign, aa[q])],
                        a[(sign, aa[q + 1])],
                        b[(sign, j0)]
                    )
                body.face(
                    a[(sign, aa[middle])],
                    b[(sign, j1)],
                    b[(sign, j0)]
                )
                for q in range(middle, len(aa) - 1):
                    body.face(
                        a[(sign, aa[q])],
                        a[(sign, aa[q + 1])],
                        b[(sign, j1)]
                    )

            else:
                middle = len(bb) // 2
                for q in range(middle):
                    body.face(
                        b[(sign, bb[q + 1])],
                        b[(sign, bb[q])],
                        a[(sign, j0)]
                    )
                body.face(
                    b[(sign, bb[middle])],
                    a[(sign, j0)],
                    a[(sign, j1)]
                )
                for q in range(middle, len(bb) - 1):
                    body.face(
                        b[(sign, bb[q + 1])],
                        b[(sign, bb[q])],
                        a[(sign, j1)]
                    )

def ring_perimeter(ring, indices):
    return (
        [ring[(1, j)] for j in indices]
        + [ring[(-1, j)] for j in reversed(indices[1:-1])]
    )

snout = body.vertex(
    0.0, 0.0, -0.037,
    lip=-0.003, throat=0.0, height=-0.055
)
body.cap(ring_perimeter(rings[0], nose_indices), snout)

peduncle_pole = body.vertex(
    0.0, HINGE + HINGE_RADIUS, 0.0,
    lip=1.0, throat=2.0, height=0.0
)
body.cap(ring_perimeter(rings[-1], tail_indices), peduncle_pole)

# Seam hints divide the long curved skin into compact bake panels.
# The mesh remains continuous and no UV layer is created.
for sign in (1, -1):
    path = [snout]
    path.extend(ring[(sign, 10)] for ring in rings)
    path.append(peduncle_pole)
    body.seam_path(path)

for station in (1.970, 4.310, 6.245):
    i = station_index[station]
    body.seam_path(
        ring_perimeter(rings[i], indices_by_ring[i]),
        closed=True
    )


# ---------------------------------------------------------------------------
# Dorsal fin grown directly from the dorsal opening.
# ---------------------------------------------------------------------------

dorsal_boundary = (
    [rings[dorsal_start][(1, 0)]]
    + [rings[i][(1, 1)] for i in range(dorsal_start, dorsal_end + 1)]
    + [rings[dorsal_end][(1, 0)]]
    + [rings[i][(-1, 1)] for i in range(dorsal_end, dorsal_start - 1, -1)]
)
assert len(dorsal_boundary) == 16

dorsal_u = [0.0, 0.059, 0.190, 0.363, 0.554, 0.741, 0.887, 0.970, 1.0]
dorsal_thickness = [0.0, 0.607, 0.943, 1.0, 0.846, 0.565, 0.286, 0.109, 0.0]

# Gradually swept leading edge and concave trailing hook.
dorsal_sections = [
    (5.191, 5.944, 0.560, 0.445, 0.0770),
    (5.287, 5.873, 0.580, 0.479, 0.0610),
    (5.373, 5.822, 0.624, 0.535, 0.0495),
    (5.460, 5.807, 0.686, 0.610, 0.0395),
    (5.565, 5.830, 0.751, 0.680, 0.0302),
    (5.675, 5.881, 0.800, 0.735, 0.0225),
    (5.784, 5.940, 0.828, 0.775, 0.0165),
    (5.877, 5.981, 0.838, 0.807, 0.0105),
    (5.942, 5.994, 0.836, 0.824, 0.0058),
]

previous = dorsal_boundary
dorsal_front_path = [previous[0]]
dorsal_rear_path = [previous[8]]
body.seam_path(dorsal_boundary, closed=True)

for number, (front, rear, zfront, zrear, halfwidth) in enumerate(dorsal_sections):
    loop = []
    contour = [(1, j) for j in range(9)] + [(-1, j) for j in range(7, 0, -1)]

    for sign, j in contour:
        u = dorsal_u[j]
        s = lerp(front, rear, u)
        z = lerp(zfront, zrear, u)
        z += 0.0045 * math.sin(PI * u) * (1.0 - number / 9.0)
        x = sign * halfwidth * dorsal_thickness[j]
        x += 0.0065 * smooth(0.49, 0.84, z)

        loop.append(body.vertex(
            x, s, z,
            lip=1.0, throat=2.0, height=1.0
        ))

    body.bridge(previous, loop)
    dorsal_front_path.append(loop[0])
    dorsal_rear_path.append(loop[8])
    previous = loop

fin_tip = body.vertex(
    0.0065, 5.995, 0.831,
    lip=1.0, throat=2.0, height=1.0
)
body.cap(previous, fin_tip)

dorsal_front_path.append(fin_tip)
dorsal_rear_path.append(fin_tip)
body.seam_path(dorsal_front_path)
body.seam_path(dorsal_rear_path)


# ---------------------------------------------------------------------------
# Pectoral flippers integrated into the shoulder topology.
# ---------------------------------------------------------------------------

pectoral_u = [0.0, 0.086, 0.322, 0.662, 0.918, 1.0]
pectoral_thick = [0.0, 0.703, 1.0, 0.775, 0.342, 0.0]

pectoral_sections = [
    (0.652, 2.282, -0.181, 0.406, 0.0670, 0.041),
    (0.697, 2.317, -0.205, 0.395, 0.0570, 0.103),
    (0.764, 2.377, -0.244, 0.390, 0.0500, 0.197),
    (0.847, 2.460, -0.292, 0.385, 0.0430, 0.312),
    (0.935, 2.558, -0.343, 0.367, 0.0370, 0.440),
    (1.030, 2.668, -0.398, 0.330, 0.0310, 0.579),
    (1.119, 2.778, -0.447, 0.280, 0.0250, 0.714),
    (1.193, 2.883, -0.488, 0.210, 0.0185, 0.832),
    (1.250, 2.968, -0.516, 0.128, 0.0115, 0.921),
    (1.285, 3.021, -0.532, 0.057, 0.0058, 0.973),
]

for sign in (1, -1):
    boundary = (
        [rings[flipper_start][(sign, 12)]]
        + [rings[i][(sign, 11)] for i in range(flipper_start, flipper_end + 1)]
        + [rings[flipper_end][(sign, 12)]]
        + [rings[i][(sign, 13)] for i in range(flipper_end, flipper_start - 1, -1)]
    )
    assert len(boundary) == 10

    previous = boundary
    leading_path = [boundary[0]]
    trailing_path = [boundary[5]]
    body.seam_path(boundary, closed=True)

    for xcenter, scenter, zcenter, chord, thickness, span in pectoral_sections:
        loop = []
        contour = [(1, j) for j in range(6)] + [(-1, j) for j in range(4, 0, -1)]

        for side, j in contour:
            u = pectoral_u[j]
            offset = (u - 0.5) * chord
            s = scenter + offset
            x = xcenter + offset * lerp(0.11, -0.085, span)
            z = zcenter - offset * lerp(0.20, 0.075, span)
            z += side * thickness * pectoral_thick[j]
            z += 0.009 * math.sin(PI * u) * (1.0 - span)

            if sign < 0:
                z += 0.015 * span * span
                s -= 0.012 * span * span

            loop.append(body.vertex(
                sign * x, s, z,
                lip=1.0, span=span, throat=1.5,
                height=-0.29 + side * 0.055
            ))

        body.bridge(previous, loop)
        leading_path.append(loop[0])
        trailing_path.append(loop[5])
        previous = loop

    tip = body.vertex(
        sign * 1.300,
        3.067 - (0.012 if sign < 0 else 0.0),
        -0.540 + (0.015 if sign < 0 else 0.0),
        lip=1.0, span=1.0, throat=1.5, height=-0.29
    )

    body.cap(previous, tip)
    leading_path.append(tip)
    trailing_path.append(tip)
    body.seam_path(leading_path)
    body.seam_path(trailing_path)


# ---------------------------------------------------------------------------
# The flukes form one closed articulated surface.
# A rounded buried root overlaps the closed, concentric peduncle.
# ---------------------------------------------------------------------------

flukes = Surface()

# Half span, leading station, trailing station, half thickness, center height.
wing_sections = [
    (0.000, 7.510, 8.365, 0.1565,  0.000),
    (0.044, 7.521, 8.453, 0.1465,  0.000),
    (0.096, 7.563, 8.500, 0.1030,  0.000),
    (0.145, 7.622, 8.497, 0.0780, -0.001),
    (0.215, 7.654, 8.480, 0.0670, -0.003),
    (0.350, 7.697, 8.432, 0.0560, -0.006),
    (0.545, 7.769, 8.361, 0.0450, -0.010),
    (0.745, 7.871, 8.311, 0.0350, -0.011),
    (0.890, 7.976, 8.300, 0.0260, -0.004),
    (1.000, 8.102, 8.318, 0.0180,  0.010),
    (1.070, 8.214, 8.344, 0.0110,  0.025),
    (1.095, 8.285, 8.343, 0.0055,  0.034),
]

wing_u = [0.000, 0.038, 0.135, 0.276, 0.463, 0.664, 0.834, 0.957, 1.000]
wing_t = [0.000, 0.571, 0.921, 1.000, 0.854, 0.598, 0.319, 0.120, 0.000]

def wing_loop(sign, index):
    x, front, rear, thickness, zcenter = wing_sections[index]
    contour = [(1, j) for j in range(9)] + [(-1, j) for j in range(7, 0, -1)]
    result = []

    for side, j in contour:
        u = wing_u[j]
        s = lerp(front, rear, u)
        thickness_factor = wing_t[j]

        camber = (
            0.009 * math.sin(PI * u) * smooth(0.10, 0.47, x)
            - 0.0085 * u * u * (1.0 - smooth(0.65, 1.10, x))
        )

        if index <= 2:
            radius = HINGE - front
            root_stations = [
                front,
                HINGE - radius * 0.790,
                HINGE - radius * 0.370,
                HINGE,
                HINGE + 0.061,
                HINGE + (rear - HINGE) * 0.323,
                HINGE + (rear - HINGE) * 0.643,
                HINGE + (rear - HINGE) * 0.895,
                rear,
            ]
            root_thickness = [
                0.000, 0.605, 0.925, 1.000, 0.946,
                0.638, 0.332, 0.115, 0.000
            ]
            s = root_stations[j]
            thickness_factor = root_thickness[j]
            camber *= smooth(HINGE, 7.98, s)

        elif index == 3:
            transition_stations = [
                front, 7.641, 7.675, 7.739, 7.860,
                8.038, 8.240, 8.421, rear
            ]
            s = transition_stations[j]
            thickness_factor = [
                0.0, 0.538, 0.884, 1.0, 0.870,
                0.584, 0.281, 0.109, 0.0
            ][j]

        z = zcenter + camber + side * thickness * thickness_factor

        root_height = z / HINGE_RADIUS
        wing_height = side * thickness_factor
        h = lerp(root_height, wing_height, smooth(0.096, 0.350, x))

        if j in (0, 8):
            h = lerp(root_height, 0.035, smooth(0.096, 0.350, x))

        result.append(flukes.vertex(
            sign * x, s, z,
            lip=1.0, span=0.0, throat=2.0, height=h
        ))

    return result

center_loop = wing_loop(1, 0)

for sign in (1, -1):
    previous = center_loop
    leading_path = [center_loop[0]]
    trailing_path = [center_loop[8]]

    for i in range(1, len(wing_sections)):
        current = wing_loop(sign, i)
        flukes.bridge(previous, current)
        leading_path.append(current[0])
        trailing_path.append(current[8])
        previous = current

    tip = flukes.vertex(
        sign * 1.100, 8.330, 0.037,
        lip=1.0, span=0.0, throat=2.0, height=0.035
    )
    flukes.cap(previous, tip)

    leading_path.append(tip)
    trailing_path.append(tip)
    flukes.seam_path(leading_path)
    flukes.seam_path(trailing_path)


# ---------------------------------------------------------------------------
# Final objects, shared skin material and transverse articulation.
# ---------------------------------------------------------------------------

whale = body.make_object("MinkeWhale", material)

moving_flukes = flukes.make_object(
    "Move_Flukes", material, origin=(0.0, HINGE_Y, 0.0)
)

moving_flukes.parent = whale
moving_flukes.matrix_parent_inverse = mathutils.Matrix.Identity(4)
moving_flukes.location = (0.0, HINGE_Y, 0.0)
moving_flukes.rotation_mode = 'XYZ'
moving_flukes.rotation_euler = (0.0, 0.0, 0.0)

# Local X rotates the flukes 20 degrees above or below the neutral pose.
# Neither object requires a geometry modifier or a separate texture set.

triangle_count = 0

for obj in (whale, moving_flukes):
    obj.data.calc_loop_triangles()
    triangle_count += len(obj.data.loop_triangles)

    assert len(obj.data.materials) == 1
    assert obj.data.materials[0] == material
    assert len(obj.data.uv_layers) == 0
    assert all(p.use_smooth for p in obj.data.polygons)

assert triangle_count <= 5000, "Triangle budget exceeded"

world_y = [
    vertex.co.y + obj.location.y
    for obj in (whale, moving_flukes)
    for vertex in obj.data.vertices
]

world_x = [
    vertex.co.x + obj.location.x
    for obj in (whale, moving_flukes)
    for vertex in obj.data.vertices
]

assert abs(min(world_y) + HALF_LENGTH) < 0.00001
assert abs(max(world_y) - HALF_LENGTH) < 0.00001
assert abs(max(world_y) - min(world_y) - LENGTH) < 0.00001
assert abs(max(world_x) + min(world_x)) < 0.00001
assert abs(max(v.co.x for v in moving_flukes.data.vertices) - 1.100) < 0.00001
assert abs(min(v.co.x for v in moving_flukes.data.vertices) + 1.100) < 0.00001
