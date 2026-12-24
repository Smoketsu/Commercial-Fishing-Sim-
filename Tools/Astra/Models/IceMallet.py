import bpy
import math
import random
from mathutils import Vector

random.seed(41783)

# All dimensions and procedural texture coordinates are in metres.
# Geometry is built directly in object space, with the grip end at the origin.

PI = math.pi
TAU = 2.0 * PI
HEAD_Z = 0.830

vertices = []
faces = []
face_materials = []
face_details = []
loop_normals = []
materials = []


# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.levels = {}
        self.rows = {}

        self.tex = self.node('ShaderNodeTexCoord')
        self.p = self.tex.outputs['Object']
        sep = self.node('ShaderNodeSeparateXYZ', self.p)
        self.put(sep.inputs[0], self.p)
        self.x, self.y, self.z = sep.outputs[0:3]

        self.bsdf = self.nodes.new('ShaderNodeBsdfPrincipled')
        self.out = self.nodes.new('ShaderNodeOutputMaterial')
        self.links.new(self.bsdf.outputs['BSDF'], self.out.inputs['Surface'])

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, identifier, *sources):
        n = self.nodes.new(identifier)
        level = 0
        for source in sources:
            if hasattr(source, 'node'):
                level = max(level, self.levels.get(source.node.name, 0) + 1)
        self.levels[n.name] = level
        row = self.rows.get(level, 0)
        n.location = (level * 225, -row * 255)
        self.rows[level] = row + 1
        return n

    def put(self, socket, value):
        if hasattr(value, 'node'):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def op(self, operation, a, b=None):
        n = self.node('ShaderNodeMath', a, b)
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op('ADD', result, value)
        return result

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op('MULTIPLY', result, value)
        return result

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def inv(self, a):
        return self.sub(1.0, a)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def distance(self, a, center):
        return self.absolute(self.sub(a, center))

    def ramp(self, value, low, high, a=0.0, b=1.0):
        n = self.node('ShaderNodeMapRange', value)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs['Value'], value)
        n.inputs['From Min'].default_value = low
        n.inputs['From Max'].default_value = high
        n.inputs['To Min'].default_value = a
        n.inputs['To Max'].default_value = b
        return n.outputs[0]

    def vicinity(self, value, center, inner, outer):
        return self.inv(self.ramp(self.distance(value, center), inner, outer))

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ', x, y, z)
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def vector(self, operation, a, b):
        n = self.node('ShaderNodeVectorMath', a, b)
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def noise(self, scale, stretch=(1.0, 1.0, 1.0),
              detail=3.0, rough=0.65, distortion=0.0, p=None):
        if p is None:
            p = self.p
        if stretch != (1.0, 1.0, 1.0):
            p = self.vector('MULTIPLY', p, stretch)
        n = self.node('ShaderNodeTexNoise', p)
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'], p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def mix(self, factor, a, b):
        n = self.node('ShaderNodeMixRGB', factor, a, b)
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def radius(self, x, y):
        return self.op('SQRT', self.add(self.mul(x, x), self.mul(y, y)))

    def bump(self, height, strength, distance, previous=None):
        n = self.node('ShaderNodeBump', height, previous)
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = distance
        self.put(n.inputs['Height'], height)
        if previous is not None:
            self.put(n.inputs['Normal'], previous)
        return n.outputs['Normal']

    def finish(self, color, metallic, roughness, normal, preview):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Metallic'], metallic)
        self.put(self.bsdf.inputs['Roughness'], roughness)
        self.put(self.bsdf.inputs['Normal'], normal)

        last = max(self.levels.values()) + 1
        self.bsdf.location = (last * 225, 0)
        self.out.location = (last * 225 + 330, 0)
        self.mat.diffuse_color = (*preview, 1.0)
        return self.index


# ---------------------------------------------------------------------------
# Ash shaft and exposed end grain
# ---------------------------------------------------------------------------

def make_ash():
    s = Surface('Ash | seawashed and glove polished')

    broad = s.noise(9.0, (1.4, 1.4, 0.37), 4.0, 0.68, 0.16)
    grain = s.noise(155.0, (1.0, 1.0, 0.045), 3.0, 0.66, 0.32)
    fibres = s.noise(720.0, (1.0, 1.0, 0.075), 2.0, 0.64, 0.18)
    pore = s.noise(1300.0, (1.0, 1.0, 0.20), 2.0, 0.7)
    dirt = s.noise(48.0, (1.0, 1.0, 0.44), 4.0, 0.71, 0.24)
    fleck = s.noise(890.0, detail=2.0)

    # An off-centre growth-ring system cuts across the round handle.
    bow = s.noise(6.7, (0.42, 0.42, 1.0), 2.0, 0.55)
    gx = s.add(s.x, 0.032, s.mul(s.sub(bow, 0.5), 0.009))
    gy = s.add(s.y, 0.013, s.mul(s.sub(broad, 0.5), 0.0035))
    radius = s.radius(gx, gy)
    rings = s.op('SINE', s.add(s.mul(radius, 2380.0),
                                s.mul(grain, 2.9),
                                s.mul(fibres, 0.58)))
    latewood = s.ramp(rings, 0.36, 0.98)

    color = s.mix(s.ramp(broad, 0.22, 0.79),
                  (0.126, 0.103, 0.075),
                  (0.282, 0.252, 0.204))
    color = s.mix(s.mul(latewood, 0.38), color,
                  (0.082, 0.061, 0.039))
    color = s.mix(s.mul(s.ramp(grain, 0.25, 0.76), 0.38), color,
                  (0.300, 0.266, 0.213))

    silvering = s.mul(s.ramp(dirt, 0.25, 0.72), 0.66)
    color = s.mix(silvering, color, (0.215, 0.212, 0.195))

    dark_fibre = s.mul(s.ramp(fibres, 0.57, 0.77),
                       s.ramp(grain, 0.27, 0.61))
    pores = s.mul(s.ramp(pore, 0.62, 0.77),
                  s.add(0.24, s.mul(0.76, latewood)))
    color = s.mix(s.mul(dark_fibre, 0.53), color,
                  (0.074, 0.061, 0.045))
    color = s.mix(s.mul(pores, 0.76), color,
                  (0.038, 0.031, 0.021))

    # Two naturally blended handling zones along the ash.
    grip1 = s.vicinity(s.z, 0.368, 0.019, 0.100)
    grip2 = s.vicinity(s.z, 0.603, 0.024, 0.125)
    polish = s.mul(s.maximum(grip1, s.mul(grip2, 0.88)),
                   s.ramp(broad, 0.12, 0.76, 0.42, 1.0))
    color = s.mix(s.mul(polish, 0.31), color,
                  (0.164, 0.137, 0.097))

    socket = s.ramp(s.add(s.z, s.mul(s.sub(dirt, 0.5), 0.024)),
                    0.731, 0.770)
    tape_dirt = s.vicinity(s.z, 0.300, 0.001, 0.014)
    grime = s.maximum(socket, s.mul(tape_dirt, 0.62))
    exposed_end = s.ramp(s.z, 0.880, 0.893)
    grime = s.mul(grime, s.inv(exposed_end))

    color = s.mix(s.mul(grime, 0.78), color,
                  (0.033, 0.025, 0.016))

    end_color = s.mix(s.ramp(grain, 0.20, 0.78),
                      (0.081, 0.061, 0.038),
                      (0.203, 0.162, 0.103))
    end_color = s.mix(s.mul(latewood, 0.53), end_color,
                      (0.043, 0.030, 0.018))
    end_color = s.mix(s.mul(s.ramp(fleck, 0.58, 0.74), 0.54),
                      end_color, (0.045, 0.032, 0.021))

    wedge_line = s.absolute(s.sub(s.add(s.x, s.mul(s.y, 0.067)), 0.0006))
    wedge_stain = s.mul(s.inv(s.ramp(wedge_line, 0.0029, 0.0075)),
                        s.vicinity(s.y, 0.0, 0.014, 0.023),
                        s.ramp(dirt, 0.18, 0.72))
    end_color = s.mix(wedge_stain, end_color,
                      (0.050, 0.022, 0.009))
    color = s.mix(exposed_end, color, end_color)

    salt = s.mul(s.ramp(fleck, 0.62, 0.77),
                 s.ramp(dirt, 0.52, 0.70),
                 s.maximum(grime, s.mul(exposed_end, 0.45)))
    color = s.mix(salt, color, (0.446, 0.439, 0.390))

    rough = s.add(0.51, s.mul(broad, 0.16),
                  s.mul(fibres, 0.08), s.mul(polish, -0.245),
                  s.mul(grime, 0.09))
    relief = s.add(s.mul(grain, 0.42), s.mul(fibres, 0.35),
                   s.mul(latewood, -0.23), s.mul(pores, -0.55))
    normal = s.bump(relief, 0.48, 0.00031)
    normal = s.bump(fleck, 0.16, 0.000065, normal)

    return s.finish(color, 0.0, rough, normal, (0.20, 0.18, 0.145))


# ---------------------------------------------------------------------------
# Cloth-backed friction tape with a continuous, irregular helical overlap
# ---------------------------------------------------------------------------

def make_tape():
    s = Surface('Grip | worn charcoal friction tape')

    angle = s.op('ARCTAN2', s.y, s.x)
    turns = s.mul(angle, 1.0 / TAU)

    blotch = s.noise(24.0, (1.0, 1.0, 0.61), 5.0, 0.71, 0.35)
    grain = s.noise(385.0, detail=3.0, rough=0.68)
    dust = s.noise(1750.0, detail=2.0, rough=0.70)
    waviness = s.noise(43.0, (1.0, 1.0, 0.78), 3.0, 0.6, 0.17)
    fray = s.noise(680.0, (1.0, 1.0, 0.45), 2.0, 0.72)
    drift = s.op('SINE', s.add(s.mul(s.z, 34.0), 1.13))

    phase = s.add(s.mul(s.z, 57.05), turns,
                  s.mul(s.sub(waviness, 0.5), 0.161),
                  s.mul(s.sub(fray, 0.5), 0.034),
                  s.mul(drift, 0.075), 0.238)
    phase = s.op('FRACT', phase)

    # The lip rises gently over one wrap and drops over its folded edge.
    lip = s.sub(s.ramp(phase, 0.66, 0.965),
                s.ramp(phase, 0.965, 0.9998))
    overlap = s.mul(s.ramp(phase, 0.03, 0.88), 0.25)
    seam_shadow = s.inv(s.ramp(phase, 0.0, 0.095))
    seam_wear = s.vicinity(phase, 0.953, 0.008, 0.070)

    # Fine crossing threads follow the cylindrical surface continuously.
    weft = s.op('SINE', s.add(s.mul(turns, TAU * 191.0),
                               s.mul(s.z, 190.0),
                               s.mul(grain, 2.1)))
    warp = s.op('SINE', s.add(s.mul(s.z, 10300.0),
                               s.mul(turns, TAU * 3.0),
                               s.mul(grain, 1.9)))
    weave = s.mul(weft, warp)

    glove = s.mul(s.vicinity(s.z, 0.152, 0.048, 0.163),
                  s.ramp(blotch, 0.14, 0.74, 0.31, 1.0))
    color = s.mix(s.ramp(blotch, 0.21, 0.77),
                  (0.0065, 0.0075, 0.0070),
                  (0.0280, 0.0300, 0.0265))
    color = s.mix(s.mul(glove, 0.49), color,
                  (0.032, 0.032, 0.027))

    imbedded = s.mul(s.ramp(blotch, 0.53, 0.76),
                     s.ramp(grain, 0.36, 0.64))
    color = s.mix(s.mul(imbedded, 0.66), color,
                  (0.056, 0.042, 0.025))

    color = s.mix(s.mul(seam_shadow, 0.78), color,
                  (0.0025, 0.0029, 0.0026))
    torn_edges = s.mul(seam_wear, s.ramp(fray, 0.33, 0.70))
    color = s.mix(s.mul(torn_edges, 0.64), color,
                  (0.071, 0.069, 0.056))

    thread = s.mul(s.ramp(weave, 0.29, 0.97),
                   s.ramp(dust, 0.32, 0.68))
    color = s.mix(s.mul(thread, 0.19), color,
                  (0.088, 0.081, 0.065))

    ends = s.maximum(s.vicinity(s.z, 0.013, 0.002, 0.027),
                     s.vicinity(s.z, 0.300, 0.001, 0.012))
    salt = s.mul(s.ramp(dust, 0.64, 0.80),
                 s.ramp(blotch, 0.46, 0.71),
                 s.add(0.10, s.mul(0.57, ends), s.mul(0.28, seam_wear)))
    color = s.mix(salt, color, (0.38, 0.36, 0.30))

    top_fold = s.ramp(s.z, 0.2981, 0.2998)
    bottom_fold = s.inv(s.ramp(s.z, 0.0127, 0.0145))
    fold = s.maximum(top_fold, bottom_fold)

    relief = s.add(lip, overlap, s.mul(fold, 0.52),
                   s.mul(seam_shadow, -0.12))
    normal = s.bump(relief, 0.66, 0.00062)
    textile = s.add(s.mul(weave, 0.22), s.mul(dust, 0.53),
                    s.mul(grain, 0.27), s.mul(torn_edges, 0.37))
    normal = s.bump(textile, 0.49, 0.000125, normal)

    rough = s.add(0.674, s.mul(grain, 0.135),
                  s.mul(glove, -0.245), s.mul(seam_wear, 0.063))
    return s.finish(color, 0.0, rough, normal, (0.021, 0.022, 0.019))


# ---------------------------------------------------------------------------
# Aged hard rubber, compressed striking ends, salt deposits and iron runoff
# ---------------------------------------------------------------------------

def make_rubber():
    s = Surface('Head | battered black hard rubber')

    ax = s.absolute(s.x)
    ay = s.absolute(s.y)
    dz = s.sub(s.z, HEAD_Z)
    az = s.absolute(dz)

    broad = s.noise(15.0, detail=4.0, rough=0.69, distortion=0.27)
    weather = s.noise(57.0, detail=5.0, rough=0.72, distortion=0.30)
    medium = s.noise(185.0, detail=4.0, rough=0.71, distortion=0.25)
    fine = s.noise(970.0, detail=3.0, rough=0.70)
    stipple = s.noise(2100.0, detail=2.0, rough=0.64)

    # Rounded-square radial field follows the forged barrel profile.
    corner_x = s.maximum(s.sub(ax, 0.036), 0.0)
    corner_z = s.maximum(s.sub(az, 0.036), 0.0)
    radial = s.add(0.036, s.radius(corner_x, corner_z))
    radial = s.maximum(radial, s.maximum(ax, az))

    band_distance = s.distance(ay, 0.095)
    band_seat = s.vicinity(band_distance, 0.012, 0.0008, 0.0085)
    face = s.ramp(ay, 0.1370, 0.1448)
    shoulder = s.ramp(ay, 0.114, 0.142)
    perimeter = s.ramp(s.add(radial, s.mul(s.sub(weather, 0.5), 0.009)),
                       0.042, 0.060)
    rim = s.mul(shoulder, perimeter)

    color = s.mix(s.ramp(broad, 0.18, 0.80),
                  (0.0060, 0.0075, 0.0080),
                  (0.0200, 0.0245, 0.0255))
    bloom = s.mul(s.ramp(weather, 0.30, 0.74),
                  s.ramp(medium, 0.24, 0.77))
    color = s.mix(s.mul(bloom, 0.43), color,
                  (0.039, 0.043, 0.042))

    # Impact polish is strongest on the high areas of each striking face.
    contact = s.mul(face, s.inv(s.ramp(radial, 0.035, 0.059)),
                    s.ramp(broad, 0.16, 0.74, 0.35, 1.0))
    color = s.mix(s.mul(contact, 0.63), color,
                  (0.028, 0.031, 0.032))

    impact_grain = s.noise(295.0, (0.26, 1.0, 1.0), 3.0, 0.64, 0.74)
    abrasion = s.mul(s.ramp(impact_grain, 0.57, 0.76),
                     s.ramp(weather, 0.31, 0.68),
                     s.maximum(face, s.mul(rim, 0.65)))
    color = s.mix(s.mul(abrasion, 0.64), color,
                  (0.074, 0.078, 0.075))

    # Ragged chips and battered depressions are entirely texture relief.
    chip_field = s.add(s.mul(medium, 0.64), s.mul(weather, 0.36))
    chips = s.mul(rim, s.ramp(chip_field, 0.525, 0.683))
    chip_edges = s.mul(rim, s.vicinity(chip_field, 0.571, 0.007, 0.036))
    dents = s.mul(s.ramp(weather, 0.61, 0.77),
                  s.add(0.16, s.mul(0.78, shoulder)))
    pinholes = s.mul(s.ramp(fine, 0.626, 0.793),
                     s.ramp(medium, 0.39, 0.70))

    color = s.mix(s.mul(rim, s.ramp(weather, 0.18, 0.72), 0.46),
                  color, (0.052, 0.055, 0.052))
    color = s.mix(s.mul(chips, 0.91), color,
                  (0.0035, 0.0040, 0.0038))
    color = s.mix(s.mul(chip_edges, 0.49), color,
                  (0.080, 0.081, 0.073))
    color = s.mix(s.mul(pinholes, 0.68), color,
                  (0.002, 0.0025, 0.0024))

    # Dark compression around the eye and the underside of the two hoops.
    eye_radius = s.radius(s.x, s.mul(s.y, 0.93))
    eye = s.mul(s.inv(s.ramp(eye_radius, 0.021, 0.034)),
                s.ramp(az, 0.044, 0.061))
    recess = s.maximum(eye, band_seat)
    color = s.mix(s.mul(recess, 0.74), color,
                  (0.0035, 0.0030, 0.0024))

    # Water carries iron oxide vertically down the sides from each hoop.
    runoff = s.noise(210.0, (0.74, 1.0, 0.052), 3.0, 0.62, 0.29)
    runoff_fine = s.noise(490.0, (1.0, 1.0, 0.085), 2.0, 0.68, 0.13)
    iron_source = s.inv(s.ramp(band_distance, 0.010, 0.033))
    lower = s.inv(s.ramp(dz, -0.047, 0.060))
    run_mask = s.mul(iron_source, s.add(0.23, s.mul(lower, 0.77)),
                     s.ramp(runoff, 0.414, 0.687),
                     s.ramp(weather, 0.22, 0.65))
    oxide = s.maximum(s.mul(run_mask, 0.86),
                      s.mul(band_seat, s.ramp(medium, 0.38, 0.73), 0.72))
    rust_color = s.mix(s.ramp(runoff_fine, 0.30, 0.71),
                       (0.032, 0.012, 0.0045),
                       (0.143, 0.043, 0.010))
    color = s.mix(oxide, color, rust_color)

    salt_zone = s.maximum(s.mul(recess, 0.86),
                          s.mul(rim, 0.64))
    salt_zone = s.add(0.072, salt_zone)
    salt = s.mul(salt_zone, s.ramp(weather, 0.45, 0.68),
                 s.ramp(fine, 0.54, 0.74))
    crust = s.mul(salt, s.ramp(stipple, 0.35, 0.70))
    color = s.mix(s.mul(salt, 0.34), color,
                  (0.156, 0.160, 0.145))
    color = s.mix(s.mul(crust, 0.83), color,
                  (0.445, 0.453, 0.416))

    relief = s.add(s.mul(chips, -0.85), s.mul(dents, -0.52),
                   s.mul(chip_edges, 0.13), s.mul(weather, 0.095))
    normal = s.bump(relief, 0.65, 0.00142)
    grain_height = s.add(s.mul(fine, 0.23), s.mul(stipple, 0.19),
                         s.mul(pinholes, -0.73), s.mul(abrasion, -0.32),
                         s.mul(crust, 0.62), s.mul(oxide, 0.18))
    normal = s.bump(grain_height, 0.51, 0.00025, normal)

    rough = s.add(0.452, s.mul(broad, 0.165),
                  s.mul(fine, 0.096), s.mul(contact, -0.217),
                  s.mul(oxide, 0.13), s.mul(chips, 0.105),
                  s.mul(salt, 0.105))
    return s.finish(color, 0.0, rough, normal, (0.017, 0.020, 0.021))


# ---------------------------------------------------------------------------
# Forged steel hoops, grip ferrule, peened pins and driven wedge
# ---------------------------------------------------------------------------

def make_steel():
    s = Surface('Steel | salt pitted blued iron')

    ay = s.absolute(s.y)
    az = s.absolute(s.sub(s.z, HEAD_Z))
    broad = s.noise(21.0, detail=4.0, rough=0.70, distortion=0.31)
    spot = s.noise(106.0, detail=4.0, rough=0.73, distortion=0.41)
    pit_noise = s.noise(460.0, detail=3.0, rough=0.73)
    micro = s.noise(1780.0, detail=2.0, rough=0.69)

    hoop_zone = s.ramp(ay, 0.042, 0.078)
    hoop_edge = s.ramp(s.distance(ay, 0.095), 0.0073, 0.0117)
    foot_zone = s.inv(s.ramp(s.z, 0.018, 0.045))
    foot_edge = s.maximum(s.inv(s.ramp(s.z, 0.0003, 0.0034)),
                          s.ramp(s.z, 0.0080, 0.0125))
    wedge = s.mul(s.inv(hoop_zone), s.ramp(s.z, 0.890, 0.8995))
    edge = s.maximum(s.mul(hoop_zone, hoop_edge),
                     s.mul(foot_zone, foot_edge))
    edge = s.maximum(edge, s.mul(wedge, 0.79))

    high_spots = s.ramp(s.maximum(s.absolute(s.x), az), 0.054, 0.065)
    rub = s.mul(s.maximum(edge, s.mul(high_spots, 0.67)),
                s.ramp(broad, 0.21, 0.68, 0.32, 1.0))

    steel = s.mix(s.ramp(broad, 0.18, 0.77),
                  (0.071, 0.088, 0.094),
                  (0.230, 0.254, 0.253))
    steel = s.mix(s.mul(rub, 0.83), steel,
                  (0.376, 0.396, 0.389))

    # Directional abrasion around the hoop circumference.
    scratch_coords = s.combine(s.mul(s.x, 0.29), s.y,
                               s.mul(s.z, 0.29))
    brushing = s.noise(1150.0, detail=2.0, rough=0.57,
                       distortion=0.12, p=scratch_coords)
    scratches = s.mul(s.ramp(brushing, 0.617, 0.768),
                      s.ramp(spot, 0.28, 0.64),
                      s.add(0.20, s.mul(rub, 0.80)))
    steel = s.mix(s.mul(scratches, 0.76), steel,
                  (0.489, 0.500, 0.477))

    low = s.inv(s.ramp(s.z, 0.772, 0.880))
    corrosion_field = s.add(s.mul(broad, 0.43), s.mul(spot, 0.42),
                             s.mul(pit_noise, 0.15),
                             s.mul(low, 0.048), s.mul(edge, 0.052),
                             s.mul(rub, -0.073))
    stain = s.ramp(corrosion_field, 0.439, 0.592)
    rust = s.ramp(corrosion_field, 0.531, 0.653)
    pits = s.mul(s.ramp(pit_noise, 0.573, 0.740),
                 s.maximum(stain, 0.13))
    rust = s.maximum(rust, s.mul(pits, 0.90))

    steel = s.mix(s.mul(stain, 0.57), steel,
                  (0.059, 0.039, 0.022))
    rust_color = s.mix(s.ramp(spot, 0.34, 0.72),
                       (0.034, 0.010, 0.003),
                       (0.186, 0.051, 0.011))
    bright_rust = s.mul(s.ramp(pit_noise, 0.51, 0.71),
                        s.ramp(micro, 0.34, 0.66))
    rust_color = s.mix(s.mul(bright_rust, 0.59), rust_color,
                       (0.287, 0.091, 0.017))
    color = s.mix(rust, steel, rust_color)

    salt = s.mul(s.ramp(micro, 0.598, 0.767),
                 s.ramp(spot, 0.49, 0.72),
                 s.maximum(s.mul(edge, 0.86), s.mul(stain, 0.51)))
    color = s.mix(salt, color, (0.475, 0.478, 0.431))

    metallic = s.mul(s.inv(rust), s.inv(salt),
                     s.sub(0.985, s.mul(stain, 0.245)))
    rough = s.add(0.328, s.mul(spot, 0.151),
                  s.mul(rub, -0.148), s.mul(rust, 0.334),
                  s.mul(salt, 0.114))

    relief = s.add(s.mul(rust, 0.31), s.mul(pits, -0.84),
                   s.mul(salt, 0.53), s.mul(spot, 0.17))
    normal = s.bump(relief, 0.67, 0.00036)
    normal = s.bump(s.add(s.mul(micro, 0.36),
                          s.mul(scratches, -0.69),
                          s.mul(brushing, 0.22)),
                    0.46, 0.000086, normal)
    return s.finish(color, metallic, rough, normal,
                    (0.158, 0.165, 0.157))


ASH = make_ash()
TAPE = make_tape()
RUBBER = make_rubber()
STEEL = make_steel()


# ---------------------------------------------------------------------------
# Closed mesh construction and analytic split normals
# ---------------------------------------------------------------------------

def unit(v):
    v = Vector(v)
    if v.length_squared > 1.0e-24:
        v.normalize()
    return tuple(v)


def vertex(co):
    index = len(vertices)
    vertices.append(tuple(co))
    return index


def polygon(indices, material, detail, normals=None):
    indices = list(indices)
    faces.append(indices)
    face_materials.append(material)
    face_details.append(float(detail))

    if normals is None:
        p0 = Vector(vertices[indices[0]])
        p1 = Vector(vertices[indices[1]])
        p2 = Vector(vertices[indices[2]])
        n = unit((p1 - p0).cross(p2 - p0))
        loop_normals.extend([n] * len(indices))
    else:
        loop_normals.extend([unit(n) for n in normals])


def ring(coords, normals):
    return ([vertex(p) for p in coords], [unit(n) for n in normals])


def bridge(a, b, material, detail, normals_a=None, normals_b=None):
    va, na = a
    vb, nb = b
    if normals_a is not None:
        na = normals_a
    if normals_b is not None:
        nb = normals_b
    assert len(va) == len(vb)
    count = len(va)
    for i in range(count):
        j = (i + 1) % count
        polygon((va[i], va[j], vb[j], vb[i]), material, detail,
                (na[i], na[j], nb[j], nb[i]))


def cap(r, normal, material, detail, reverse=False):
    indices = list(r[0])
    if reverse:
        indices.reverse()
    polygon(indices, material, detail, [normal] * len(indices))


def circular_ring(center, u, v, axis, rx, ry, slope,
                  count=20, phase=0.0):
    center = Vector(center)
    u, v, axis = Vector(u), Vector(v), Vector(axis)
    coords = []
    normals = []
    for i in range(count):
        angle = phase + TAU * i / count
        c, sn = math.cos(angle), math.sin(angle)
        coords.append(center + u * (rx * c) + v * (ry * sn))
        radial_normal = (u * (c / rx) + v * (sn / ry)).normalized()
        normals.append(radial_normal - axis * slope)
    return ring(coords, normals)


def z_ring(z, rx, ry, slope, count=20, phase=0.0):
    return circular_ring((0.0, 0.0, z),
                         (1.0, 0.0, 0.0),
                         (0.0, 1.0, 0.0),
                         (0.0, 0.0, 1.0),
                         rx, ry, slope, count, phase)


def z_normals(count, slope, phase=0.0):
    return [unit((math.cos(phase + TAU * i / count),
                  math.sin(phase + TAU * i / count),
                  -slope)) for i in range(count)]


# ---------------------------------------------------------------------------
# Handle and integral steel pommel ferrule
# ---------------------------------------------------------------------------

# The shaft and wrapped grip retain the exact 21 mm hand radius.
# The short ferrule projects beyond it only at the bottom end.
handle = [
    z_ring(0.0000, 0.0209, 0.0209, 8.0),
    z_ring(0.0019, 0.0235, 0.0235, 0.24),
    z_ring(0.0106, 0.0235, 0.0235, -0.15),
    z_ring(0.0128, 0.0210, 0.0210, 0.0),
    z_ring(0.3000, 0.0210, 0.0210, 0.0),
    z_ring(0.8000, 0.0210, 0.0210, 0.0),
]

cap(handle[0], (0, 0, -1), STEEL, 0.61, True)
bridge(handle[0], handle[1], STEEL, 0.85)
bridge(handle[1], handle[2], STEEL, 0.86)
bridge(handle[2], handle[3], STEEL, 0.89,
       normals_b=z_normals(20, -2.35))
bridge(handle[3], handle[4], TAPE, 1.0)
bridge(handle[4], handle[5], ASH, 0.95)
cap(handle[5], (0, 0, 1), ASH, 0.30)


# ---------------------------------------------------------------------------
# Square-round, barrel-profile head with two seated steel hoops
# ---------------------------------------------------------------------------

# Five carefully spaced vertices per quadrant give broad bearing surfaces
# and continuously rounded corners, with independent smooth shading normals.
quarter_profile = [
    (1.000, 0.000, 0.0),
    (0.977, 0.625, 8.0),
    (0.904, 0.802, 34.0),
    (0.802, 0.904, 56.0),
    (0.625, 0.977, 82.0),
]

head_profile = []
for quadrant in range(4):
    a = quadrant * PI / 2.0
    ca, sa = math.cos(a), math.sin(a)
    for px, pz, normal_angle in quarter_profile:
        x = ca * px - sa * pz
        z = sa * px + ca * pz
        na = a + math.radians(normal_angle)
        head_profile.append((x, z, math.cos(na), math.sin(na)))


def barrel_normals(slope):
    result = []
    for x, z, nx, nz in head_profile:
        support = nx * x + nz * z
        result.append(unit((nx, slope * support, nz)))
    return result


def barrel_ring(s, radius, slope):
    coords = [(radius * x, -s, HEAD_Z + radius * z)
              for x, z, nx, nz in head_profile]
    return ring(coords, barrel_normals(slope))


# The local longitudinal coordinate increases toward the front (-Y).
# Each hoop has recessed seats, rolled steel shoulders and a broad crown.
# The striking ends flare, roll inward and terminate in solid, flat faces.
half_sections = [
    # distance, half-width, outward radius derivative
    (0.00000, 0.06500,  0.000),
    (0.08300, 0.06060, -0.072),
    (0.08365, 0.06255,  1.850),
    (0.08530, 0.06370,  0.050),
    (0.10470, 0.06370, -0.050),
    (0.10635, 0.06255, -1.850),
    (0.10710, 0.05995,  0.165),
    (0.13400, 0.06495,  0.035),
    (0.14185, 0.06205, -0.965),
    (0.14500, 0.05510, -12.00),
]

sections = []
for k in range(len(half_sections) - 1, 0, -1):
    distance, radius, slope = half_sections[k]
    sections.append((-distance, radius, -slope, k, -1))

for k, (distance, radius, slope) in enumerate(half_sections):
    sections.append((distance, radius, slope, k, 1))

head_rings = [barrel_ring(s, radius, slope)
              for s, radius, slope, k, side in sections]

cap(head_rings[0], (0, 1, 0), RUBBER, 1.0, True)

for i in range(len(head_rings) - 1):
    a = sections[i]
    b = sections[i + 1]
    ka, kb = a[3], b[3]
    smaller = min(ka, kb)
    larger = max(ka, kb)

    is_band = smaller >= 1 and larger <= 6
    material = STEEL if is_band else RUBBER
    na = None
    nb = None

    if is_band:
        # Preserve the material boundary at the tight underside of a hoop.
        if ka == 1:
            na = barrel_normals(3.40 * a[4])
        if kb == 1:
            nb = barrel_normals(3.40 * b[4])
        if ka == 6:
            na = barrel_normals(-3.50 * a[4])
        if kb == 6:
            nb = barrel_normals(-3.50 * b[4])
        detail = 0.91 if smaller in (1, 5) else 1.0
    else:
        detail = 1.0 if larger >= 7 else 0.89
        if ka == 9:
            na = [(0.0, 1.0, 0.0)] * 20
        if kb == 9:
            nb = [(0.0, -1.0, 0.0)] * 20

    bridge(head_rings[i], head_rings[i + 1],
           material, detail, na, nb)

cap(head_rings[-1], (0, -1, 0), RUBBER, 1.0)


# ---------------------------------------------------------------------------
# Through-eye ash tenon
# ---------------------------------------------------------------------------

# The tenon starts within the upper end of the shaft and emerges through
# the crown. Its oval section spreads along the long axis of the head.
tenon = [
    z_ring(0.7975, 0.02035, 0.02065, 0.018),
    z_ring(0.8964, 0.02145, 0.02575, 0.065),
    z_ring(0.8987, 0.01945, 0.02370, -2.30),
]

cap(tenon[0], (0, 0, -1), ASH, 0.30, True)
bridge(tenon[0], tenon[1], ASH, 0.62)
bridge(tenon[1], tenon[2], ASH, 1.0)
cap(tenon[2], (0, 0, 1), ASH, 1.0)


# ---------------------------------------------------------------------------
# Driven, bevelled steel locking wedge
# ---------------------------------------------------------------------------

wedge_outline = [
    (-0.00315, -0.01575),
    ( 0.00000, -0.01885),
    ( 0.00315, -0.01575),
    ( 0.00315,  0.01575),
    ( 0.00000,  0.01885),
    (-0.00315,  0.01575),
]

wedge_angle = 0.067
wc, ws = math.cos(wedge_angle), math.sin(wedge_angle)


def wedge_ring(z, sx, sy):
    result = []
    for x, y in wedge_outline:
        x *= sx
        y *= sy
        result.append(vertex((wc * x - ws * y + 0.0006,
                              ws * x + wc * y - 0.0007, z)))
    return result


wedge_bottom = wedge_ring(0.89180, 0.70, 0.94)
wedge_shoulder = wedge_ring(0.89945, 1.00, 1.00)
wedge_top = wedge_ring(0.90025, 0.77, 0.956)

polygon(list(reversed(wedge_bottom)), STEEL, 0.30)

for i in range(6):
    j = (i + 1) % 6
    polygon((wedge_bottom[i], wedge_bottom[j],
             wedge_shoulder[j], wedge_shoulder[i]), STEEL, 0.66)
    polygon((wedge_shoulder[i], wedge_shoulder[j],
             wedge_top[j], wedge_top[i]), STEEL, 1.0)

polygon(wedge_top, STEEL, 1.0)


# ---------------------------------------------------------------------------
# Small, flush-peened steel retaining pins
# ---------------------------------------------------------------------------

def make_pin(y, z, phase, radius):
    # Eight sides on these approximately 11 mm fasteners.
    # Their base is buried in the hoop and their crown stays inside
    # the specified overall head width.
    u = (0.0, 1.0, 0.0)
    v = (0.0, 0.0, 1.0)
    axis = (1.0, 0.0, 0.0)
    base = circular_ring((0.06235, y, z), u, v, axis,
                         radius, radius, -0.24, 8, phase)
    crown = circular_ring((0.06500, y, z), u, v, axis,
                          radius * 0.62, radius * 0.62,
                          -2.70, 8, phase)
    cap(base, (-1, 0, 0), STEEL, 0.30, True)
    bridge(base, crown, STEEL, 0.96)
    cap(crown, (1, 0, 0), STEEL, 0.95)


make_pin(-0.09465, HEAD_Z + 0.0058, 0.16, 0.00545)
make_pin( 0.09535, HEAD_Z - 0.0071, 0.47, 0.00565)


# ---------------------------------------------------------------------------
# Assemble the single static object
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count == 1196
assert triangle_count <= 1200
assert len(loop_normals) == sum(len(f) for f in faces)

mesh = bpy.data.meshes.new('IceMallet')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

detail_attribute = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE'
)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = True
    detail_attribute.data[i].value = face_details[i]

mesh.normals_split_custom_set(loop_normals)
mesh.update()

mallet = bpy.data.objects.new('IceMallet', mesh)
bpy.context.scene.collection.objects.link(mallet)

mallet.location = (0.0, 0.0, 0.0)
mallet.rotation_euler = (0.0, 0.0, 0.0)
mallet.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = mallet
mallet.select_set(True)
