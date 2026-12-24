import bpy
import math
import random
from mathutils import Vector

random.seed(481726)

PI = math.pi
TAU = 2.0 * PI
Y = Vector((0.0, 1.0, 0.0))
PIVOT = Vector((0.0, 0.004, 0.0))

sin = math.sin
cos = math.cos
sqrt = math.sqrt


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def radial(a):
    return Vector((-cos(a), 0.0, sin(a)))


def transverse(a):
    return Vector((sin(a), 0.0, cos(a)))


# ---------------------------------------------------------------------------
# Procedural surface construction
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*preview, 1.0)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.count = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        self.out.location = (1500, 100)
        self.bsdf.location = (1180, 100)

        tex = self.node("ShaderNodeTexCoord")
        self.p = tex.outputs["Object"]

    def node(self, kind):
        n = self.nodes.new(kind)
        k = self.count
        n.location = (-2300 + (k % 12) * 245, 1100 - (k // 12) * 310)
        self.count += 1
        return n

    def put(self, socket, value):
        if hasattr(value, "node"):
            self.links.new(value, socket)
        else:
            if isinstance(value, (tuple, list)) and len(value) == 3:
                if socket.type == 'RGBA':
                    value = (*value, 1.0)
            socket.default_value = value

    def attr(self, name, vector=False):
        n = self.node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Vector" if vector else "Fac"]

    def math(self, op, a, b=None, limit=False):
        n = self.node("ShaderNodeMath")
        n.operation = op
        n.use_clamp = limit
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b, limit=False):
        return self.math('ADD', a, b, limit)

    def sub(self, a, b, limit=False):
        return self.math('SUBTRACT', a, b, limit)

    def mul(self, a, b, limit=False):
        return self.math('MULTIPLY', a, b, limit)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def invert(self, a):
        return self.sub(1.0, a)

    def remap(self, a, low, high):
        return self.mul(self.sub(a, low), 1.0 / (high - low), True)

    def vec(self, op, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs["Vector"]

    def scale(self, a, xyz):
        return self.vec('MULTIPLY', a, xyz)

    def split(self, a):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def length(self, p):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'LENGTH'
        self.put(n.inputs[0], p)
        return n.outputs["Value"]

    def noise(self, p, scale, detail=3.0, rough=0.65, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], p)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def ramp(self, fac, stops):
        n = self.node("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = 'EASE'
        r.elements[0].position = stops[0][0]
        r.elements[0].color = (*stops[0][1], 1.0)
        r.elements[1].position = stops[-1][0]
        r.elements[1].color = (*stops[-1][1], 1.0)
        for position, color in stops[1:-1]:
            e = r.elements.new(position)
            e.color = (*color, 1.0)
        self.put(n.inputs[0], fac)
        return n.outputs["Color"]

    def mix(self, fac, a, b, mode='MIX'):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = mode
        self.put(n.inputs[0], fac)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def bump(self, height, strength, distance, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self.put(n.inputs["Height"], height)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs["Normal"]

    def finish(self, color, metallic, roughness, normal):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metallic)
        self.put(self.bsdf.inputs["Roughness"], roughness)
        self.put(self.bsdf.inputs["Normal"], normal)
        return self.mat


BOLT_ANGLES = [math.radians(-8.0 + i * 45.0) for i in range(8)]
BOLT_RADIUS = 0.1215


def make_bronze():
    s = Surface("Intake | aged marine bronze", (0.135, 0.109, 0.061))
    p = s.p
    x, y, z = s.split(p)
    planar = s.combine(x, 0.0, z)
    radius = s.length(planar)

    rub = s.attr("rub")
    edge = s.absolute(s.attr("edge"))
    bar = s.attr("bar")
    fastener = s.attr("fastener")

    broad = s.noise(p, 23.0, 5.0, 0.70, 0.38)
    corrosion = s.noise(p, 105.0, 5.0, 0.73, 0.32)
    grain = s.noise(p, 720.0, 3.0, 0.71, 0.12)
    micro = s.noise(p, 2850.0, 2.0, 0.63)

    streak_coords = s.scale(p, (1.0, 1.0, 0.145))
    streaks = s.noise(streak_coords, 190.0, 4.0, 0.67, 0.52)

    patina = s.add(s.mul(broad, 0.53), s.mul(corrosion, 0.32))
    patina = s.add(patina, s.mul(streaks, 0.15))

    bronze = s.ramp(patina, [
        (0.18, (0.032, 0.017, 0.008)),
        (0.32, (0.091, 0.047, 0.018)),
        (0.405, (0.175, 0.095, 0.032)),
        (0.468, (0.073, 0.053, 0.023)),
        (0.532, (0.030, 0.052, 0.034)),
        (0.596, (0.035, 0.089, 0.067)),
        (0.68, (0.067, 0.153, 0.110)),
        (0.81, (0.115, 0.192, 0.140)),
    ])

    # Polished shoulders and intermittent abrasion along the bars.
    bar_edge = s.mul(bar, s.remap(edge, 0.49, 0.95))
    exposure = s.add(rub, s.mul(bar_edge, 0.58), True)
    exposure = s.mul(exposure, s.add(0.34, s.mul(broad, 1.16)))
    exposure = s.add(exposure, s.mul(s.sub(grain, 0.5), 0.42))
    exposed = s.remap(exposure, 0.30, 0.96)

    scratch_p = s.scale(p, (0.19, 2.2, 1.0))
    scratches = s.noise(scratch_p, 1850.0, 2.0, 0.57, 0.17)
    scratches = s.remap(scratches, 0.65, 0.78)
    scratches = s.mul(scratches, s.add(0.15, s.mul(exposure, 0.69)))
    exposed = s.add(exposed, s.mul(scratches, 0.46), True)

    gold = s.ramp(corrosion, [
        (0.20, (0.182, 0.090, 0.025)),
        (0.44, (0.327, 0.174, 0.055)),
        (0.65, (0.462, 0.282, 0.109)),
        (0.85, (0.550, 0.353, 0.153)),
    ])
    color = s.mix(exposed, bronze, gold)

    # Dark deposits at the flange throat and around each bolt seat.
    throat = s.absolute(s.sub(radius, 0.1103))
    throat = s.invert(s.remap(throat, 0.0005, 0.0056))

    seat_distance = None
    for a in BOLT_ANGLES:
        q = radial(a) * BOLT_RADIUS
        d = s.length(s.vec('SUBTRACT', planar, tuple(q)))
        seat_distance = d if seat_distance is None else s.minimum(seat_distance, d)

    seat = s.invert(s.remap(seat_distance, 0.0068, 0.0116))
    seat = s.mul(seat, s.invert(fastener))
    seat = s.mul(seat, s.remap(y, 0.002, 0.008))

    # Contact staining where the two layers of grate meet.
    grid_x = s.math('FRACT', s.add(s.mul(x, 1.0 / 0.022), 0.5))
    grid_x = s.absolute(s.sub(grid_x, 0.5))
    crossing = s.invert(s.remap(grid_x, 0.155, 0.315))
    crossing = s.mul(crossing, s.invert(s.remap(y, 0.0008, 0.0032)))
    crossing = s.mul(crossing, bar)

    depth = s.invert(s.remap(y, -0.006, 0.006))
    grime = s.add(s.mul(throat, 0.74), s.mul(seat, 0.86))
    grime = s.add(grime, s.mul(crossing, 0.67))
    grime = s.add(grime, s.mul(depth, 0.49), True)
    grime = s.mul(grime, s.add(0.43, s.mul(corrosion, 0.77)), True)

    color = s.mix(grime, color, (0.013, 0.023, 0.014))

    # Broken mineral deposits and sparse annular barnacle attachment scars.
    vor = s.node("ShaderNodeTexVoronoi")
    vor.voronoi_dimensions = '3D'
    vor.feature = 'F1'
    vor.distance = 'EUCLIDEAN'
    s.put(vor.inputs["Vector"], planar)
    vor.inputs["Scale"].default_value = 56.0
    vor.inputs["Randomness"].default_value = 1.0
    cell = vor.outputs["Distance"]

    shell_radius = s.add(0.218, s.mul(s.sub(grain, 0.5), 0.093))
    shell = s.absolute(s.sub(cell, shell_radius))
    shell = s.invert(s.remap(shell, 0.008, 0.046))
    patches = s.noise(planar, 37.0, 3.0, 0.64, 0.42)
    shell = s.mul(shell, s.remap(patches, 0.555, 0.668))
    shell = s.mul(shell, s.remap(grain, 0.29, 0.61))
    shell = s.mul(shell, s.invert(fastener))

    salt = s.remap(grain, 0.575, 0.738)
    salt = s.mul(salt, s.add(s.mul(grime, 0.75), s.mul(streaks, 0.28)))
    salt = s.add(salt, s.mul(shell, 0.91), True)

    salt_color = s.ramp(corrosion, [
        (0.22, (0.115, 0.130, 0.094)),
        (0.55, (0.243, 0.239, 0.176)),
        (0.82, (0.392, 0.375, 0.295)),
    ])
    color = s.mix(salt, color, salt_color)

    slime = s.mul(s.remap(streaks, 0.53, 0.70), grime)
    color = s.mix(s.mul(slime, 0.49), color, (0.030, 0.055, 0.015))

    metallic = s.invert(s.remap(patina, 0.425, 0.605))
    metallic = s.add(0.16, s.mul(metallic, 0.56))
    metallic = s.add(metallic, s.mul(exposed, 0.76), True)
    metallic = s.mul(metallic, s.invert(s.mul(grime, 0.64)))
    metallic = s.mul(metallic, s.invert(s.mul(salt, 0.96)))

    rough = s.add(0.35, s.mul(corrosion, 0.27))
    rough = s.add(rough, s.mul(grain, 0.079))
    rough = s.sub(rough, s.mul(exposed, 0.23))
    rough = s.sub(rough, s.mul(slime, 0.17))
    rough = s.add(rough, s.mul(salt, 0.15), True)

    pits = s.invert(s.remap(grain, 0.22, 0.39))
    height = s.add(s.mul(corrosion, 0.45), s.mul(grain, 0.33))
    height = s.sub(height, s.mul(pits, 0.22))
    height = s.add(height, s.mul(shell, 0.36))
    height = s.sub(height, s.mul(scratches, 0.23))
    n1 = s.bump(height, 0.39, 0.00043)
    n2 = s.bump(micro, 0.25, 0.000095, n1)

    return s.finish(color, metallic, rough, n2)


def make_bowl():
    s = Surface("Intake | blackened recessed bronze", (0.012, 0.019, 0.015))
    p = s.p
    x, y, z = s.split(p)
    r = s.length(s.combine(x, 0.0, z))

    cloud = s.noise(p, 39.0, 5.0, 0.74, 0.61)
    scale = s.noise(p, 264.0, 4.0, 0.67)
    grain = s.noise(p, 1400.0, 3.0, 0.69)

    f = s.add(s.mul(cloud, 0.69), s.mul(scale, 0.31))
    color = s.ramp(f, [
        (0.19, (0.003, 0.005, 0.004)),
        (0.39, (0.006, 0.010, 0.009)),
        (0.53, (0.010, 0.017, 0.014)),
        (0.66, (0.020, 0.032, 0.023)),
        (0.83, (0.038, 0.046, 0.025)),
    ])

    edge = s.remap(r, 0.085, 0.110)
    color = s.mix(s.mul(edge, 0.51), color, (0.004, 0.008, 0.006))
    rough = s.add(0.39, s.mul(scale, 0.26))
    normal = s.bump(s.add(scale, s.mul(grain, 0.3)), 0.33, 0.00032)
    return s.finish(color, 0.27, rough, normal)


def make_weed():
    s = Surface("Intake | wet kelp and eelgrass", (0.078, 0.092, 0.022))
    p = s.p
    fiber = s.attr("fiber", True)
    u, v, seed = s.split(fiber)
    tone = s.attr("tone")
    blade = s.attr("blade")
    edge = s.absolute(u)

    # Strand-relative coordinates run continuously along each curved leaf.
    long_p = s.combine(s.mul(u, 6.5), s.mul(v, 28.0), seed)
    fine_p = s.combine(s.mul(u, 25.0), s.mul(v, 79.0), seed)
    tear_p = s.combine(s.mul(u, 2.4), s.mul(v, 340.0), seed)

    fibers = s.noise(long_p, 1.0, 4.0, 0.66, 0.24)
    fine = s.noise(fine_p, 1.0, 3.0, 0.62, 0.13)
    tears = s.noise(tear_p, 1.0, 3.0, 0.69, 0.55)
    mottling = s.noise(p, 93.0, 4.0, 0.69, 0.49)
    film = s.noise(p, 540.0, 3.0, 0.64, 0.14)
    specks = s.noise(p, 1650.0, 2.0, 0.68)

    variation = s.add(s.mul(s.sub(mottling, 0.5), 0.51),
                      s.mul(s.sub(fibers, 0.5), 0.25))
    hue = s.add(tone, variation, True)

    color = s.ramp(hue, [
        (0.00, (0.009, 0.022, 0.007)),
        (0.13, (0.014, 0.039, 0.012)),
        (0.27, (0.026, 0.060, 0.015)),
        (0.39, (0.050, 0.076, 0.015)),
        (0.51, (0.081, 0.089, 0.016)),
        (0.64, (0.112, 0.078, 0.014)),
        (0.77, (0.159, 0.103, 0.022)),
        (0.90, (0.201, 0.143, 0.033)),
        (1.00, (0.237, 0.185, 0.051)),
    ])

    midrib = s.invert(s.remap(edge, 0.025, 0.155))
    midrib = s.mul(midrib, s.add(0.46, s.mul(blade, 0.48)))
    veins = s.remap(fine, 0.49, 0.71)
    veins = s.mul(veins, s.remap(fibers, 0.31, 0.67))

    rib_color = s.ramp(hue, [
        (0.00, (0.055, 0.104, 0.026)),
        (0.42, (0.115, 0.153, 0.034)),
        (0.72, (0.214, 0.151, 0.036)),
        (1.00, (0.289, 0.221, 0.069)),
    ])
    color = s.mix(s.mul(midrib, 0.58), color, rib_color)
    color = s.mix(s.mul(veins, 0.17), color, rib_color)

    # Faded, ragged margins with dark bruising inside the damaged edge.
    margin = s.sub(1.015, s.mul(s.remap(tears, 0.35, 0.72), 0.31))
    ragged = s.remap(s.sub(edge, margin), -0.055, 0.045)
    bruise = s.mul(s.remap(edge, 0.55, 0.98),
                   s.remap(mottling, 0.42, 0.65))
    color = s.mix(s.mul(bruise, 0.65), color, (0.022, 0.028, 0.005))
    color = s.mix(s.mul(ragged, 0.63), color, (0.158, 0.128, 0.034))

    pinholes = s.mul(s.remap(specks, 0.67, 0.79),
                     s.remap(mottling, 0.46, 0.61))
    color = s.mix(s.mul(pinholes, 0.58), color, (0.013, 0.017, 0.004))

    wet = s.add(s.mul(film, 0.53), s.mul(fibers, 0.47))
    rough = s.add(0.30, s.mul(wet, 0.17))
    rough = s.add(rough, s.mul(ragged, 0.025))

    height = s.add(s.mul(fibers, 0.25), s.mul(fine, 0.21))
    height = s.add(height, s.mul(midrib, 0.45))
    height = s.sub(height, s.mul(ragged, 0.19))
    normal = s.bump(height, 0.36, 0.00030)
    normal = s.bump(film, 0.17, 0.000075, normal)

    return s.finish(color, 0.0, rough, normal)


bronze_mat = make_bronze()
bowl_mat = make_bowl()
weed_mat = make_weed()


# ---------------------------------------------------------------------------
# Mesh accumulator with explicit corner normals and bake-priority attributes
# ---------------------------------------------------------------------------

class Geometry:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.materials = []
        self.normals = []
        self.details = []
        self.point_data = {}
        self.vector_data = {}

    def vertex(self, p, **attributes):
        idx = len(self.vertices)
        self.vertices.append(tuple(p))

        for name, data in self.point_data.items():
            data.append(0.0)
        for name, data in self.vector_data.items():
            data.append((0.0, 0.0, 0.0))

        for name, value in attributes.items():
            if isinstance(value, (tuple, list, Vector)):
                if name not in self.vector_data:
                    self.vector_data[name] = [(0.0, 0.0, 0.0)] * (idx + 1)
                self.vector_data[name][idx] = tuple(value)
            else:
                if name not in self.point_data:
                    self.point_data[name] = [0.0] * (idx + 1)
                self.point_data[name][idx] = float(value)

        return idx

    def face(self, indices, material=0, detail=0.85, normals=None):
        ids = tuple(indices)
        self.faces.append(ids)
        self.materials.append(material)
        self.details.append(detail)

        if normals is None:
            p0 = Vector(self.vertices[ids[0]])
            normal = Vector((0.0, 0.0, 0.0))
            for j in range(1, len(ids) - 1):
                a = Vector(self.vertices[ids[j]]) - p0
                b = Vector(self.vertices[ids[j + 1]]) - p0
                normal += a.cross(b)
            normal.normalize()
            self.normals.extend([tuple(normal)] * len(ids))
        else:
            self.normals.extend(tuple(Vector(n).normalized()) for n in normals)

    def build(self, name, mats, origin=(0.0, 0.0, 0.0)):
        origin = Vector(origin)
        mesh = bpy.data.meshes.new(name + "_mesh")
        mesh.from_pydata(
            [tuple(Vector(p) - origin) for p in self.vertices],
            [],
            self.faces
        )

        for mat in mats:
            mesh.materials.append(mat)

        for polygon, mat_index in zip(mesh.polygons, self.materials):
            polygon.material_index = mat_index
            polygon.use_smooth = True

        for key, values in self.point_data.items():
            attr = mesh.attributes.new(key, 'FLOAT', 'POINT')
            attr.data.foreach_set("value", values)

        for key, values in self.vector_data.items():
            attr = mesh.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
            attr.data.foreach_set("vector", [c for v in values for c in v])

        detail = mesh.attributes.new("detail", 'FLOAT', 'FACE')
        detail.data.foreach_set("value", self.details)

        mesh.update()
        mesh.normals_split_custom_set(self.normals)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin
        return obj


body = Geometry()


# ---------------------------------------------------------------------------
# Integral cast flange and closed shallow dished backing
# ---------------------------------------------------------------------------

# Radius, axial position, circumference resolution, polished-edge influence.
profile = [
    (0.10100, -0.01600, 20, 0.035),
    (0.11400, -0.00900, 20, 0.045),
    (0.13150, -0.00900, 40, 0.140),
    (0.13300, -0.00750, 40, 0.270),
    (0.13300,  0.00655, 40, 0.410),
    (0.13228,  0.00828, 40, 0.925),
    (0.13055,  0.00900, 40, 0.440),
    (0.11245,  0.00900, 40, 0.325),
    (0.11072,  0.00828, 40, 0.820),
    (0.11000,  0.00655, 40, 0.325),
    (0.11000, -0.00670, 40, 0.025),
    (0.09600, -0.01200, 40, 0.000),
]

rings = []

for radius, axial, count, polish in profile:
    ring = []
    for i in range(count):
        a = TAU * i / count
        uneven = 0.91 + 0.064 * sin(3.0 * a + 0.72) + 0.041 * sin(7.0 * a)
        ring.append(body.vertex(
            radial(a) * radius + Y * axial,
            rub=polish * uneven,
            edge=0.0,
            bar=0.0,
            fastener=0.0
        ))
    rings.append(ring)


def lathe_normal(a, components):
    r, y = components
    return (radial(a) * r + Y * y).normalized()


# Analytic shading follows the cast radii while preserving the machined land.
bands = [
    ((0.474, -0.881), (0.474, -0.881), 0, 0.30),
    ((0.000, -1.000), (0.000, -1.000), 0, 0.30),
    ((0.000, -1.000), (1.000,  0.000), 0, 0.42),
    ((1.000,  0.000), (1.000,  0.000), 0, 0.72),
    ((1.000,  0.000), (0.707,  0.707), 0, 0.98),
    ((0.707,  0.707), (0.000,  1.000), 0, 1.00),
    ((0.000,  1.000), (0.000,  1.000), 0, 1.00),
    ((0.000,  1.000), (-0.707, 0.707), 0, 1.00),
    ((-0.707, 0.707), (-1.000, 0.000), 0, 0.98),
    ((-1.000, 0.000), (-1.000, 0.000), 0, 0.67),
    ((-0.410, 0.912), (0.000,  1.000), 1, 0.48),
]

for j, (na, nb, mat, importance) in enumerate(bands):
    ra = rings[j]
    rb = rings[j + 1]
    count_a = len(ra)
    count_b = len(rb)

    for i in range(count_a):
        i1 = (i + 1) % count_a
        a0 = TAU * i / count_a
        a1 = TAU * (i + 1) / count_a

        n0 = lathe_normal(a0, na)
        n1 = lathe_normal(a1, na)
        m0 = lathe_normal(a0, nb)
        m1 = lathe_normal(a1, nb)

        if count_b == count_a:
            body.face(
                [ra[i], ra[i1], rb[i1], rb[i]],
                mat, importance, [n0, n1, m1, m0]
            )
        else:
            b0 = 2 * i
            bm = (2 * i + 1) % count_b
            b1 = (2 * i + 2) % count_b
            mm = lathe_normal((a0 + a1) * 0.5, nb)
            body.face([ra[i], ra[i1], rb[bm]],
                      mat, importance, [n0, n1, mm])
            body.face([ra[i], rb[bm], rb[b0]],
                      mat, importance, [n0, mm, m0])
            body.face([ra[i1], rb[b1], rb[bm]],
                      mat, importance, [n1, m1, mm])

body.face(list(reversed(rings[0])), 0, 0.30)
body.face(rings[-1], 1, 0.47)


# ---------------------------------------------------------------------------
# Crossed bronze grate
# ---------------------------------------------------------------------------

def grate_bar(across, offset, bottom, top, bevel, variation):
    along = across.cross(Y).normalized()
    half = 0.0035
    c = bevel

    # Both ends terminate inside the throat wall.
    nearest = max(0.0, abs(offset) - half)
    extent = sqrt(0.11155 ** 2 - nearest ** 2)

    section = [
        (-half, bottom, -1.0, 0.045),
        ( half, bottom,  1.0, 0.045),
        ( half, top - c, 1.0, 0.285),
        ( half - c, top, (half - c) / half, 0.245),
        (-half + c, top, (-half + c) / half, 0.245),
        (-half, top - c, -1.0, 0.285),
    ]

    ends = []
    for sign in (-1.0, 1.0):
        loop = []
        for u, y, edge, polish in section:
            p = across * (offset + u) + Y * y + along * (sign * extent)
            loop.append(body.vertex(
                p, rub=polish * variation, edge=edge,
                bar=1.0, fastener=0.0
            ))
        ends.append(loop)

    n = len(section)
    a, b = ends

    side_normals = [
        (-Y, -Y),
        (across, across),
        (across, Y),
        (Y, Y),
        (Y, -across),
        (-across, -across),
    ]

    for i, (ni, nj) in enumerate(side_normals):
        j = (i + 1) % n
        importance = 0.96 if i in (2, 3, 4) else 0.59
        if i == 0:
            importance = 0.34
        body.face(
            [a[i], a[j], b[j], b[i]],
            0, importance, [ni, nj, nj, ni]
        )

    body.face(list(reversed(a)), 0, 0.30)
    body.face(b, 0, 0.30)


for i in range(-4, 5):
    grate_bar(
        Vector((0.0, 0.0, 1.0)),
        i * 0.022,
        -0.00565, 0.00125,
        0.00100, random.uniform(0.76, 1.08)
    )

for i in range(-4, 5):
    grate_bar(
        Vector((1.0, 0.0, 0.0)),
        i * 0.022,
        0.00015, 0.00705,
        0.00120, random.uniform(0.88, 1.22)
    )


# ---------------------------------------------------------------------------
# Eight seated bronze hex fasteners with chamfered driving faces
# ---------------------------------------------------------------------------

def hex_fastener(a):
    center = radial(a) * BOLT_RADIUS
    spin = random.uniform(0.0, PI / 3.0)
    size = random.uniform(0.00805, 0.00825)
    polish = random.uniform(0.83, 1.08)

    levels = [
        (size, 0.00830, 0.080),
        (size, 0.01252, 0.860),
        (size - 0.00132, 0.01385, 0.505),
    ]

    loops = []
    for radius, height, rub in levels:
        loop = []
        for k in range(6):
            theta = spin + k * TAU / 6.0
            p = center + radial(theta) * radius + Y * height
            loop.append(body.vertex(
                p, rub=rub * polish, edge=0.0,
                bar=0.0, fastener=1.0
            ))
        loops.append(loop)

    for k in range(6):
        j = (k + 1) % 6
        face_axis = radial(spin + (k + 0.5) * TAU / 6.0)
        side_a = (face_axis * 0.91 + radial(spin + k * TAU / 6.0) * 0.09).normalized()
        side_b = (face_axis * 0.91 + radial(spin + j * TAU / 6.0) * 0.09).normalized()

        body.face(
            [loops[0][k], loops[0][j], loops[1][j], loops[1][k]],
            0, 0.83, [side_a, side_b, side_b, side_a]
        )

        lower_a = (side_a * 0.88 + Y * 0.48).normalized()
        lower_b = (side_b * 0.88 + Y * 0.48).normalized()
        upper_a = (side_a * 0.35 + Y * 0.94).normalized()
        upper_b = (side_b * 0.35 + Y * 0.94).normalized()

        body.face(
            [loops[1][k], loops[1][j], loops[2][j], loops[2][k]],
            0, 1.0, [lower_a, lower_b, upper_b, upper_a]
        )

    body.face(list(reversed(loops[0])), 0, 0.30)
    body.face(loops[2], 0, 1.0)


for bolt_angle in BOLT_ANGLES:
    hex_fastener(bolt_angle)

intake = body.build("IntakeStrainer", [bronze_mat, bowl_mat])


# ---------------------------------------------------------------------------
# Three independent wet weed tangles
# ---------------------------------------------------------------------------

# Each entry describes one closed leaf sweep.
# Segments, start, end, lateral spread, maximum width, tint, blade character.
strand_specs = [
    (16, -0.1300, 0.1080,  0.0000, 0.0208, 0.54, 1.00),
    (11, -0.1100, 0.1150, -0.0090, 0.0115, 0.72, 0.76),
    ( 9, -0.0900, 0.1320,  0.0135, 0.0051, 0.21, 0.08),
    ( 9, -0.1170, 0.0940, -0.0158, 0.0048, 0.35, 0.04),
    ( 9, -0.0820, 0.1160,  0.0075, 0.0062, 0.43, 0.14),
    ( 9, -0.0990, 0.1030, -0.0050, 0.0043, 0.16, 0.03),
    ( 8, -0.1370, 0.0860,  0.0167, 0.0049, 0.63, 0.09),
    ( 8, -0.0850, 0.1220, -0.0115, 0.0039, 0.28, 0.02),
]


def strand_samples(start, end, knot, segments, anchor=None):
    # All leaves pass through a shared entangled region.
    if anchor is not None:
        left_count = max(2, round(segments * (knot - start) / (end - start)))
        left_count = min(segments - 2, left_count)
        samples = [start, anchor]
        for i in range(1, left_count):
            t = i / (left_count - 1)
            samples.append(anchor + (knot - anchor) * t)
        for i in range(1, segments - left_count + 1):
            t = i / (segments - left_count)
            samples.append(knot + (end - knot) * t)
        return samples

    left_count = max(2, round(segments * (knot - start) / (end - start)))
    left_count = min(segments - 2, left_count)

    samples = []
    for i in range(left_count + 1):
        samples.append(start + (knot - start) * i / left_count)
    for i in range(1, segments - left_count + 1):
        samples.append(knot + (end - knot) * i / (segments - left_count))
    return samples


def make_tangle(index, degrees, offset):
    g = Geometry()
    rng = random.Random(91371 + index * 7919)

    angle = math.radians(degrees)
    direction = radial(angle)
    sideways = transverse(angle)

    knot = (-0.01963, -0.03926, -0.01963)[index]
    knot_height = (0.01615, 0.02365, 0.03120)[index]
    common_phase = (0.42, 2.17, 4.73)[index]

    anchor_angle = BOLT_ANGLES[(5, 6, 7)[index]]
    anchor_point = radial(anchor_angle) * BOLT_RADIUS
    anchor_s = anchor_point.dot(direction)
    anchor_side = anchor_point.dot(sideways) - offset

    for strand_id, spec in enumerate(strand_specs):
        segments, start, end, spread, width, base_tone, broad = spec
        primary = strand_id == 0

        if primary:
            start += rng.uniform(-0.0012, 0.0012)
            end += rng.uniform(-0.0045, 0.0045)
        else:
            start += rng.uniform(-0.0055, 0.0055)
            end += rng.uniform(-0.0055, 0.0055)

        width *= rng.uniform(0.89, 1.10)
        spread *= rng.uniform(0.85, 1.10)
        if index == 1:
            spread *= -1.0

        tone = clamp(base_tone + rng.uniform(-0.072, 0.072)
                     + (0.015, -0.052, 0.031)[index], 0.08, 0.92)

        phase = rng.uniform(0.0, TAU)
        twist_phase = rng.uniform(0.0, TAU)
        waves = rng.uniform(1.04, 1.74)
        twist_rate = rng.uniform(1.12, 2.08)
        curl_sign = rng.choice((-1.0, 1.0))
        end_curl = rng.uniform(0.004, 0.011) * curl_sign
        root_curl = rng.uniform(-0.0065, 0.0065)
        lift = rng.uniform(-0.0015, 0.0054)
        curl_lift = rng.uniform(-0.003, 0.0053)
        seed = rng.uniform(1.0, 92.0)
        center_bias = spread * 0.23
        center_height = rng.uniform(-0.00052, 0.00052)
        if primary:
            center_bias = 0.0
            center_height = 0.0

        samples = strand_samples(
            start, end, knot, segments,
            anchor_s if primary else None
        )

        centers = []
        widths = []
        rolls = []

        for j, s in enumerate(samples):
            t = (s - start) / (end - start)
            d = s - knot
            loosen = smoothstep(0.0, 0.053, abs(d))
            tip = smoothstep(0.72, 1.0, t)
            root = 1.0 - smoothstep(0.0, 0.22, t)

            group_wave = (
                0.0037 * sin(31.0 * d + common_phase)
                + 0.0018 * sin(65.0 * d + common_phase * 1.37)
                - 0.0037 * sin(common_phase)
                - 0.0018 * sin(common_phase * 1.37)
            )

            mobile = (
                (0.0028 + 0.0017 * (1.0 - broad))
                * sin(TAU * waves * t + phase)
                + 0.00155 * sin(TAU * 2.65 * t + phase * 0.53)
            )

            side = group_wave * 0.69
            side += center_bias + (spread - center_bias) * loosen
            side += mobile * loosen
            side += end_curl * tip + root_curl * root

            if primary:
                side *= 0.68
                # The broad blade rests across a seated fastener.
                attachment = 1.0 - smoothstep(0.0, 0.033, abs(s - anchor_s))
                side = side * (1.0 - attachment) + anchor_side * attachment

            envelope = max(0.0, sin(PI * t))
            if broad > 0.5:
                taper = 0.155 + 0.845 * envelope ** 0.54
                taper *= 0.84 + 0.22 * t
                ruffle = (
                    1.0
                    + 0.135 * sin(8.0 * PI * t + phase)
                    + 0.073 * sin(15.0 * PI * t + twist_phase)
                    + rng.uniform(-0.068, 0.068)
                )
            else:
                taper = 0.39 + 0.61 * envelope ** 0.36
                taper *= 1.0 - 0.21 * tip
                ruffle = 1.0 + 0.094 * sin(5.0 * PI * t + phase)
                ruffle += rng.uniform(-0.053, 0.053)

            w = max(0.00175, width * taper * ruffle)
            if primary and abs(s - anchor_s) < 0.00001:
                w = max(w, 0.0072)

            roll = (
                (0.48 + 0.30 * (1.0 - broad))
                * sin(TAU * twist_rate * t + twist_phase)
                + 0.205 * sin(TAU * 2.85 * t + phase)
                + 0.20 * curl_sign * (t - 0.5)
            )
            roll *= 0.22 + 0.78 * loosen
            if primary:
                roll += 0.17 * sin(10.0 * PI * t + common_phase) * loosen
                roll *= smoothstep(0.0, 0.026, abs(s - anchor_s))

            height = knot_height + center_height
            height += loosen * (
                0.0029 * sin(39.0 * d + common_phase)
                + 0.00235 * sin(TAU * waves * t + twist_phase)
                + lift
            )
            height += curl_lift * tip

            # The upper tangles descend onto the grate toward their ends.
            if index:
                height -= (0.0030 if index == 1 else 0.0083) * loosen
                height += 0.0019 * sin(62.0 * d + phase) * loosen

            if primary:
                hold = 1.0 - smoothstep(0.0, 0.048, abs(s - anchor_s))
                height = height * (1.0 - hold) + 0.01428 * hold

            vertical_extent = abs(sin(roll)) * w * 0.5 + 0.00078
            height = clamp(
                height,
                0.01007 + vertical_extent,
                0.03990 - vertical_extent
            )

            centers.append(direction * s + sideways * (offset + side) + Y * height)
            widths.append(w)
            rolls.append(roll)

        # Construct each section perpendicular to the local centerline.
        frames = []
        positions = []
        rails = [[], [], [], []]
        half_thickness = 0.00075

        for j in range(len(centers)):
            if j == 0:
                tangent = centers[1] - centers[0]
            elif j == len(centers) - 1:
                tangent = centers[-1] - centers[-2]
            else:
                prev = (centers[j] - centers[j - 1]).normalized()
                nxt = (centers[j + 1] - centers[j]).normalized()
                tangent = prev + nxt

            tangent.normalize()
            w0 = (sideways - tangent * tangent.dot(sideways)).normalized()
            n0 = tangent.cross(w0).normalized()

            roll = rolls[j]
            w_axis = (w0 * cos(roll) + n0 * sin(roll)).normalized()
            normal = tangent.cross(w_axis).normalized()
            frames.append((tangent, w_axis, normal))

            hw = widths[j] * 0.5
            center = centers[j]

            # Keep the complete thickness inside the specified weed envelope.
            dy = abs(w_axis.y) * hw + abs(normal.y) * half_thickness
            center.y = clamp(center.y, 0.01002 + dy, 0.03998 - dy)

            section = [
                center - w_axis * hw - normal * half_thickness,
                center + w_axis * hw - normal * half_thickness,
                center + w_axis * hw + normal * half_thickness,
                center - w_axis * hw + normal * half_thickness,
            ]
            positions.append(section)

            for k in range(4):
                rails[k].append(section[k])

        # Physical longitudinal distance prevents fiber stretching on curls.
        distances = [0.0]
        for j in range(1, len(centers)):
            distances.append(distances[-1] + (centers[j] - centers[j - 1]).length)

        loops = []
        signs = (-1.0, 1.0, 1.0, -1.0)

        for j, section in enumerate(positions):
            loop = []
            for k, p in enumerate(section):
                loop.append(g.vertex(
                    p,
                    fiber=(signs[k], distances[j] + seed * 0.013, seed),
                    tone=tone,
                    blade=broad
                ))
            loops.append(loop)

        # Smooth longitudinal shading with a very slight convex leaf section.
        corner_normals = []
        for j in range(len(loops)):
            tangent, w_axis, normal = frames[j]
            normals_at_j = []

            for k in range(4):
                if j == 0:
                    rail_t = rails[k][1] - rails[k][0]
                elif j == len(loops) - 1:
                    rail_t = rails[k][-1] - rails[k][-2]
                else:
                    rail_t = (
                        (rails[k][j] - rails[k][j - 1]).normalized()
                        + (rails[k][j + 1] - rails[k][j]).normalized()
                    )
                rail_t.normalize()

                outward = rail_t.cross(w_axis)
                if outward.length_squared < 1.e-12:
                    outward = normal.copy()
                outward.normalize()

                if outward.dot(normal) < 0.0:
                    outward.negate()

                convexity = 0.095 + 0.085 * broad
                outward = (outward + w_axis * signs[k] * convexity).normalized()
                normals_at_j.append(outward)

            corner_normals.append(normals_at_j)

        for j in range(len(loops) - 1):
            a = loops[j]
            b = loops[j + 1]

            for k in range(4):
                m = (k + 1) % 4
                ids = [a[k], a[m], b[m], b[k]]

                if k == 0:
                    normals = [
                        -corner_normals[j][k],
                        -corner_normals[j][m],
                        -corner_normals[j + 1][m],
                        -corner_normals[j + 1][k],
                    ]
                    detail = 0.78
                elif k == 2:
                    normals = [
                        corner_normals[j][k],
                        corner_normals[j][m],
                        corner_normals[j + 1][m],
                        corner_normals[j + 1][k],
                    ]
                    detail = 1.0
                else:
                    sign = 1.0 if k == 1 else -1.0
                    wa = frames[j][1] * sign
                    wb = frames[j + 1][1] * sign
                    normals = [wa, wa, wb, wb]
                    detail = 0.62

                # Triangulate the twisted quads along their shorter diagonal.
                p0, p1, p2, p3 = [Vector(g.vertices[v]) for v in ids]
                if (p0 - p2).length_squared < (p1 - p3).length_squared:
                    triangles = ((0, 1, 2), (0, 2, 3))
                else:
                    triangles = ((0, 1, 3), (1, 2, 3))

                for tri in triangles:
                    g.face(
                        [ids[h] for h in tri],
                        0, detail,
                        [normals[h] for h in tri]
                    )

        g.face(list(reversed(loops[0])), 0, 0.58)
        g.face(loops[-1], 0, 0.62)

    obj = g.build("Move_weed" + str(index), [weed_mat], PIVOT)
    obj.parent = intake
    obj.location = PIVOT
    return obj


weed0 = make_tangle(0, 22.0, -0.034)
weed1 = make_tangle(1, 82.0, 0.000)
weed2 = make_tangle(2, 142.0, 0.034)


# ---------------------------------------------------------------------------
# Final geometry and triangle-budget checks
# ---------------------------------------------------------------------------

objects = (intake, weed0, weed1, weed2)
triangle_total = 0

for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_total += len(mesh.loop_triangles)

assert triangle_total <= 3500, "IntakeStrainer exceeds the triangle budget"
assert all(len(obj.data.materials) > 0 for obj in objects)
assert all((obj.location - PIVOT).length < 1.e-7 for obj in objects[1:])
assert all(obj.parent == intake for obj in objects[1:])
