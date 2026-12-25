import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector, Matrix

random.seed(1986)

V = Vector
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos

ANGLE = math.atan2(0.18, 1.05)
ROT = Matrix.Rotation(ANGLE, 3, 'Z')
PIVOT = V((0.5, 0, 0))
DOCK = 0.65
LIMIT = 12000

FRONT_AXLE = -0.211
REAR_AXLE = 1.190
TRACK = 0.533

material_random = random.Random(1986)


def world(p):
    p = V(p)
    if p.x > 1.51:
        p.x = 1.51 + (p.x - 1.51) * 0.879
    return ROT @ (p - PIVOT) + PIVOT


# -------------------------------------------------------------------------
# Procedural surface construction
# -------------------------------------------------------------------------

materials = []


def material(name, base, metal, rough, kind='paint', age=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)

    nt = mat.node_tree
    nt.nodes.clear()

    def node(typ):
        return nt.nodes.new(typ)

    class F:
        def __init__(self, socket):
            self.socket = socket

        def __add__(self, other):
            return operation('ADD', self, other)

        def __radd__(self, other):
            return operation('ADD', other, self)

        def __sub__(self, other):
            return operation('SUBTRACT', self, other)

        def __rsub__(self, other):
            return operation('SUBTRACT', other, self)

        def __mul__(self, other):
            return operation('MULTIPLY', self, other)

        def __rmul__(self, other):
            return operation('MULTIPLY', other, self)

        def __truediv__(self, other):
            return operation('DIVIDE', self, other)

        def __neg__(self):
            return self * -1.0

    def connect(value, socket):
        if isinstance(value, F):
            value = value.socket

        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list, Vector)):
            socket.default_value = tuple(value)
        else:
            nt.links.new(value, socket)

    def operation(mode, a, b=0.0, clamp_result=False):
        n = node('ShaderNodeMath')
        n.operation = mode
        n.use_clamp = clamp_result
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return F(n.outputs[0])

    def minimum(a, b):
        return operation('MINIMUM', a, b)

    def maximum(a, b):
        return operation('MAXIMUM', a, b)

    def absolute(a):
        return operation('ABSOLUTE', a)

    def sine(a):
        return operation('SINE', a)

    def fract(a):
        return operation('FRACT', a)

    def floor(a):
        return operation('FLOOR', a)

    def sqrt(a):
        return operation('SQRT', maximum(a, 0.0))

    def clamp(a):
        return operation('MULTIPLY', a, 1.0, True)

    def mask(a, lo, hi):
        return operation('MULTIPLY', a-lo, 1.0/(hi-lo), True)

    def band(a, center, width, feather):
        return 1.0-mask(absolute(a-center), width, width+feather)

    def inside(a, lo, hi, feather=0.003):
        return (
            mask(a, lo-feather, lo) *
            (1.0-mask(a, hi, hi+feather))
        )

    def ellipse(a, b, ra, rb):
        return sqrt((a/ra)*(a/ra)+(b/rb)*(b/rb))

    def spot(a, b, ca, cb, ra, rb, softness=0.30):
        return 1.0-mask(
            ellipse(a-ca, b-cb, ra, rb),
            1.0-softness, 1.0+softness)

    def combine(a, b, c):
        n = node('ShaderNodeCombineXYZ')
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        connect(c, n.inputs[2])
        return n.outputs[0]

    def vector_op(mode, a, b):
        n = node('ShaderNodeVectorMath')
        n.operation = mode
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return n.outputs[0]

    def dot(a, b):
        n = node('ShaderNodeVectorMath')
        n.operation = 'DOT_PRODUCT'
        connect(a, n.inputs[0])
        connect(b, n.inputs[1])
        return F(n.outputs['Value'])

    def vecmul(a, b):
        return vector_op('MULTIPLY', a, b)

    def noise(coord, scale, detail=3.0, distortion=0.0):
        n = node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        connect(coord, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = 0.685
        n.inputs['Distortion'].default_value = distortion
        return F(n.outputs['Fac'])

    def cell_edge(coord, scale):
        n = node('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = '3D'
        n.feature = 'DISTANCE_TO_EDGE'
        connect(coord, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = 0.94
        return F(n.outputs['Distance'])

    def rgba(c):
        return (*c, 1.0) if len(c) == 3 else tuple(c)

    def mix(factor, a, b):
        n = node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        connect(factor, n.inputs[0])
        connect(rgba(a) if isinstance(a, (tuple, list)) else a,
                n.inputs[1])
        connect(rgba(b) if isinstance(b, (tuple, list)) else b,
                n.inputs[2])
        return n.outputs[0]

    def tint(c, f):
        return tuple(max(0.0, min(1.0, q*f)) for q in c)

    def attr(attribute_name, output='Fac'):
        n = node('ShaderNodeAttribute')
        n.attribute_name = attribute_name
        if output == 'Fac':
            return F(n.outputs[output])
        return n.outputs[output]

    coord = node('ShaderNodeTexCoord').outputs['Object']
    geom = node('ShaderNodeNewGeometry')
    normal = geom.outputs['Normal']

    local_delta = vector_op('SUBTRACT', coord, PIVOT)

    x = dot(local_delta, ROT @ X)+0.5
    y = dot(local_delta, ROT @ Y)
    z = dot(coord, Z)

    nx = dot(normal, ROT @ X)
    ny = dot(normal, ROT @ Y)
    nz = dot(normal, Z)

    ay = absolute(y)
    top = mask(nz, 0.32, 0.93)
    sideface = mask(absolute(ny), 0.52, 0.93)

    edge = attr('edge_wear')
    distance = attr('edge_distance', 'Vector')
    margins = node('ShaderNodeSeparateXYZ')
    connect(distance, margins.inputs[0])

    ma = F(margins.outputs[0])
    mb = F(margins.outputs[1])
    mc = F(margins.outputs[2])
    face_halfwidth = attr('edge_span')

    side_distance = maximum(face_halfwidth-absolute(mc), 0.0)
    end_distance = minimum(ma, mb)
    full_distance = minimum(end_distance, side_distance)

    near_edge = 1.0-mask(end_distance, 0.0005, 0.011)
    close_edge = 1.0-mask(full_distance, 0.0004, 0.0055)

    offset = tuple(material_random.uniform(-7.0, 7.0)
                   for i in range(3))
    space = vector_op('ADD', coord, offset)

    broad = noise(space, 2.45, 4.0, 0.33)
    middle = noise(space, 13.8, 4.0, 0.41)
    grain = noise(space, 106.0, 3.2, 0.22)
    fine = noise(space, 405.0, 2.0, 0.17)

    runs = noise(vecmul(space, (1.0, 1.0, 0.078)),
                 42.0, 3.0, 0.43)

    scratches = noise(combine(x*0.084, y, z*1.7),
                      184.0, 2.5, 0.22)

    low = 1.0-mask(z, 0.80, 1.51)
    splash = low*mask(broad*0.49+middle*0.51, 0.31, 0.67)
    patina = broad*0.57+middle*0.43

    color = mix(patina, tint(base, 0.68), tint(base, 1.26))
    roughness = rough+(grain-0.5)*0.18
    metallic = metal
    bump_height = grain*0.44+fine*0.56
    bump_distance = 0.00072
    bump_strength = 0.29

    # ---------------------------------------------------------------------
    # Layered enamel, exposed primer, salt corrosion and wheel contamination
    # ---------------------------------------------------------------------

    if kind in ('paint', 'dark', 'rim'):
        exposed = clamp(edge*0.70+near_edge*0.68)
        old = mask(broad*0.72+middle*0.28, 0.48, 0.65)
        patch = mask(broad*0.78+middle*0.22, 0.573, 0.598)

        if kind == 'paint':
            color = mix(old*0.46, color, (0.623, 0.391, 0.117))
            color = mix(patch*0.33, color, (0.453, 0.247, 0.048))
            bleach = top*(0.30+0.52*broad)
            color = mix(bleach*0.56, color, (0.676, 0.456, 0.174))
            roughness = roughness+bleach*0.085
        else:
            color = mix(old*0.23, color, tint(base, 1.64))

        erosion = middle*0.39+grain*0.31+broad*0.20+fine*0.10
        erosion = erosion+exposed*(0.172*age)
        erosion = erosion+splash*(0.132*age)
        erosion = erosion+mask(scratches, 0.636, 0.751)*0.08

        if kind == 'paint':
            lower_edge = maximum(
                band(z, 0.954, 0.023, 0.100),
                band(z, 1.023, 0.014, 0.072))
            lower_edge = lower_edge*mask(ay, 0.27, 0.52)
            erosion = erosion+lower_edge*(0.065+grain*0.085)

        primer = mask(erosion, 0.648+(1-age)*0.13,
                      0.686+(1-age)*0.13)
        bare = mask(erosion, 0.695+(1-age)*0.13,
                    0.734+(1-age)*0.13)

        orange = mix(middle, (0.033, 0.013, 0.005),
                     (0.185, 0.055, 0.015))
        oxidized = mix(grain, (0.049, 0.041, 0.031),
                       (0.182, 0.169, 0.143))
        rust = mask(broad*0.42+grain*0.58, 0.373, 0.601)
        worn = mix(rust, oxidized, orange)

        color = mix(primer, color, (0.092, 0.066, 0.042))
        color = mix(bare, color, worn)

        metallic = metal*(1.0-primer)+bare*(1.0-rust)*0.84
        roughness = roughness+primer*0.19-bare*(1.0-rust)*0.24

        drips = mask(runs, 0.565, 0.725)*mask(
            broad*0.74+middle*0.26, 0.44, 0.65)

        color = mix(drips*(0.34*age), color,
                    (0.100, 0.036, 0.012))

        salt = mask(grain*0.47+middle*0.53,
                    0.553, 0.722)*splash*0.53
        color = mix(salt, color, (0.278, 0.286, 0.245))
        color = mix(splash*0.22, color, (0.039, 0.037, 0.020))

        scraped = mask(scratches, 0.666, 0.759)*mask(
            middle, 0.49, 0.67)*exposed
        color = mix(scraped*0.75, color, (0.222, 0.201, 0.159))
        roughness = roughness-scraped*0.11

        bump_height = bump_height*0.61-primer*0.24-bare*0.18
        bump_distance = 0.00138
        bump_strength = 0.38

        if kind == 'paint':
            soot_coord = combine(
                (x-1.118+(z-1.82)*0.22)*4.3,
                (y+0.402)*5.8,
                (z-1.73)*2.5)

            soot_noise = noise(soot_coord, 2.8, 4.0, 0.56)
            soot = spot(x, y, 1.159, -0.390, 0.315, 0.183, 0.65)
            soot = soot*mask(z, 1.275, 1.707)
            soot = clamp(soot*(0.44+soot_noise*0.96))

            color = mix(soot*0.85, color, (0.022, 0.021, 0.017))
            roughness = roughness+soot*0.055

            hinge = maximum(
                spot(x, z, 0.431, 1.567, 0.093, 0.071, 0.62),
                spot(x, z, 0.912, 1.568, 0.102, 0.080, 0.62))
            hinge = hinge*mask(ay, 0.390, 0.477)

            lower_vent = inside(x, 0.486, 0.821, 0.035)*inside(
                z, 1.115, 1.356, 0.020)
            upper_vent = inside(x, 0.602, 0.901, 0.033)*inside(
                z, 1.426, 1.581, 0.020)

            vent = maximum(lower_vent, upper_vent)*mask(
                ay, 0.397, 0.487)

            oil = clamp(
                hinge*(0.52+grain*0.56) +
                vent*mask(runs, 0.38, 0.67)*0.62)

            color = mix(oil, color, (0.029, 0.026, 0.017))
            roughness = roughness-oil*0.23

            wheel_splash = maximum(
                spot(x, z, 0.147, 1.181, 0.273, 0.434, 0.64),
                spot(x, z, 0.973, 1.150, 0.280, 0.323, 0.65))
            wheel_splash = wheel_splash*mask(ay, 0.284, 0.489)

            flecks = mask(
                middle*0.35+grain*0.48+fine*0.17,
                0.515, 0.679)
            mud = clamp(wheel_splash*(0.16+flecks*0.87))

            dock_mud = mix(broad, (0.030, 0.029, 0.019),
                           (0.104, 0.087, 0.053))
            color = mix(mud*0.83, color, dock_mud)

            slime = wheel_splash*mask(
                grain*0.38+middle*0.40+broad*0.22,
                0.566, 0.666)

            color = mix(slime*0.60, color, (0.135, 0.145, 0.105))
            roughness = roughness-slime*0.20

            rot = lower_edge*mask(
                middle*0.38+grain*0.42+broad*0.20, 0.41, 0.64)

            color = mix(
                rot*0.83, color,
                mix(grain, (0.036, 0.019, 0.008),
                    (0.156, 0.059, 0.018)))

            bump_height = bump_height+rot*0.19+mud*0.11

            # Quiet enamel fields reserved for the game's flat decals.
            side_label = (
                inside(x, 0.230, 0.444, 0.012) *
                inside(z, 1.229, 1.341, 0.011) *
                sideface*mask(ay, 0.475, 0.520)
            )
            hood_label = (
                inside(x, 0.374, 0.565, 0.009) *
                inside(z, 1.509, 1.581, 0.008) *
                sideface*mask(ay, 0.39, 0.45)
            )
            rear_label = (
                inside(y, -0.204, 0.204, 0.014) *
                inside(z, 1.641, 1.703, 0.009) *
                mask(nx, 0.76, 0.95)*mask(x, 1.57, 1.63)
            )
            counterweight_label = (
                inside(x, 1.123, 1.415, 0.014) *
                inside(z, 1.445, 1.587, 0.012) *
                sideface*mask(ay, 0.427, 0.470)
            )

            clean = maximum(
                maximum(side_label, hood_label),
                maximum(rear_label, counterweight_label))

            clean_paint = mix(broad, tint(base, 0.91), tint(base, 1.05))
            color = mix(clean*0.94, color, clean_paint)
            bump_height = bump_height*(1.0-clean*0.82)
            roughness = roughness*(1.0-clean)+clean*rough
            metallic = metallic*(1.0-clean)+clean*metal

        if kind == 'rim':
            front = 1.0-mask(x, 0.18, 0.78)
            cx = REAR_AXLE-front*(REAR_AXLE-FRONT_AXLE)
            cz = 0.940+front*0.070
            radius = 0.290+front*0.070
            dx = x-cx
            dz = z-cz
            radial = sqrt(dx*dx+dz*dz)/radius

            dust = mask(radial, 0.22, 0.52)*mask(
                broad*0.35+middle*0.43+grain*0.22, 0.32, 0.63)
            lip = band(radial, 0.498, 0.023, 0.067)
            rot_rim = lip*mask(middle*0.50+grain*0.50, 0.39, 0.62)

            color = mix(dust*0.67, color, (0.029, 0.025, 0.019))
            color = mix(rot_rim*0.82, color, (0.120, 0.042, 0.012))
            roughness = roughness+dust*0.12
            bump_height = bump_height+rot_rim*0.17

    # ---------------------------------------------------------------------
    # Plain folded vent slats with hard, abraded leading edges
    # ---------------------------------------------------------------------

    elif kind in ('vent', 'vent_touch'):
        steel_under = mix(grain, (0.065, 0.061, 0.049),
                          (0.258, 0.245, 0.209))

        enamel = mix(broad, tint(base, 0.84), tint(base, 1.10))
        enamel = mix(top*0.18, enamel, (0.561, 0.365, 0.126))

        aft = mask(ay, 0.514, 0.534)
        leading_position = 0.497+aft*0.073
        leading = 1.0-mask(
            absolute(ay-leading_position), 0.0007, 0.0042)

        exposed = maximum(leading, close_edge*0.54)
        chipped_noise = middle*0.31+grain*0.52+fine*0.17
        chips = mask(
            chipped_noise+exposed*0.24, 0.678, 0.724)
        chips = chips*clamp(0.19+exposed*1.05)

        rust = mask(broad*0.51+grain*0.49, 0.431, 0.626)
        exposed_metal = mix(rust, steel_under, (0.120, 0.042, 0.013))

        under = 1.0-mask(nz, -0.40, 0.16)
        soot = clamp(
            under*0.76 +
            (1.0-exposed)*mask(runs, 0.49, 0.68)*0.28)

        color = mix(soot, enamel, (0.021, 0.019, 0.013))
        color = mix(chips, color, exposed_metal)

        rubbed = leading*mask(grain, 0.38, 0.61)*(1.0-rust*0.71)
        color = mix(rubbed*0.55, color, (0.248, 0.232, 0.192))

        metallic = 0.08+chips*(1.0-rust)*0.75+rubbed*0.16
        roughness = 0.54+soot*0.15+rust*chips*0.17-rubbed*0.22
        roughness = roughness+(fine-0.5)*0.047

        bump_height = fine*0.095+grain*0.075-chips*0.47
        bump_height = bump_height+leading*0.13
        bump_distance = 0.00057
        bump_strength = 0.36

    elif kind == 'vent_recess':
        dust = mask(middle*0.61+grain*0.39, 0.44, 0.67)
        blackening = mask(runs, 0.37, 0.66)
        color = mix(dust, (0.004, 0.005, 0.004),
                    (0.020, 0.019, 0.014))
        color = mix(blackening*0.52, color, (0.003, 0.004, 0.003))
        roughness = 0.68-blackening*0.17
        metallic = 0.16
        bump_height = grain*0.23+fine*0.17
        bump_distance = 0.00043
        bump_strength = 0.26

    # ---------------------------------------------------------------------
    # Faded overhead guard and load backrest
    # ---------------------------------------------------------------------

    elif kind == 'guard':
        faded = mask(broad*0.63+middle*0.37, 0.30, 0.68)
        chalk = clamp(faded*0.76+top*0.20)

        color = mix(chalk, (0.018, 0.022, 0.022),
                    (0.078, 0.084, 0.079))

        vertical = noise(combine(x*1.2, y*1.1, z*0.045),
                         127.0, 2.4, 0.24)
        larger_vertical = noise(
            combine(x, y, z*0.082), 37.0, 3.3, 0.34)

        front_post = (
            inside(x, -0.065, 0.054, 0.035) *
            inside(ay, 0.434, 0.526, 0.040) *
            inside(z, 1.510, 2.775, 0.040)
        )

        grab_zone = (
            front_post *
            inside(z, 1.650, 2.134, 0.085)
        )

        left_post = grab_zone*(1.0-mask(y, -0.38, -0.15))
        hand_contact = left_post*clamp(
            spot(x, z, -0.009, 1.877, 0.064, 0.205, 0.52) *
            (0.65+larger_vertical*0.54))

        frame_edge = 1.0-mask(full_distance, 0.0011, 0.0078)
        edge_fragments = grain*0.46+middle*0.31+fine*0.23

        chip_level = (
            edge_fragments+
            frame_edge*0.247+
            near_edge*0.082+
            grab_zone*0.087+
            edge*0.036)

        primer = mask(chip_level, 0.638, 0.692)
        chips = mask(chip_level, 0.694, 0.744)

        scratches_v = mask(vertical, 0.621, 0.712)
        scratches_v = scratches_v*mask(
            larger_vertical, 0.434, 0.601)
        scratches_v = scratches_v*inside(z, 1.120, 2.824, 0.050)

        damage = clamp(chips+scratches_v*0.61+grab_zone*0.10)

        oxidation = mask(
            middle*0.41+broad*0.35+grain*0.24,
            0.391, 0.624)
        oxidation = oxidation*(1.0-hand_contact*0.95)

        steel_color = mix(vertical,
                          (0.110, 0.112, 0.101),
                          (0.302, 0.302, 0.269))
        rust_color = mix(grain,
                         (0.043, 0.019, 0.008),
                         (0.183, 0.063, 0.017))

        color = mix(primer*0.80, color, (0.060, 0.046, 0.032))
        color = mix(damage, color, mix(oxidation, steel_color, rust_color))

        roof_runs = (
            inside(z, 2.315, 2.862, 0.041) *
            mask(runs*0.58+larger_vertical*0.42, 0.551, 0.675) *
            mask(z, 2.276, 2.832)
        )

        roof_joint = maximum(
            band(x, -0.015, 0.042, 0.090),
            band(x, 1.033, 0.041, 0.096))
        roof_runs = roof_runs*clamp(
            roof_joint*0.76+mask(ay, 0.418, 0.485)*0.37)

        color = mix(roof_runs*0.88, color, (0.111, 0.041, 0.013))

        rub = hand_contact*clamp(
            0.61+vertical*0.43+frame_edge*0.16)
        rubbed_steel = mix(vertical,
                           (0.117, 0.123, 0.118),
                           (0.320, 0.330, 0.308))

        color = mix(rub, color, rubbed_steel)

        salt = mask(middle*0.58+grain*0.42, 0.595, 0.709)
        color = mix(salt*0.18, color, (0.181, 0.188, 0.169))

        metallic = 0.23+damage*(1.0-oxidation)*0.61+rub*0.65
        metallic = metallic*(1.0-roof_runs*0.61)

        roughness = (
            0.478+faded*0.095+oxidation*damage*0.19+
            roof_runs*0.13-rub*0.32-
            damage*(1.0-oxidation)*0.15+(fine-0.5)*0.09)

        bump_height = (
            grain*0.21+fine*0.17+vertical*0.095-
            primer*0.20-damage*0.30+
            oxidation*damage*0.22+roof_runs*0.12)

        bump_height = bump_height*(1.0-rub*0.68)
        bump_strength = 0.48
        bump_distance = 0.00128

    # ---------------------------------------------------------------------
    # Mast channels, longitudinal wear tracks and trapped grease
    # ---------------------------------------------------------------------

    elif kind in ('rail', 'guide'):
        vertical = noise(
            combine(x*1.05, y*1.12, z*0.021),
            176.0, 2.4, 0.21)
        long_grain = noise(
            combine(x, y, z*0.040),
            54.0, 3.0, 0.22)
        interrupted = noise(
            combine(x*0.8, y, z*0.17),
            17.0, 3.7, 0.50)

        faded = mask(broad*0.56+middle*0.44, 0.34, 0.68)
        color = mix(faded, (0.014, 0.018, 0.018),
                    (0.074, 0.081, 0.078))

        channel_edge = 1.0-mask(full_distance, 0.0006, 0.0064)
        edge_damage = mask(
            middle*0.29+grain*0.44+fine*0.27+
            channel_edge*0.246+near_edge*0.071,
            0.640, 0.714)

        if kind == 'rail':
            outside = mask(ay, 0.310, 0.360)
            track_a = band(ay, 0.310, 0.0125, 0.013)
            track_b = band(x, -0.511, 0.021, 0.018)

            contact = maximum(
                track_a*mask(absolute(nx), 0.34, 0.87),
                track_b*sideface)

            scratch_mask = (
                mask(vertical, 0.583, 0.682) *
                mask(long_grain, 0.435, 0.590) *
                mask(interrupted, 0.320, 0.501)
            )
            long_scrapes = maximum(
                scratch_mask,
                mask(long_grain, 0.618, 0.679) *
                mask(interrupted, 0.350, 0.545)*0.76)

            long_scrapes = long_scrapes*clamp(
                0.60+outside*0.36+channel_edge*0.25)

            grease_factor = 0.66
            polished_factor = 0.84
        else:
            track_a = band(ay, 0.241, 0.014, 0.012)
            track_b = band(x, -0.587, 0.018, 0.015)

            contact = maximum(
                track_a*mask(absolute(nx), 0.34, 0.87),
                track_b*sideface)

            long_scrapes = (
                mask(vertical, 0.624, 0.713) *
                mask(long_grain, 0.408, 0.622) *
                mask(interrupted, 0.343, 0.560)
            )

            grease_factor = 1.0
            polished_factor = 0.94

        track = clamp(contact*(0.67+long_grain*0.56))
        track = track*inside(z, 0.856, 2.825, 0.064)

        damage = clamp(
            edge_damage*0.92+long_scrapes*0.92+track*0.58)

        rust = mask(
            middle*0.33+grain*0.24+broad*0.26+
            interrupted*0.17, 0.410, 0.604)
        rust = rust*(1.0-track*0.77)

        polished = mix(vertical,
                       (0.115, 0.123, 0.120),
                       (0.344, 0.351, 0.327))

        oxidized = mix(grain,
                       (0.042, 0.018, 0.007),
                       (0.193, 0.070, 0.018))

        color = mix(damage, color, mix(rust, polished, oxidized))
        color = mix(track*polished_factor, color, polished)

        grease_noise = (
            long_grain*0.37+middle*0.31+
            grain*0.19+interrupted*0.13)

        grease = mask(grease_noise, 0.423, 0.620)*grease_factor
        grease = grease*clamp(1.0-track*0.57+channel_edge*0.23)

        lumps = mask(
            middle*0.37+grain*0.39+fine*0.24,
            0.556, 0.652)
        lumps = lumps*mask(long_grain, 0.419, 0.609)

        aged_grease = mix(long_grain,
                          (0.023, 0.016, 0.006),
                          (0.139, 0.088, 0.025))

        color = mix(grease*0.86, color, aged_grease)
        color = mix(lumps*0.89, color, (0.010, 0.009, 0.005))

        rust_runs = (
            mask(runs, 0.593, 0.696) *
            mask(broad, 0.419, 0.648) *
            (1.0-track*0.81)
        )
        color = mix(rust_runs*0.59, color, (0.119, 0.043, 0.011))

        metallic = clamp(
            0.32+damage*(1.0-rust)*0.47+track*0.39-
            grease*0.42-lumps*0.28)

        roughness = (
            0.483+faded*0.076-track*0.254-
            grease*0.17+rust*damage*0.17+
            lumps*0.084+(fine-0.5)*0.064)

        bump_height = (
            vertical*0.19+grain*0.17+fine*0.10-
            long_scrapes*0.27-edge_damage*0.28+
            grease*0.20+lumps*0.66+rust_runs*0.11)

        bump_strength = 0.53
        bump_distance = 0.00155

    # ---------------------------------------------------------------------
    # Hydraulic rods, working steel and forged forks
    # ---------------------------------------------------------------------

    elif kind in ('steel', 'chrome', 'grease', 'chain', 'fork'):
        stain = mask(broad*0.45+middle*0.55, 0.38, 0.65)
        scuff = mask(scratches, 0.58, 0.728)
        streak = mask(runs, 0.49, 0.69)

        color = mix(stain*(0.38*age), color, (0.041, 0.030, 0.019))
        color = mix(scuff*0.34, color, tint(base, 1.8))

        corrosion = mask(middle*0.62+grain*0.38, 0.568, 0.69)*age
        color = mix(corrosion, color, (0.147, 0.044, 0.012))

        metallic = metal*(1.0-corrosion*0.83)
        roughness = roughness+corrosion*0.29-streak*0.10
        bump_distance = 0.00052 if kind == 'chrome' else 0.00106

        if kind == 'fork':
            longitudinal = noise(
                combine(x*0.017, y*1.28, z*1.85),
                264.0, 2.0, 0.12)
            long_wear = noise(
                combine(x*0.045, y, z*1.15),
                71.0, 3.0, 0.16)
            hairlines = noise(
                combine(x*0.011, y*1.64, z*1.33),
                414.0, 2.0, 0.083)
            upright_lines = noise(
                combine(x, y*1.5, z*0.048),
                170.0, 2.4, 0.18)

            lateral = absolute(ay-0.309)
            side = mask(absolute(ny), 0.38, 0.88)
            back_face = mask(nx, 0.42, 0.91)
            front_face = mask(-nx, 0.28, 0.88)
            upper = mask(nz, 0.14, 0.86)

            blade = 1.0-mask(z, 0.790, 0.858)
            heel = (
                inside(x, -0.764, -0.602, 0.037) *
                inside(z, 0.739, 0.859, 0.025)
            )
            tip = 1.0-mask(x, -1.662, -1.382)

            horizontal_contact = blade*upper
            heel_contact = heel*clamp(upper+front_face*0.93)
            top_contact = upper*mask(z, 1.316, 1.365)

            rub = maximum(horizontal_contact, heel_contact)
            rub = maximum(rub, top_contact*0.91)
            rub = maximum(rub, tip*clamp(upper+front_face)*0.95)
            rub = clamp(rub*(0.91+long_wear*0.17))
            rub = rub*(1.0-side*0.81)

            upright_contact = (
                front_face*mask(z, 0.807, 0.979) *
                (0.13+upright_lines*0.22)
            )

            scale = mask(
                broad*0.40+middle*0.39+grain*0.21,
                0.31, 0.68)

            scale_color = mix(scale, (0.014, 0.016, 0.016),
                              (0.065, 0.067, 0.060))

            brown = clamp(side*0.91+back_face*0.87)
            brown = brown*(1.0-rub*0.94)
            forge_oxide = mix(middle,
                              (0.033, 0.020, 0.012),
                              (0.104, 0.052, 0.022))

            color = mix(brown, scale_color, forge_oxide)

            burnished = mix(longitudinal,
                            (0.244, 0.253, 0.249),
                            (0.513, 0.526, 0.492))
            burnished = mix(long_wear*0.24, burnished,
                            (0.353, 0.365, 0.350))

            color = mix(upright_contact, color,
                        (0.132, 0.138, 0.128))
            color = mix(rub, color, burnished)

            gouge = mask(longitudinal, 0.628, 0.715)
            gouge = gouge*mask(long_wear, 0.395, 0.566)

            hair = mask(hairlines, 0.648, 0.736)
            hair = hair*mask(middle, 0.340, 0.520)

            color = mix(rub*gouge*0.83, color, (0.081, 0.087, 0.083))
            color = mix(rub*hair*0.62, color, (0.561, 0.570, 0.535))

            rusty_edge = mask(lateral, 0.052, 0.062)
            rustfilm = clamp(
                (brown*0.56+rusty_edge*side*0.60) *
                mask(middle*0.58+grain*0.42, 0.397, 0.635))
            rustfilm = rustfilm*(1.0-rub*0.97)*(1.0-tip*0.48)

            color = mix(rustfilm, color, (0.130, 0.043, 0.012))

            metallic = clamp(
                0.61+rub*0.34+upright_contact*0.17-rustfilm*0.65)
            roughness = (
                0.478-rub*0.291+(grain-0.5)*0.074+
                gouge*rub*0.119+rustfilm*0.205)

            bump_height = (
                grain*0.16+fine*0.14+longitudinal*0.22-
                rub*gouge*0.53-rub*hair*0.18+
                rustfilm*0.19+upright_lines*upright_contact*0.14)

            bump_strength = 0.49
            bump_distance = 0.00091

        if kind == 'grease':
            vertical_noise = noise(
                combine(x, y, z*0.027), 203, 2.0, 0.18)
            vertical_run = noise(
                combine(x, y, z*0.061), 46, 3.5, 0.25)

            rail_region = (
                inside(x, -0.651, -0.422, 0.025) *
                inside(z, 0.856, 2.807, 0.06)
            )
            outer_track = band(ay, 0.312, 0.018, 0.020)
            inner_track = band(ay, 0.240, 0.014, 0.014)
            track_x = maximum(
                band(x, -0.507, 0.023, 0.022),
                band(x, -0.586, 0.016, 0.019))

            track = maximum(
                maximum(outer_track, inner_track) *
                mask(absolute(nx), 0.38, 0.90),
                track_x*sideface)
            track = clamp(track*rail_region*(0.66+vertical_run*0.58))

            polished = mix(vertical_noise,
                           (0.097, 0.102, 0.095),
                           (0.282, 0.296, 0.282))
            color = mix(track*0.86, color, polished)

            grease = mask(
                vertical_run*0.39+middle*0.38+grain*0.23,
                0.46, 0.65)
            lumps = mask(
                middle*0.39+grain*0.42+fine*0.19,
                0.568, 0.668)*mask(vertical_run, 0.42, 0.65)

            color = mix(grease*0.58, color, (0.009, 0.011, 0.008))
            color = mix(lumps*0.90, color, (0.006, 0.006, 0.004))

            roughness = 0.39-track*0.20-grease*0.12+lumps*0.11
            metallic = clamp(0.69+track*0.26-grease*0.40)
            bump_height = vertical_noise*0.16+grain*0.22+lumps*0.67
            bump_strength = 0.48
            bump_distance = 0.00145

        if kind == 'chain':
            u = ay-0.147
            pitch = 0.0275

            phase = fract((z-1.276)/pitch)
            stagger = fract((z-1.276)/(pitch*2.0))
            v = (phase-0.5)*pitch
            alternate = mask(stagger, 0.492, 0.508)

            plate_center = (alternate-0.5)*0.007
            plate_u = u-plate_center

            enddist = maximum(absolute(v)-0.0062, 0.0)
            profile = sqrt(plate_u*plate_u+enddist*enddist)
            plate = 1.0-mask(profile, 0.0094, 0.0110)
            plate_edge = band(profile, 0.0096, 0.00065, 0.0011)

            pin_v = (fract((z-1.276)/pitch+0.5)-0.5)*pitch
            pin_r = sqrt(u*u+pin_v*pin_v)
            pin = 1.0-mask(pin_r, 0.0036, 0.0046)
            pin_rim = band(pin_r, 0.0042, 0.0004, 0.0008)

            sideplates = mask(absolute(ny), 0.54, 0.92)
            side_seam = band(pin_v, 0.0, 0.0010, 0.0009)*sideplates

            dust = mask(
                broad*0.34+middle*0.45+grain*0.21,
                0.38, 0.66)

            chain_metal = mix(grain,
                              (0.041, 0.045, 0.041),
                              (0.130, 0.126, 0.102))
            color = mix(plate, (0.006, 0.008, 0.007), chain_metal)
            color = mix(plate_edge*0.80, color, (0.155, 0.146, 0.118))
            color = mix(pin, color, (0.193, 0.184, 0.150))
            color = mix(pin_rim*0.84, color, (0.021, 0.018, 0.013))
            color = mix(side_seam*0.94, color, (0.008, 0.008, 0.006))
            color = mix(dust*0.43, color, (0.086, 0.070, 0.044))

            metallic = 0.44+plate*0.30+pin*0.20
            roughness = 0.42+dust*0.17-pin*0.15
            bump_height = plate*0.50+plate_edge*0.13+pin*0.37
            bump_height = bump_height-pin_rim*0.20-side_seam*0.57
            bump_height = bump_height+fine*0.12
            bump_strength = 0.73
            bump_distance = 0.00235

    # ---------------------------------------------------------------------
    # Industrial tyres, brake dust, slime, cuts and fish scales
    # ---------------------------------------------------------------------

    elif kind in ('rubber', 'tread'):
        front = 1.0-mask(x, 0.18, 0.78)
        cx = REAR_AXLE-front*(REAR_AXLE-FRONT_AXLE)
        cz = 0.940+front*0.070
        radius = 0.290+front*0.070
        halfwidth = 0.112+front*0.007

        dx = x-cx
        dz = z-cz
        radial = sqrt(dx*dx+dz*dz)/radius
        axial = absolute(ay-TRACK)/halfwidth

        mud = mask(
            broad*0.37+middle*0.39+grain*0.24,
            0.46, 0.675)
        mud = mud*(0.77 if kind == 'rubber' else 0.59)

        soil = mix(grain, (0.029, 0.025, 0.017),
                   (0.114, 0.091, 0.059))
        color = mix(mud, color, soil)

        scales = noise(vecmul(space, (0.59, 1.33, 1.9)), 142, 2)
        flakes = mask(scales, 0.724, 0.793)*mask(middle, 0.44, 0.60)
        color = mix(flakes, color, (0.292, 0.346, 0.324))
        metallic = flakes*0.53

        wet = mask(broad, 0.33, 0.665)
        roughness = roughness-wet*0.225-flakes*0.13

        groove = (
            (1.0-mask(radial, 0.949, 0.986)) *
            mask(radial, 0.83, 0.933)
        )

        slime_noise = noise(
            combine(x*1.5, y*2.0, z*1.2), 47, 3.0, 0.38)
        slime = groove*mask(
            slime_noise*0.53+middle*0.47, 0.37, 0.65)
        slime = clamp(
            slime+mud*mask(z, 0.64, 0.72) *
            (1.0-mask(z, 0.77, 1.05))*0.39)

        color = mix(slime*0.83, color,
                    mix(grain, (0.052, 0.058, 0.048),
                        (0.190, 0.196, 0.167)))
        roughness = roughness-slime*0.18

        ribs = maximum(
            band(radial, 0.605, 0.0034, 0.0065),
            band(radial, 0.628, 0.0025, 0.0060))
        ribs = maximum(ribs, maximum(
            band(radial, 0.811, 0.0040, 0.0070),
            band(radial, 0.839, 0.0032, 0.0065)))

        ribs = ribs*mask(axial, 0.77, 0.96)
        color = mix(ribs*0.42, color, (0.052, 0.052, 0.044))

        brake_dust = (
            (1.0-mask(radial, 0.534, 0.753)) *
            mask(axial, 0.70, 0.96)
        )

        rim_rust = brake_dust*mask(
            runs*0.38+middle*0.40+grain*0.22, 0.44, 0.66)
        color = mix(brake_dust*0.65, color, (0.018, 0.015, 0.012))
        color = mix(rim_rust*0.65, color, (0.116, 0.043, 0.014))

        cuts_coord = combine((x+z*0.37)*0.19, y, z-x*0.43)
        cuts_noise = noise(cuts_coord, 164, 2.0, 0.65)
        cuts = (
            mask(cuts_noise, 0.695, 0.772) *
            mask(middle, 0.45, 0.63) *
            mask(radial, 0.68, 0.91)
        )

        color = mix(cuts*0.84, color, (0.005, 0.006, 0.005))

        bump_height = grain*0.43+fine*0.25+mud*0.28
        bump_height = bump_height+ribs*0.40-cuts*0.56+slime*0.19
        bump_distance = 0.00195
        bump_strength = 0.48

    # ---------------------------------------------------------------------
    # Upholstery with tapered seam failures and cracked vinyl
    # ---------------------------------------------------------------------

    elif kind in ('vinyl', 'seatback'):
        pebbles = noise(space, 520.0, 2.0)
        wrinkles = noise(
            combine(x*0.37, y*1.08, z*1.8),
            78.0, 3.0, 0.62)

        warp_a = noise(space, 24.0, 3.0, 0.49)
        warp_b = noise(space, 46.0, 2.5, 0.34)

        if kind == 'vinyl':
            crack_space = combine(
                x+(warp_a-0.5)*0.021,
                y*1.19+(warp_b-0.5)*0.014,
                z*0.47)
        else:
            crack_space = combine(
                y*1.14+(warp_a-0.5)*0.016,
                z+(warp_b-0.5)*0.019,
                x*0.51)

        network = cell_edge(crack_space, 39.0)
        network_fine = cell_edge(
            vector_op('ADD', crack_space, (1.73, 0.27, -2.18)),
            77.0)

        cracks_a = (
            (1.0-mask(network, 0.008, 0.034)) *
            mask(middle*0.57+grain*0.43, 0.360, 0.555)
        )
        cracks_b = (
            (1.0-mask(network_fine, 0.006, 0.028)) *
            mask(broad*0.36+middle*0.38+grain*0.26, 0.45, 0.61)
        )

        color = mix(pebbles*0.33, color, (0.034, 0.034, 0.030))

        if kind == 'vinyl':
            sit = spot(x, y, 0.571, -0.018, 0.236, 0.240, 0.46)*top
            sit = clamp(sit*(0.75+broad*0.41))

            center_wear = sit*clamp(0.76+middle*0.39)
            worn_grey = mix(broad,
                            (0.039, 0.041, 0.039),
                            (0.076, 0.077, 0.071))

            color = mix(center_wear*0.84, color, worn_grey)
            roughness = (
                0.46+center_wear*0.135+
                (pebbles-0.5)*0.16-
                mask(wrinkles, 0.53, 0.70)*0.055)

            crack_region = clamp(
                sit*1.06+
                spot(x, y, 0.366, -0.123, 0.143, 0.196, 0.48)*0.46)

            ax = absolute(x-0.580)-0.201
            by = absolute(y)-0.222
            outside = sqrt(
                maximum(ax, 0.0)*maximum(ax, 0.0) +
                maximum(by, 0.0)*maximum(by, 0.0))

            sdf = outside+minimum(maximum(ax, by), 0.0)-0.059

            piping = band(sdf, 0.0, 0.0015, 0.0025)*mask(
                z, 1.752, 1.779)
            seam = band(sdf, -0.008, 0.0007, 0.0014)*mask(
                z, 1.755, 1.780)

            lower_seam = band(z, 1.722, 0.0009, 0.0017)*(1.0-top)
            seam = maximum(seam, lower_seam)

            stitch_phase = fract((x+y*0.93+z*0.18)*103.0)
            stitch = seam*inside(stitch_phase, 0.18, 0.64, 0.035)

            # A seam split follows an irregular narrow path.
            # Its width collapses continuously to zero at both ends.
            def split(path, along, center, half_length, half_width,
                      region, irregularity, phase):
                t = (along-center)/half_length
                taper = clamp(1.0-t*t)
                envelope = taper*sqrt(taper)
                ends = 1.0-mask(absolute(t), 0.948, 1.0)

                wobble = (
                    (grain-0.5)*0.0036+
                    (fine-0.5)*0.0017+
                    sine(t*5.81+phase)*0.00078+
                    sine(t*14.27+phase)*0.00039
                )*taper

                q = path+wobble
                width = (
                    half_width*envelope*
                    (0.66+irregularity*0.56+fine*0.25)
                )

                sdf_split = absolute(q)-width

                hole = (
                    (1.0-mask(sdf_split, -0.00025, 0.00061)) *
                    ends*region
                )

                dark_border = (
                    band(sdf_split, -0.00023, 0.00062, 0.00084) *
                    ends*region
                )

                inner = (
                    (1.0-mask(
                        absolute(q)-width*0.53,
                        -0.00024, 0.00036)) *
                    mask(envelope, 0.125, 0.47) *
                    ends*region
                )

                curl = (
                    band(sdf_split, 0.00100, 0.00062, 0.00111) *
                    mask(taper, 0.04, 0.26)*region
                )
                curl = curl*(0.56+fine*0.74)

                fray = (
                    band(sdf_split, 0.00119, 0.00135, 0.00169) *
                    mask(fine*0.64+grain*0.36, 0.534, 0.668) *
                    ends*region
                )

                lip_shadow = (
                    band(q+width, 0.00032, 0.00079, 0.00116) *
                    ends*region
                )

                return hole, dark_border, inner, curl, fray, lip_shadow

            front_region = (
                mask(z, 1.756, 1.783) *
                (1.0-mask(x, 0.355, 0.391))
            )

            front_path = (
                x-0.329+
                (y+0.121)*0.022+
                (warp_a-0.5)*0.0030
            )

            front_split = split(
                front_path, y, -0.119, 0.064, 0.00405,
                front_region, middle, 0.72)

            side_region = (
                (1.0-mask(y, -0.304, -0.286)) *
                inside(z, 1.691, 1.762, 0.012)
            )

            side_path = (
                z-1.723-(x-0.478)*0.017+
                (warp_b-0.5)*0.0026
            )

            side_split = split(
                side_path, x, 0.485, 0.049, 0.00365,
                side_region, warp_a, 2.38)

            damage, border, foam_region, curl, fray, lip_shadow = [
                maximum(a, b)
                for a, b in zip(front_split, side_split)
            ]

        else:
            seat_front = 1.0-mask(
                x-(0.690+(z-1.794)*0.223), 0.019, 0.072)

            sit = spot(y, z, -0.025, 1.967, 0.245, 0.184, 0.52)
            sit = sit*seat_front

            color = mix(sit*0.37, color, (0.036, 0.037, 0.034))
            roughness = 0.468+sit*0.059+(pebbles-0.5)*0.13
            crack_region = sit*0.54

            piping = maximum(
                band(ay, 0.256, 0.0015, 0.0027) *
                inside(z, 1.806, 2.144, 0.018),
                band(z, 2.161, 0.0016, 0.0026) *
                inside(y, -0.242, 0.242, 0.014))
            piping = piping*seat_front

            seam = maximum(
                band(ay, 0.246, 0.0008, 0.0016),
                band(z, 2.151, 0.0008, 0.0016))*seat_front

            stitch = seam*inside(
                fract((y+z)*106.0), 0.18, 0.61, 0.045)

            damage = 0.0
            border = 0.0
            foam_region = 0.0
            curl = 0.0
            fray = 0.0
            lip_shadow = 0.0

        cracks = maximum(cracks_a, cracks_b*0.78)*crack_region

        crack_lip = (
            band(network, 0.037, 0.007, 0.009) *
            crack_region*mask(middle, 0.39, 0.58)
        )

        color = mix(cracks*0.89, color, (0.007, 0.008, 0.007))
        color = mix(crack_lip*0.31, color, (0.089, 0.085, 0.071))

        color = mix(piping*0.57, color, (0.043, 0.042, 0.036))
        color = mix(seam*0.91, color, (0.004, 0.005, 0.004))
        color = mix(stitch*0.54, color, (0.086, 0.081, 0.066))

        foam = mix(grain, (0.049, 0.045, 0.029),
                   (0.192, 0.182, 0.119))

        foam = mix(mask(fine, 0.53, 0.72)*0.57,
                   foam, (0.057, 0.052, 0.033))

        deep = foam_region*mask(middle*0.46+fine*0.54, 0.29, 0.53)

        color = mix(curl*0.84, color, (0.058, 0.056, 0.047))
        color = mix(fray*0.76, color, (0.129, 0.120, 0.091))
        color = mix(damage, color, (0.008, 0.008, 0.005))
        color = mix(deep, color, foam)
        color = mix(border*0.76, color, (0.009, 0.008, 0.005))
        color = mix(lip_shadow*0.69, color, (0.004, 0.004, 0.003))

        roughness = roughness+cracks*0.13+damage*0.30+curl*0.14

        bump_height = (
            pebbles*0.25+wrinkles*0.17-
            cracks*0.36+crack_lip*0.11+
            piping*0.39-seam*0.25+stitch*0.12+
            curl*0.52+fray*0.21-
            damage*0.91-border*0.24-
            lip_shadow*0.13+deep*fine*0.15
        )

        bump_distance = 0.00262
        bump_strength = 0.68

    # ---------------------------------------------------------------------
    # Scuffed aluminium cylinder and oxidised strap contact areas
    # ---------------------------------------------------------------------

    elif kind == 'tank':
        oxide = mask(
            broad*0.46+middle*0.34+grain*0.20,
            0.34, 0.64)
        aluminum = mix(broad, (0.196, 0.217, 0.209),
                       (0.416, 0.433, 0.399))

        color = mix(oxide*0.78, aluminum, (0.256, 0.269, 0.245))
        metallic = 0.74-oxide*0.36
        roughness = 0.35+oxide*0.25+(fine-0.5)*0.09

        strap_edge = maximum(
            band(ay, 0.215, 0.003, 0.012),
            band(ay, 0.260, 0.003, 0.013))

        circumferential = noise(
            combine(x*0.57, y*4.6, z*0.62),
            159.0, 2.6, 0.25)

        strap_scuff = strap_edge*mask(
            circumferential*0.67+grain*0.33, 0.38, 0.63)

        color = mix(strap_scuff*0.89, color, (0.464, 0.475, 0.440))
        metallic = metallic+strap_scuff*0.21
        roughness = roughness-strap_scuff*0.19

        grime = maximum(
            (1.0-mask(z, 1.786, 1.926))*mask(middle, 0.32, 0.69),
            mask(ay, 0.318, 0.414)*mask(
                middle*0.59+grain*0.41, 0.35, 0.67))
        color = mix(grime*0.80, color, (0.073, 0.061, 0.040))

        dent_a = spot(
            y, z, 0.091, 1.942, 0.055, 0.032, 0.56)*mask(
                x, 1.337, 1.404)
        dent_b = spot(
            y, z, -0.127, 1.991, 0.043, 0.024, 0.60)*mask(
                x, 1.318, 1.381)
        dent_c = spot(
            x, z, 1.294, 1.922, 0.052, 0.026, 0.62)*mask(
                y, 0.329, 0.381)

        dent = maximum(maximum(dent_a, dent_b), dent_c)
        color = mix(dent*0.24, color, (0.127, 0.134, 0.125))

        scrape = mask(scratches, 0.633, 0.727)*mask(
            middle, 0.42, 0.64)
        color = mix(scrape*0.68, color, (0.477, 0.485, 0.445))
        roughness = roughness-scrape*0.13

        bump_height = grain*0.12+fine*0.10+oxide*0.10
        bump_height = bump_height-dent*0.91-scrape*0.14
        bump_height = bump_height+strap_scuff*0.07
        bump_distance = 0.0065
        bump_strength = 0.48

    # ---------------------------------------------------------------------
    # Opaque, weathered lamp glass and scratched ribbed plastic
    # ---------------------------------------------------------------------

    elif kind in ('glass', 'amber', 'red'):
        cloudy = mask(middle*0.65+grain*0.35, 0.38, 0.69)
        color = mix(cloudy*0.34, color, tint(base, 0.48))
        roughness = roughness+cloudy*0.17
        bump_distance = 0.00042
        bump_strength = 0.28

        if kind == 'glass':
            color = mix(0.39+grain*0.18, color,
                        (0.279, 0.303, 0.270))

            fluting = sine(y*421.0)
            dirt = mask(middle*0.52+grain*0.48, 0.46, 0.67)

            color = mix(dirt*0.42, color, (0.077, 0.076, 0.061))
            color = mix((fluting+1.0)*0.055, color,
                        (0.457, 0.459, 0.401))

            roughness = 0.43+cloudy*0.19
            bump_height = bump_height*0.49+fluting*0.18

        if kind == 'red':
            u = ay-0.374
            v = z-1.601
            ribs = sine(v*905.0)*0.5+0.5
            rib_edge = mask(ribs, 0.73, 0.94)

            perimeter = maximum(
                mask(absolute(u), 0.025, 0.046),
                mask(absolute(v), 0.017, 0.033))

            lens = mix(broad, (0.111, 0.010, 0.007),
                       (0.267, 0.029, 0.018))
            color = mix(perimeter*0.69, lens, (0.031, 0.005, 0.004))
            color = mix(rib_edge*0.27, color, (0.364, 0.059, 0.036))

            abrasion = mask(scratches, 0.628, 0.731)
            color = mix(abrasion*0.50, color, (0.301, 0.136, 0.095))

            fracture_noise = (grain-0.5)*0.0045+(fine-0.5)*0.0015

            crack_a = band(v-u*0.63+fracture_noise,
                           0.003, 0.0004, 0.0009)
            crack_a = crack_a*inside(u, -0.038, 0.022, 0.003)

            crack_b = band(v+u*1.06+fracture_noise,
                           0.006, 0.0003, 0.0008)
            crack_b = crack_b*inside(u, -0.013, 0.018, 0.002)

            crack_c = band(v+u*0.25+fracture_noise,
                           -0.013, 0.00035, 0.00075)
            crack_c = crack_c*inside(u, -0.038, -0.009, 0.002)

            fracture = (
                maximum(maximum(crack_a, crack_b), crack_c) *
                (1.0-mask(y, -0.300, 0.0))
            )

            color = mix(fracture*0.94, color, (0.013, 0.003, 0.002))
            roughness = 0.35+cloudy*0.20+abrasion*0.12
            bump_height = ribs*0.43+fine*0.12-fracture*0.72
            bump_height = bump_height-abrasion*0.17
            bump_distance = 0.00105
            bump_strength = 0.55

        if kind == 'amber':
            lens_ribs = sine(z*1100.0)
            bump_height = fine*0.21+lens_ribs*0.24
            color = mix(cloudy*0.23, color, (0.269, 0.070, 0.012))

    # ---------------------------------------------------------------------
    # Pressed diamond floor plate with alternating raised lozenges
    # ---------------------------------------------------------------------

    elif kind == 'deck':
        px = x*1.0124+0.017
        py = y+0.009

        pitch = 0.0375
        ix = floor(px/pitch)
        iy = floor(py/pitch)

        fx = (fract(px/pitch)-0.5)*pitch
        fy = (fract(py/pitch)-0.5)*pitch

        alternate = mask(fract((ix+iy)*0.5), 0.20, 0.30)
        direction = alternate*2.0-1.0

        u = (fx+fy*direction)*0.70710678
        v = (fy-fx*direction)*0.70710678

        diamond = absolute(u)/0.0203+absolute(v)/0.00535

        footprint = (1.0-mask(diamond, 0.905, 1.046))*top
        crown = (1.0-mask(diamond, 0.420, 0.844))*top
        shoulder = band(diamond, 0.837, 0.065, 0.105)*top

        diamond_height = (
            (1.0-mask(diamond, 0.595, 1.025))*0.78+
            (1.0-mask(diamond, 0.075, 0.636))*0.22
        )*top

        worn_center = spot(
            x, y, 0.085, -0.006, 0.260, 0.258, 0.58)*top

        heel_wear = maximum(
            spot(x, y, 0.137, -0.177, 0.158, 0.098, 0.53),
            spot(x, y, 0.114, 0.148, 0.158, 0.097, 0.56)
        )*top

        wear = clamp(
            (worn_center*0.74+heel_wear*0.47) *
            (0.76+middle*0.42))

        floor_edges = maximum(
            mask(ay, 0.252, 0.411),
            maximum(1.0-mask(x, -0.179, -0.047),
                    mask(x, 0.204, 0.344)))

        dirt = mask(
            broad*0.37+middle*0.41+grain*0.22,
            0.343, 0.659)

        packed_mud = clamp(
            (0.11+floor_edges*0.78) *
            (0.37+dirt*0.85) *
            (1.0-crown*0.81))

        base_plate = mix(broad,
                         (0.022, 0.026, 0.025),
                         (0.071, 0.074, 0.065))
        color = mix(wear*0.47, base_plate, (0.151, 0.153, 0.138))

        raised_metal = mix(grain,
                           (0.116, 0.122, 0.113),
                           (0.221, 0.224, 0.206))
        raised_metal = mix(wear*0.91, raised_metal,
                           (0.354, 0.357, 0.328))

        color = mix(footprint*0.88, color, raised_metal)
        color = mix(crown*wear*0.47, color, (0.410, 0.417, 0.390))
        color = mix(shoulder*0.32, color, (0.061, 0.063, 0.056))

        mud_color = mix(middle,
                        (0.023, 0.021, 0.013),
                        (0.105, 0.080, 0.045))
        color = mix(packed_mud*0.91, color, mud_color)

        pedal_dirt = maximum(
            spot(x, y, 0.036, -0.182, 0.104, 0.074, 0.54),
            spot(x, y, 0.067, 0.156, 0.101, 0.072, 0.60))

        oil = pedal_dirt*(0.21+middle*0.46)*(1.0-crown*0.58)
        color = mix(oil, color, (0.015, 0.016, 0.011))

        metallic = clamp(
            0.59+footprint*0.19+wear*0.15-packed_mud*0.73-oil*0.25)

        roughness = (
            0.558-footprint*0.105-crown*wear*0.173+
            packed_mud*0.205-oil*0.24+(fine-0.5)*0.061)

        bump_height = (
            diamond_height*(1.0-wear*0.11)+
            grain*0.079+fine*0.052+
            packed_mud*0.16+oil*0.025)

        bump_distance = 0.00285
        bump_strength = 0.79

    bsdf = node('ShaderNodeBsdfPrincipled')
    out = node('ShaderNodeOutputMaterial')
    bump = node('ShaderNodeBump')

    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance

    connect(bump_height, bump.inputs['Height'])
    connect(color, bsdf.inputs['Base Color'])
    connect(clamp(metallic), bsdf.inputs['Metallic'])
    connect(clamp(roughness), bsdf.inputs['Roughness'])
    connect(bump.outputs['Normal'], bsdf.inputs['Normal'])

    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    dependencies = {}

    for link in nt.links:
        dependencies.setdefault(link.to_node.as_pointer(), []).append(
            link.from_node)

    levels = {}

    def depth_of(n):
        key = n.as_pointer()

        if key in levels:
            return levels[key]

        sources = dependencies.get(key, [])
        level = 0 if not sources else 1+max(depth_of(p) for p in sources)
        levels[key] = level
        return level

    last_level = depth_of(out)
    columns = {}

    for n in nt.nodes:
        col = levels.get(n.as_pointer(), 0)
        row = columns.get(col, 0)
        n.location = ((col-last_level)*225, -row*265)
        columns[col] = row+1

    materials.append(mat)
    return len(materials)-1


YELLOW = material('01 | Faded industrial yellow',
                  (0.493, 0.280, 0.055), 0.105, 0.565, 'paint', 1.0)
CAST = material('02 | Salt-worn counterweight enamel',
                (0.425, 0.223, 0.043), 0.12, 0.595, 'paint', 1.10)
TOUCH = material('03 | Replacement panel enamel',
                 (0.558, 0.322, 0.072), 0.11, 0.535, 'paint', 0.85)
BLACK = material('04 | Black machinery enamel',
                 (0.022, 0.027, 0.026), 0.29, 0.425, 'dark', 0.97)
MAST = material('05 | Greased machinery steel',
                (0.036, 0.043, 0.040), 0.76, 0.34, 'grease', 0.64)
STEEL = material('06 | Weathered fasteners',
                 (0.157, 0.149, 0.125), 0.83, 0.43, 'steel', 0.88)
FORK = material('07 | Load-polished forged steel',
                (0.075, 0.069, 0.058), 0.88, 0.41, 'fork', 0.69)
CHROME = material('08 | Hydraulic piston rods',
                  (0.398, 0.418, 0.401), 0.94, 0.235, 'chrome', 0.17)
TYRE = material('09 | Aged industrial tyre sidewalls',
                (0.018, 0.020, 0.018), 0.0, 0.76, 'rubber')
TREAD = material('10 | Dock slime and worn tread',
                 (0.023, 0.025, 0.022), 0.0, 0.68, 'tread')
RIM = material('11 | Brake-stained wheel enamel',
               (0.318, 0.292, 0.218), 0.35, 0.49, 'rim', 1.0)
VINYL = material('12 | Split seam and worn vinyl cushion',
                 (0.016, 0.016, 0.014), 0.0, 0.51, 'vinyl')
BACK = material('13 | Stitched vinyl backrest',
                (0.019, 0.019, 0.017), 0.0, 0.50, 'seatback')
GRIP = material('14 | Worn black grips',
                (0.018, 0.020, 0.018), 0.0, 0.59, 'plain')
TANK = material('15 | Oxidised aluminium LPG cylinder',
                (0.366, 0.386, 0.357), 0.53, 0.46, 'tank', 0.84)
GLASS = material('16 | Dull work lamp glass',
                 (0.278, 0.302, 0.276), 0.10, 0.43, 'glass')
AMBER = material('17 | Aged amber lens',
                 (0.560, 0.108, 0.009), 0.03, 0.32, 'amber')
RED = material('18 | Cracked ribbed rear lamp plastic',
               (0.226, 0.019, 0.011), 0.03, 0.35, 'red')
DECK = material('19 | Worn diamond floor plate',
                (0.068, 0.071, 0.059), 0.66, 0.53, 'deck')
VOID = material('20 | Machinery recesses',
                (0.007, 0.009, 0.008), 0.17, 0.68, 'plain')
CHAIN = material('21 | Dusty lubricated leaf chain',
                 (0.095, 0.101, 0.092), 0.85, 0.35, 'chain', 0.57)
GUARD = material('22 | Chipped grey-black guard enamel',
                 (0.041, 0.047, 0.043), 0.34, 0.49, 'guard')
RAIL = material('23 | Scraped outer mast channels',
                (0.039, 0.044, 0.042), 0.55, 0.43, 'rail')
GUIDE = material('24 | Inner channels and aged bearing grease',
                 (0.033, 0.038, 0.034), 0.65, 0.38, 'guide')
VENT = material('25 | Chipped folded cooling slats',
                (0.451, 0.255, 0.051), 0.12, 0.54, 'vent')
VENT_TOUCH = material('26 | Replacement folded cooling slats',
                      (0.507, 0.291, 0.067), 0.12, 0.54, 'vent_touch')
VENT_VOID = material('27 | Soot behind cooling slats',
                     (0.008, 0.009, 0.007), 0.16, 0.68, 'vent_recess')


# Preserve the original deterministic wheel wear sequence.
for _ in range(21*3):
    random.uniform(-7.0, 7.0)


# -------------------------------------------------------------------------
# Closed mesh construction and exact triangle accounting
# -------------------------------------------------------------------------

verts = []
faces = []
face_material = []
face_detail = []
face_wear = []
face_style = []
face_span = []
corner_margin = []

triangles = 0


def vertex(p):
    verts.append(tuple(world(p)))
    return len(verts)-1


def face(indices, mat, detail=1.0, wear=0.0, style=1,
         margins=None, span=0.2):
    global triangles

    indices = tuple(indices)

    faces.append(indices)
    face_material.append(mat)
    face_detail.append(float(detail))
    face_wear.append(float(wear))
    face_style.append(style)
    face_span.append(float(span))

    if margins is None:
        corner_margin.extend([(0.2, 0.2, 0.0)]*len(indices))
    else:
        corner_margin.extend(margins)

    triangles += len(indices)-2


def centroid(points):
    return sum(points, V((0, 0, 0)))/len(points)


def loft(rings, mat, d=1.0, bands=None, wear=0.0,
         band_wear=None, caps=None, smooth=1, margins=True,
         direction=None):
    rings = [[V(p) for p in ring] for ring in rings]
    n = len(rings[0])

    assert n >= 3
    assert len(rings) >= 2
    assert all(len(r) == n for r in rings)

    if bands is not None:
        assert len(bands) == len(rings)-1

    if band_wear is not None:
        assert len(band_wear) == len(rings)-1

    # direction: which way the rings run; a tyre's first ring bulges back, so turn() names it
    if direction is None:
        direction = centroid(rings[1])-centroid(rings[0])

    normal = V((0, 0, 0))
    origin = rings[0][0]

    for j in range(n):
        normal += (rings[0][j]-origin).cross(
            rings[0][(j+1) % n]-origin)

    if normal.dot(direction) < 0.0:
        rings = [list(reversed(r)) for r in rings]

    ids = [[vertex(p) for p in ring] for ring in rings]
    path = [[0.0]*n]

    for k in range(1, len(rings)):
        path.append([
            path[-1][j]+(rings[k][j]-rings[k-1][j]).length
            for j in range(n)
        ])

    cap_mats = caps if caps is not None else (mat, mat)

    face(list(reversed(ids[0])), cap_mats[0], d, wear*0.32, 0)

    for k in range(len(rings)-1):
        m = bands[k] if bands is not None else mat
        w = band_wear[k] if band_wear is not None else wear

        for j in range(n):
            l = (j+1) % n
            corners = ((k, j), (k, l), (k+1, l), (k+1, j))
            values = None
            span = 0.2

            if margins:
                span = (
                    (rings[k][l]-rings[k][j]).length+
                    (rings[k+1][l]-rings[k+1][j]).length
                )*0.25

                values = [
                    (
                        path[a][b],
                        path[-1][b]-path[a][b],
                        -span if b == j else span
                    )
                    for a, b in corners
                ]

            face([ids[a][b] for a, b in corners],
                 m, d, w, smooth, values, span)

    face(ids[-1], cap_mats[1], d, wear*0.32, 0)


def roundrect(w, h, radius, k=1):
    a, b = w*0.5, h*0.5
    r = min(radius, a*0.98, b*0.98)

    if r <= 0.00001:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]

    points = []

    corners = (
        (a-r, b-r, 0),
        (-a+r, b-r, PI/2),
        (-a+r, -b+r, PI),
        (a-r, -b+r, 3*PI/2)
    )

    for cx, cy, ang in corners:
        for i in range(k+1):
            t = ang+(PI*0.5)*i/k
            points.append((cx+r*cos(t), cy+r*sin(t)))

    return points


def section(poly, lo, hi, axis, mat, d=1.0, wear=0.25, smooth=1):
    def put(a, b, value):
        if axis == 0:
            return V((value, a, b))
        if axis == 1:
            return V((a, value, b))
        return V((a, b, value))

    loft([[put(a, b, value) for a, b in poly]
          for value in (lo, hi)],
         mat, d, wear=wear, smooth=smooth)


def pad(center, size, radius, mat, d=1.0, axis=2,
        k=1, bevel=0.0, wear=0.30):
    c = V(center)

    if axis == 0:
        u, v, normal = Y, Z, X
        w, h, depth = size[1], size[2], size[0]
    elif axis == 1:
        u, v, normal = X, Z, Y
        w, h, depth = size[0], size[2], size[1]
    else:
        u, v, normal = X, Y, Z
        w, h, depth = size

    bevel = min(bevel, depth*0.32, w*0.19, h*0.19)

    if bevel > 0.00001:
        layers = [
            (-depth/2, bevel),
            (-depth/2+bevel, 0),
            (depth/2-bevel, 0),
            (depth/2, bevel)
        ]

        bw = [min(1.0, wear+0.47), wear, min(1.0, wear+0.48)]
    else:
        layers = [(-depth/2, 0), (depth/2, 0)]
        bw = [wear]

    rings = []

    for offset, inset in layers:
        rr = max(0.0001, radius-inset) if radius > 0 else 0
        poly = roundrect(w-2*inset, h-2*inset, rr, k)

        rings.append([c+normal*offset+u*a+v*b for a, b in poly])

    loft(rings, mat, d, wear=wear, band_wear=bw)


def frame(axis, reference=None):
    axis = V(axis).normalized()

    if reference is None:
        reference = X if abs(axis.x) < 0.85 else Y

    u = V(reference)-axis*V(reference).dot(axis)

    if u.length_squared < 1e-10:
        u = axis.orthogonal()

    u.normalize()
    return u, axis.cross(u).normalized(), axis


def bar(a, b, width, depth, mat, d=1.0,
        cut=0.0, ref=None, wear=0.35):
    a, b = V(a), V(b)
    u, v, axis = frame(b-a, ref)
    poly = roundrect(width, depth, cut, 1)

    loft([[p+u*x+v*y for x, y in poly] for p in (a, b)],
         mat, d, wear=wear, smooth=1 if cut else 0)


def turn(origin, axis, profile, mat, n=10, d=1.0,
         bands=None, caps=None, wear=0.23, band_wear=None,
         phase=0.0, smooth=2):
    o = V(origin)
    u, v, axis = frame(axis)

    circle = [
        u*cos(phase+i*TAU/n)+v*sin(phase+i*TAU/n)
        for i in range(n)
    ]

    rings = [[o+axis*t+q*r for q in circle] for t, r in profile]

    loft(rings, mat, d, bands=bands, caps=caps, wear=wear,
         band_wear=band_wear, smooth=smooth, margins=False,
         direction=axis*(profile[-1][0]-profile[0][0]))


def rod(a, b, r, mat, n=8, d=1.0, wear=0.25, facet=False):
    a, b = V(a), V(b)

    turn(a, b-a, [(0, r), ((b-a).length, r)], mat, n, d,
         wear=wear, smooth=0 if facet else 2)


def bolt(p, direction, r=0.015, length=0.012, mat=STEEL, d=1.0):
    direction = V(direction).normalized()
    p = V(p)

    rod(p-direction*0.003, p+direction*length,
        r, mat, 6, d, 0.78, True)


def torus(c, normal, radius, tube, major, minor, mat, d=1.0):
    c = V(c)
    u, v, axis = frame(normal)
    rings = []

    for i in range(major):
        a = TAU*i/major
        radial = u*cos(a)+v*sin(a)

        rings.append([
            vertex(c+radial*(radius+tube*cos(TAU*j/minor))
                   +axis*(tube*sin(TAU*j/minor)))
            for j in range(minor)
        ])

    for i in range(major):
        ii = (i+1) % major

        for j in range(minor):
            jj = (j+1) % minor

            face((rings[i][j], rings[ii][j],
                  rings[ii][jj], rings[i][jj]),
                 mat, d, 0.23, 3)


def rounded_levels(levels, mat, k=2, d=1.0, wear=0.35,
                   bands=None, band_wear=None):
    rings = []

    for x, y, z, w, h, r in levels:
        rings.append([
            V((x+a, y+b, z))
            for a, b in roundrect(w, h, r, k)
        ])

    loft(rings, mat, d, bands=bands,
         wear=wear, band_wear=band_wear)


def hose(points, radius, mat, steps=6, d=1.0):
    points = [V(p) for p in points]
    rings = []
    previous = None

    for j, p in enumerate(points):
        if j == 0:
            tangent = (points[1]-p).normalized()
        elif j == len(points)-1:
            tangent = (p-points[j-1]).normalized()
        else:
            tangent = (
                (p-points[j-1]).normalized() +
                (points[j+1]-p).normalized()
            ).normalized()

        u, v, axis = frame(tangent, previous)
        previous = u

        rings.append([
            p+radius*(u*cos(TAU*i/steps)+v*sin(TAU*i/steps))
            for i in range(steps)
        ])

    loft(rings, mat, d, wear=0.22, smooth=2, margins=False)


# -------------------------------------------------------------------------
# Chassis and continuous ten-step pressed front mudguards
# -------------------------------------------------------------------------

pad((0.536, 0, 1.021), (1.946, 0.756, 0.258), 0.086,
    BLACK, 0.22, k=1, bevel=0.026, wear=0.66)

section([
    (-0.431, 1.006), (-0.366, 0.925), (0.942, 0.914),
    (1.269, 1.014), (1.318, 1.260), (1.153, 1.428),
    (0.383, 1.451), (-0.394, 1.488), (-0.438, 1.423)],
    -0.397, 0.397, 1, CAST, 0.45, 0.56)

for xx, zz, rr in (
        (FRONT_AXLE, 1.010, 0.120),
        (REAR_AXLE, 0.940, 0.088)):
    rod((xx, -0.484, zz), (xx, 0.484, zz),
        rr, MAST, 4, 0.22)

pad((-0.293, 0, 1.277), (0.291, 0.802, 0.413),
    0.054, BLACK, 0.40, axis=1, wear=0.50)


def mudguard(side):
    # A single continuous rolled section follows the complete arch.
    # The outer return and sheet underside share the same perimeter.
    rings = []

    def arch(t):
        s = sin(t)
        c = max(0.0, cos(t))

        xx = -0.1365+0.3005*s
        zz = 1.3475+0.2020*(c**0.76)-0.0055*s

        # The crown is gently flattened where the guard foot is mounted.
        zz += 0.0105*math.exp(-((xx+0.015)/0.112)**2)
        zz -= 0.0040*math.exp(-((xx+0.175)/0.122)**2)

        return V((xx, 0, zz))

    for i in range(11):
        t = -PI*0.5+PI*i/10.0
        center = arch(t)

        dt = 0.0002
        p0 = arch(max(-PI*0.5, t-dt))
        p1 = arch(min(PI*0.5, t+dt))
        tangent = (p1-p0).normalized()

        outward = V((-tangent.z, 0, tangent.x)).normalized()

        dent = 0.0
        edge_pull = 0.0

        if side < 0:
            dent = 0.0135*math.exp(-((center.x+0.146)/0.086)**2)
            edge_pull = 0.016*math.exp(-((center.x+0.148)/0.093)**2)
        else:
            dent = 0.0028*math.exp(-((center.x+0.276)/0.081)**2)

        profile = (
            (0.352, 0.000, 0.00),
            (0.552, 0.000, 0.72),
            (0.573, -0.004, 0.96),
            (0.583, -0.018, 1.00),
            (0.579, -0.047, 1.00),
            (0.562, -0.060, 0.96),
            (0.352, -0.033, 0.00)
        )

        ring = []

        for depth, offset, influence in profile:
            yy = side*(depth-edge_pull*influence)
            p = center+Y*yy+outward*offset
            p.z -= dent*influence
            ring.append(p)

        rings.append(ring)

    loft(rings, YELLOW, 1.0, wear=0.60,
         band_wear=[
             0.79, 0.68, 0.62, 0.58, 0.67,
             0.71, 0.63, 0.64, 0.73, 0.82],
         smooth=5)


for side in (-1, 1):
    mudguard(side)

    section([
        (0.119, 1.413), (0.161, 1.074), (0.200, 0.939),
        (0.268, 0.905), (0.845, 0.905), (0.870, 0.945),
        (0.883, 1.012), (0.906, 1.084), (0.947, 1.140),
        (0.997, 1.191), (1.069, 1.228), (1.146, 1.248),
        (1.257, 1.251), (1.319, 1.308), (1.310, 1.417)],
        min(side*0.366, side*0.518), max(side*0.366, side*0.518),
        1, CAST, 0.90, 0.72)

    section([
        (0.171, 1.095), (0.229, 0.981), (0.288, 0.955),
        (0.837, 0.955), (0.857, 0.981), (0.875, 1.039),
        (0.895, 1.098), (0.884, 1.139), (0.217, 1.146)],
        min(side*0.515, side*0.537), max(side*0.515, side*0.537),
        1, YELLOW, 0.90, 0.83)

    pad((0.520, side*0.522, 1.279), (0.695, 0.023, 0.243),
        0.034, VOID, 0.85, axis=1, k=2, wear=0.17)

    pad((0.519, side*0.535, 1.282), (0.667, 0.022, 0.219),
        0.025, YELLOW if side < 0 else TOUCH,
        1.0, axis=1, k=2, wear=0.48)

    pad((0.650, side*0.547, 1.276), (0.321, 0.008, 0.154),
        0.016, VENT_VOID, 1.0, axis=1, k=2, wear=0.09)

    for j in range(4):
        zz = 1.218+j*0.037

        # Folded steel with a crisp upper plane and a turned-down lip.
        lip = [
            (side*0.546, zz+0.0135),
            (side*0.567, zz+0.0055),
            (side*0.570, zz-0.0055),
            (side*0.546, zz+0.0015)
        ]

        section(lip, 0.496, 0.802, 0,
                VENT if side < 0 else VENT_TOUCH,
                1.0, 0.73, 0)

    pad((0.342, side*0.520, 1.102), (0.397, 0.145, 0.042),
        0.025, BLACK, 0.67, wear=0.86)

    pad((0.341, side*0.536, 1.127), (0.369, 0.125, 0.015),
        0.021, DECK, 0.65, wear=0.8)

    bolt((0.215, side*0.545, 1.359),
         Y*side, 0.0115, 0.009, STEEL, 0.95)

    bolt((0.820, side*0.545, 1.203),
         Y*side, 0.0115, 0.009, STEEL, 0.95)

section([
    (-0.407, 1.399), (-0.359, 1.508), (-0.179, 1.537),
    (0.296, 1.453), (0.466, 1.454), (0.463, 1.413),
    (0.245, 1.408), (-0.195, 1.477), (-0.353, 1.459)],
    -0.452, 0.452, 1, BLACK, 0.56, 0.51)

section([
    (-0.190, 1.519), (0.318, 1.439), (0.371, 1.439),
    (0.369, 1.462), (0.319, 1.464), (-0.190, 1.545)],
    -0.421, 0.421, 1, DECK, 0.72, 0.7)


# -------------------------------------------------------------------------
# Rounded cast counterweight, radiator grille and rear lamps
# -------------------------------------------------------------------------

rounded_levels([
    (1.302, 0, 0.987, 0.688, 0.648, 0.109),
    (1.305, 0, 1.045, 0.755, 0.766, 0.125),
    (1.300, 0, 1.242, 0.779, 0.800, 0.139),
    (1.277, 0, 1.317, 0.774, 0.832, 0.129)],
    CAST, k=2, d=0.65, wear=0.65,
    band_wear=[0.95, 0.54, 0.73])

rounded_levels([
    (1.229, 0, 1.241, 0.803, 0.835, 0.138),
    (1.234, 0, 1.300, 0.910, 0.972, 0.177),
    (1.244, 0, 1.416, 0.916, 1.007, 0.187),
    (1.238, 0, 1.635, 0.904, 0.987, 0.180),
    (1.232, 0, 1.713, 0.916, 0.948, 0.172),
    (1.226, 0, 1.765, 0.777, 0.892, 0.156)],
    CAST, k=3, d=1.0, wear=0.40,
    band_wear=[0.82, 0.66, 0.29, 0.51, 0.83])

pad((1.688, 0, 1.470), (0.031, 0.661, 0.305),
    0.052, BLACK, 1.0, axis=0, k=3, wear=0.57)

pad((1.705, 0, 1.470), (0.012, 0.604, 0.263),
    0.041, VOID, 0.85, axis=0, k=3, wear=0.12)

for j in range(6):
    zz = 1.367+0.041*j
    length = 0.277 if j in (0, 5) else 0.285

    section([
        (1.705, zz+0.011), (1.719, zz+0.006),
        (1.720, zz-0.005), (1.708, zz-0.010)],
        -length, length, 1, BLACK, 1.0, 0.82, 0)

for yy in (-0.197, 0.197):
    bar((1.712, yy, 1.345), (1.712, yy, 1.596),
        0.014, 0.018, MAST, 0.85, ref=X, wear=0.44)

pad((1.671, 0, 1.105), (0.076, 0.254, 0.144),
    0.027, BLACK, 0.55, axis=0, wear=0.65)

pad((1.707, 0, 1.115), (0.024, 0.167, 0.073),
    0.021, VOID, 0.45, axis=0, wear=0.12)

rod((1.711, 0, 1.036), (1.711, 0, 1.192),
    0.022, STEEL, 8, 0.53)

for side in (-1, 1):
    normal = V((0.934, 0.357*side, 0.023)).normalized()
    tangent = V((-0.357*side, 0.934, 0)).normalized()
    up = normal.cross(tangent).normalized()
    center = V((1.670, side*0.374, 1.601))
    rings = []

    for off, w, h, r in (
            (-0.039, 0.118, 0.098, 0.022),
            (0.014, 0.118, 0.098, 0.022),
            (0.022, 0.094, 0.073, 0.018),
            (0.032, 0.086, 0.066, 0.017)):

        rings.append([
            center+normal*off+tangent*u+up*v
            for u, v in roundrect(w, h, r, 2)
        ])

    loft(rings, BLACK, 0.90,
         bands=[BLACK, BLACK, RED],
         caps=(BLACK, RED),
         band_wear=[0.50, 0.67, 0.09])


# -------------------------------------------------------------------------
# Engine bonnet and folded cooling louvres
# -------------------------------------------------------------------------

pad((0.682, 0, 1.448), (0.874, 0.954, 0.085),
    0.079, BLACK, 0.66, k=1, wear=0.38)

rounded_levels([
    (0.685, 0, 1.472, 0.861, 0.925, 0.067),
    (0.688, 0, 1.510, 0.890, 0.960, 0.074),
    (0.705, 0, 1.599, 0.820, 0.944, 0.082),
    (0.722, 0, 1.638, 0.768, 0.889, 0.087)],
    YELLOW, k=2, d=1.0, wear=0.40,
    band_wear=[0.72, 0.38, 0.75])

for side in (-1, 1):
    pad((0.751, side*0.467, 1.536), (0.299, 0.024, 0.103),
        0.017, VENT_VOID, 1.0, axis=1, k=2, wear=0.42)

    for j in range(3):
        zz = 1.503+j*0.031

        section([
            (side*0.474, zz+0.011),
            (side*0.494, zz+0.004),
            (side*0.497, zz-0.006),
            (side*0.474, zz+0.001)],
            0.613, 0.887, 0, VENT, 1.0, 0.68, 0)

    rod((0.395, side*0.473, 1.574),
        (0.466, side*0.473, 1.574),
        0.018, STEEL, 6, 1.0)

    rod((0.883, side*0.468, 1.571),
        (0.947, side*0.468, 1.571),
        0.018, STEEL, 6, 1.0)


# -------------------------------------------------------------------------
# Two-stage mast, rolled channels, rollers and hydraulic lift
# -------------------------------------------------------------------------

def mast_channel(cx, cy, width, depth, wall, opening, z0, z1, mat):
    a, b = width*0.5, depth*0.5

    poly = [
        (-a, -b), (a, -b), (a, b), (a-wall, b),
        (a-wall, -b+wall), (-a+wall, -b+wall),
        (-a+wall, b), (-a, b)
    ]

    section([(cx+x, cy+opening*y) for x, y in poly],
            z0, z1, 2, mat, 1.0, 0.72, 0)


for side in (-1, 1):
    mast_channel(-0.505, side*0.312, 0.135, 0.105, 0.019,
                 -side, 0.789, 2.925, RAIL)

    mast_channel(-0.587, side*0.240, 0.101, 0.083, 0.016,
                 side, 0.814, 2.649, GUIDE)

    for zz in (1.103, 2.525):
        rod((-0.507, side*0.225, zz),
            (-0.507, side*0.350, zz),
            0.049, STEEL, 6, 0.87)

    pad((-0.448, side*0.364, 1.483), (0.150, 0.090, 0.188),
        0.032, BLACK, 1.0, axis=1, wear=0.69)

    rod((-0.471, side*0.326, 1.506),
        (-0.471, side*0.419, 1.506),
        0.039, STEEL, 8, 1.0)

    a = V((-0.027, side*0.388, 1.398))
    b = V((-0.475, side*0.388, 1.523))
    axis = (b-a).normalized()

    turn(a, axis,
         [(0, 0.038), (0.020, 0.047),
          (0.268, 0.047), (0.284, 0.042)],
         BLACK, 8, 1.0,
         bands=[STEEL, BLACK, STEEL], wear=0.45)

    rod(a+axis*0.268, b, 0.024, CHROME, 8, 1.0)

    rod((-0.035, side*0.345, 1.405),
        (-0.035, side*0.440, 1.405),
        0.032, MAST, 7, 0.88)

bar((-0.503, -0.361, 2.879), (-0.503, 0.361, 2.879),
    0.136, 0.102, GUARD, 0.38, 0.015, ref=X, wear=0.69)

bar((-0.497, -0.351, 0.870), (-0.497, 0.351, 0.870),
    0.125, 0.141, MAST, 0.43, 0.016, ref=X, wear=0.77)

bar((-0.581, -0.274, 2.614), (-0.581, 0.274, 2.614),
    0.099, 0.080, GUARD, 0.60, 0.012, ref=X, wear=0.62)

bar((-0.474, -0.309, 1.510), (-0.474, 0.309, 1.510),
    0.081, 0.067, MAST, 0.83, 0.009, ref=X, wear=0.67)

turn((-0.501, 0, 0.906), Z,
     [(0, 0.071), (0.040, 0.078),
      (0.861, 0.078), (0.897, 0.071)],
     BLACK, 10, 0.86,
     bands=[MAST, BLACK, STEEL], wear=0.50)

rod((-0.501, 0, 1.781), (-0.501, 0, 2.608),
    0.046, CHROME, 10, 0.91)

turn((-0.501, 0, 1.757), Z,
     [(0, 0.081), (0.048, 0.081)],
     STEEL, 9, 0.90, wear=0.63)

bar((-0.512, -0.190, 2.573), (-0.512, 0.190, 2.573),
    0.102, 0.070, MAST, 0.65, 0.012, ref=X)

for side in (-1, 1):
    yy = side*0.147

    rod((-0.547, yy-0.033, 2.569),
        (-0.547, yy+0.033, 2.569),
        0.074, STEEL, 10, 0.79)

    rod((-0.547, yy-0.044, 2.569),
        (-0.547, yy+0.044, 2.569),
        0.026, MAST, 7, 0.72)

    chain_poly = [(-0.627, 1.266), (-0.627, 2.569)]

    for i in range(1, 7):
        t = PI-i*PI/6
        chain_poly.append(
            (-0.547+0.080*cos(t), 2.569+0.080*sin(t)))

    chain_poly.extend([(-0.467, 1.519), (-0.481, 1.519)])

    for i in range(7):
        t = i*PI/6
        chain_poly.append(
            (-0.547+0.066*cos(t), 2.569+0.066*sin(t)))

    chain_poly.append((-0.613, 1.266))

    section(chain_poly, yy-0.015, yy+0.015,
            1, CHAIN, 1.0, 0.43, 0)

    bar((-0.497, yy, 1.489), (-0.438, yy, 1.558),
        0.048, 0.058, BLACK, 0.80, ref=Y)

    rod((-0.623, yy-0.026, 1.280),
        (-0.623, yy+0.026, 1.280),
        0.025, STEEL, 7, 0.89)


# -------------------------------------------------------------------------
# Carriage, weathered load backrest and forged forks
# -------------------------------------------------------------------------

for zz, hh in ((0.921, 0.124), (1.287, 0.152)):
    bar((-0.608, -0.456, zz), (-0.608, 0.456, zz),
        0.069, hh, GUARD, 1.0, 0.012, ref=X, wear=0.79)

for side in (-1, 1):
    bar((-0.615, side*0.391, 0.889),
        (-0.615, side*0.391, 1.368),
        0.068, 0.082, GUARD, 1.0, 0.011, ref=X, wear=0.70)

    bar((-0.633, side*0.450, 1.284),
        (-0.633, side*0.450, 1.946),
        0.044, 0.044, GUARD, 0.85, 0.006, ref=X, wear=0.64)

    for zz in (0.935, 1.275):
        rod((-0.583, side*0.204, zz),
            (-0.583, side*0.290, zz),
            0.046, STEEL, 8, 0.87)

bar((-0.633, -0.471, 1.941), (-0.633, 0.471, 1.941),
    0.048, 0.053, GUARD, 0.89, 0.007, ref=X, wear=0.75)

for yy in (-0.298, -0.149, 0, 0.149, 0.298):
    bar((-0.633, yy, 1.351), (-0.633, yy, 1.926),
        0.028, 0.024, GUARD, 0.83, ref=X, wear=0.59)


def fork(side):
    yy = side*0.309

    def cross(cx, cz, width, thickness, angle, corner):
        poly = roundrect(width, thickness, corner, 1)
        up = V((-sin(angle), 0, cos(angle)))

        return [
            V((cx, yy, cz))+Y*a+up*b
            for a, b in poly
        ]

    rings = [
        cross(-1.685, 0.732, 0.096, 0.020, 0, 0.005),
        cross(-1.640, 0.737, 0.121, 0.032, 0, 0.007),
        cross(-1.393, 0.744, 0.124, 0.045, 0, 0.007),
        cross(-0.734, 0.751, 0.126, 0.061, 0, 0.009),
        cross(-0.686, 0.759, 0.126, 0.065, 0.47, 0.008),
        cross(-0.656, 0.787, 0.126, 0.064, 1.05, 0.008),
        cross(-0.646, 0.822, 0.122, 0.058, PI/2, 0.008),
        cross(-0.646, 1.349, 0.118, 0.054, PI/2, 0.008),
        cross(-0.646, 1.373, 0.110, 0.046, PI/2, 0.007)
    ]

    loft(rings, FORK, 1.0, wear=0.64,
         band_wear=[1.0, 0.80, 0.66, 0.91, 0.93, 0.88, 0.54, 0.91],
         margins=False)

    section([
        (-0.656, 1.327), (-0.651, 1.381), (-0.566, 1.381),
        (-0.552, 1.360), (-0.556, 1.327), (-0.579, 1.327),
        (-0.588, 1.349), (-0.626, 1.349), (-0.629, 1.327)],
        yy-0.052, yy+0.052, 1, FORK, 1.0, 0.82, 0)

    section([
        (-0.651, 0.837), (-0.556, 0.837), (-0.546, 0.850),
        (-0.546, 0.881), (-0.574, 0.892), (-0.651, 0.886)],
        yy-0.048, yy+0.048, 1, FORK, 0.76, 0.80, 0)

    bolt((-0.593, yy, 1.378), Z, 0.015, 0.017, STEEL, 0.95)


fork(-1)
fork(1)


# -------------------------------------------------------------------------
# Tubular overhead guard, work lamps and amber beacon
# -------------------------------------------------------------------------

for side in (-1, 1):
    for xx, topx in ((-0.004, -0.015), (1.023, 1.033)):
        yy = side*0.486

        pad((xx, yy, 1.546 if xx < 0 else 1.622),
            (0.128, 0.116, 0.038), 0.017,
            GUARD, 0.91, wear=0.61)

        bar((xx, yy, 1.516 if xx < 0 else 1.604),
            (topx, side*0.492, 2.840),
            0.066, 0.062, GUARD, 1.0, 0.009, ref=X, wear=0.49)

    bar((-0.121, side*0.515, 2.848),
        (1.124, side*0.515, 2.848),
        0.078, 0.109, GUARD, 0.33, 0.013, ref=Y, wear=0.67)

for xx in (-0.090, 1.093):
    bar((xx, -0.542, 2.849), (xx, 0.542, 2.849),
        0.073, 0.104, GUARD, 0.33, 0.012, ref=X, wear=0.71)

for yy in (-0.352, -0.176, 0.0, 0.176, 0.352):
    bar((-0.083, yy, 2.861), (1.090, yy, 2.861),
        0.036, 0.059, GUARD, 0.28, ref=Y, wear=0.50)

for side in (-1, 1):
    yy = side*0.489

    for xx, sgn in ((-0.007, 1), (1.027, -1)):
        section([
            (xx-0.024*sgn, 2.815), (xx+0.164*sgn, 2.815),
            (xx+0.033*sgn, 2.658), (xx-0.024*sgn, 2.646)],
            yy-0.021, yy+0.021, 1, GUARD, 0.45, 0.47, 0)

for side in (-1, 1):
    yy = side*0.410

    bar((-0.060, yy, 2.825), (-0.062, yy, 2.712),
        0.040, 0.046, STEEL, 0.66, ref=Y)

    rings = []

    for xx, w, h, r in (
            (-0.018, 0.138, 0.104, 0.021),
            (-0.047, 0.171, 0.127, 0.026),
            (-0.137, 0.168, 0.125, 0.025),
            (-0.147, 0.142, 0.098, 0.020),
            (-0.155, 0.136, 0.092, 0.019)):

        rings.append([
            V((xx, yy+a, 2.722+b))
            for a, b in roundrect(w, h, r, 2)
        ])

    loft(rings, BLACK, 0.73,
         bands=[BLACK, BLACK, BLACK, GLASS],
         caps=(BLACK, GLASS),
         band_wear=[0.56, 0.42, 0.76, 0.08])

bar((0.869, -0.190, 2.879), (0.869, 0.190, 2.879),
    0.136, 0.023, GUARD, 0.30, ref=X)

turn((0.869, 0, 2.887), Z,
     [(0, 0.065), (0.019, 0.065), (0.033, 0.058),
      (0.108, 0.055), (0.135, 0.046), (0.145, 0.032)],
     BLACK, 10, 0.36,
     bands=[BLACK, STEEL, AMBER, AMBER, AMBER],
     caps=(BLACK, AMBER), wear=0.26)


# -------------------------------------------------------------------------
# Sagging vinyl cushion, backrest and driver controls
# -------------------------------------------------------------------------

for yy in (-0.188, 0.188):
    bar((0.353, yy, 1.642), (0.876, yy, 1.642),
        0.044, 0.051, MAST, 0.66, ref=Y)

pad((0.594, 0, 1.674), (0.595, 0.610, 0.068),
    0.074, BLACK, 0.89, k=1, wear=0.64)

seat_levels = [
    (0.591, 0.000, 1.685, 0.568, 0.596, 0.072),
    (0.586, 0.000, 1.714, 0.604, 0.638, 0.085),
    (0.580, 0.000, 1.766, 0.595, 0.633, 0.088),
    (0.576, 0.000, 1.794, 0.531, 0.565, 0.087),
    (0.581, -0.008, 1.783, 0.404, 0.430, 0.105),
    (0.592, -0.014, 1.760, 0.242, 0.267, 0.088)
]

seat_rings = []

for level, (cx, cy, zz, w, h, rr) in enumerate(seat_levels):
    ring = []

    for a, b in roundrect(w, h, rr, 3):
        zoff = 0.0

        if level in (3, 4):
            zoff = -0.0045*math.exp(
                -((a+0.084)**2/0.023+(b+0.168)**2/0.012))
            zoff += 0.0021*sin(a*14.0+b*9.0)

        ring.append(V((cx+a, cy+b, zz+zoff)))

    seat_rings.append(ring)

loft(seat_rings, VINYL, 1.0, wear=0.25, smooth=3)

for side in (-1, 1):
    bar((0.808, side*0.208, 1.651),
        (0.924, side*0.208, 2.120),
        0.046, 0.036, BLACK, 0.90, ref=Y)

back_rings = []

for zz, cx, w, h, r in (
        (1.757, 0.785, 0.144, 0.504, 0.050),
        (1.804, 0.787, 0.194, 0.574, 0.055),
        (2.108, 0.855, 0.191, 0.581, 0.054),
        (2.181, 0.866, 0.166, 0.557, 0.052),
        (2.209, 0.872, 0.123, 0.494, 0.045)):

    back_rings.append([
        V((cx+x, y, zz))
        for x, y in roundrect(w, h, r, 2)
    ])

loft(back_rings, BACK, 1.0, wear=0.34, smooth=3)

section([
    (0.829, 1.755), (0.869, 1.750), (0.968, 2.141),
    (0.952, 2.173), (0.920, 2.159)],
    -0.230, 0.230, 1, BLACK, 0.82, 0.54)

wheel_c = V((0.149, 0, 2.106))
wheel_axis = V((0.407, 0, 0.914)).normalized()
wu, wv, wa = frame(wheel_axis, Y)

column_base = V((-0.100, 0, 1.515))
column_top = wheel_c-wheel_axis*0.035
column_axis = (column_top-column_base).normalized()

turn(column_base, column_axis,
     [(0, 0.085), (0.047, 0.092),
      (0.168, 0.070), (0.207, 0.052)],
     BLACK, 8, 0.97, wear=0.47)

rod(column_base+column_axis*0.188,
    column_top, 0.034, MAST, 8, 1.0)

turn(wheel_c, wheel_axis,
     [(-0.061, 0.042), (-0.018, 0.053), (0.024, 0.039)],
     BLACK, 9, 1.0, wear=0.53)

torus(wheel_c, wheel_axis, 0.157, 0.015, 20, 5, GRIP, 1.0)

for i in range(3):
    ang = i*TAU/3+0.17
    direction = wu*cos(ang)+wv*sin(ang)

    bar(wheel_c+direction*0.032-wheel_axis*0.012,
        wheel_c+direction*0.154,
        0.024, 0.013, BLACK, 1.0,
        ref=wheel_axis.cross(direction))

spinner_direction = wu*cos(2.47)+wv*sin(2.47)
spinner_origin = wheel_c+spinner_direction*0.151

rod(spinner_origin-wheel_axis*0.006,
    spinner_origin+wheel_axis*0.041,
    0.010, STEEL, 6, 1.0)

turn(spinner_origin, wheel_axis,
     [(0.032, 0.013), (0.042, 0.023),
      (0.067, 0.024), (0.078, 0.014)],
     GRIP, 7, 1.0, wear=0.36)

pad((0.279, 0.368, 1.617), (0.242, 0.168, 0.257),
    0.031, BLACK, 1.0, axis=1, wear=0.53)

pad((0.273, 0.369, 1.750), (0.212, 0.145, 0.023),
    0.017, MAST, 1.0, wear=0.69)

for i in range(3):
    bx = 0.196+i*0.072
    p = V((bx, 0.364+0.006*i, 1.741))
    q = V((bx-0.045+0.014*i, 0.367, 1.943+0.039*i))

    rod(p, q, 0.009, STEEL, 6, 1.0)
    t = (q-p).normalized()

    turn(q, t,
         [(-0.019, 0.014), (0.006, 0.025), (0.036, 0.020)],
         GRIP, 7, 1.0, wear=0.34)

for i, yy in enumerate((-0.182, 0.156)):
    p = V((-0.035, yy, 1.501))
    q = V((0.052+i*0.024, yy, 1.599))

    bar(p, q, 0.028, 0.021, MAST, 0.85, ref=Y)

    bar(q+V((-0.041, 0, 0.011)),
        q+V((0.043, 0, -0.013)),
        0.097 if not i else 0.077, 0.020,
        DECK, 0.90, 0.004, ref=Y, wear=0.79)


# -------------------------------------------------------------------------
# Horizontal LPG cylinder, cradle, restraints, valve and exhaust
# -------------------------------------------------------------------------

tank_center = V((1.290, 0, 1.923))

for yy in (-0.236, 0.236):
    section([
        (1.117, 1.746), (1.455, 1.746), (1.449, 1.828),
        (1.398, 1.865), (1.348, 1.811), (1.224, 1.811),
        (1.173, 1.865), (1.122, 1.827)],
        yy-0.025, yy+0.025, 1, BLACK, 0.83, 0.61, 0)

tank_profile = [
    (-0.401, 0.039),
    (-0.395, 0.068),
    (-0.379, 0.104),
    (-0.354, 0.131),
    (-0.326, 0.147),
    (-0.296, 0.153),
    (-0.123, 0.153),
    (0.096, 0.153),
    (0.296, 0.153),
    (0.326, 0.147),
    (0.354, 0.131),
    (0.379, 0.104),
    (0.395, 0.068),
    (0.401, 0.039)
]

tank_rings = []
tank_segments = 16

for yy, rr in tank_profile:
    ring = []

    for i in range(tank_segments):
        ang = i*TAU/tank_segments
        xx = cos(ang)
        zz = -sin(ang)
        loss = 0.0

        if abs(yy-0.096) < 0.001:
            loss += (
                0.0085*math.exp(-((zz-0.16)/0.32)**2) *
                max(0, xx)
            )

        if abs(yy+0.123) < 0.001:
            loss += (
                0.0065*math.exp(-((zz-0.43)/0.28)**2) *
                max(0, xx)
            )

        rr_actual = rr-loss
        ring.append(
            tank_center+Y*yy+X*(xx*rr_actual)+Z*(zz*rr_actual))

    tank_rings.append(ring)

loft(tank_rings, TANK, 1.0, wear=0.30,
     band_wear=[
         0.59, 0.50, 0.42, 0.37, 0.32, 0.18, 0.15,
         0.17, 0.33, 0.38, 0.44, 0.51, 0.58],
     smooth=2, margins=False)

for yy in (-0.237, 0.237):
    turn(tank_center+Y*yy, Y,
         [(-0.018, 0.156), (0.018, 0.156)],
         BLACK, 16, 1.0, wear=0.67)

    section([
        (1.390, 1.795), (1.446, 1.795), (1.454, 1.820),
        (1.446, 1.866), (1.414, 1.872), (1.390, 1.844)],
        yy-0.029, yy+0.029, 1, STEEL, 1.0, 0.65)

    bolt((1.450, yy, 1.836), X, 0.013, 0.010, STEEL)

turn(tank_center, -Y,
     [(0.391, 0.048), (0.421, 0.048), (0.434, 0.032)],
     STEEL, 9, 1.0, wear=0.75)

rod((1.290, -0.430, 1.923), (1.290, -0.467, 1.923),
    0.021, MAST, 7, 1.0)

rod((1.290, -0.453, 1.918), (1.290, -0.453, 1.979),
    0.012, STEEL, 6, 1.0)

turn((1.290, -0.453, 1.972), Z,
     [(0, 0.029), (0.014, 0.029)],
     CAST, 8, 1.0, wear=0.76)

for xx in (1.224, 1.356):
    bar((xx, -0.354, 1.892), (xx, -0.470, 1.892),
        0.019, 0.072, TANK, 1.0, ref=X)

bar((1.215, -0.465, 1.892), (1.365, -0.465, 1.892),
    0.019, 0.070, TANK, 1.0, ref=Y)

hose([
    (1.287, -0.451, 1.922),
    (1.239, -0.467, 1.910),
    (1.181, -0.475, 1.870),
    (1.172, -0.464, 1.794),
    (1.180, -0.441, 1.725),
    (1.174, -0.405, 1.687)],
    0.012, GRIP, 6, 1.0)

turn((1.118, -0.402, 1.646), Z,
     [(0, 0.041), (0.095, 0.047), (0.121, 0.053),
      (0.442, 0.053), (0.464, 0.035), (0.584, 0.035)],
     MAST, 8, 0.95,
     bands=[BLACK, STEEL, MAST, STEEL, MAST], wear=0.69)

bar((1.037, -0.468, 2.021), (1.119, -0.402, 2.021),
    0.023, 0.037, STEEL, 0.95, ref=Z)

hose([
    (1.118, -0.402, 2.210),
    (1.124, -0.402, 2.233),
    (1.154, -0.402, 2.266),
    (1.207, -0.402, 2.281)],
    0.035, MAST, 8, 0.90)

rod((1.204, -0.402, 2.280), (1.210, -0.402, 2.282),
    0.026, VOID, 8, 0.80)


# -------------------------------------------------------------------------
# Wheel curvature and tread allocation
# -------------------------------------------------------------------------

HUB_SEGMENTS = 16


def wheel_cost(n, teeth, nuts, block_mode):
    body = 22*n-4
    hub = 6*HUB_SEGMENTS-4
    hardware = nuts*20
    blocks = teeth*(24+4*block_mode)
    return body+hub+hardware+blocks


def pair_cost(nf, nr, tf, tr, block_mode):
    return (
        2*wheel_cost(nf, tf, 6, block_mode) +
        2*wheel_cost(nr, tr, 5, block_mode)
    )


available = LIMIT-triangles

# Preserve the original wheel silhouettes, tread spacing and hub resolution.
NF, NR, TF, TR, BLOCK_MODE = 30, 26, 13, 11, 1
wheel_budget = pair_cost(NF, NR, TF, TR, BLOCK_MODE)

if wheel_budget > available:
    best = None

    for block_mode in (2, 1, 0):
        for nf in range(20, 39, 2):
            for nr in range(18, nf+1, 2):
                for tf in range(12, 22):
                    for tr in range(11, min(tf+1, 21)):
                        cost = pair_cost(nf, nr, tf, tr, block_mode)

                        if cost > available:
                            continue

                        score = (
                            4.1*math.log(nf)+3.7*math.log(nr) +
                            1.36*math.log(tf)+1.18*math.log(tr) +
                            (0.67 if block_mode == 1 else 0.0) +
                            (0.84 if block_mode == 2 else 0.0) -
                            0.043*abs(nf-nr-2) -
                            0.048*abs(tf-tr-2) -
                            0.00011*(available-cost)
                        )

                        if best is None or score > best[0]:
                            best = (
                                score, nf, nr, tf, tr,
                                block_mode, cost
                            )

    assert best is not None
    _, NF, NR, TF, TR, BLOCK_MODE, wheel_budget = best


# -------------------------------------------------------------------------
# Rounded tyre carcasses, recessed steel rims and worn tread blocks
# -------------------------------------------------------------------------

def build_wheel(cx, cy, cz, radius, halfwidth,
                side, front, n, teeth):
    center = V((cx, cy, cz))
    out = Y*side
    w, r = halfwidth, radius

    profile = [
        (-w*0.965, r*0.564),
        (-w*1.000, r*0.785),
        (-w*0.904, r*0.903),
        (-w*0.651, r*0.960),
        (w*0.651, r*0.960),
        (w*0.907, r*0.899),
        (w*1.025, r*0.726),
        (w*1.008, r*0.565),
        (w*1.061, r*0.493),
        (w*0.790, r*0.408),
        (w*0.838, r*0.194)
    ]

    bands = [
        TYRE, TYRE, TYRE, TREAD, TYRE,
        TYRE, TYRE, RIM, RIM, RIM
    ]

    turn(center, out, profile, TYRE, n, 1.0,
         bands=bands, caps=(MAST, RIM), wear=0.40,
         band_wear=[
             0.32, 0.42, 0.51, 0.64, 0.54,
             0.43, 0.34, 0.86, 0.74, 0.55],
         phase=PI/n, smooth=2)

    turn(center, out,
         [(w*0.813, r*0.222),
          (w*1.119, r*0.201),
          (w*1.257, r*0.145)],
         RIM, HUB_SEGMENTS, 1.0,
         bands=[RIM, STEEL], caps=(RIM, MAST), wear=0.68)

    nut_count = 6 if front else 5
    nut_phase = random.uniform(0.0, TAU/nut_count)

    for j in range(nut_count):
        a = nut_phase+j*TAU/nut_count
        pos = (
            center +
            X*(cos(a)*r*0.295) +
            Z*(sin(a)*r*0.295)
        )

        bolt(pos+out*(w*0.807), out,
             0.015, 0.023, STEEL, 1.0)

    pitch = TAU/teeth
    damaged_index = random.randrange(2, teeth-1)
    second_index = (damaged_index+random.randrange(3, 7)) % teeth

    def tread_point(a, yy, rr):
        return center+X*(sin(a)*rr)+Y*yy-Z*(cos(a)*rr)

    for row in (-1, 1):
        rounded = BLOCK_MODE == 2 or (
            BLOCK_MODE == 1 and row == side)

        for j in range(teeth):
            jitter = random.uniform(-0.019, 0.019)*pitch
            a0 = j*pitch+(0.47*pitch if row > 0 else 0.0)

            if j != 0 or row > 0:
                a0 += jitter

            fraction = random.uniform(0.555, 0.631)
            a1 = a0+pitch*fraction
            skew = pitch*(0.144+random.uniform(-0.021, 0.019))

            chipped = (
                (j == damaged_index and row == side) or
                (j == second_index and row != side and j != 0)
            )

            deficit = random.uniform(0.0003, 0.0022)
            crown = r if j == 0 and row < 0 else r-deficit
            shoulder_extent = random.uniform(0.754, 0.801)

            if chipped:
                shoulder_extent -= random.uniform(0.115, 0.206)

            y0 = row*w*0.018
            y1 = row*w*shoulder_extent
            shoulder = crown-random.uniform(0.006, 0.010)

            if chipped:
                shoulder -= random.uniform(0.004, 0.008)

            if rounded:
                block_rings = []

                for end in (0, 1):
                    aa = a0 if end == 0 else a1
                    end_loss = 0.0

                    if chipped and end == 1:
                        end_loss = random.uniform(0.004, 0.012)

                    outer_a = aa+skew

                    if chipped and end == 1:
                        outer_a -= pitch*0.14

                    knee_y = y1*0.79
                    top_radius = crown

                    if j != 0 or row > 0:
                        top_radius -= random.uniform(0.0, 0.0008)

                    block_rings.append([
                        tread_point(aa, y0, r*0.923),
                        tread_point(aa, y0, top_radius),
                        tread_point(aa+skew*0.75, knee_y,
                                    crown-0.0022-end_loss*0.33),
                        tread_point(outer_a, y1, shoulder-end_loss),
                        tread_point(outer_a, y1, r*0.890)
                    ])

                loft(block_rings, TREAD, 1.0, wear=0.65,
                     smooth=4, margins=False)

            else:
                outer_a1 = a1+skew-(pitch*0.14 if chipped else 0.0)

                inner = [
                    tread_point(a0, y0, r*0.923),
                    tread_point(a1, y0, r*0.923),
                    tread_point(outer_a1, y1, r*0.890),
                    tread_point(a0+skew, y1, r*0.890)
                ]

                outer = [
                    tread_point(a0, y0, crown),
                    tread_point(a1, y0, crown-0.0007),
                    tread_point(outer_a1, y1,
                                shoulder-(0.008 if chipped else 0.0)),
                    tread_point(a0+skew, y1, shoulder)
                ]

                loft([inner, outer], TREAD, 1.0, wear=0.65,
                     smooth=4, margins=False)


before_wheels = triangles

for side in (-1, 1):
    build_wheel(FRONT_AXLE, side*TRACK, 1.010, 0.360, 0.119,
                side, True, NF, TF)

    build_wheel(REAR_AXLE, side*TRACK, 0.940, 0.290, 0.112,
                side, False, NR, TR)

assert triangles-before_wheels == wheel_budget


# -------------------------------------------------------------------------
# Residual budget for exposed service hardware
# -------------------------------------------------------------------------

hardware = [
    (0.220, -0.545, 1.203, -1),
    (0.810, 0.545, 1.356, 1),
    (0.810, -0.545, 1.356, -1),
    (0.220, 0.545, 1.203, 1),
    (0.267, -0.535, 1.003, -1),
    (0.822, 0.535, 1.012, 1),
    (0.822, -0.535, 1.012, -1),
    (0.267, 0.535, 1.003, 1)
]

for xx, yy, zz, side in hardware:
    if triangles+20 <= LIMIT:
        bolt((xx, yy, zz), Y*side,
             0.012, 0.010, STEEL, 0.95)

for side in (-1, 1):
    for xx in (-0.004, 1.023):
        if triangles+20 <= LIMIT:
            zz = 1.565 if xx < 0 else 1.641

            bolt((xx+0.043, side*0.486, zz), Z,
                 0.011, 0.010, STEEL, 0.86)


# -------------------------------------------------------------------------
# Single static mesh, bake priorities and custom split normals
# -------------------------------------------------------------------------

assert triangles <= LIMIT
assert len(faces) == len(face_material)
assert len(faces) == len(face_detail)
assert len(faces) == len(face_wear)
assert len(faces) == len(face_style)
assert len(faces) == len(face_span)
assert len(corner_margin) == sum(len(p) for p in faces)

mesh = bpy.data.meshes.new('DockForklift')
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

mesh.attributes.new(name='detail', type='FLOAT', domain='FACE')
mesh.attributes.new(name='edge_wear', type='FLOAT', domain='FACE')
mesh.attributes.new(name='edge_span', type='FLOAT', domain='FACE')
mesh.attributes.new(name='edge_distance', type='FLOAT_VECTOR',
                    domain='CORNER')

detail_attr = mesh.attributes['detail']
wear_attr = mesh.attributes['edge_wear']
span_attr = mesh.attributes['edge_span']
distance_attr = mesh.attributes['edge_distance']

for i, p in enumerate(mesh.polygons):
    p.material_index = face_material[i]
    p.use_smooth = face_style[i] != 0

    factor = face_detail[i]

    if p.normal.z < -0.72:
        factor = min(factor, 0.23)
    elif p.center.z > 2.78:
        factor = min(factor, 0.30)
    elif p.center.z < 0.86 and p.normal.z < 0.08:
        factor = min(factor, 0.48)

    detail_attr.data[i].value = factor
    wear_attr.data[i].value = face_wear[i]
    span_attr.data[i].value = face_span[i]

for i, value in enumerate(corner_margin):
    distance_attr.data[i].vector = value

mesh.update()

edge_faces = {}

for p in mesh.polygons:
    for key in p.edge_keys:
        k = tuple(sorted(key))
        edge_faces.setdefault(k, []).append(p.index)


def smooth_threshold(a, b):
    if a == 5 and b == 5:
        return 0.30
    if a == 3 and b == 3:
        return 0.24
    if a == 4 and b == 4:
        return 0.64
    if a == 2 and b == 2:
        return 0.39
    return 0.49


for e in mesh.edges:
    key = tuple(sorted(e.vertices))
    linked = edge_faces.get(key, [])
    sharp = len(linked) != 2

    if len(linked) == 2:
        a, b = linked
        na = mesh.polygons[a].normal
        nb = mesh.polygons[b].normal
        sa, sb = face_style[a], face_style[b]

        sharp = (
            sa == 0 or sb == 0 or
            na.dot(nb) < smooth_threshold(sa, sb)
        )

    e.use_edge_sharp = sharp

incident = [[] for _ in mesh.vertices]
poly_normals = [p.normal.copy() for p in mesh.polygons]
poly_areas = [max(1e-12, p.area) for p in mesh.polygons]

for p in mesh.polygons:
    for vi in p.vertices:
        incident[vi].append(p.index)

loop_normals = [(0.0, 0.0, 1.0)]*len(mesh.loops)

for p in mesh.polygons:
    i = p.index
    n = poly_normals[i]
    style = face_style[i]

    for li in p.loop_indices:
        vi = mesh.loops[li].vertex_index

        if style == 0:
            loop_normals[li] = tuple(n)
            continue

        total = V((0, 0, 0))

        for j in incident[vi]:
            other = face_style[j]

            if other == 0:
                continue

            q = poly_normals[j]
            threshold = smooth_threshold(style, other)

            if n.dot(q) < threshold:
                continue

            if style == 1:
                weight = poly_areas[j]**0.74
            elif style == 2:
                weight = poly_areas[j]**0.12
            elif style == 4:
                weight = poly_areas[j]**0.34
            elif style == 5:
                weight = poly_areas[j]**0.16
            else:
                weight = 1.0

            total += q*weight

        if total.length_squared < 1e-12:
            total = n.copy()

        total.normalize()
        loop_normals[li] = tuple(total)

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == triangles
assert len(mesh.loop_triangles) <= LIMIT
assert all(len(linked) == 2 for linked in edge_faces.values())
assert min(v.co.z for v in mesh.vertices) >= DOCK-0.00001
assert abs(min(v.co.z for v in mesh.vertices)-DOCK) < 0.0001

obj = bpy.data.objects.new('DockForklift', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['texture_resolution'] = 2048
obj['triangle_count'] = len(mesh.loop_triangles)
obj['dock_elevation'] = DOCK
obj['texture_sets'] = 1

# From where she is looked at: low corner, high corner, how closely
EYES = [((-2.72, -6.8, 1.2), (2.72, -1.2, 2.7), 1), ((-7.72, -0.8, 1.2), (-2.12, 0.8, 2.7), 1), ((-2.72, 1.2, 1.2), (2.72, 6.8, 2.7), 1), ((2.12, -0.8, 1.2), (7.72, 0.8, 2.7), 1), ((-3.72, -2.8, 6.5), (3.72, 2.8, 8), 0.7)]
