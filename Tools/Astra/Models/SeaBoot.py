import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731904)

# SeaBoot
# Construction coordinates are millimetres relative to the centre of the cuff.
# The finished mesh uses metres, with the cuff at Z=0 and tread at Z=-0.455.

V = Vector
sin = math.sin
cos = math.cos
pi = math.pi
tau = 2.0 * pi

# ---------------------------------------------------------------------------
# Procedural materials
# ---------------------------------------------------------------------------

materials = []


class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()

        self.output = self.node("ShaderNodeOutputMaterial", 1150, 100)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 875, 100)
        self.links.new(self.bsdf.outputs["BSDF"], self.output.inputs["Surface"])
        self.bsdf.inputs["Metallic"].default_value = 0.0

        self.tex = self.node("ShaderNodeTexCoord", -1800, 350)
        self.p = self.tex.outputs["Object"]

        sep = self.node("ShaderNodeSeparateXYZ", -1590, 610)
        self.put(sep.inputs[0], self.p)
        self.z = sep.outputs["Z"]

        attr = self.node("ShaderNodeAttribute", -1590, -650)
        attr.attribute_name = "rub"
        self.rub = attr.outputs["Fac"]

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind, x=0, y=0):
        n = self.nodes.new(kind)
        n.location = (x, y)
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=0.0, x=-400, y=0, clamp=False):
        n = self.node("ShaderNodeMath", x, y)
        n.operation = operation
        n.use_clamp = clamp
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def mul(self, a, b, x=-400, y=0):
        return self.math("MULTIPLY", a, b, x, y)

    def add(self, a, b, x=-400, y=0):
        return self.math("ADD", a, b, x, y)

    def scale_vector(self, p, scale, x=-1400, y=0):
        n = self.node("ShaderNodeVectorMath", x, y)
        n.operation = "MULTIPLY"
        self.put(n.inputs[0], p)
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def vector_add(self, a, b, x=-1000, y=0):
        n = self.node("ShaderNodeVectorMath", x, y)
        n.operation = "ADD"
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.6, distortion=0.0,
              p=None, x=-1200, y=0, color=False):
        n = self.node("ShaderNodeTexNoise", x, y)
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.p if p is None else p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Color" if color else "Fac"]

    def remap(self, a, lo, hi, out_lo=0.0, out_hi=1.0,
              x=-700, y=0):
        n = self.node("ShaderNodeMapRange", x, y)
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        self.put(n.inputs["Value"], a)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = out_lo
        n.inputs["To Max"].default_value = out_hi
        return n.outputs[0]

    def mix(self, f, a, b, x=0, y=0):
        n = self.node("ShaderNodeMixRGB", x, y)
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], f)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def ramp(self, value, stops, x=-400, y=0):
        n = self.node("ShaderNodeValToRGB", x, y)
        r = n.color_ramp
        r.interpolation = 'EASE'
        r.elements[0].position = stops[0][0]
        r.elements[0].color = (*stops[0][1], 1.0)
        r.elements[1].position = stops[-1][0]
        r.elements[1].color = (*stops[-1][1], 1.0)
        for t, c in stops[1:-1]:
            e = r.elements.new(t)
            e.color = (*c, 1.0)
        self.put(n.inputs[0], value)
        return n.outputs[0]

    def bump(self, height, distance, strength, normal=None,
             invert=False, x=480, y=-420):
        n = self.node("ShaderNodeBump", x, y)
        n.invert = invert
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self.put(n.inputs["Height"], height)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs["Normal"]

    def finish(self, color, roughness, normal=None):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)


def rubber_material(name, reinforced=False):
    s = Surface(name, (0.068, 0.090, 0.037))

    field = s.noise(8.5, 5.0, 0.67, 0.36, x=-1430, y=390)
    bloom = s.noise(39.0, 4.0, 0.69, 0.21, x=-1430, y=120)
    grain = s.noise(610.0, 2.0, 0.58, x=-1430, y=-170)

    if reinforced:
        tones = [
            (0.18, (0.012, 0.019, 0.010)),
            (0.42, (0.026, 0.039, 0.016)),
            (0.66, (0.044, 0.060, 0.024)),
            (0.85, (0.075, 0.083, 0.039)),
        ]
    else:
        tones = [
            (0.18, (0.018, 0.029, 0.013)),
            (0.41, (0.040, 0.061, 0.022)),
            (0.62, (0.067, 0.089, 0.034)),
            (0.83, (0.101, 0.111, 0.053)),
        ]

    color = s.ramp(field, tones, -970, 530)

    # Long gravity-driven wet runnels with broken edges.
    flow_coord = s.scale_vector(s.p, (1.0, 1.0, 0.105), -1520, 920)
    flow = s.noise(92.0, 3.0, 0.56, 0.42,
                   flow_coord, -1270, 950)
    runnel = s.remap(flow, 0.49, 0.655, 0.0, 0.87, -980, 910)
    damp = s.mul(runnel, s.remap(field, 0.23, 0.70, 0.4, 1.0),
                 -730, 850)
    color = s.mix(damp, color, (0.012, 0.024, 0.012), -380, 630)

    # A discontinuous tide of mud follows the foot and the ankle folds.
    tide = s.add(s.z, s.mul(field, 0.117, -1050, 300), -830, 300)
    low = s.remap(tide, -0.345, -0.179, 1.0, 0.0, -620, 300)
    dirt_mask = s.remap(bloom, 0.425, 0.676, 0.0, 0.86, -850, 120)
    dirt = s.mul(low, dirt_mask, -400, 280)
    mud_color = s.ramp(bloom, [
        (0.18, (0.019, 0.016, 0.008)),
        (0.49, (0.056, 0.041, 0.020)),
        (0.78, (0.121, 0.087, 0.041)),
    ], -640, 80)
    color = s.mix(dirt, color, mud_color, -100, 500)

    # Recesses retain sediment. Exposed edges polish and fade.
    abrasion = s.mul(s.rub, s.remap(grain, 0.30, 0.68, 0.18, 0.8),
                     -430, -100)
    color = s.mix(abrasion, color, (0.134, 0.143, 0.076), 100, 490)

    salt_base = s.remap(bloom, 0.575, 0.735, 0.0, 0.56, -630, -130)
    salt_grain = s.remap(grain, 0.465, 0.65, 0.0, 0.86, -640, -250)
    salt = s.mul(salt_base, salt_grain, -230, -120)
    color = s.mix(salt, color, (0.30, 0.29, 0.215), 300, 450)

    # Warped, interrupted, anisotropic stress fractures.
    crack_p = s.scale_vector(s.p, (1.0, 1.0, 3.7), -1490, -880)
    warp = s.noise(46.0, 3.0, 0.66, 0.34, s.p,
                   -1480, -1160, True)
    warp = s.scale_vector(warp, (0.009, 0.009, 0.017), -1240, -1130)
    crack_p = s.vector_add(crack_p, warp, -1010, -870)

    vor = s.node("ShaderNodeTexVoronoi", -790, -890)
    vor.voronoi_dimensions = '3D'
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs["Scale"].default_value = 34.0
    vor.inputs["Randomness"].default_value = 0.91
    s.put(vor.inputs["Vector"], crack_p)

    lines = s.remap(vor.outputs["Distance"], 0.003, 0.028,
                    1.0, 0.0, -550, -870)
    above = s.remap(s.z, -0.355, -0.298, 0.0, 1.0, -960, -510)
    below = s.remap(s.z, -0.272, -0.195, 1.0, 0.0, -960, -660)
    ankle = s.mul(above, below, -730, -550)
    broken = s.remap(bloom, 0.374, 0.60, 0.0, 1.0, -730, -390)
    cracks = s.mul(lines, s.mul(ankle, broken, -430, -530), -180, -650)

    color = s.mix(cracks, color, (0.0045, 0.006, 0.003), 515, 370)

    rough = s.remap(bloom, 0.22, 0.76, 0.29, 0.52, -10, 20)
    rough = s.add(rough, s.mul(damp, -0.19, 20, -130), 230, 20)
    rough = s.add(rough, s.mul(dirt, 0.19, 40, -250), 420, 25)
    rough = s.math("MAXIMUM", rough, 0.145, 620, 20)

    normal = s.bump(grain, 0.00021, 0.32, x=25, y=-420)
    normal = s.bump(bloom, 0.00046, 0.22, normal,
                    x=240, y=-450)
    normal = s.bump(cracks, 0.00064, 0.66, normal,
                    invert=True, x=535, y=-485)

    s.finish(color, rough, normal)
    return s.index


RUBBER = rubber_material("SeaBoot | Aged olive vulcanised rubber")
GUARD = rubber_material("SeaBoot | Dense toe and heel compound", True)


def sole_material():
    s = Surface("SeaBoot | Abraded pale gum outsole", (0.31, 0.28, 0.17))

    broad = s.noise(16.0, 5.0, 0.68, 0.36, x=-1440, y=370)
    aggregate = s.noise(105.0, 4.0, 0.67, 0.23, x=-1440, y=60)
    grain = s.noise(780.0, 2.0, 0.62, x=-1440, y=-265)

    base = s.ramp(broad, [
        (0.15, (0.080, 0.065, 0.038)),
        (0.37, (0.175, 0.153, 0.088)),
        (0.58, (0.305, 0.275, 0.174)),
        (0.84, (0.433, 0.391, 0.269)),
    ], -1000, 460)

    dirt = s.remap(aggregate, 0.365, 0.665, 0.0, 0.76, -980, 110)
    pockets = s.remap(s.rub, 0.0, 0.9, 1.0, 0.28, -950, -90)
    dirt = s.mul(dirt, pockets, -640, 110)

    color = s.mix(dirt, base, (0.041, 0.034, 0.018), -220, 340)
    polish = s.mul(s.rub, s.remap(grain, 0.32, 0.68, 0.16, 0.55),
                   -530, -140)
    color = s.mix(polish, color, (0.46, 0.421, 0.297), 230, 320)

    grit = s.remap(grain, 0.57, 0.73, 0.0, 0.24, -580, -380)
    color = s.mix(grit, color, (0.133, 0.106, 0.061), 500, 290)

    rough = s.remap(aggregate, 0.24, 0.77, 0.29, 0.58, 140, 100)
    rough = s.add(rough, s.mul(s.rub, -0.095), 490, 90)

    n = s.bump(grain, 0.00030, 0.42, x=180, y=-210)
    n = s.bump(aggregate, 0.00070, 0.32, n, x=510, y=-235)
    s.finish(color, rough, n)
    return s.index


SOLE = sole_material()


def lining_material():
    s = Surface("SeaBoot | Saturated inner rubber", (0.021, 0.027, 0.013))
    n = s.noise(57.0, 4.0, 0.66, 0.31, x=-1290, y=260)
    grain = s.noise(480.0, 3.0, 0.62, x=-1290, y=-100)
    depth = s.remap(s.z, -0.100, -0.005, 0.0, 1.0, -1000, 480)

    c = s.ramp(n, [
        (0.20, (0.009, 0.012, 0.006)),
        (0.54, (0.032, 0.043, 0.021)),
        (0.80, (0.060, 0.069, 0.039)),
    ], -820, 180)
    c = s.mix(depth, (0.0035, 0.005, 0.0025), c, 110, 290)

    rough = s.remap(n, 0.28, 0.73, 0.18, 0.35, 100, 60)
    normal = s.bump(grain, 0.00022, 0.25, x=380, y=-230)
    s.finish(c, rough, normal)
    return s.index


LINING = lining_material()


def water_material():
    s = Surface("SeaBoot | Opaque murky seawater", (0.012, 0.022, 0.016))

    sediment = s.noise(29.0, 4.0, 0.63, 0.49, x=-1300, y=330)
    ripple = s.noise(86.0, 3.0, 0.49, 0.18, x=-1300, y=-110)
    flecks = s.noise(460.0, 2.0, 0.58, x=-1300, y=-390)

    c = s.ramp(sediment, [
        (0.19, (0.003, 0.006, 0.005)),
        (0.48, (0.009, 0.018, 0.012)),
        (0.72, (0.025, 0.032, 0.016)),
        (0.90, (0.049, 0.042, 0.020)),
    ], -780, 360)

    scum = s.mul(s.remap(sediment, 0.55, 0.73),
                 s.remap(flecks, 0.50, 0.70, 0.0, 0.37),
                 -180, 0)
    c = s.mix(scum, c, (0.125, 0.106, 0.054), 280, 305)
    rough = s.remap(sediment, 0.32, 0.72, 0.095, 0.19, 260, 65)
    normal = s.bump(ripple, 0.00029, 0.21, x=480, y=-260)
    s.finish(c, rough, normal)
    return s.index


WATER = water_material()


def weed_material():
    s = Surface("SeaBoot | Waterlogged Atlantic wrack", (0.075, 0.071, 0.019))

    p = s.scale_vector(s.p, (1.6, 1.6, 0.34), -1550, 100)
    n = s.noise(58.0, 4.0, 0.62, 0.64, p, -1290, 200)
    fibre = s.noise(380.0, 3.0, 0.63, 0.26, p, -1290, -180)

    c = s.ramp(n, [
        (0.15, (0.010, 0.017, 0.004)),
        (0.38, (0.034, 0.047, 0.008)),
        (0.61, (0.089, 0.065, 0.013)),
        (0.82, (0.155, 0.110, 0.023)),
    ], -740, 330)

    c = s.mix(s.remap(fibre, 0.44, 0.71, 0.0, 0.32),
              c, (0.136, 0.127, 0.034), 160, 310)
    rough = s.remap(n, 0.23, 0.73, 0.105, 0.285, 230, 40)
    normal = s.bump(fibre, 0.00019, 0.35, x=430, y=-220)
    s.finish(c, rough, normal)
    return s.index


WEED = weed_material()


def shell_material():
    s = Surface("SeaBoot | Encrusted barnacle shell", (0.34, 0.32, 0.23))

    n = s.noise(265.0, 4.0, 0.72, 0.35, x=-1280, y=290)
    grain = s.noise(990.0, 2.0, 0.60, x=-1280, y=-120)

    c = s.ramp(n, [
        (0.16, (0.084, 0.075, 0.046)),
        (0.41, (0.195, 0.184, 0.126)),
        (0.61, (0.410, 0.382, 0.288)),
        (0.86, (0.552, 0.523, 0.421)),
    ], -700, 320)

    c = s.mix(s.rub, (0.016, 0.018, 0.009), c, 180, 300)
    rough = s.remap(n, 0.24, 0.77, 0.34, 0.59, 160, 60)
    normal = s.bump(grain, 0.00041, 0.55, x=420, y=-210)
    s.finish(c, rough, normal)
    return s.index


SHELL = shell_material()

# ---------------------------------------------------------------------------
# Indexed mesh construction
# ---------------------------------------------------------------------------

verts = []
wear = []
faces = []
face_material = []
face_detail = []
face_smooth = []
sharp_edges = set()


def vertex(p, rub=0.0):
    verts.append(V(p) * 0.001)
    wear.append(max(0.0, min(1.0, rub)))
    return len(verts) - 1


def point(i):
    return verts[i] * 1000.0


def face(seq, mat, detail=0.8, smooth=True):
    clean = []
    for i in seq:
        if not clean or clean[-1] != i:
            clean.append(i)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    if len(clean) < 3:
        return
    assert len(set(clean)) == len(clean)
    faces.append(tuple(clean))
    face_material.append(mat)
    face_detail.append(detail)
    face_smooth.append(smooth)


def sharp(a, b):
    if a != b:
        sharp_edges.add(tuple(sorted((a, b))))


def sharp_path(path, closed=True):
    n = len(path) if closed else len(path) - 1
    for k in range(n):
        sharp(path[k], path[(k + 1) % len(path)])


def bridge(a, b, mat, detail=0.8, smooth=True, closed=True):
    assert len(a) == len(b)
    n = len(a) if closed else len(a) - 1
    for k in range(n):
        j = (k + 1) % len(a)
        face((a[k], a[j], b[j], b[k]), mat, detail, smooth)


def ring(coords, rub=0.0):
    if isinstance(rub, (list, tuple)):
        return [vertex(p, w) for p, w in zip(coords, rub)]
    return [vertex(p, rub) for p in coords]


def lerp(a, b, t):
    return a + (b - a) * t


def xy_unit(p):
    v = V((p.x, p.y, 0.0))
    return v.normalized() if v.length > 1.0e-8 else V((1, 0, 0))


N = 22


def perimeter_offsets(coords):
    # Mitered offsets preserve the specified wall thickness on every edge.
    result = []
    for i in range(len(coords)):
        prev = coords[i] - coords[i - 1]
        nxt = coords[(i + 1) % len(coords)] - coords[i]
        a = xy_unit(V((prev.y, -prev.x, 0)))
        b = xy_unit(V((nxt.y, -nxt.x, 0)))
        result.append((a + b) / max(0.4, 1.0 + a.dot(b)))
    return result


def section(data, cx=0.0, asym=1.0):
    # Each section starts at the toe and travels around the right side.
    coords = []
    for i in range(N):
        j = min(i, N - i)
        side = 1.0 if i <= 11 else -1.0
        x, y, z = data[j]
        t = j / 11.0
        bend = -4.8 + 13.3 * t
        skew = sin(pi * t)
        x = side * x * (1.0 + side * 0.023 * asym * skew)
        x += cx + bend * asym
        y += side * skew * asym * (1.3 + 1.7 * sin(t * 5.5))
        z += side * skew * asym * (1.15 + 0.7 * cos(t * 8.1))
        coords.append(V((x, y, z)))
    return coords


# ---------------------------------------------------------------------------
# Outsole and arched heel
# ---------------------------------------------------------------------------

sole_outline = [
    (0, -245, -392),
    (33, -239, -395),
    (57, -220, -400),
    (69, -186, -405),
    (70, -143, -408),
    (64, -98, -409),
    (54, -55, -406),
    (53, -18, -402),
    (57, 25, -400),
    (52, 62, -400),
    (32, 87, -400),
    (0, 95, -400),
]

outline = section(sole_outline)
outline_off = perimeter_offsets(outline)

bottom_z = [
    -427, -431, -438, -444, -444, -444,
    -422, -444, -444, -444, -441, -436,
]

sole_rows = []

for level in range(4):
    coords = []
    weights = []
    for i, p in enumerate(outline):
        j = min(i, N - i)
        h = bottom_z[j]
        if level == 0:
            inset, z, w = 3.7, h, 0.28
        elif level == 1:
            inset, z, w = 0.0, h + 4.4, 0.67
        elif level == 2:
            inset, z, w = 0.0, p.z - 4.1, 0.61
        else:
            inset, z, w = 3.2, p.z, 0.81

        q = p - outline_off[i] * inset
        q.z = z
        coords.append(q)
        weights.append(w + random.uniform(-0.07, 0.07))
    sole_rows.append(ring(coords, weights))

S0, S1, S2, S3 = sole_rows

bridge(S0, S1, SOLE, 0.87)
bridge(S1, S2, SOLE, 0.94)
bridge(S2, S3, SOLE, 0.95)

sharp_path(S0)
sharp_path(S3)

# Crosswise strips keep the arched underside and the heel geometrically real.
for i in range(11):
    a = S0[i]
    b = S0[i + 1]
    c = S0[-(i + 1)]
    d = S0[-i]
    face((a, d, c, b), SOLE, 0.56, False)

# ---------------------------------------------------------------------------
# Foot and ankle
# ---------------------------------------------------------------------------

Acoords = []
for i, p in enumerate(outline):
    q = p - outline_off[i] * 6.2
    q.z += 1.1
    Acoords.append(q)

Bcoords = section([
    (0, -237, -371),
    (31, -232, -372),
    (53, -215, -374),
    (63, -184, -377),
    (63, -144, -379),
    (58, -99, -380),
    (50, -57, -378),
    (49, -17, -375),
    (52, 25, -374),
    (47, 59, -374),
    (29, 81, -374),
    (0, 89, -374),
], 0.4, 1.0)

Ccoords = section([
    (0, -222, -349),
    (28, -217, -351),
    (47, -205, -355),
    (58, -180, -360),
    (59, -143, -363),
    (55, -99, -365),
    (49, -56, -362),
    (49, -15, -357),
    (51, 26, -353),
    (45, 59, -351),
    (27, 80, -351),
    (0, 88, -351),
], 1.1, 0.95)

Dcoords = section([
    (0, -173, -338),
    (23, -171, -340),
    (40, -164, -343),
    (51, -153, -348),
    (56, -135, -353),
    (53, -96, -353),
    (49, -54, -350),
    (49, -13, -346),
    (50, 28, -342),
    (44, 60, -339),
    (26, 79, -339),
    (0, 87, -339),
], 2.0, 0.86)

Ecoords = section([
    (0, -123, -326),
    (22, -119, -328),
    (39, -108, -330),
    (51, -93, -332),
    (56, -73, -333),
    (57, -48, -335),
    (55, -21, -336),
    (54, 7, -334),
    (54, 33, -331),
    (46, 61, -329),
    (28, 79, -327),
    (0, 86, -326),
], 4.5, 0.75)

Fcoords = section([
    (0, -80, -304),
    (18, -77, -305),
    (34, -67, -307),
    (46, -51, -310),
    (54, -31, -313),
    (57, -9, -315),
    (56, 13, -316),
    (54, 35, -314),
    (47, 54, -311),
    (35, 69, -308),
    (19, 79, -306),
    (0, 83, -305),
], 8.0, 0.52)


def shaft_section(cx, cy, rx, ry, z, mode):
    coords = []
    for i in range(N):
        a = tau * i / N

        if mode == "G":
            radial = -1.8 + 2.1 * sin(3.0 * a + 0.5)
            dz = 3.5 * sin(a - 0.8) + 2.1 * sin(3.0 * a + 1.2)
            squash = 0.035
        elif mode == "H":
            radial = 3.0 + 2.5 * sin(2.0 * a + 1.9)
            dz = 3.1 * sin(a - 0.8) + 1.8 * sin(3.0 * a + 1.2)
            squash = 0.048
        elif mode == "I":
            radial = -2.8 + 1.9 * sin(3.0 * a - 0.7)
            dz = 2.9 * sin(a - 0.7) + 1.4 * sin(3.0 * a + 1.1)
            squash = 0.043
        elif mode == "J":
            radial = 1.7 * sin(3.0 * a + 0.8)
            dz = 2.0 * sin(2.0 * a - 0.5)
            squash = 0.035
        elif mode == "K":
            radial = 1.6 * sin(3.0 * a - 0.5) + 0.8 * cos(5.0 * a)
            dz = 1.4 * sin(2.0 * a + 0.7)
            squash = 0.034
        elif mode == "L":
            radial = 1.1 * sin(3.0 * a + 0.3)
            dz = 0.0
            squash = 0.044
        else:
            radial = 1.35 * cos(4.0 * a + 0.47)
            dz = 0.0
            squash = 0.050

        x = (rx + radial) * sin(a)
        y = -(ry + radial) * cos(a)

        # Soft compression of the fore and rear walls.
        x *= 1.0 - squash * cos(2.0 * a + 0.65)
        y *= 1.0 + 0.026 * cos(2.0 * a - 0.5)

        angle = -0.095 if mode in ("K", "L", "M") else -0.051
        xx = x * cos(angle) - y * sin(angle)
        yy = x * sin(angle) + y * cos(angle)

        coords.append(V((cx + xx, cy + yy, z + dz)))

    return coords


Gcoords = shaft_section(15.0, 12.0, 56.8, 70.0, -284.0, "G")
Hcoords = shaft_section(16.0, 13.5, 58.3, 71.0, -274.0, "H")
Icoords = shaft_section(17.0, 14.0, 57.0, 70.0, -264.0, "I")
Jcoords = shaft_section(18.0, 14.5, 60.0, 72.5, -242.0, "J")
Kcoords = shaft_section(15.0, 11.0, 65.0, 77.5, -181.0, "K")
Lcoords = shaft_section(7.0, 5.0, 68.4, 80.0, -100.0, "L")
Mcoords = shaft_section(0.0, 0.0, 69.8, 81.5, -12.0, "M")

A = ring(Acoords, 0.19)
B = ring(Bcoords, 0.15)
C = ring(Ccoords, 0.12)
D = ring(Dcoords, 0.14)
E = ring(Ecoords, 0.16)
F = ring(Fcoords, 0.09)
G = ring(Gcoords, 0.035)
H = ring(Hcoords, 0.37)
I = ring(Icoords, 0.025)
J = ring(Jcoords, 0.12)
K = ring(Kcoords, 0.09)
L = ring(Lcoords, 0.095)
M = ring(Mcoords, 0.18)

bridge(S3, A, RUBBER, 0.93)
sharp_path(A)

# The raised toe is part of the same continuous shell.
# Its perimeter turns back into the vamp through two narrow bevels.
toe_indices = list(range(-4, 5))


def area_normal(rows, row_number, i):
    r = rows[row_number]
    tangent = r[(i + 1) % N] - r[(i - 1) % N]
    rise = rows[row_number + 1][i % N] - rows[row_number - 1][i % N]
    return tangent.cross(rise).normalized()


construction_rows = [Acoords, Bcoords, Ccoords, Dcoords, Ecoords]

toe_grid = {}
toe_grid[0] = [A[i] for i in toe_indices]

for level, ids in ((1, B), (2, C), (3, D)):
    row = []
    for i in toe_indices:
        normal = area_normal(construction_rows, level, i)
        pos = construction_rows[level][i].copy()

        edge_side = abs(i) == 4
        edge_top = level == 3
        if edge_side or edge_top:
            continue

        depth = 3.75 if level == 1 else 4.15
        displacement = normal * depth
        verts[ids[i]] += displacement * 0.001
        wear[ids[i]] = 0.28 + random.uniform(0.0, 0.13)

    toe_grid[level] = [ids[i] for i in toe_indices]

boundary_keys = [
    (1, -4), (2, -4),
    (3, -4), (3, -3), (3, -2), (3, -1), (3, 0),
    (3, 1), (3, 2), (3, 3), (3, 4),
    (2, 4), (1, 4),
]

base_rows = [A, B, C, D]
outer_border = [A[-4]]
middle_border = [A[-4]]
raised_border = [A[-4]]

for level, i in boundary_keys:
    base = construction_rows[level][i]
    normal = area_normal(construction_rows, level, i)
    inward = V((0.0, 0.0, 0.0))

    if abs(i) == 4:
        k = i + (1 if i < 0 else -1)
        inward += (construction_rows[level][k] - base).normalized()
    if level == 3:
        inward += (construction_rows[2][i] - base).normalized()

    inward = inward - normal * inward.dot(normal)
    if inward.length > 0.00001:
        inward.normalize()

    outer_border.append(base_rows[level][i])
    middle_border.append(vertex(base + normal * 2.8 + inward * 0.75,
                                0.59))
    raised_id = vertex(base + normal * 4.0 + inward * 3.1, 0.67)
    raised_border.append(raised_id)
    toe_grid[level][i + 4] = raised_id

outer_border.append(A[4])
middle_border.append(A[4])
raised_border.append(A[4])

bridge(middle_border, outer_border, GUARD, 1.0, True, False)
bridge(raised_border, middle_border, GUARD, 1.0, True, False)
sharp_path(outer_border, False)

for level in range(3):
    bridge(toe_grid[level], toe_grid[level + 1],
           GUARD, 1.0, True, False)

# Remainder of the lower foot. Reserve a band for the heel reinforcement.
for i in range(4, 18):
    j = (i + 1) % N
    face((A[i], A[j], B[j], B[i]), RUBBER, 0.88)

    if not 8 <= i < 14:
        face((B[i], B[j], C[j], C[i]), RUBBER, 0.86)

    face((C[i], C[j], D[j], D[i]), RUBBER, 0.89)

# Rounded horizontal heel rib with tapered ends.
heel_indices = list(range(8, 15))
heel_rows = [[B[i] for i in heel_indices]]

for t, extrusion, edge_wear in (
        (0.42, 0.35, 0.14),
        (0.57, 4.45, 0.43),
        (0.81, 4.05, 0.59)):
    row = [C[8]]
    for i in range(9, 14):
        p = lerp(Bcoords[i], Ccoords[i], t)
        u = (i - 8) / 6.0
        n = xy_unit(V((p.x - 9.0, p.y - 24.0, 0.0)))
        p += n * extrusion * (0.60 + 0.40 * sin(pi * u))
        row.append(vertex(p, edge_wear + random.uniform(-0.04, 0.04)))
    row.append(C[14])
    heel_rows.append(row)

heel_rows.append([C[i] for i in heel_indices])

for i in range(4):
    bridge(heel_rows[i], heel_rows[i + 1],
           RUBBER if i == 0 else GUARD, 0.95, True, False)

sharp_path(heel_rows[1], False)

bridge(D, E, RUBBER, 0.97)
bridge(E, F, RUBBER, 1.0)
bridge(F, G, RUBBER, 1.0)
bridge(G, H, RUBBER, 1.0)
bridge(H, I, RUBBER, 1.0)
bridge(I, J, RUBBER, 1.0)
bridge(J, K, RUBBER, 0.90)
bridge(K, L, RUBBER, 0.90)
bridge(L, M, RUBBER, 0.94)

# ---------------------------------------------------------------------------
# Rolled upper edge, genuine inner wall, and water
# ---------------------------------------------------------------------------

rim_off = perimeter_offsets(Mcoords)
lower_inner_off = perimeter_offsets(Lcoords)


def cuff_coords(offset, z):
    result = []
    for p, d in zip(Mcoords, rim_off):
        q = p + d * offset
        q.z = z
        result.append(q)
    return result


Ncoords = cuff_coords(2.35, -9.2)
Ocoords = cuff_coords(3.15, -4.1)
Pcoords = cuff_coords(0.65, 0.0)
Qcoords = cuff_coords(-3.35, 0.0)
Rcoords = cuff_coords(-5.0, -3.6)
Scoords = cuff_coords(-5.0, -12.0)

Tcoords = []
for p, d in zip(Lcoords, lower_inner_off):
    q = p - d * 5.0
    q.z = -100.0
    Tcoords.append(q)

RN = ring(Ncoords, 0.32)
RO = ring(Ocoords, 0.52)
RP = ring(Pcoords, 0.67)
RQ = ring(Qcoords, 0.58)
RR = ring(Rcoords, 0.23)
RS = ring(Scoords, 0.075)
RT = ring(Tcoords, 0.015)

bridge(M, RN, RUBBER, 1.0)
bridge(RN, RO, RUBBER, 1.0)
bridge(RO, RP, RUBBER, 1.0)
bridge(RP, RQ, RUBBER, 1.0)
bridge(RQ, RR, LINING, 1.0)
bridge(RR, RS, LINING, 0.83)
bridge(RS, RT, LINING, 0.72)

# The opaque liquid closes the submerged volume at its actual waterline.
face(RT, WATER, 0.94, False)
sharp_path(RT)

# ---------------------------------------------------------------------------
# Coarse chevron tread
# ---------------------------------------------------------------------------

def tread_block(xc, side, inner_y, outer_y, inner_x, outer_x,
                thickness, top_z, contact_z):
    # Four-point tapered footprint and a rounded lower contact bevel.
    h = thickness * 0.5
    corners = [
        V((xc + side * inner_x, inner_y - h, 0.0)),
        V((xc + side * outer_x, outer_y - h * 0.82, 0.0)),
        V((xc + side * (outer_x - 1.1), outer_y + h * 0.85, 0.0)),
        V((xc + side * (inner_x + 0.8), inner_y + h, 0.0)),
    ]
    if side < 0:
        corners.reverse()

    cent = sum(corners, V((0.0, 0.0, 0.0))) / 4.0
    rows = []

    for level in range(3):
        pts = []
        rubs = []
        for k, p in enumerate(corners):
            toward = xy_unit(cent - p)
            if level == 0:
                q = p - toward * 1.2
                q.z = top_z
                w = 0.065
            elif level == 1:
                q = p + toward * 0.6
                q.z = contact_z + 2.4
                w = 0.41
            else:
                q = p + toward * 3.4
                q.z = contact_z
                w = 0.83
            pts.append(q)
            rubs.append(w + random.uniform(-0.06, 0.06))
        rows.append(ring(pts, rubs))

    top, shoulder, bottom = rows
    face(top, SOLE, 0.33, False)
    bridge(bottom, shoulder, SOLE, 0.79, False)
    bridge(shoulder, top, SOLE, 0.65, False)
    face(list(reversed(bottom)), SOLE, 0.85, False)


tread_layout = [
    # centre, Y, sweep, outside extent, depth, buried root, contact
    (-3.0, -211.0, 7.2, 46.5, 15.4, -426.0, -449.5),
    (-2.0, -184.0, 8.4, 58.0, 16.7, -433.0, -454.0),
    (-0.6, -156.0, 8.0, 61.0, 17.0, -435.0, -455.0),
    (0.5, -128.0, 7.5, 58.0, 16.1, -435.0, -455.0),
    (1.8, -100.0, 7.0, 53.0, 15.4, -431.0, -454.5),
    (5.0, -4.0, -6.5, 44.5, 16.0, -429.0, -455.0),
    (6.3, 23.0, -7.1, 47.0, 17.1, -434.0, -455.0),
    (7.5, 51.0, -6.5, 43.0, 16.5, -430.0, -454.0),
]

for row_number, (xc, y, sweep, extent, depth, root, floor) in enumerate(
        tread_layout):
    for side in (-1, 1):
        phase = 0.85 * side * sin(row_number * 1.13 + 0.4)
        tread_block(
            xc, side,
            y - sweep * 0.48 + phase,
            y + sweep * 0.52 + phase,
            3.3 + random.uniform(-0.35, 0.65),
            extent + random.uniform(-0.8, 0.7),
            depth + random.uniform(-0.5, 0.55),
            root, floor
        )

# ---------------------------------------------------------------------------
# Closed, tapered weed strips
# ---------------------------------------------------------------------------

def ribbon(path, widths, guides, twists, thicknesses):
    assert len(path) == len(widths) == len(guides)
    rows = []
    previous_width = None

    for i, p in enumerate(path):
        if i == 0:
            tangent = (path[1] - p).normalized()
        elif i == len(path) - 1:
            tangent = (p - path[i - 1]).normalized()
        else:
            t0 = (p - path[i - 1]).normalized()
            t1 = (path[i + 1] - p).normalized()
            tangent = (t0 + t1).normalized()

        across = guides[i] - tangent * guides[i].dot(tangent)
        if across.length < 0.00001:
            across = tangent.orthogonal()
        across.normalize()

        if previous_width is not None and across.dot(previous_width) < 0:
            across.negate()

        second = tangent.cross(across).normalized()
        angle = twists[i]
        across = (across * cos(angle) + second * sin(angle)).normalized()
        normal = tangent.cross(across).normalized()
        previous_width = across.copy()

        w = widths[i] * 0.5
        h = thicknesses[i] * 0.5
        coords = [
            p - across * w - normal * h,
            p + across * w - normal * h,
            p + across * w + normal * h,
            p - across * w + normal * h,
        ]
        rows.append(ring(coords, 0.09 + 0.09 * random.random()))

    face(list(reversed(rows[0])), WEED, 0.68, False)
    for i in range(len(rows) - 1):
        bridge(rows[i], rows[i + 1], WEED, 0.93, True)
        for j in range(4):
            sharp(rows[i][j], rows[i + 1][j])
    face(rows[-1], WEED, 0.83, False)


def edge_point(coords, index, fraction):
    return lerp(coords[index % N], coords[(index + 1) % N], fraction)


def rim_weed(index, fraction, long_strand):
    center = edge_point(Mcoords, index, fraction)
    along = xy_unit(Mcoords[(index + 1) % N] - Mcoords[index % N])
    outward = V((along.y, -along.x, 0.0))

    lower = edge_point(Lcoords, index, fraction)
    lower2 = edge_point(Kcoords, index, fraction)

    def local(out, slide, z):
        p = center + outward * out + along * slide
        p.z = z
        return p

    def descend(z, out, slide):
        if z >= -100.0:
            t = (-z - 12.0) / 88.0
            p = lerp(center, lower, t)
        else:
            t = (-z - 100.0) / 81.0
            p = lerp(lower, lower2, t)
        p += outward * out + along * slide
        p.z = z
        return p

    if long_strand:
        path = [
            local(-18.0, -6.4, -59.0),
            local(-11.2, -3.0, -24.0),
            local(-6.5, -1.0, -5.3),
            local(-3.2, 0.0, 0.55),
            local(1.15, 0.6, 0.57),
            local(3.95, 1.0, -4.0),
            local(3.45, 1.8, -11.6),
            descend(-39.0, 2.2, 4.5),
            descend(-78.0, 4.0, -1.2),
            descend(-121.0, 8.0, -7.0),
            descend(-161.0, 13.0, -2.0),
        ]
        widths = [3.2, 6.4, 7.1, 7.8, 8.1, 7.9,
                  8.3, 9.2, 7.0, 5.4, 1.15]
        twists = [0.65, 0.18, 0.0, -0.02, 0.0,
                  0.08, 0.15, 0.35, -0.43, -0.88, -0.2]
    else:
        path = [
            local(-15.0, 3.0, -44.0),
            local(-8.0, 1.3, -13.0),
            local(-5.0, 0.1, -2.0),
            local(-2.1, -0.3, 0.62),
            local(1.6, -0.3, 0.50),
            local(3.95, 0.0, -5.0),
            local(2.4, -2.1, -16.0),
            descend(-43.0, 1.9, -6.0),
            descend(-72.0, 5.0, -8.5),
            descend(-97.0, 9.5, -4.0),
        ]
        widths = [2.0, 5.1, 5.4, 5.6, 5.8,
                  5.45, 5.4, 6.8, 4.4, 0.9]
        twists = [-0.3, 0.19, 0.0, 0.02, 0.0,
                  -0.04, 0.26, 0.7, 0.12, -0.7]

    guides = [along.copy() for _ in path]
    thicknesses = [
        0.65 if i in (0, len(path) - 1) else 1.05
        for i in range(len(path))
    ]
    ribbon(path, widths, guides, twists, thicknesses)


rim_weed(1, 0.58, True)
rim_weed(-4, 0.39, False)

# A third strip has snagged on the ankle fold and hangs over the instep.
ankle_path = []
ankle_guides = []

ankle_samples = [
    (Hcoords, 7, 0.50, -0.35, 1.8),
    (Hcoords, 6, 0.65, 0.25, 0.6),
    (Hcoords, 5, 0.75, 0.55, -0.8),
    (Hcoords, 4, 0.80, 0.65, -2.3),
    (Gcoords, 4, 0.15, 3.1, 1.0),
    (Fcoords, 3, 0.75, 2.8, 1.7),
]

for coords, idx, frac, offset, dz in ankle_samples:
    p = edge_point(coords, idx, frac)
    tangent = xy_unit(coords[idx + 1] - coords[idx])
    out = V((tangent.y, -tangent.x, 0.0))
    p += out * offset
    p.z += dz
    ankle_path.append(p)
    ankle_guides.append(V((0.0, 0.0, 1.0)))

ankle_path += [
    V((66.5, -71.0, -324.0)),
    V((68.0, -87.0, -348.0)),
    V((64.0, -92.0, -376.0)),
]
ankle_guides += [
    V((0.08, 0.85, 0.6)),
    V((0.15, 1.0, 0.18)),
    V((0.48, 0.88, 0.0)),
]

ribbon(
    ankle_path,
    [1.8, 5.6, 7.3, 7.9, 7.1, 6.5, 6.2, 4.8, 0.95],
    ankle_guides,
    [-0.18, -0.02, 0.12, 0.20, 0.35, 0.15, 0.50, 0.78, 0.15],
    [0.55, 0.95, 1.0, 1.15, 1.05, 1.0, 0.90, 0.74, 0.5],
)

# ---------------------------------------------------------------------------
# Small attached calcareous growths
# ---------------------------------------------------------------------------

def barnacle(lower, upper, sector, u, v, radius, height):
    i = sector % N
    j = (i + 1) % N

    a = point(lower[i])
    b = point(lower[j])
    c = point(upper[j])
    d = point(upper[i])

    root = lerp(lerp(a, b, u), lerp(d, c, u), v)
    tangent = lerp(b - a, c - d, v).normalized()
    rise = lerp(d - a, c - b, u).normalized()
    normal = tangent.cross(rise).normalized()
    bitangent = normal.cross(tangent).normalized()

    # The buried base intersects the supporting rubber.
    root -= normal * max(1.3, radius * 0.31)
    phase = random.uniform(0.0, tau)

    base = []
    crown = []
    lean = tangent * random.uniform(-0.65, 0.65)
    lean += bitangent * random.uniform(-0.6, 0.6)

    for k in range(5):
        angle = phase + tau * k / 5.0 + random.uniform(-0.07, 0.07)
        direction = tangent * cos(angle) + bitangent * sin(angle)

        width = radius * random.uniform(0.87, 1.13)
        base.append(vertex(root + direction * width, 0.50))

        top = root + normal * (height + random.uniform(-0.38, 0.42))
        top += direction * width * random.uniform(0.47, 0.62) + lean
        crown.append(vertex(top, random.uniform(0.79, 1.0)))

    center = vertex(root + normal * height * 0.54 + lean, 0.015)

    face(list(reversed(base)), SHELL, 0.49, False)
    bridge(base, crown, SHELL, 1.0, False)

    for k in range(5):
        face((crown[k], crown[(k + 1) % 5], center),
             SHELL, 1.0, False)


barnacle(K, L, 3, 0.38, 0.30, 6.0, 6.3)
barnacle(K, L, 3, 0.73, 0.39, 3.9, 4.6)
barnacle(K, L, 3, 0.34, 0.45, 3.3, 4.0)
barnacle(J, K, -4, 0.62, 0.68, 5.2, 5.4)
barnacle(J, K, -4, 0.29, 0.58, 3.3, 4.1)
barnacle(D, E, 7, 0.52, 0.48, 4.2, 4.7)

# ---------------------------------------------------------------------------
# Assemble the single asset and validate the topology and budget.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("SeaBoot")
mesh.from_pydata([tuple(p) for p in verts], [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for poly, mat_id, smooth in zip(mesh.polygons, face_material, face_smooth):
    poly.material_index = mat_id
    poly.use_smooth = smooth

rub_attr = mesh.attributes.new(name="rub", type='FLOAT', domain='POINT')
rub_attr.data.foreach_set("value", wear)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
detail_attr.data.foreach_set("value", face_detail)

for edge in mesh.edges:
    key = tuple(sorted(edge.vertices))
    if key in sharp_edges:
        edge.use_edge_sharp = True

# Consistent outward normals for each closed physical component.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

assert all(e.is_manifold for e in bm.edges), "Open or non-manifold mesh"

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

# Check signed volume independently so the thin wrack and tread components
# also have outward-facing normals.
unvisited = set(bm.faces)

while unvisited:
    seed = unvisited.pop()
    component = [seed]
    stack = [seed]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in unvisited:
                    unvisited.remove(neighbor)
                    component.append(neighbor)
                    stack.append(neighbor)

    reference = component[0].verts[0].co.copy()
    volume6 = 0.0

    for f in component:
        points = [v.co - reference for v in f.verts]
        for j in range(1, len(points) - 1):
            volume6 += points[0].dot(points[j].cross(points[j + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 1800, "SeaBoot triangle budget exceeded"
assert abs(min(v.co.z for v in mesh.vertices) + 0.455) < 0.000001

boot = bpy.data.objects.new("SeaBoot", mesh)
bpy.context.collection.objects.link(boot)

boot.location = (0.0, 0.0, 0.0)
boot.rotation_euler = (0.0, 0.0, 0.0)
boot.scale = (1.0, 1.0, 1.0)

boot["triangle_count"] = len(mesh.loop_triangles)
boot["rim_origin"] = (0.0, 0.0, 0.0)
boot["sole_z_m"] = -0.455
boot["foot_length_m"] = 0.340
boot["wall_thickness_m"] = 0.005
boot["waterline_z_m"] = -0.100

bpy.context.view_layer.objects.active = boot
boot.select_set(True)
