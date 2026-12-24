import bpy
import math
import random
from mathutils import Vector

random.seed(73491)

# PowerBoard
# Coordinates are in metres. The operator stands on the positive Y side.
# All geometry is built directly into one stationary mesh and thirteen
# independently pivoted moving meshes. No UV layers are created.

PI = math.pi
TAU = 2.0 * PI
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))

FRONT = 0.0354
BAYS = (0.460, 0.230, 0.0, -0.230, -0.460)
METERS = (0.394, 0.0, -0.394)
BUTTONS = (0.500, 0.300, 0.100, -0.100, -0.300, -0.500)

# ---------------------------------------------------------------------------
# Material construction
# ---------------------------------------------------------------------------

materials = {}


class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.counter = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bs = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bs.outputs["BSDF"], self.out.inputs["Surface"])

        geo = self.node("ShaderNodeNewGeometry")
        self.pos = geo.outputs["Position"]
        self.normal = geo.outputs["Normal"]

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_name = "stock"
        self.local = attr.outputs["Vector"]

        self.xyz = self.split(self.pos)
        self.uvw = self.split(self.local)
        self.nxyz = self.split(self.normal)

        materials[name] = self.mat

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        n.location = (-2200 + (i % 10) * 215, 900 - (i // 10) * 235)
        self.counter += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def split(self, vec):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], vec)
        return tuple(n.outputs[i] for i in range(3))

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def ramp(self, a, lo, hi, v0=0.0, v1=1.0):
        n = self.node("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHERSTEP"
        n.clamp = True
        for i, v in enumerate((a, lo, hi, v0, v1)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, a, b, fac):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        self.put(n.inputs[0], fac)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def stretch(self, vec, factors):
        n = self.node("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        self.put(n.inputs[0], vec)
        self.put(n.inputs[1], factors)
        return n.outputs[0]

    def noise(self, scale, detail=3.0, vec=None, rough=0.62):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        self.put(n.inputs["Vector"], self.pos if vec is None else vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def radius(self):
        u, v, _ = self.uvw
        return self.op("SQRT", self.add(self.mul(u, u), self.mul(v, v)))

    def band(self, value, center, inner, outer):
        return self.ramp(self.absolute(self.sub(value, center)),
                         inner, outer, 1.0, 0.0)

    def finish(self, color, metallic, roughness, height=None,
               distance=0.00015, strength=0.32):
        self.put(self.bs.inputs["Base Color"], color)
        self.put(self.bs.inputs["Metallic"], metallic)
        self.put(self.bs.inputs["Roughness"], roughness)

        if height is not None:
            b = self.node("ShaderNodeBump")
            b.inputs["Distance"].default_value = distance
            b.inputs["Strength"].default_value = strength
            self.put(b.inputs["Height"], height)
            self.links.new(b.outputs["Normal"], self.bs.inputs["Normal"])

        self.bs.location = (400, 100)
        self.out.location = (720, 100)
        return self.mat


def rgba(r, g, b):
    return (r, g, b, 1.0)


def painted_cabinet():
    s = Surface("PowerBoard | Weathered grey-green enamel")
    x, y, z = s.xyz
    nx, ny, nz = s.nxyz
    ax = s.absolute(x)

    broad = s.noise(5.8, 5.0)
    mottling = s.noise(43.0, 5.0)
    chipnoise = s.noise(178.0, 4.0)
    micro = s.noise(1250.0, 2.5)
    vertical = s.noise(1.0, 4.0,
                       s.stretch(s.pos, (145.0, 66.0, 10.5)))
    scratches = s.noise(1.0, 2.0,
                        s.stretch(s.pos, (53.0, 570.0, 1270.0)))

    # Distance to the outer rolled edges and the inner frame return.
    dx = s.sub(0.660, ax)
    dz = s.minimum(s.sub(0.540, z), s.add(z, 0.500))
    edge_distance = s.minimum(dx, dz)
    outer = s.ramp(edge_distance, 0.002, 0.027, 1.0, 0.0)
    return_edge = s.band(edge_distance, 0.0215, 0.0015, 0.0065)
    corners = s.mul(s.ramp(dx, 0.005, 0.081, 1.0, 0.0),
                    s.ramp(dz, 0.005, 0.077, 1.0, 0.0))
    edge = s.maximum(outer, s.mul(return_edge, 0.67))
    edge = s.add(edge, s.mul(corners, 0.70))

    # Broad, irregular hand-contact deposits.
    grip = s.mul(s.band(ax, 0.607, 0.015, 0.067),
                 s.band(z, 0.0, 0.138, 0.211))

    breaker_x = s.mul(
        s.absolute(s.sub(s.mul(x, 1.0 / 0.230),
                         s.op("ROUND", s.mul(x, 1.0 / 0.230)))),
        0.230)
    breaker_area = s.mul(
        s.band(breaker_x, 0.0, 0.046, 0.109),
        s.band(z, -0.186, 0.061, 0.121))
    breaker_area = s.mul(breaker_area,
                         s.ramp(ax, 0.534, 0.568, 1.0, 0.0))

    button_coord = s.mul(s.sub(x, 0.100), 5.0)
    button_dx = s.mul(s.absolute(s.sub(button_coord,
                                       s.op("ROUND", button_coord))), 0.2)
    button_r = s.op("SQRT",
                    s.add(s.mul(button_dx, button_dx),
                          s.mul(s.add(z, 0.372), s.add(z, 0.372))))
    button_area = s.ramp(button_r, 0.018, 0.069, 1.0, 0.0)
    button_area = s.mul(button_area,
                        s.ramp(ax, 0.547, 0.584, 1.0, 0.0))

    touch = s.maximum(grip, s.maximum(breaker_area, button_area))
    touch = s.mul(touch, s.ramp(mottling, 0.23, 0.72, 0.20, 0.93))
    face_mask = s.ramp(y, 0.021, 0.034)
    touch = s.mul(touch, face_mask)

    # Accumulation against the gauge flanges.
    gauge_coord = s.mul(x, 1.0 / 0.394)
    gauge_dx = s.mul(s.sub(gauge_coord, s.op("ROUND", gauge_coord)), 0.394)
    gauge_dz = s.sub(z, 0.193)
    gauge_r = s.op("SQRT", s.add(s.mul(gauge_dx, gauge_dx),
                                 s.mul(gauge_dz, gauge_dz)))
    meter_grime = s.mul(s.band(gauge_r, 0.190, 0.002, 0.014),
                        s.ramp(ax, 0.580, 0.603, 1.0, 0.0))
    meter_grime = s.mul(meter_grime, face_mask)

    # Gravity streaks originate at the eight actual fasteners.
    warp = s.mul(s.sub(vertical, 0.5), 0.009)
    streak_x = s.absolute(s.add(s.sub(ax, 0.608), warp))
    streaks = 0.0
    screw_dirt = 0.0

    for h, length in ((0.464, 0.167), (0.222, 0.108),
                      (-0.222, 0.153), (-0.453, 0.040)):
        down = s.sub(h, z)
        trail = s.mul(s.ramp(down, -0.003, 0.005),
                      s.ramp(down, 0.008, length, 1.0, 0.0))
        trail = s.mul(trail, s.ramp(streak_x, 0.0009, 0.009, 1.0, 0.0))
        streaks = s.maximum(streaks, trail)
        sd = s.add(s.mul(s.sub(ax, 0.608), s.sub(ax, 0.608)),
                   s.mul(down, down))
        screw_dirt = s.maximum(screw_dirt,
                               s.ramp(sd, 0.000045, 0.00040, 1.0, 0.0))

    streaks = s.mul(s.mul(streaks, face_mask),
                    s.ramp(vertical, 0.26, 0.69, 0.18, 0.94))
    screw_dirt = s.mul(screw_dirt, face_mask)

    # Coating loss has separate primer, oxide and exposed steel regions.
    injury = s.add(s.mul(chipnoise, 0.54), s.mul(mottling, 0.30))
    injury = s.add(injury, s.mul(broad, 0.16))
    injury = s.add(injury, s.mul(edge, 0.265))
    injury = s.add(injury, s.mul(screw_dirt, 0.20))
    injury = s.add(injury, s.mul(touch, 0.085))

    hairline = s.mul(s.ramp(scratches, 0.715, 0.782),
                     s.ramp(mottling, 0.51, 0.70))
    injury = s.add(injury, s.mul(hairline, 0.135))
    primer = s.ramp(injury, 0.700, 0.747)
    bare = s.ramp(injury, 0.756, 0.797)
    oxide = s.mul(bare, s.ramp(mottling, 0.30, 0.62))
    steel = s.mul(bare, s.sub(1.0, oxide))

    color = s.mix(rgba(0.085, 0.127, 0.111),
                  rgba(0.196, 0.245, 0.209),
                  s.ramp(broad, 0.23, 0.76))
    color = s.mix(color, rgba(0.256, 0.282, 0.246),
                  s.mul(s.ramp(mottling, 0.36, 0.72), 0.32))
    color = s.mix(color, rgba(0.078, 0.083, 0.065), s.mul(primer, 0.91))
    color = s.mix(color, rgba(0.212, 0.219, 0.201), steel)
    rust_color = s.mix(rgba(0.055, 0.020, 0.008),
                       rgba(0.286, 0.086, 0.020), chipnoise)
    color = s.mix(color, rust_color, oxide)

    dirt = s.maximum(s.mul(meter_grime, 0.71),
                     s.maximum(s.mul(touch, 0.61), s.mul(screw_dirt, 0.67)))
    color = s.mix(color, rgba(0.023, 0.031, 0.024), dirt)
    color = s.mix(color, rgba(0.119, 0.060, 0.024), s.mul(streaks, 0.78))

    salt = s.mul(s.ramp(s.add(s.mul(mottling, 0.58),
                              s.mul(chipnoise, 0.42)), 0.614, 0.728),
                 s.clamp(s.add(s.mul(edge, 0.73),
                               s.add(s.mul(corners, 0.67),
                                     s.mul(streaks, 0.81)))))
    color = s.mix(color, rgba(0.472, 0.486, 0.421), s.mul(salt, 0.83))

    upward = s.ramp(nz, 0.33, 0.93)
    dust = s.mul(upward, s.ramp(broad, 0.24, 0.69, 0.12, 0.57))
    color = s.mix(color, rgba(0.255, 0.234, 0.180), dust)

    # The cabinet door gasket is a recessed dark material line.
    side = s.ramp(s.absolute(ny), 0.18, 0.80, 1.0, 0.0)
    gasket = s.mul(side, s.band(y, 0.019, 0.0009, 0.0021))
    color = s.mix(color, rgba(0.009, 0.012, 0.010), gasket)

    rough = s.ramp(mottling, 0.20, 0.78, 0.43, 0.71)
    rough = s.sub(rough, s.mul(touch, 0.23))
    rough = s.add(rough, s.mul(salt, 0.17))
    rough = s.add(rough, s.mul(oxide, 0.18))
    rough = s.sub(rough, s.mul(steel, 0.17))

    height = s.add(s.mul(micro, 0.29), s.mul(mottling, 0.12))
    height = s.add(height, s.mul(salt, 0.28))
    height = s.sub(height, s.mul(primer, 0.36))
    height = s.sub(height, s.mul(bare, 0.43))
    height = s.sub(height, s.mul(gasket, 0.90))
    height = s.sub(height, s.mul(hairline, 0.31))

    return s.finish(color, s.mul(steel, 0.90), s.clamp(rough),
                    height, 0.00032, 0.55)


def aged_metal(name, low, high, metallic=0.86, roughness=0.35,
               rust_amount=0.24, polished=False):
    s = Surface(name)
    n = s.noise(65.0, 4.5)
    f = s.noise(690.0, 3.0)
    grain = s.noise(1.0, 2.0,
                    s.stretch(s.pos, (1260.0, 860.0, 82.0)))
    color = s.mix(low, high, s.ramp(n, 0.22, 0.76))
    oxidation = s.mul(s.ramp(s.add(s.mul(n, 0.70),
                                    s.mul(f, 0.30)), 0.59, 0.725),
                       rust_amount)
    color = s.mix(color, rgba(0.178, 0.058, 0.016), oxidation)
    color = s.mix(color, rgba(0.039, 0.043, 0.036),
                  s.mul(s.ramp(f, 0.63, 0.75), 0.23))
    rough = s.add(roughness, s.mul(s.sub(n, 0.5), 0.32))
    rough = s.add(rough, s.mul(oxidation, 0.35))
    if polished:
        hand = s.band(s.xyz[2], 0.0, 0.078, 0.151)
        rough = s.sub(rough, s.mul(hand, 0.085))
        color = s.mix(color, rgba(0.303, 0.316, 0.300),
                      s.mul(hand, 0.23))
    height = s.add(s.mul(f, 0.51), s.mul(grain, 0.27))
    height = s.sub(height, s.mul(oxidation, 0.42))
    return s.finish(color, s.mul(metallic, s.sub(1.0, oxidation)),
                    s.clamp(rough), height, 0.00010, 0.32)


def polymer(name, dark, light, roughness=0.42, lever=False):
    s = Surface(name)
    n = s.noise(76.0, 4.0)
    f = s.noise(1050.0, 2.6)
    c = s.mix(dark, light, s.ramp(n, 0.25, 0.76))
    r = s.add(roughness, s.mul(s.sub(n, 0.50), 0.26))
    if lever:
        x, y, z = s.uvw
        wear = s.maximum(s.ramp(s.absolute(x), 0.035, 0.044),
                         s.ramp(s.absolute(z), 0.024, 0.034))
        wear = s.mul(wear, s.ramp(f, 0.29, 0.67, 0.27, 0.81))
        c = s.mix(c, rgba(0.053, 0.056, 0.050), wear)
        r = s.sub(r, 0.085)
    return s.finish(c, 0.0, r, f, 0.000068, 0.27)


def gauge_bezel():
    s = Surface("PowerBoard | Rolled black instrument bezels")
    r = s.radius()
    n = s.noise(68.0, 4.0)
    f = s.noise(910.0, 2.5)
    lip = s.maximum(s.band(r, 0.1840, 0.0005, 0.0022),
                    s.band(r, 0.1618, 0.0004, 0.0016))
    groove = s.band(r, 0.1682, 0.00040, 0.00105)
    wear = s.mul(lip, s.ramp(s.add(s.mul(n, 0.65),
                                   s.mul(f, 0.35)), 0.46, 0.70))
    c = s.mix(rgba(0.006, 0.008, 0.009),
              rgba(0.030, 0.033, 0.032), n)
    c = s.mix(c, rgba(0.151, 0.143, 0.115), wear)
    c = s.mix(c, rgba(0.0025, 0.003, 0.003), groove)
    dust = s.mul(s.ramp(s.nxyz[2], 0.35, 0.95),
                 s.ramp(n, 0.32, 0.73, 0.0, 0.31))
    c = s.mix(c, rgba(0.149, 0.131, 0.096), dust)
    rough = s.add(0.30, s.mul(n, 0.21))
    rough = s.sub(rough, s.mul(wear, 0.15))
    height = s.sub(s.mul(f, 0.21), s.mul(groove, 0.73))
    return s.finish(c, s.add(0.18, s.mul(wear, 0.69)),
                    rough, height, 0.00020, 0.43)


def blank_surface(name, base, metallic, roughness):
    s = Surface(name)
    f = s.noise(810.0, 2.0)
    return s.finish(base, metallic,
                    s.add(roughness, s.mul(s.sub(f, 0.5), 0.026)),
                    f, 0.000012, 0.10)


def screw_material():
    s = Surface("PowerBoard | Slotted oxidised screw heads")
    u, v, h = s.uvw
    r = s.radius()
    n = s.noise(550.0, 3.0)
    slot = s.mul(s.band(v, 0.0, 0.00057, 0.00092),
                 s.ramp(s.absolute(u), 0.0055, 0.0068, 1.0, 0.0))
    slot = s.mul(slot, s.ramp(h, 0.0036, 0.0050))
    rim = s.ramp(r, 0.0064, 0.0084)
    rust = s.mul(s.ramp(n, 0.48, 0.69), s.add(0.27, s.mul(rim, 0.68)))
    c = s.mix(rgba(0.103, 0.112, 0.107),
              rgba(0.312, 0.315, 0.277), n)
    c = s.mix(c, rgba(0.167, 0.052, 0.013), rust)
    c = s.mix(c, rgba(0.007, 0.009, 0.008), slot)
    height = s.sub(s.mul(n, 0.11), s.mul(slot, 0.92))
    return s.finish(c, s.mul(0.82, s.sub(1.0, rust)),
                    s.add(0.31, s.mul(rust, 0.41)),
                    height, 0.00072, 0.83)


def collar_material():
    s = Surface("PowerBoard | Nickel plated control collars")
    r = s.radius()
    n = s.noise(170.0, 3.0)
    f = s.noise(1050.0, 2.0)
    groove = s.maximum(s.band(r, 0.0242, 0.00045, 0.00105),
                       s.band(r, 0.0289, 0.00015, 0.0006))
    c = s.mix(rgba(0.125, 0.137, 0.126),
              rgba(0.353, 0.359, 0.321), n)
    c = s.mix(c, rgba(0.017, 0.021, 0.018), s.mul(groove, 0.90))
    return s.finish(c, 0.83, s.add(0.255, s.mul(n, 0.21)),
                    s.sub(s.mul(f, 0.19), groove), 0.00027, 0.48)


def flag_material():
    s = Surface("PowerBoard | Worn red trip plates")
    u, v, w = s.uvw
    edge = s.minimum(s.sub(0.052, s.absolute(u)),
                     s.sub(0.022, s.absolute(v)))
    n = s.noise(245.0, 4.0)
    f = s.noise(1150.0, 2.0)
    chip = s.mul(s.ramp(edge, 0.0001, 0.0027, 1.0, 0.0),
                 s.ramp(n, 0.41, 0.69))
    c = s.mix(rgba(0.260, 0.013, 0.007),
              rgba(0.474, 0.039, 0.017), n)
    c = s.mix(c, rgba(0.208, 0.198, 0.157), chip)
    return s.finish(c, s.mul(0.72, chip),
                    s.add(0.38, s.mul(n, 0.18)),
                    s.sub(s.mul(f, 0.14), chip), 0.00012, 0.37)


def lens_material(name, dark, light):
    s = Surface(name)
    n = s.noise(350.0, 2.0)
    f = s.noise(1350.0, 2.0)
    c = s.mix(dark, light, s.ramp(n, 0.22, 0.77))
    return s.finish(c, 0.04, s.add(0.235, s.mul(n, 0.17)),
                    f, 0.000028, 0.12)


def gland_material():
    s = Surface("PowerBoard | Tarnished cable compression fittings")
    u, v, h = s.uvw
    a = s.op("ARCTAN2", v, u)
    flute = s.mul(s.add(s.op("COSINE", s.mul(a, 20.0)), 1.0), 0.5)
    flute = s.mul(flute, s.band(h, 0.014, 0.008, 0.012))
    seam = s.maximum(s.band(h, 0.006, 0.0006, 0.0016),
                     s.band(h, 0.025, 0.0005, 0.0017))
    rubber = s.ramp(h, 0.030, 0.034)
    n = s.noise(255.0, 3.5)
    c = s.mix(rgba(0.092, 0.097, 0.079),
              rgba(0.246, 0.237, 0.179), n)
    c = s.mix(c, rgba(0.012, 0.015, 0.013), s.maximum(rubber, seam))
    c = s.mix(c, rgba(0.051, 0.055, 0.042), s.mul(flute, 0.24))
    height = s.sub(s.add(s.mul(n, 0.17), s.mul(flute, 0.55)), seam)
    return s.finish(c, s.mul(0.78, s.sub(1.0, rubber)),
                    s.add(0.37, s.mul(n, 0.25)), height, 0.00044, 0.61)


paint = painted_cabinet()
bezel = gauge_bezel()
dial = blank_surface("PowerBoard | Blank warm ivory dial",
                     rgba(0.726, 0.704, 0.589), 0.0, 0.57)
plate = blank_surface("PowerBoard | Plain satin aluminium decal grounds",
                      rgba(0.418, 0.443, 0.394), 0.52, 0.42)
plate_edge = aged_metal("PowerBoard | Plate sheared edges",
                        rgba(0.074, 0.084, 0.076),
                        rgba(0.200, 0.209, 0.183), 0.72, 0.42, 0.16)
steel = aged_metal("PowerBoard | Exposed marine steel",
                   rgba(0.084, 0.099, 0.098),
                   rgba(0.279, 0.294, 0.271), 0.85, 0.34, 0.35)
grip_steel = aged_metal("PowerBoard | Hand polished steel",
                        rgba(0.105, 0.119, 0.116),
                        rgba(0.352, 0.376, 0.347), 0.91, 0.29, 0.14, True)
hinge_steel = aged_metal("PowerBoard | Dark zinc hinge hardware",
                         rgba(0.050, 0.059, 0.052),
                         rgba(0.190, 0.201, 0.174), 0.78, 0.41, 0.48)
screw = screw_material()
collar = collar_material()
gland = gland_material()

breaker = polymer("PowerBoard | Aged moulded breaker phenolic",
                  rgba(0.011, 0.014, 0.015),
                  rgba(0.041, 0.045, 0.043), 0.47)
slot = polymer("PowerBoard | Deep mechanism recess",
               rgba(0.0018, 0.0024, 0.0023),
               rgba(0.0067, 0.0081, 0.0072), 0.64)
lever_mat = polymer("PowerBoard | Polished black toggle grips",
                    rgba(0.0055, 0.0070, 0.0070),
                    rgba(0.024, 0.027, 0.025), 0.38, True)
needle_mat = polymer("PowerBoard | Black instrument pointers",
                     rgba(0.0035, 0.0045, 0.0042),
                     rgba(0.012, 0.014, 0.013), 0.36)
flag_mat = flag_material()

black_button = polymer("PowerBoard | Black push buttons",
                       rgba(0.006, 0.008, 0.008),
                       rgba(0.027, 0.030, 0.028), 0.35)
green_button = polymer("PowerBoard | Faded green push buttons",
                       rgba(0.012, 0.061, 0.034),
                       rgba(0.036, 0.149, 0.078), 0.37)
grey_button = polymer("PowerBoard | Grey push buttons",
                      rgba(0.103, 0.114, 0.105),
                      rgba(0.205, 0.221, 0.198), 0.38)
red_button = polymer("PowerBoard | Emergency mushroom red",
                     rgba(0.254, 0.009, 0.005),
                     rgba(0.501, 0.036, 0.015), 0.34)

amber_glass = lens_material("PowerBoard | Dull amber indicator glass",
                            rgba(0.127, 0.040, 0.005),
                            rgba(0.407, 0.170, 0.018))
green_glass = lens_material("PowerBoard | Dull green indicator glass",
                            rgba(0.007, 0.046, 0.023),
                            rgba(0.037, 0.177, 0.075))
red_glass = lens_material("PowerBoard | Dull red indicator glass",
                          rgba(0.093, 0.004, 0.003),
                          rgba(0.341, 0.024, 0.010))

# ---------------------------------------------------------------------------
# Mesh assembly
# ---------------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = Vector(origin)
        self.vertices = []
        self.stock = []
        self.faces = []
        self.face_materials = []
        self.face_detail = []
        self.custom_normals = []
        self.smooth = []
        self.triangles = 0

    def vertex(self, position, local=None):
        p = Vector(position)
        self.vertices.append(tuple(p - self.origin))
        self.stock.append(tuple(Vector(local) if local is not None else p))
        return len(self.vertices) - 1

    def face(self, indices, material, normals=None, flip=False, detail=0.8):
        ids = list(indices)
        if flip:
            ids.reverse()
        self.faces.append(ids)
        self.face_materials.append(material)
        self.face_detail.append(float(detail))
        self.triangles += len(ids) - 2

        if normals is None:
            a, b, c = (Vector(self.vertices[ids[j]]) for j in range(3))
            n = (b - a).cross(c - a).normalized()
            self.custom_normals.extend([tuple(n)] * len(ids))
            self.smooth.append(False)
        else:
            ns = list(normals)
            if flip:
                ns.reverse()
            self.custom_normals.extend(
                tuple(Vector(n).normalized()) for n in ns)
            self.smooth.append(True)

    def build(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        used = []
        lookup = {}
        for m in self.face_materials:
            if m.name not in lookup:
                lookup[m.name] = len(used)
                used.append(m)

        for m in used:
            mesh.materials.append(m)

        for i, p in enumerate(mesh.polygons):
            p.material_index = lookup[self.face_materials[i].name]
            p.use_smooth = self.smooth[i]

        stock = mesh.attributes.new(
            name="stock", type='FLOAT_VECTOR', domain='POINT')
        for item, value in zip(stock.data, self.stock):
            item.vector = value

        detail = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE')
        for item, value in zip(detail.data, self.face_detail):
            item.value = value

        mesh.normals_split_custom_set(self.custom_normals)
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin
        return obj


body = MeshBuilder("PowerBoard")
moving = []


def circle_solid(builder, center, profile, sides, side_mats,
                 back_mat, front_mat, axis=Y, basis_u=X, basis_v=Z,
                 normal_profile=None, tip=None, phase=0.0,
                 detail=0.9, stock_angle=0.0):
    """Closed turned part with smoothly interpolated radial normals."""
    c = Vector(center)
    a = Vector(axis).normalized()
    u = Vector(basis_u).normalized()
    v = Vector(basis_v).normalized()
    flip = u.cross(v).dot(a) < 0.0

    radials = []
    rings = []
    for j in range(sides):
        t = phase + TAU * j / sides
        radials.append(u * math.cos(t) + v * math.sin(t))

    for radius, depth in profile:
        ring = []
        for j in range(sides):
            t = phase + TAU * j / sides + stock_angle
            ring.append(builder.vertex(
                c + a * depth + radials[j] * radius,
                (radius * math.cos(t), radius * math.sin(t), depth)))
        rings.append(ring)

    builder.face(rings[0][::-1], back_mat, flip=flip, detail=0.3)

    for k in range(len(rings) - 1):
        r0, d0 = profile[k]
        r1, d1 = profile[k + 1]
        dr = r1 - r0
        dd = d1 - d0

        if normal_profile is None:
            n0 = n1 = (dd, -dr)
        else:
            n0, n1 = normal_profile[k]

        for j in range(sides):
            l = (j + 1) % sides
            normals = (
                radials[j] * n0[0] + a * n0[1],
                radials[l] * n0[0] + a * n0[1],
                radials[l] * n1[0] + a * n1[1],
                radials[j] * n1[0] + a * n1[1])
            builder.face(
                (rings[k][j], rings[k][l],
                 rings[k + 1][l], rings[k + 1][j]),
                side_mats[k], normals, flip, detail)

    if tip is None:
        builder.face(rings[-1], front_mat, flip=flip, detail=detail)
    else:
        tip_index = builder.vertex(c + a * tip, (0.0, 0.0, tip))
        radius, depth = profile[-1]
        slope = 2.0 * (tip - depth) / radius
        for j in range(sides):
            l = (j + 1) % sides
            builder.face((rings[-1][j], rings[-1][l], tip_index),
                         front_mat,
                         (radials[j] * slope + a,
                          radials[l] * slope + a, a),
                         flip, detail)


def rect_points(width, height, radius, segments):
    hw = width * 0.5
    hh = height * 0.5
    points = []
    directions = []

    if radius <= 0.0:
        for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            points.append((hw * sx, hh * sz))
            directions.append(Vector((sx, 0.0, sz)).normalized())
        return points, directions

    for k, (sx, sz) in enumerate(((1, 1), (-1, 1),
                                  (-1, -1), (1, -1))):
        for j in range(segments + 1):
            t = k * PI / 2.0 + (PI / 2.0) * j / segments
            ca, sa = math.cos(t), math.sin(t)
            points.append((sx * (hw - radius) + radius * ca,
                           sz * (hh - radius) + radius * sa))
            directions.append(Vector((ca, 0.0, sa)))
    return points, directions


def rect_loft(builder, center, profiles, segments, side_mats,
              back_mat, front_mat, smooth_profile=None, detail=0.8):
    """Closed rectangular shell. Profiles are width, height, radius, Y."""
    cx, cy, cz = center
    rings = []
    directions = []

    for width, height, radius, depth in profiles:
        points, dirs = rect_points(width, height, radius, segments)
        rings.append([builder.vertex((cx + x, cy + depth, cz + z),
                                     (x, z, depth)) for x, z in points])
        directions.append(dirs)

    builder.face(rings[0][::-1], back_mat, flip=True, detail=0.3)

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        mat = side_mats[k]
        if len(r0) == len(r1):
            for j in range(len(r0)):
                l = (j + 1) % len(r0)
                ns = None
                if smooth_profile is not None and smooth_profile[k] is not None:
                    p, q = smooth_profile[k]
                    ns = (
                        directions[k][j] * p[0] + Y * p[1],
                        directions[k][l] * p[0] + Y * p[1],
                        directions[k + 1][l] * q[0] + Y * q[1],
                        directions[k + 1][j] * q[0] + Y * q[1])
                builder.face((r0[j], r0[l], r1[l], r1[j]), mat,
                             ns, True, detail)
        elif len(r0) == 8 and len(r1) == 4:
            for j in range(4):
                l = (j + 1) % 4
                builder.face((r0[2 * j], r0[2 * j + 1], r1[j]),
                             mat, flip=True, detail=detail)
                builder.face((r0[2 * j + 1], r0[2 * l],
                              r1[l], r1[j]),
                             mat, flip=True, detail=detail)
        else:
            raise ValueError("Unsupported rectangular ring transition")

    builder.face(rings[-1], front_mat, flip=True, detail=detail)


def prism(builder, center, polygon, u, v, axis, start, end, mat,
          end_mat=None, edge_mats=None, detail=0.8, stock_mode=False):
    """Extrude a counterclockwise polygon into a closed solid."""
    c = Vector(center)
    u, v, axis = Vector(u), Vector(v), Vector(axis)
    flip = u.cross(v).dot(axis) < 0.0
    rings = []

    for d in (start, end):
        ring = []
        for a, b in polygon:
            p = c + u * a + v * b + axis * d
            local = (p - c) if stock_mode else (a, b, d)
            ring.append(builder.vertex(p, local))
        rings.append(ring)

    builder.face(rings[0][::-1], mat, flip=flip, detail=0.4)
    builder.face(rings[1], end_mat or mat, flip=flip, detail=detail)

    for j in range(len(polygon)):
        l = (j + 1) % len(polygon)
        builder.face((rings[0][j], rings[0][l],
                      rings[1][l], rings[1][j]),
                     edge_mats[j] if edge_mats else mat,
                     flip=flip, detail=detail)


def thin_plate(builder, x, z, width, height, y0, y1,
               edge_material, face_material, inset=0.00065, detail=0.85):
    # Tapered sheared edge. The complete front remains flat for the decal.
    rect_loft(builder, (x, 0.0, z),
              ((width, height, 0.0, y0),
               (width - 2.0 * inset, height - 2.0 * inset, 0.0, y1)),
              1, (edge_material,), edge_material, face_material,
              detail=detail)


# ---------------------------------------------------------------------------
# Rolled cabinet and its front return
# ---------------------------------------------------------------------------

# The underside is inset to accommodate the gland outlets within the
# overall 1.080 m height. The complete assembly spans Z -0.540 to +0.540.
rect_loft(
    body, (0.0, 0.0, 0.020),
    (
        (1.306, 1.026, 0.023, -0.0550),
        (1.320, 1.040, 0.030, -0.0480),
        (1.320, 1.040, 0.030,  0.0340),
        (1.306, 1.026, 0.023,  0.0450),
        (1.286, 1.006, 0.013,  0.0450),
        (1.274, 0.994, 0.007,  FRONT),
    ),
    3, (paint, paint, paint, paint, paint), paint, paint,
    smooth_profile=(
        ((0.12, -1.0), (1.0, -0.10)),
        ((1.0, 0.0), (1.0, 0.0)),
        ((1.0, 0.08), (0.10, 1.0)),
        None,
        ((-0.50, 1.0), (-0.85, 0.36)),
    ),
    detail=0.76)

# ---------------------------------------------------------------------------
# Three large flush instrument assemblies
# ---------------------------------------------------------------------------

for i, x in enumerate(METERS):
    circle_solid(
        body, (x, 0.0, 0.193),
        ((0.1900, 0.0330),
         (0.1900, 0.0525),
         (0.1840, 0.0605),
         (0.1620, 0.0580),
         (0.1590, 0.0360)),
        44, (bezel, bezel, bezel, bezel), bezel, dial,
        normal_profile=(
            ((1.0, 0.0), (1.0, 0.13)),
            ((0.98, 0.15), (0.11, 1.0)),
            ((0.10, 1.0), (-0.31, 1.0)),
            ((-0.95, 0.26), (-1.0, 0.05)),
        ),
        phase=PI / 44.0,
        detail=1.0)

    needle = MeshBuilder("Move_needle" + str(i), (x, 0.043, 0.193))

    # The hub extends into the dial surface and encloses the needle root.
    circle_solid(
        needle, (x, 0.043, 0.193),
        ((0.0100, -0.0073), (0.0082, 0.0075)),
        12, (needle_mat,), needle_mat, needle_mat,
        normal_profile=(((1.0, 0.03), (0.86, 0.49)),),
        detail=1.0)

    prism(needle, (x, 0.043, 0.193),
          ((0.0031, -0.0030), (0.00065, 0.1500),
           (-0.00065, 0.1500), (-0.0031, -0.0030)),
          X, Z, Y, -0.00165, 0.00165, needle_mat, detail=1.0)

    moving.append(needle)

# ---------------------------------------------------------------------------
# Five recessed breaker housings, toggles, flags and indicator lamps
# ---------------------------------------------------------------------------

for i, x in enumerate(BAYS):
    rect_loft(
        body, (x, 0.0, -0.186),
        (
            (0.148, 0.170, 0.010, 0.0330),
            (0.148, 0.170, 0.010, 0.0480),
            (0.138, 0.160, 0.007, 0.0550),
            (0.092, 0.106, 0.000, 0.0550),
            (0.092, 0.106, 0.000, 0.0380),
        ),
        1, (breaker, breaker, breaker, slot), breaker, slot,
        smooth_profile=(
            None,
            ((1.0, 0.08), (0.08, 1.0)),
            None,
            None,
        ),
        detail=1.0)

    lever = MeshBuilder("Move_lever" + str(i), (x, 0.043, -0.186))

    # The moving grip is a single closed extrusion along its hinge axis.
    # Its rear root penetrates the bottom of the mechanism recess.
    lever_section = (
        (-0.0065, -0.0190),
        ( 0.0260, -0.0320),
        ( 0.0405, -0.0340),
        ( 0.0465, -0.0305),
        ( 0.0490, -0.0240),
        ( 0.0490,  0.0260),
        ( 0.0460,  0.0320),
        ( 0.0400,  0.0340),
        (-0.0065,  0.0190),
    )
    prism(lever, (x, 0.043, -0.186), lever_section,
          Y, Z, X, -0.044, 0.044, lever_mat,
          detail=1.0, stock_mode=True)
    moving.append(lever)

    # Short stationary steel pins overlap the moving trip plate at its axis.
    for sign in (-1.0, 1.0):
        circle_solid(
            body, (x + sign * 0.0492, 0.0, -0.180),
            ((0.0025, 0.0480), (0.00235, 0.1025)),
            6, (steel,), steel, steel, detail=0.78)

    flag = MeshBuilder("Move_flag" + str(i), (x, 0.100, -0.180))
    rect_loft(
        flag, (x, 0.100, -0.180),
        ((0.1040, 0.0440, 0.0, -0.002),
         (0.1034, 0.0434, 0.0,  0.002)),
        1, (flag_mat,), flag_mat, flag_mat, detail=1.0)
    moving.append(flag)

    lamp_mat = (green_glass, amber_glass, green_glass,
                red_glass, amber_glass)[i]
    circle_solid(
        body, (x + 0.083, 0.0, -0.154),
        ((0.0100, 0.0338),
         (0.0096, 0.0394),
         (0.0075, 0.0407)),
        12, (steel, collar), steel, lamp_mat,
        normal_profile=(
            ((1.0, 0.0), (0.94, 0.34)),
            ((0.57, 0.82), (0.15, 1.0)),
        ),
        tip=0.0427, detail=0.94)

# ---------------------------------------------------------------------------
# Control row and pilot lights
# ---------------------------------------------------------------------------

button_materials = (black_button, green_button, grey_button,
                    black_button, green_button, red_button)

for i, x in enumerate(BUTTONS):
    cap_material = button_materials[i]

    if i < 5:
        circle_solid(
            body, (x, 0.0, -0.372),
            ((0.0310, 0.0339),
             (0.0220, 0.0463),
             (0.0210, 0.0590)),
            20, (collar, cap_material), steel, cap_material,
            normal_profile=(
                ((0.93, 0.36), (0.23, 0.97)),
                ((1.0, 0.0), (0.73, 0.68)),
            ),
            phase=PI / 20.0, detail=1.0)
    else:
        circle_solid(
            body, (x, 0.0, -0.372),
            ((0.0320, 0.0339),
             (0.0220, 0.0490),
             (0.0380, 0.0575),
             (0.0355, 0.0730)),
            20, (collar, red_button, red_button), steel, red_button,
            normal_profile=(
                ((0.89, 0.45), (0.24, 0.97)),
                ((0.57, -0.82), (0.96, -0.28)),
                ((1.0, 0.04), (0.37, 0.93)),
            ),
            phase=PI / 20.0, detail=1.0)

for i, x in enumerate(BUTTONS[:4]):
    lens = (green_glass, amber_glass, green_glass, red_glass)[i]
    circle_solid(
        body, (x, 0.0, -0.296),
        ((0.0190, 0.0339),
         (0.0184, 0.0418),
         (0.0160, 0.0430)),
        20, (steel, collar), steel, lens,
        normal_profile=(
            ((1.0, 0.0), (0.91, 0.42)),
            ((0.56, 0.83), (0.09, 1.0)),
        ),
        tip=0.0476, phase=PI / 20.0, detail=0.96)

# ---------------------------------------------------------------------------
# Blank decal grounds
# ---------------------------------------------------------------------------

thin_plate(body, 0.0, 0.480, 0.584, 0.049,
           0.0348, 0.0376, plate_edge, plate, 0.00075, 0.95)

for x in BAYS:
    thin_plate(body, x, -0.085, 0.137, 0.020,
               0.0349, 0.0371, plate_edge, plate, 0.00055, 0.97)

for x in METERS:
    thin_plate(body, x, -0.033, 0.202, 0.032,
               0.0348, 0.0373, plate_edge, plate, 0.00065, 0.98)

for x in BUTTONS:
    thin_plate(body, x, -0.420, 0.112, 0.017,
               0.0349, 0.0370, plate_edge, plate, 0.00050, 0.94)

# ---------------------------------------------------------------------------
# Eight fasteners
# ---------------------------------------------------------------------------

for sx in (-1.0, 1.0):
    for z in (0.464, 0.222, -0.222, -0.453):
        circle_solid(
            body, (sx * 0.608, 0.0343, z),
            ((0.0087, 0.0000), (0.0077, 0.0054)),
            8, (screw,), screw, screw,
            normal_profile=(((1.0, 0.0), (0.78, 0.63)),),
            tip=0.0068, phase=PI / 8.0,
            stock_angle=random.uniform(-PI, PI), detail=0.89)

# ---------------------------------------------------------------------------
# Side grab handles
# ---------------------------------------------------------------------------

def grab_handle(x):
    # Each bend uses an intermediate station to preserve its rolled silhouette.
    path = [
        Vector((x, 0.032, -0.147)),
        Vector((x, 0.078, -0.147)),
        Vector((x, 0.099, -0.126)),
        Vector((x, 0.099,  0.126)),
        Vector((x, 0.078,  0.147)),
        Vector((x, 0.032,  0.147)),
    ]
    rings = []
    normal_rings = []

    for k, p in enumerate(path):
        if k == 0:
            tangent = (path[1] - path[0]).normalized()
        elif k == len(path) - 1:
            tangent = (path[-1] - path[-2]).normalized()
        else:
            t0 = (path[k] - path[k - 1]).normalized()
            t1 = (path[k + 1] - path[k]).normalized()
            tangent = (t0 + t1).normalized()

        u = X
        v = tangent.cross(u).normalized()
        ring = []
        normals = []

        for j in range(8):
            angle = TAU * j / 8.0 + PI / 8.0
            radial = u * math.cos(angle) + v * math.sin(angle)
            size = 0.0095
            ring.append(body.vertex(p + radial * size, p + radial * size))
            normals.append(radial)
        rings.append(ring)
        normal_rings.append(normals)

    body.face(rings[0][::-1], grip_steel, detail=0.3)
    for k in range(len(path) - 1):
        for j in range(8):
            l = (j + 1) % 8
            body.face(
                (rings[k][j], rings[k][l],
                 rings[k + 1][l], rings[k + 1][j]),
                grip_steel,
                (normal_rings[k][j], normal_rings[k][l],
                 normal_rings[k + 1][l], normal_rings[k + 1][j]),
                detail=0.94)
    body.face(rings[-1], grip_steel, detail=0.3)


grab_handle(0.607)
grab_handle(-0.607)

# ---------------------------------------------------------------------------
# Hinged edge, side ventilation and underside cable fittings
# ---------------------------------------------------------------------------

for z in (-0.322, 0.322):
    # A folded hinge leaf is embedded in both the rolled frame and barrel.
    thin_plate(body, -0.6305, z, 0.041, 0.086,
               0.0337, 0.0474, hinge_steel, hinge_steel,
               inset=0.0017, detail=0.79)

    circle_solid(
        body, (-0.6500, 0.0432, z),
        ((0.0097, -0.050), (0.0097, 0.050)),
        12, (hinge_steel,), steel, steel,
        axis=Z, basis_u=X, basis_v=Y,
        phase=PI / 12.0, detail=0.82)

for sx in (-1.0, 1.0):
    for z in (-0.327, -0.371, -0.415):
        # Hoods over the side ventilation slots have a dark lower throat.
        # The rear of each folded hood penetrates the steel cabinet wall.
        section = (
            (-0.0020, -0.0080),
            ( 0.0085, -0.0080),
            ( 0.0085, -0.0032),
            ( 0.0040,  0.0050),
            (-0.0020,  0.0080),
        )
        prism(body, (sx * 0.660, 0.0, z), section,
              X * sx, Z, Y, -0.037, 0.018, paint,
              edge_mats=(slot, hinge_steel, paint, paint, paint),
              detail=0.65)

for x in (-0.352, 0.307):
    circle_solid(
        body, (x, -0.009, -0.497),
        ((0.0270, 0.000),
         (0.0250, 0.026),
         (0.0155, 0.043)),
        20, (gland, gland), gland, slot,
        axis=-Z, basis_u=X, basis_v=Y,
        normal_profile=(
            ((1.0, 0.00), (0.98, 0.20)),
            ((0.89, 0.45), (0.63, 0.78)),
        ),
        phase=PI / 20.0, detail=0.69)

# ---------------------------------------------------------------------------
# Final assembly and hard triangle-budget verification
# ---------------------------------------------------------------------------

builders = [body] + moving
triangle_count = sum(b.triangles for b in builders)

if triangle_count > 5000:
    raise RuntimeError(
        "PowerBoard exceeds the 5,000 triangle limit: " + str(triangle_count))

if len(moving) != 13:
    raise RuntimeError("PowerBoard moving-part count is incorrect")

root = body.build()
children = []

for builder in moving:
    obj = builder.build()
    obj.parent = root
    obj.location = builder.origin
    children.append(obj)

actual_triangles = 0
for obj in [root] + children:
    obj.data.calc_loop_triangles()
    actual_triangles += len(obj.data.loop_triangles)

if actual_triangles > 5000:
    raise RuntimeError(
        "Final PowerBoard tessellation exceeds triangle budget: "
        + str(actual_triangles))

bpy.context.view_layer.update()
