import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(731942)

CY = -0.21
PI = math.pi
TAU = math.tau
LIMIT = 15000
UP = Vector((0, 0, 1))
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))

ST = [
    (-5.805, .071, .056, .040, 2.105, 1.145, -.160, .650),
    (-5.650, .278, .214, .116, 2.055, 1.082, -.300, .575),
    (-5.390, .528, .414, .252, 1.970, .994, -.480, .493),
    (-5.070, .780, .634, .424, 1.885, .902, -.640, .391),
    (-4.660, 1.025, .880, .653, 1.784, .791, -.777, .298),
    (-4.180, 1.242, 1.108, .879, 1.675, .690, -.885, .213),
    (-3.690, 1.407, 1.283, 1.081, 1.569, .606, -.960, .154),
    (-3.140, 1.528, 1.427, 1.250, 1.459, .532, -1.018, .096),
    (-2.620, 1.604, 1.509, 1.365, 1.373, .482, -1.052, .055),
    (-1.920, 1.668, 1.586, 1.472, 1.280, .443, -1.076, .020),
    (-1.570, 1.686, 1.608, 1.501, 1.244, .432, -1.083, .010),
    (-.730, 1.701, 1.635, 1.541, 1.178, .415, -1.087, .000),
    (.210, 1.700, 1.638, 1.546, 1.136, .409, -1.080, -.008),
    (.570, 1.695, 1.633, 1.543, 1.128, .410, -1.073, -.012),
    (1.350, 1.671, 1.613, 1.523, 1.115, .415, -1.046, -.025),
    (1.830, 1.647, 1.594, 1.499, 1.114, .419, -1.019, -.039),
    (2.160, 1.625, 1.574, 1.479, 1.115, .423, -.995, -.046),
    (2.990, 1.556, 1.510, 1.409, 1.127, .437, -.908, -.070),
    (3.450, 1.506, 1.463, 1.352, 1.140, .447, -.843, -.088),
    (3.780, 1.464, 1.423, 1.305, 1.153, .456, -.780, -.103),
    (4.480, 1.359, 1.321, 1.176, 1.188, .480, -.619, -.148),
    (4.790, 1.304, 1.265, 1.102, 1.207, .492, -.530, -.175),
    (5.190, 1.219, 1.179, .981, 1.237, .511, -.401, -.220),
    (5.570, 1.127, 1.083, .826, 1.270, .535, -.276, -.282),
    (5.892, 1.023, .978, .673, 1.302, .557, -.155, -.358)
]

FRAME_X = (
    -4.78, -4.05, -3.34, -2.55, -1.99, -1.40, -.65, .10,
    .78, 1.49, 2.37, 3.11, 3.97, 4.93, 5.55
)


def monotone_slopes(xs, ys):
    count = len(xs)
    h = [xs[i+1]-xs[i] for i in range(count-1)]
    delta = [(ys[i+1]-ys[i])/h[i] for i in range(count-1)]
    m = [0.0]*count
    for i in range(1, count-1):
        a, b = delta[i-1], delta[i]
        if a*b > 0:
            w1 = 2*h[i]+h[i-1]
            w2 = h[i]+2*h[i-1]
            m[i] = (w1+w2)/(w1/a+w2/b)

    def endpoint(h0, h1, d0, d1):
        value = ((2*h0+h1)*d0-h0*d1)/(h0+h1)
        if value*d0 <= 0:
            return 0.0
        if d0*d1 < 0 and abs(value) > 3*abs(d0):
            return 3*d0
        return value

    m[0] = endpoint(h[0], h[1], delta[0], delta[1])
    m[-1] = endpoint(h[-1], h[-2], delta[-1], delta[-2])
    return m


SX = [st[0] for st in ST]
SLOPES = [None]+[
    monotone_slopes(SX, [st[k] for st in ST])
    for k in range(1, 8)
]


def station(x):
    if x <= SX[0]:
        return ST[0]
    if x >= SX[-1]:
        return ST[-1]
    for i in range(len(ST)-1):
        if SX[i] <= x <= SX[i+1]:
            a, b = ST[i], ST[i+1]
            h = b[0]-a[0]
            t = (x-a[0])/h
            t2 = t*t
            t3 = t2*t
            values = [x]
            for k in range(1, 8):
                value = ((2*t3-3*t2+1)*a[k] +
                         (t3-2*t2+t)*h*SLOPES[k][i] +
                         (-2*t3+3*t2)*b[k] +
                         (t3-t2)*h*SLOPES[k][i+1])
                values.append(value)
            return tuple(values)
    return ST[-1]


def deck_z(x, y=0):
    st = station(x)
    inner = st[2]-min(.067, st[2]*.72)
    return st[5]-.001+.057*(1-min(1, abs(y)/max(.001, inner)))


def rail_at(x, s=1):
    st = station(x)
    return Vector((x, s*(st[1]-.035), st[4]))


def stem_rake(x):
    t = max(0, min(1, (-x-5.055)/.750))
    return .086*t*t*(2-t)


# The sheer used for planking is evaluated continuously at the actual
# object-space X coordinate, including the forward rake of the stem.
# A natural cubic spline supplies continuous first and second derivatives.

def natural_cubic(xs, ys):
    count = len(xs)
    h = [xs[i+1]-xs[i] for i in range(count-1)]
    alpha = [0.0]*count

    for i in range(1, count-1):
        alpha[i] = (3*(ys[i+1]-ys[i])/h[i] -
                    3*(ys[i]-ys[i-1])/h[i-1])

    diag = [1.0]*count
    upper = [0.0]*count
    rhs = [0.0]*count
    curvature = [0.0]*count

    for i in range(1, count-1):
        diag[i] = 2*(xs[i+1]-xs[i-1])-h[i-1]*upper[i-1]
        upper[i] = h[i]/diag[i]
        rhs[i] = (alpha[i]-h[i-1]*rhs[i-1])/diag[i]

    coefficients = [None]*(count-1)
    for i in range(count-2, -1, -1):
        curvature[i] = rhs[i]-upper[i]*curvature[i+1]
        b = ((ys[i+1]-ys[i])/h[i] -
             h[i]*(curvature[i+1]+2*curvature[i])/3)
        d = (curvature[i+1]-curvature[i])/(3*h[i])
        coefficients[i] = (
            xs[i], xs[i+1], ys[i],
            b*h[i], curvature[i]*h[i]*h[i], d*h[i]**3
        )
    return coefficients


SHEER_X = [st[0]-stem_rake(st[0]) for st in ST]
SHEER_Z = [st[4] for st in ST]

fore_slope = (SHEER_Z[1]-SHEER_Z[0])/(SHEER_X[1]-SHEER_X[0])
aft_slope = (SHEER_Z[-1]-SHEER_Z[-2])/(SHEER_X[-1]-SHEER_X[-2])

SHEER_X = [-6.03]+SHEER_X+[6.05]
SHEER_Z = [
    SHEER_Z[0]+fore_slope*(-6.03-SHEER_X[1])
]+SHEER_Z+[
    SHEER_Z[-1]+aft_slope*(6.05-SHEER_X[-2])
]

SHEER_SPLINE = natural_cubic(SHEER_X, SHEER_Z)
WATERLINE_Z = 0.0
PLANK_COUNT = 7.0


def smooth_sheer_height(x):
    if x <= SHEER_X[0]:
        return SHEER_Z[0]
    if x >= SHEER_X[-1]:
        return SHEER_Z[-1]
    for left, right, a, b, c, d in SHEER_SPLINE:
        if left <= x <= right:
            t = (x-left)/(right-left)
            return a+t*(b+t*(c+t*d))
    return SHEER_Z[-1]


def plank_course(x, z):
    sheer = smooth_sheer_height(x)
    return (z-WATERLINE_Z)/(sheer-WATERLINE_Z)


# ---------------------------------------------------------------------------
# Object-space finishes for the common 2048 bake
# ---------------------------------------------------------------------------

materials = []
material_index = {}


def finish(name, base, exposed, rough, metal=0.0, kind="paint"):
    m = bpy.data.materials.new("DockBoatC_"+name)
    m.use_nodes = True
    m.diffuse_color = (*base, 1.0)
    nt = m.node_tree
    nt.nodes.clear()

    def node(t):
        return nt.nodes.new(t)

    def assign(value, socket):
        if isinstance(value, (tuple, list)):
            if len(socket.default_value) == 4:
                socket.default_value = (*value[:3], 1.0)
            else:
                socket.default_value = value[:3]
        elif isinstance(value, (int, float)):
            socket.default_value = float(value)
        else:
            nt.links.new(value, socket)

    def op(operation, a, b=0.0, clamp=False):
        n = node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        assign(a, n.inputs[0])
        assign(b, n.inputs[1])
        return n.outputs[0]

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def divide(a, b):
        return op("DIVIDE", a, b)

    def absolute(a):
        return op("ABSOLUTE", a)

    def maximum(a, b):
        return op("MAXIMUM", a, b)

    def minimum(a, b):
        return op("MINIMUM", a, b)

    def saturate(a):
        return op("ADD", a, 0, True)

    def sq(a):
        return mul(a, a)

    def distance2(a, b):
        return op("SQRT", add(sq(a), sq(b)))

    def mix(a, b, f):
        n = node("ShaderNodeMixRGB")
        n.blend_type = "MIX"
        n.use_clamp = True
        assign(f, n.inputs[0])
        assign(a, n.inputs[1])
        assign(b, n.inputs[2])
        return n.outputs[0]

    def ramp(a, lo, hi, left=0.0, right=1.0):
        n = node("ShaderNodeMapRange")
        n.clamp = True
        assign(a, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = left
        n.inputs["To Max"].default_value = right
        return n.outputs["Result"]

    def band(a, center, inner, outer):
        return ramp(absolute(sub(a, center)), inner, outer, 1, 0)

    def scale(v, s):
        n = node("ShaderNodeVectorMath")
        n.operation = "MULTIPLY"
        assign(v, n.inputs[0])
        n.inputs[1].default_value = s
        return n.outputs[0]

    def combine(a, b, c):
        n = node("ShaderNodeCombineXYZ")
        assign(a, n.inputs[0])
        assign(b, n.inputs[1])
        assign(c, n.inputs[2])
        return n.outputs[0]

    def noise(v, frequency, detail=3.0, irregularity=.63, distortion=0.0):
        n = node("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        assign(v, n.inputs["Vector"])
        n.inputs["Scale"].default_value = frequency
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = irregularity
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def attr(key):
        n = node("ShaderNodeAttribute")
        n.attribute_type = "GEOMETRY"
        n.attribute_name = key
        return n.outputs["Fac"]

    def ellipse(px, py, cx, cy, rx, ry):
        return distance2(mul(sub(px, cx), 1/rx),
                         mul(sub(py, cy), 1/ry))

    def spline_height(px, spline):
        # Accumulate clamped cubic interval increments. The resulting
        # function is independent of the mesh's triangle interpolation.
        result = spline[0][2]
        for left, right, a, b, c, d in spline:
            t = ramp(px, left, right)
            increment = mul(t, add(b, mul(t, add(c, mul(t, d)))))
            result = add(result, increment)
        return result

    output = node("ShaderNodeOutputMaterial")
    bs = node("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], output.inputs["Surface"])

    tex = node("ShaderNodeTexCoord")
    p = tex.outputs["Object"]
    separate = node("ShaderNodeSeparateXYZ")
    assign(p, separate.inputs[0])
    x, y, z = separate.outputs[0], separate.outputs[1], separate.outputs[2]
    ly = sub(y, CY)
    ay = absolute(ly)

    chafe = attr("chafe")
    grime = attr("grime")
    u = attr("local_u")
    v = attr("local_v")
    variation = attr("variation")

    broad = noise(p, .83, 4.1, .67, .31)
    patch = noise(p, 3.75, 4, .69, .24)
    flake = noise(p, 22.6, 3.8, .67, .31)
    grit = noise(p, 127, 2.8, .65)
    saltgrain = noise(p, 212, 2, .58)
    runoff = noise(scale(p, (19, 19, .91)), 1.48, 3.5, .64, .17)
    streak = noise(scale(p, (47, 47, 1.6)), 1, 2.9, .63)

    weather = add(mul(broad, .36), add(mul(patch, .36), mul(flake, .28)))
    wear = ramp(add(weather, mul(chafe, .158)), .593, .708)
    wear = mul(wear, ramp(grit, .23, .76, .48, 1))

    light = tuple(min(.72, c*1.105+.018) for c in base)
    dark = tuple(c*.70 for c in base)
    surface = mix(dark, light, ramp(weather, .265, .742, .19, .91))
    surface = mix(surface, base, .31)

    height = add(mul(flake, .48), mul(grit, .52))
    strength = .25
    bump_distance = .0013
    roughness = add(rough, mul(sub(flake, .5), .23))
    metallic = metal
    wet = ramp(add(mul(patch, .66), mul(broad, .34)), .46, .69)
    salt = mul(ramp(saltgrain, .594, .805),
               ramp(patch, .27, .72, .035, .19))

    wood_types = {"hull", "deck", "cabin", "wood", "rail",
                  "frame", "oak", "roof", "hatch"}

    if kind in wood_types:
        if kind in {"deck", "hatch", "roof"}:
            grain_vector = scale(p, (.76, 36, 12))
        elif kind == "cabin":
            grain_vector = scale(p, (17, 17, .91))
        elif kind == "frame":
            grain_vector = combine(mul(u, 8.2), mul(v, 30),
                                   mul(variation, 13))
        else:
            grain_vector = scale(p, (.81, 13, 36))

        grain = noise(grain_vector, 2.45, 4.2, .68, .61)
        barewood = mix((.104, .092, .071), exposed, ramp(grain, .19, .79))
        barewood = mix(barewood, (.267, .261, .232),
                       ramp(broad, .36, .73, .06, .54))
        height = add(mul(height, .65), mul(grain, .35))

        if kind == "hull":
            # Every seam is a level set of one normalized vertical
            # coordinate. At a given X both sides share the same value.
            # The horizontal waterline and continuously curved sheer
            # bound exactly seven courses over the complete hull length.
            sheer = spline_height(x, SHEER_SPLINE)
            waterline = WATERLINE_Z
            span = maximum(sub(sheer, waterline), .001)
            course = divide(sub(z, waterline), span)
            phase = mul(course, PLANK_COUNT)

            row = op("FLOOR", phase)
            joint_row = op("FLOOR", add(phase, .5))
            frac = op("FRACT", phase)
            edge_dist = minimum(frac, sub(1, frac))

            # Keep the apparent paint ridge and caulking widths in metres.
            # Noise modifies the amount of paint covering the seam without
            # displacing its centreline.
            plank_height = divide(span, PLANK_COUNT)
            joint_distance = mul(edge_dist, plank_height)

            soft_joint = ramp(joint_distance, .001395, .013485, 1, 0)
            joint_core = ramp(joint_distance, .000124, .004960, 1, 0)
            ridge = band(joint_distance, .009145, .000930, .008370)

            row_seed = noise(combine(mul(row, 3.19), 4.71, 1.31),
                             1, 1, .48)
            plank_field = noise(combine(mul(x, .94), mul(row, 4.63),
                                        mul(ly, .77)), 1, 2, .53)
            joint_field = noise(combine(mul(x, .76), mul(joint_row, 3.71),
                                        mul(ly, .89)), 1, 1.8, .54)

            open_run = ramp(joint_field, .552, .645)
            open_joint = mul(joint_core, open_run)
            refilled = mul(soft_joint, ramp(joint_field, .32, .43, 1, 0))
            refilled = mul(refilled, ramp(grain, .24, .71, .3, .95))

            butt_phase = op("FRACT", add(mul(x, .304), mul(row_seed, 7.27)))
            butt_dist = minimum(butt_phase, sub(1, butt_phase))
            butt = ramp(butt_dist, .00015, .0018, 1, 0)
            butt = mul(butt, ramp(edge_dist, .012, .065))
            butt = mul(butt, ramp(plank_field, .25, .64, .27, .82))

            bow_field = mul(ramp(x, -5.32, -4.85),
                            ramp(x, -4.10, -3.74, 1, 0))
            bow_field = mul(bow_field, ramp(z, .67, 1.02))
            stern_field = mul(ramp(x, 5.60, 5.85),
                              ramp(ay, .57, .89, 1, 0))
            stern_field = mul(stern_field, ramp(z, .36, .58))
            protected = maximum(bow_field, stern_field)
            visible = sub(1, mul(protected, .96))

            surface = mix(surface, (.690, .664, .604),
                          mul(ramp(plank_field, .33, .73), .15))

            for color, mask, amount in (
                ((.285, .267, .224), soft_joint, .34),
                ((.122, .103, .078), joint_core, .22),
                ((.045, .033, .024), open_joint, .73),
                ((.695, .673, .613), refilled, .62),
                ((.096, .077, .055), butt, .50)
            ):
                surface = mix(surface, color, mul(mul(mask, visible), amount))

            below = sub(1, frac)
            weep = mul(ramp(below, .012, .34, 1, 0),
                       ramp(below, .002, .025))
            weep = mul(weep, mul(open_run, ramp(runoff, .30, .72)))
            weep_color = mix((.36, .20, .09), (.62, .52, .38),
                             ramp(below, .012, .34))
            surface = mix(surface, weep_color,
                          mul(mul(weep, visible), .41))

            crown = op("SINE", mul(frac, PI))
            for mask, amount in (
                (crown, .30), (sub(row_seed, .5), .15),
                (ridge, .20), (soft_joint, -.67),
                (open_joint, -.72), (butt, -.31)
            ):
                height = add(height, mul(mul(mask, visible), amount))

            frame_distance = 20.0
            for px in FRAME_X:
                frame_distance = minimum(frame_distance, absolute(sub(x, px)))
            plug_x = add(frame_distance, mul(sub(plank_field, .5), .009))
            plug_y = mul(minimum(absolute(sub(frac, .255)),
                                 absolute(sub(frac, .745))), plank_height)
            plug_radius = distance2(plug_x, plug_y)
            plug = band(plug_radius, .0107, .0011, .0046)
            plug = mul(plug, mul(visible, ramp(grain, .19, .78, .35, 1)))
            plug = mul(plug, ramp(z, .09, .31))
            surface = mix(surface, (.379, .350, .295), mul(plug, .27))
            height = sub(height, mul(plug, .125))

            long_grain = noise(scale(p, (1.86, 6.4, 67)), 1, 4.4, .67, .37)
            torn = add(mul(long_grain, .66), mul(flake, .34))

            # Preserve the old chipped courses in the new fair coordinates.
            seam_select = maximum(
                band(mul(sub(phase, 3.0), plank_height), 0, .009, .048),
                maximum(
                    band(mul(sub(phase, 5.0), plank_height), 0, .008, .042),
                    band(mul(sub(phase, 7.0), plank_height), 0, .008, .038)
                ))
            bow_damage = mul(seam_select,
                             mul(ramp(x, -5.78, -5.40),
                                 ramp(x, -3.20, -2.61, 1, 0)))

            scupper_damage = 0.0
            for left, right, pz in (
                (-1.920, -1.570, .463), (.210, .570, .440),
                (1.830, 2.160, .451), (3.450, 3.780, .480),
                (4.480, 4.790, .512)
            ):
                horizontal = mul(ramp(x, left-.105, left+.025),
                                 ramp(x, right-.018, right+.125, 1, 0))
                vertical = band(z, pz-.023, .018, .094)
                scupper_damage = maximum(scupper_damage,
                                         mul(horizontal, vertical))

            seam_damage = maximum(bow_damage, scupper_damage)
            chips = ramp(add(torn, mul(seam_damage, .25)), .660, .758)
            chips = mul(chips, mul(seam_damage, visible))
            greywood = mix((.125, .119, .101), (.360, .344, .298),
                           ramp(long_grain, .24, .73))
            surface = mix(surface, greywood, mul(chips, .94))
            height = sub(height, mul(chips, .56))

            # Thin yellow-brown oxidation. Retain each original source,
            # reach, lateral drift, breakup and mask strength.
            drift = add(mul(sub(runoff, .5), .034),
                        mul(sub(broad, .5), .021))
            stain_mask = 0.0
            source_weight = 0.0

            for px, width, top, reach in (
                (-5.77, .077, 2.03, 1.59), (-5.69, .039, 1.81, 1.16),
                (-5.26, .043, 1.89, .50), (-4.80, .060, 1.78, .62),
                (-4.19, .035, 1.65, .42), (-3.89, .068, 1.53, .60),
                (-2.79, .046, 1.41, .73), (-1.907, .039, .484, .324),
                (-1.579, .025, .476, .191), (.219, .033, .450, .242),
                (.553, .047, .455, .360), (1.25, .065, 1.15, .82),
                (1.841, .035, .466, .276), (2.147, .025, .469, .174),
                (2.55, .037, 1.11, .65), (3.464, .043, .493, .378),
                (3.769, .026, .502, .274), (4.28, .043, 1.16, .51),
                (4.492, .035, .524, .283), (4.777, .048, .534, .410),
                (5, .040, 1.22, .57), (5.09, .054, 1.22, .59)
            ):
                dx = absolute(sub(add(x, drift), px))
                lateral = ramp(dx, width*.09, width, 1, 0)
                vertical = ramp(z, top-reach, top-.042)
                cutoff = ramp(z, top-.020, top+.038, 1, 0)
                stain = mul(mul(lateral, vertical), cutoff)
                stain_mask = maximum(stain_mask, stain)
                source_weight = maximum(
                    source_weight, mul(stain, vertical))

            concentration = saturate(
                divide(source_weight, maximum(stain_mask, .00001)))
            rust_color = mix((.62, .52, .38), (.36, .20, .09),
                             concentration)

            stain_mask = mul(stain_mask, ramp(streak, .26, .74, .34, 1))
            stain_mask = mul(stain_mask, ramp(patch, .19, .76, .61, 1))
            stain_mask = mul(stain_mask, visible)
            surface = mix(surface, rust_color, mul(stain_mask, .79))
            surface = mix(surface, (.123, .100, .066),
                          mul(mul(grime, ramp(runoff, .44, .76)), .32))

            stem = ramp(x, -5.82, -5.52, 1, 0)
            corner = mul(ramp(x, 5.50, 5.92), ramp(ay, .69, .975))
            damage = maximum(chafe, maximum(stem, corner))
            damage = maximum(damage, mul(grime, .87))
            broken = ramp(add(add(mul(flake, .52), mul(long_grain, .48)),
                              mul(damage, .23)), .727, .811)
            broken = mul(broken, visible)
            surface = mix(surface, greywood, mul(broken, .91))
            height = sub(height, mul(broken, .42))

            rubs = 0.0
            for px, pz, wx, wz in (
                (-3.96, 1.08, .39, .38), (-1.82, .57, .29, .34),
                (.56, .54, .32, .30), (2.95, .46, .28, .28),
                (4.49, .92, .43, .42)
            ):
                rubs = maximum(rubs, ramp(ellipse(x, z, px, pz, wx, wz),
                                           .18, 1.36, 1, 0))
            rubs = mul(rubs, ramp(ly, .85, 1.20))
            rubs = mul(rubs, ramp(grain, .27, .73, .18, .90))
            surface = mix(surface, (.056, .060, .052), mul(rubs, .72))

            scrape_noise = noise(scale(p, (.69, 4.1, 82)), 1.4, 3.8, .63, .21)
            dockzone = maximum(band(z, .707, .055, .234),
                               band(z, .916, .027, .166))
            dockzone = mul(dockzone, mul(ramp(x, -3.94, -2.86),
                                         ramp(x, 4.72, 5.36, 1, 0)))
            scrape = mul(ramp(scrape_noise, .596, .717),
                         mul(dockzone, visible))
            surface = mix(surface, (.190, .181, .158), mul(scrape, .69))
            height = sub(height, mul(scrape, .30))

            fish = mul(ramp(x, 3.91, 4.35), ramp(x, 5.71, 5.94, 1, .18))
            fish = mul(fish, ramp(z, .19, 1.12))
            fish = mul(fish, ramp(runoff, .49, .73))
            surface = mix(surface, (.161, .084, .046),
                          mul(mul(fish, visible), .32))

            water = add(z, mul(sub(broad, .5), .009))
            water = add(water, mul(sub(flake, .5), .0035))
            bottom = mix((.064, .013, .010), (.192, .034, .022),
                         ramp(weather, .24, .73))
            bottom = mix(bottom, (.109, .053, .037),
                         mul(ramp(patch, .55, .714), .58))
            bottom = mix(bottom, (.051, .035, .024),
                         mul(ramp(grit, .56, .78), .29))
            surface = mix(bottom, surface, ramp(water, -.049, -.044))

            boot = mul(ramp(water, -.058, -.054),
                       ramp(water, .063, .067, 1, 0))
            bootcolor = mix((.008, .012, .012), (.040, .047, .042),
                            ramp(patch, .26, .75))
            surface = mix(surface, bootcolor, boot)

            ragged = add(water, add(mul(sub(patch, .5), .125),
                                    mul(sub(flake, .5), .054)))
            weed = mul(ramp(ragged, -.188, -.075),
                       ramp(water, -.056, -.039, 1, 0))
            weed = mul(weed, ramp(grit, .25, .69, .26, 1))
            weedcolor = mix((.022, .036, .012), (.133, .147, .036),
                            ramp(flake, .22, .76))
            surface = mix(surface, weedcolor, weed)
            film = mul(ramp(water, .062, .073),
                       ramp(ragged, .078, .252, 1, 0))
            surface = mix(surface, (.193, .184, .109),
                          mul(film, ramp(patch, .19, .78, .22, .61)))
            height = add(height, mul(weed, .36))
            roughness = sub(roughness, mul(weed, .18))
            strength = .43
            bump_distance = .0032

        elif kind == "rail":
            arris = attr("guard_edge")
            guard_id = attr("guard_id")
            cap = ramp(guard_id, .45, .85)
            rubbing = sub(1, cap)
            positive_side = ramp(ly, -.10, .10)
            negative_side = sub(1, positive_side)

            enamel = add(mul(broad, .61), mul(patch, .39))
            surface = mix((.0105, .0142, .0137),
                          (.0255, .0305, .0292),
                          ramp(enamel, .235, .775, .14, .87))
            surface = mix(surface, (.031, .035, .032),
                          mul(ramp(flake, .34, .73), .085))
            roughness = add(.567, mul(sub(patch, .5), .145))
            roughness = add(roughness, mul(sub(grit, .5), .070))

            seed = add(mul(guard_id, 5.373), mul(ly, 1.719))
            longgrain = noise(combine(mul(x, 2.05), mul(arris, 121),
                                      seed), 1, 3.7, .65, .18)
            fibres = noise(combine(mul(x, 4.7), mul(arris, 284),
                                   add(seed, 7.911)), 1, 3, .63, .13)
            splitgrain = noise(combine(mul(x, 1.3), mul(arris, 75),
                                       add(seed, 12.3)), 1, 2.7, .61, .21)
            torn = add(mul(longgrain, .56),
                       add(mul(fibres, .29), mul(flake, .15)))

            def stretches(runs):
                mask = 0.0
                for left, right in runs:
                    length = right-left
                    feather = min(.045, length*.19)
                    span = mul(ramp(x, left, left+feather),
                               ramp(x, right-feather, right, 1, 0))
                    mask = maximum(mask, span)
                return mask

            cap_near = stretches((
                (-5.61, -5.39), (-4.32, -3.94),
                (-2.89, -2.66), (-1.59, -1.45),
                (.85, 1.16), (2.47, 2.92),
                (3.86, 4.03), (5.24, 5.58)
            ))
            cap_far = stretches((
                (-5.42, -5.14), (-4.15, -3.74),
                (-2.04, -1.62), (.32, .78),
                (1.84, 2.00), (2.70, 3.20),
                (4.06, 4.19), (5.51, 5.78)
            ))
            rub_near = stretches((
                (-5.73, -5.54), (-4.29, -4.11),
                (-2.28, -1.84), (.57, .72),
                (1.43, 1.75), (3.17, 3.46),
                (5.01, 5.32)
            ))
            rub_far = stretches((
                (-5.01, -4.77), (-4.10, -3.83),
                (-2.19, -1.61), (.41, .92),
                (2.82, 3.09), (3.44, 3.58),
                (5.29, 5.68)
            ))

            cap_runs = add(mul(cap_near, negative_side),
                           mul(cap_far, positive_side))
            rub_runs = add(mul(rub_near, negative_side),
                           mul(rub_far, positive_side))
            runs = add(mul(cap, cap_runs), mul(rubbing, rub_runs))

            width = add(.0072, mul(sub(splitgrain, .5), .016))
            width = add(width, mul(sub(torn, .5), .014))
            edge_distance = absolute(add(arris, .0013))
            thin_strip = ramp(sub(width, edge_distance), -.0025, .0021)
            breakup = ramp(add(mul(splitgrain, .59), mul(torn, .41)),
                           .394, .503)
            strips = mul(mul(thin_strip, runs), breakup)

            def contact(cx, length, down, upper):
                along = mul(absolute(sub(x, cx)), 1/length)
                low = mul(maximum(sub(0, arris), 0), 1/down)
                high = mul(maximum(arris, 0), 1/upper)
                transverse = add(low, high)
                footprint = distance2(along, transverse)
                footprint = add(footprint, mul(sub(torn, .5), .73))
                footprint = add(footprint, mul(sub(splitgrain, .5), .37))
                return ramp(footprint, .73, 1.025, 1, 0)

            gurdy_near = contact(4.694, .268, .041, .029)
            gurdy_far = contact(4.613, .231, .046, .033)
            gurdy = add(mul(gurdy_near, negative_side),
                        mul(gurdy_far, positive_side))
            boarding_near = contact(-.226, .321, .037, .032)
            boarding_far = contact(-.145, .251, .028, .026)
            boarding = add(mul(boarding_near, negative_side),
                           mul(boarding_far, positive_side))
            local_wear = maximum(gurdy, boarding)
            local_wear = mul(local_wear, ramp(torn, .285, .516, .52, 1))
            local_wear = mul(local_wear, add(.72, mul(cap, .28)))

            def scrape(left, right, offset, width, slope, phase):
                t = ramp(x, left, right)
                envelope = mul(ramp(t, .0, .12), ramp(t, .82, 1, 1, 0))
                center = add(offset, mul(sub(t, .5), slope))
                center = add(center,
                             mul(op("SINE", add(mul(t, 5.2), phase)), .0012))
                center = add(center, mul(sub(longgrain, .5), .0032))
                line = band(arris, center, width*.32, width)
                return mul(mul(line, envelope), ramp(torn, .37, .55))

            near_scuffs = maximum(
                mul(rubbing, scrape(-3.99, -2.96, -.024, .0049, .009, .1)),
                maximum(
                    mul(cap, scrape(.93, 1.76, -.018, .0038, -.006, .7)),
                    mul(rubbing, scrape(2.75, 3.91, -.033, .0042, .011, .4))
                ))
            far_scuffs = maximum(
                mul(rubbing, scrape(-2.44, -1.28, -.031, .0051, -.009, .6)),
                maximum(
                    mul(cap, scrape(-.04, .79, -.019, .0037, .006, .3)),
                    mul(rubbing, scrape(2.50, 3.35, -.021, .0042, -.007, .9))
                ))
            scratches = add(mul(negative_side, near_scuffs),
                            mul(positive_side, far_scuffs))

            transom = ramp(x, 5.878, 5.916)
            transom_grain = noise(combine(mul(ly, 3.2), mul(arris, 173),
                                         mul(guard_id, 7.9)), 1, 3, .64)
            corner_run = maximum(band(ly, -.896, .052, .117),
                                 band(ly, .817, .038, .090))
            transom_strip = mul(corner_run,
                                band(arris, -.001, .003, .010))
            transom_strip = mul(transom_strip,
                                 ramp(transom_grain, .38, .58))

            bare = maximum(strips, maximum(local_wear, scratches))
            bare = add(mul(bare, sub(1, transom)),
                       mul(transom_strip, transom))
            bare = mul(bare, ramp(absolute(arris), .052, .067, 1, 0))
            bare = saturate(bare)

            timber = mix((.087, .081, .067), (.284, .277, .253),
                         ramp(longgrain, .20, .80))
            timber = mix(timber, (.217, .214, .199),
                         mul(ramp(fibres, .34, .72), .31))
            surface = mix(surface, timber, mul(bare, .96))

            dent = mul(ramp(splitgrain, .57, .72),
                       maximum(mul(runs, .56), local_wear))
            dent = mul(dent, band(arris, -.003, .008, .032))
            height = add(mul(grit, .24), mul(longgrain, .12))
            height = add(height, mul(flake, .13))
            height = sub(height, mul(bare, .49))
            height = sub(height, mul(dent, .25))
            height = add(height, mul(mul(fibres, bare), .19))
            roughness = add(roughness, mul(bare, .145))
            strength = .39
            bump_distance = .0026

        elif kind in {"deck", "hatch"}:
            cuts = noise(scale(p, (1.1, 32, 8)), 2.3, 3, .65)
            travel = band(ay, 1.305, .085, .365)
            centerwalk = mul(ramp(x, 1.35, 1.82), band(ay, .665, .125, .49))
            travel = maximum(travel, centerwalk)
            patchwear = add(mul(patch, .39), mul(cuts, .36))
            patchwear = add(patchwear, mul(grit, .25))
            patchwear = add(patchwear, mul(travel, .175))
            patchwear = add(patchwear, mul(chafe, .11))
            through = ramp(patchwear, .620, .749)
            greywood = mix((.115, .109, .085), (.343, .329, .277),
                           ramp(grain, .19, .81))
            surface = mix(surface, greywood, mul(through, .89))
            surface = mix(surface, (.042, .057, .037), mul(wet, .47))
            roughness = sub(roughness, mul(wet, .285))

            jointphase = op("FRACT", mul(add(ly, mul(sub(flake, .5), .002)),
                                         1/.129))
            jointdist = minimum(jointphase, sub(1, jointphase))
            joint = ramp(jointdist, .001, .032, 1, 0)
            wetjoint = ramp(jointdist, .008, .090, 1, 0)
            wetjoint = mul(wetjoint, ramp(patch, .28, .71, .22, .95))

            if kind == "hatch":
                joint = mul(joint, .54)
                wetjoint = mul(wetjoint, .71)
                ring = ellipse(x, ly, 3.357, -.053, .305, .243)
                dirt_ring = band(add(ring, mul(sub(patch, .5), .19)),
                                 1, .059, .245)
                surface = mix(surface, (.014, .024, .016), mul(dirt_ring, .74))
                roughness = sub(roughness, mul(dirt_ring, .11))
            else:
                ring = ellipse(x, ly, 2.194, -.474, .148, .146)
                dirt_ring = band(add(ring, mul(sub(flake, .5), .16)),
                                 1, .063, .29)
                dirt_ring = maximum(dirt_ring,
                                    mul(ramp(ring, .78, 1.09, 1, 0), .38))
                surface = mix(surface, (.025, .032, .018), mul(dirt_ring, .75))

            surface = mix(surface, (.010, .016, .011), mul(joint, .80))
            surface = mix(surface, (.014, .024, .018), mul(wetjoint, .46))
            roughness = sub(roughness, mul(wetjoint, .21))

            corner = maximum(ramp(ay, 1.03, 1.58), grime)
            corner = maximum(corner, ramp(x, 4.84, 5.89))
            surface = mix(surface, (.056, .070, .023),
                          mul(mul(corner, ramp(patch, .34, .69)), .43))

            scales = noise(scale(p, (62, 93, 41)), 1, 1.6, .55, .08)
            scales = mul(ramp(scales, .650, .736),
                         mul(ramp(flake, .44, .68), maximum(corner, .54)))
            surface = mix(surface, (.490, .526, .471), mul(scales, .88))
            roughness = add(mul(roughness, sub(1, scales)), mul(scales, .118))
            metallic = mul(scales, .55)
            height = add(mul(grit, .71), mul(grain, .29))
            height = sub(height, mul(joint, .61))
            height = sub(height, mul(through, .16))
            height = add(height, mul(scales, .24))
            strength = .47
            bump_distance = .0021

        elif kind == "roof":
            walkway = maximum(band(ay, .909, .105, .373),
                              band(x, -2.401, .116, .345))
            walkway = mul(walkway, ramp(z, 2.94, 3.029))
            worn = ramp(add(add(mul(patch, .53), mul(grain, .47)),
                            mul(walkway, .137)), .565, .706)
            surface = mix(surface, (.361, .344, .301), mul(worn, .69))

            puddle_field = noise(scale(p, (1.26, 2.19, .46)),
                                 2.36, 3.5, .68, .46)
            rim = mul(band(puddle_field, .464, .005, .027),
                      ramp(broad, .33, .61))
            puddle = mul(ramp(puddle_field, .31, .47, 1, 0),
                         ramp(broad, .29, .66))
            surface = mix(surface, (.331, .312, .260), mul(rim, .67))
            surface = mix(surface, (.372, .366, .329), mul(puddle, .49))

            edge_mask = maximum(ramp(ay, .984, 1.279),
                                maximum(ramp(x, -2.997, -2.678, 1, 0),
                                        ramp(x, 1.151, 1.450)))
            moss = mul(edge_mask, ramp(add(mul(flake, .40),
                                            mul(patch, .60)), .41, .68))
            surface = mix(surface, (.082, .103, .049), mul(moss, .69))
            soot = mul(ramp(x, .40, 1.41),
                       mul(ramp(ly, .11, .78), ramp(z, 2.90, 3.06)))
            surface = mix(surface, (.076, .075, .067),
                          mul(soot, ramp(patch, .24, .77, .22, .68)))

            drops = 0.0
            for px, py, rx, ry in (
                (-2.691, -.263, .079, .043), (-2.585, -.189, .029, .022),
                (-2.271, .902, .041, .065), (-1.497, -.902, .086, .045),
                (-1.394, -.883, .021, .018), (-.443, .764, .051, .071),
                (.107, .432, .036, .056), (.881, .081, .064, .032),
                (1.194, -.874, .038, .033)
            ):
                dd = ellipse(x, ly, px, py, rx, ry)
                dd = add(dd, mul(sub(flake, .5), .81))
                drops = maximum(drops, ramp(dd, .58, 1.20, 1, 0))
            drops = mul(drops, ramp(z, 3.004, 3.036))
            dropcolor = mix((.246, .238, .170), (.704, .691, .619),
                            ramp(grit, .28, .63))
            surface = mix(surface, dropcolor, mul(drops, .93))
            height = add(mul(grit, .65), mul(grain, .35))
            height = add(height, mul(drops, .79))
            height = sub(height, mul(worn, .23))
            roughness = sub(add(.705, mul(sub(grit, .5), .21)),
                            mul(puddle, .275))
            strength = .42
            bump_distance = .0021

        elif kind == "cabin":
            joins = op("FRACT", mul(add(x, ly), 1/.119))
            joins = ramp(minimum(joins, sub(1, joins)), .001, .016, 1, 0)
            lower = ramp(z, 1.39, 1.69, 1, 0)
            decal = mul(band(x, -1.615, .625, .883),
                        band(z, 1.11, .227, .410))
            joins = mul(joins, mul(lower, sub(1, decal)))
            surface = mix(surface, (.184, .167, .125), mul(joins, .19))
            surface = mix(surface, barewood, mul(mul(wear, .54), sub(1, decal)))
            dirt = mul(ramp(runoff, .50, .73), ramp(z, .54, 2.76, .61, .13))
            dirt = mul(dirt, sub(1, mul(decal, .94)))
            surface = mix(surface, (.204, .174, .126), dirt)
            algae = mul(ramp(z, .46, .85, .71, 0), ramp(patch, .32, .70))
            surface = mix(surface, (.056, .074, .039), algae)
            soot = mul(ramp(x, .41, 1.41),
                       mul(ramp(ly, .11, .78), ramp(z, 2.64, 3.07)))
            surface = mix(surface, (.088, .086, .076),
                          mul(soot, ramp(patch, .24, .77, .14, .61)))
            height = sub(height, mul(joins, .46))
            bump_distance = .0017

        elif kind in {"frame", "wood"}:
            if kind == "frame":
                lowedge = ramp(v, -.409, -.125, 1, 0)
                corner = mul(lowedge, ramp(absolute(u), .091, .286))
                trimgrain = noise(combine(mul(u, 4.6), mul(v, 67),
                                          mul(variation, 11.7)),
                                  1.47, 3.8, .65, .39)
            else:
                lowedge = maximum(chafe, mul(grime, .85))
                corner = maximum(lowedge, ramp(broad, .52, .74))
                trimgrain = noise(scale(p, (1.14, 11.7, 52)),
                                  2.17, 3.6, .68, .42)

            varnish = mix((.070, .025, .009), (.258, .119, .048),
                          ramp(trimgrain, .17, .80))
            varnish = mix(varnish, base, .28)
            oldvarnish = ramp(add(mul(patch, .59), mul(flake, .41)), .49, .65)
            varnish = mix(varnish, (.064, .023, .010), mul(oldvarnish, .63))
            peel_field = add(mul(weather, .58), mul(trimgrain, .42))
            peel_field = add(peel_field, mul(lowedge, .125))
            peel_field = add(peel_field, mul(corner, .107))
            peeled = ramp(peel_field, .586, .693)
            peeled = mul(peeled, ramp(grit, .21, .76, .42, 1))
            grey = mix((.125, .110, .084), (.332, .313, .270),
                       ramp(trimgrain, .22, .79))
            surface = mix(varnish, grey, peeled)
            surface = mix(surface, (.078, .060, .039),
                          mul(lowedge, mul(runoff, .26)))
            roughness = add(.435, mul(peeled, .267))
            height = add(mul(trimgrain, .81), mul(grit, .19))
            height = sub(height, mul(peeled, .47))
            strength = .39
            bump_distance = .0016

        else:
            surface = mix(surface, barewood, .63)
            surface = mix(surface, (.278, .250, .204), mul(wear, .66))

    elif kind in {"steel", "galv", "trough", "brass", "bronze",
                  "paint", "bottom"}:
        corrosion = ramp(add(weather, mul(chafe, .14)), .586, .708)
        corrosion = mul(corrosion, ramp(grit, .24, .74, .40, 1))
        surface = mix(surface, exposed, corrosion)
        foot = mul(grime, ramp(flake, .24, .73, .28, 1))

        if kind in {"steel", "galv", "paint"}:
            rust = maximum(mul(corrosion, .53), mul(foot, .94))
            if kind == "paint" and min(base) > .4:
                oxide = mix((.62, .52, .38), (.36, .20, .09),
                            ramp(rust, .05, .78))
                surface = mix(surface, oxide, rust)
                surface = mix(surface, (.36, .20, .09),
                              mul(mul(foot, streak), .62))
            else:
                surface = mix(surface, (.199, .057, .013), rust)
                surface = mix(surface, (.086, .038, .019),
                              mul(mul(foot, streak), .62))
            height = add(height, mul(foot, .27))
            metallic = mul(metal, sub(1, mul(rust, .81)))

        if kind == "galv":
            scratches = noise(scale(p, (3.4, 46, 52)), 2.8, 2.5, .64)
            surface = mix(surface, (.444, .457, .441),
                          mul(ramp(scratches, .66, .797), .31))
            strength = .22
            bump_distance = .00066

        if kind in {"brass", "bronze"}:
            verdigris = ramp(add(weather, mul(grime, .155)), .56, .704)
            surface = mix(surface, (.031, .082, .061), mul(verdigris, .69))
            metallic = mul(metal, sub(1, mul(verdigris, .64)))
            strength = .22
            bump_distance = .00073

        if kind == "trough":
            scratches = noise(scale(p, (1.18, 91, 61)), 2.7, 3.2, .64, .14)
            crosscuts = noise(scale(p, (73, 2.5, 52)), 2.1, 2.4, .62)
            scratch = maximum(ramp(scratches, .643, .769),
                              mul(ramp(crosscuts, .692, .79), .64))
            surface = mix(surface, (.443, .449, .413), mul(scratch, .44))
            residue = add(mul(patch, .54), mul(flake, .46))
            residue = add(residue, mul(grime, .08))
            stain = ramp(residue, .529, .688)

            # Dull brown residue on the steel, with the existing masks.
            brown = mix((.211, .172, .114), (.128, .091, .047),
                        ramp(residue, .529, .688))
            surface = mix(surface, brown, mul(stain, .69))
            surface = mix(surface, (.068, .052, .029),
                          mul(ramp(residue, .658, .773), .48))
            scales = mul(ramp(grit, .663, .768), ramp(flake, .40, .66))
            surface = mix(surface, (.543, .558, .485), mul(scales, .80))
            roughness = sub(roughness, mul(wet, .195))
            metallic = mul(metal, sub(1, mul(stain, .6)))
            height = sub(height, mul(scratch, .38))
            strength = .34
            bump_distance = .00094

        if kind == "paint":
            soot = mul(ramp(x, .55, 1.44),
                       mul(ramp(ly, .16, .86), band(z, 3.044, .045, .205)))
            surface = mix(surface, (.078, .079, .074),
                          mul(soot, ramp(patch, .26, .76, .15, .73)))

        if kind == "bottom":
            surface = mix(surface, (.060, .030, .019),
                          mul(ramp(patch, .47, .69), .42))
            surface = mix(surface, (.111, .040, .025),
                          mul(ramp(broad, .56, .73), .61))

    elif kind == "glass":
        reflection = noise(scale(p, (.85, .94, 1.35)), 1.42, 2.5, .54)
        surface = mix((.008, .015, .018), (.038, .055, .058),
                      ramp(reflection, .24, .79))
        surface = mix(surface, (.066, .079, .077), ramp(v, -.40, .41, .02, .23))
        curtain = mul(ramp(absolute(u), .156, .257), ramp(variation, .27, .73))
        folds = noise(combine(mul(u, 23), mul(v, 1.3),
                              mul(variation, 9)), 1, 2, .52)
        curtain = mul(curtain, ramp(folds, .23, .72, .32, .91))
        curtain = mul(curtain, ramp(v, -.35, -.19))
        surface = mix(surface, (.114, .102, .074), mul(curtain, .37))

        wx = sub(u, mul(sub(variation, .5), .29))
        wz = add(v, .164)
        wheelradius = distance2(wx, wz)
        wheel = band(wheelradius, .162, .008, .018)
        hub = ramp(wheelradius, .022, .037, 1, 0)
        spoke = minimum(absolute(wx),
                        minimum(absolute(add(wz, mul(wx, .58))),
                                absolute(sub(wz, mul(wx, .58)))))
        spoke = mul(ramp(spoke, .004, .011, 1, 0),
                    ramp(wheelradius, .145, .164, 1, 0))
        wheel = maximum(wheel, maximum(hub, spoke))
        wheel = mul(wheel, ramp(variation, .03, .39, 1, 0))
        surface = mix(surface, (.108, .075, .043), mul(wheel, .62))

        lampx = sub(u, mul(sub(variation, .5), .37))
        lamp = distance2(mul(lampx, 1.1), mul(sub(v, .219), 2))
        lamp = mul(ramp(lamp, .034, .089, 1, 0), ramp(variation, .28, .57))
        surface = mix(surface, (.255, .214, .134), mul(lamp, .31))

        radius = distance2(sub(u, .023), sub(v, .448))
        swept = mul(ramp(radius, .216, .246), ramp(radius, .673, .701, 1, 0))
        swept = mul(swept, ramp(absolute(u), .205, .311, 1, 0))
        swept = mul(swept, ramp(x, -2.76, -2.52, 1, 0))
        arc = maximum(band(radius, .683, .002, .009),
                      band(radius, .237, .001, .006))
        arc = mul(arc, ramp(x, -2.76, -2.52, 1, 0))
        mist = add(mul(salt, .63), mul(ramp(runoff, .50, .77), .077))
        mist = mul(mist, sub(1, mul(swept, .83)))
        mist = add(mist, mul(arc, .088))
        surface = mix(surface, (.378, .403, .369), mist)
        roughness = sub(add(.235, mul(mist, .45)), mul(swept, .039))
        height = add(mul(grit, .55), mul(mist, .45))
        strength = .075
        bump_distance = .00017

    elif kind == "raft":
        surface = mix(surface, exposed, mul(wear, .54))
        strap = maximum(band(ly, -.875, .019, .024),
                        band(ly, -.311, .019, .024))
        surface = mix(surface, (.027, .033, .031), strap)
        seam = band(z, 3.270, .002, .006)
        surface = mix(surface, (.177, .171, .143), mul(seam, .45))
        height = sub(height, mul(seam, .23))

    elif kind in {"rope", "hose"}:
        twist = noise(scale(p, (33, 35, 28)), 2.3, 3.1, .63)
        surface = mix(base, exposed, ramp(twist, .22, .76))
        surface = mix(surface, (.079, .069, .049), mul(wear, .42))
        height = add(mul(twist, .68), mul(grit, .32))
        strength = .42 if kind == "rope" else .22
        bump_distance = .0012 if kind == "rope" else .0007

    elif kind in {"vinyl", "rubber"}:
        scuff = noise(scale(p, (2.8, 18, 38)), 2.2, 3.8, .69, .35)
        damaged = ramp(add(mul(scuff, .59), mul(flake, .41)), .57, .704)
        surface = mix(surface, exposed, mul(damaged, .77))
        surface = mix(surface, (.043, .043, .036),
                      mul(ramp(patch, .54, .69), .36))
        surface = mix(surface, (.309, .296, .257),
                      mul(ramp(grit, .65, .78), .13))
        height = sub(height, mul(damaged, .34))
        bump_distance = .0009

    elif kind in {"cloth", "oilskin"}:
        fibres = noise(scale(p, (74, 71, 43)), 2.1, 2.8, .61)
        surface = mix(surface, exposed, mul(wear, .74))
        surface = mix(surface, (.051, .050, .037),
                      mul(ramp(runoff, .55, .75), .37))
        surface = mix(surface, (.260, .243, .186),
                      mul(ramp(fibres, .59, .76), .16))
        height = add(mul(fibres, .72), mul(flake, .28))
        strength = .42
        bump_distance = .0011

        if kind == "oilskin":
            hem = add(z, mul(sub(flake, .5), .083))
            hem = ramp(hem, 1.083, 1.294, 1, 0)
            hem = maximum(hem, mul(grime, .83))
            damp = mul(hem, ramp(patch, .24, .65, .47, 1))
            surface = mix(surface, (.063, .042, .016), mul(damp, .85))
            roughness = sub(roughness, mul(damp, .254))
            foldshade = ramp(variation, .25, .76)
            surface = mix(surface, (.132, .061, .013), mul(foldshade, .38))
            height = add(height, mul(foldshade, .16))

    else:
        surface = mix(surface, exposed, mul(wear, .53))

    if kind not in {"glass", "rope", "rubber", "hose", "bottom", "rail"}:
        surface = mix(surface, (.687, .674, .619), mul(salt, .53))

    ceiling = node("ShaderNodeVectorMath")
    ceiling.operation = "MINIMUM"
    assign(surface, ceiling.inputs[0])
    ceiling.inputs[1].default_value = (.720, .720, .720)

    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = bump_distance
    assign(height, bump.inputs["Height"])
    assign(bump.outputs["Normal"], bs.inputs["Normal"])
    assign(ceiling.outputs[0], bs.inputs["Base Color"])
    assign(saturate(roughness), bs.inputs["Roughness"])
    assign(metallic, bs.inputs["Metallic"])

    output.location = (1150, 0)
    bs.location = (865, 0)
    bump.location = (590, -275)
    tex.location = (-1800, 0)

    material_index[name] = len(materials)
    materials.append(m)
    return name


HULL = finish("WhiteLeadPlanking", (.647, .641, .601),
              (.305, .279, .222), .58, kind="hull")
DECK = finish("WornGreenNonSkid", (.026, .098, .057),
              (.317, .297, .238), .65, kind="deck")
HATCH = finish("GreenFishHatch", (.030, .108, .065),
               (.317, .297, .238), .60, kind="hatch")
CABIN = finish("WeatheredWhiteCoachwork", (.658, .650, .614),
               (.307, .277, .216), .58, kind="cabin")
ROOF = finish("ChalkedRoofNonSkid", (.633, .619, .571),
              (.298, .276, .229), .70, kind="roof")
WHITE = finish("OldWhiteEnamel", (.627, .621, .580),
               (.228, .163, .102), .55)
WOOD = finish("DullDouglasFir", (.176, .071, .026),
              (.264, .151, .074), .52, kind="wood")
FRAME = finish("PeelingWindowVarnish", (.189, .082, .033),
               (.279, .174, .094), .49, kind="frame")
OAK = finish("GreyScrubbedOak", (.295, .221, .137),
             (.356, .289, .198), .65, kind="oak")
BLACK = finish("ScrapedIronbark", (.012, .017, .016),
               (.202, .151, .093), .56, kind="rail")
GREEN = finish("GreenCoamings", (.030, .108, .065),
               (.195, .126, .067), .52)
STEEL = finish("BlackenedWetIron", (.054, .065, .066),
               (.168, .051, .016), .39, .80, "steel")
GALV = finish("SaltedGalvanizing", (.293, .317, .312),
              (.113, .100, .074), .43, .77, "galv")
TROUGH = finish("FishCleaningSteel", (.241, .261, .254),
                (.113, .078, .041), .51, .74, "trough")
BRASS = finish("TarnishedBellBrass", (.370, .203, .055),
               (.130, .070, .020), .39, .78, "brass")
BRONZE = finish("OldPropellerBronze", (.120, .082, .038),
                (.050, .046, .030), .52, .71, "bronze")
RUBBER = finish("RubberGaskets", (.008, .012, .012),
                (.052, .056, .047), .65, kind="rubber")
GLASS = finish("SaltFilmedWheelhouseGlass", (.013, .027, .031),
               (.132, .156, .149), .26, .12, "glass")
LENS = finish("CloudedLampGlass", (.222, .261, .256),
              (.386, .397, .348), .25, .15, "lens")
ROPE = finish("OldManila", (.126, .095, .052),
              (.391, .328, .207), .76, kind="rope")
LINE = finish("TarredWire", (.018, .026, .024),
              (.084, .090, .072), .58, .19, "rope")
ORANGE = finish("ScuffedOrangeFloat", (.627, .085, .015),
                (.253, .079, .030), .49, kind="vinyl")
FLOAT = finish("ScuffedWhiteFloat", (.582, .576, .520),
               (.228, .213, .174), .55, kind="vinyl")
RAFT = finish("LifeRaftShell", (.564, .557, .509),
              (.261, .237, .186), .58, kind="raft")
RED = finish("DullRedAntifouling", (.126, .023, .016),
             (.058, .036, .024), .61, .07, "bottom")
MACHINE = finish("ChippedGurdyEnamel", (.014, .058, .038),
                 (.153, .072, .024), .47, .29, "steel")
NAVRED = finish("PortLens", (.229, .012, .008),
                (.321, .051, .015), .32, .11, "lens")
NAVGREEN = finish("StarboardLens", (.009, .099, .043),
                  (.038, .145, .069), .34, .11, "lens")
HOSE = finish("DirtyGreenHose", (.017, .053, .043),
              (.062, .139, .107), .53, kind="hose")
TARP = finish("WeatheredCanvas", (.051, .096, .096),
              (.157, .197, .167), .72, kind="cloth")
OILSKIN = finish("FadedOchreOilskins", (.455, .197, .027),
                 (.217, .112, .031), .53, kind="oilskin")
TOTE = finish("OldBluePolyethylene", (.042, .105, .135),
              (.150, .189, .175), .56, kind="vinyl")
FLASH = finish("TrollingFlasher", (.345, .377, .337),
               (.099, .135, .122), .31, .76, "galv")


# ---------------------------------------------------------------------------
# Closed-shell mesh construction
# ---------------------------------------------------------------------------

V, F, FM, FD = [], [], [], []
VC, VW, VG, VU, VV, VR, VE, VI = [], [], [], [], [], [], [], []
SHARP = set()
TRIS = 0
Q = 1.0
SMALL = 4
WINDOW_STEPS = 3
LOD = 0


def reset(q, small, window_steps, lod):
    global V, F, FM, FD, VC, VW, VG, VU, VV, VR, VE, VI
    global SHARP, TRIS, Q, SMALL, WINDOW_STEPS, LOD
    V, F, FM, FD = [], [], [], []
    VC, VW, VG, VU, VV, VR, VE, VI = [], [], [], [], [], [], [], []
    SHARP = set()
    TRIS = 0
    Q = q
    SMALL = small
    WINDOW_STEPS = window_steps
    LOD = lod
    random.seed(731942)


def resolution(n):
    if n < 0:
        return -n
    if n <= 4:
        return SMALL
    return max(SMALL, int(n*Q+.5))


def edge(a, b):
    return (a, b) if a < b else (b, a)


def sharp(a, b):
    SHARP.add(edge(a, b))


def vert(p, course=None, wear=0.0, grime=0.0,
         uv=(0.0, 0.0), variation=0.0, guard_edge=1.0, guard_id=0.0):
    p = Vector(p)
    V.append((p.x, p.y+CY, p.z))
    VC.append(float(plank_course(p.x, p.z) if course is None else course))
    VW.append(float(wear))
    VG.append(float(grime))
    VU.append(float(uv[0]))
    VV.append(float(uv[1]))
    VR.append(float(variation))
    VE.append(float(guard_edge))
    VI.append(float(guard_id))
    return len(V)-1


def face(ids, mat, d=1.0):
    global TRIS
    ids = tuple(ids)
    assert len(ids) >= 3 and len(set(ids)) == len(ids)
    F.append(ids)
    FM.append(material_index[mat])
    FD.append(float(d))
    TRIS += len(ids)-2


def loft(rings, mat, d=1.0, bands=None, sides=None, caps=None,
         ridges=(), creases=(), flat=False, courses=None,
         wears=None, dirt=None, details=None, capdetail=None,
         coords=None, variation=0.0, variations=None,
         guard_edges=None, guard_ids=None):
    rows = []
    count = len(rings)
    n = len(rings[0])

    for i, ring in enumerate(rings):
        assert len(ring) == n
        ids = []
        for j, p in enumerate(ring):
            c = courses[i][j] if courses is not None else None
            w = wears[i][j] if wears is not None else 0.0
            g = dirt[i][j] if dirt is not None else 0.0
            uv = coords[i][j] if coords is not None else (0, 0)
            value = variations[i][j] if variations is not None else variation
            ge = guard_edges[i][j] if guard_edges is not None else 1.0
            gi = guard_ids[i][j] if guard_ids is not None else 0.0
            ids.append(vert(p, c, w, g, uv, value, ge, gi))
        rows.append(ids)

    for i in range(count-1):
        for j in range(n):
            k = (j+1) % n
            material = mat
            if bands is not None:
                material = bands[i]
            if sides is not None:
                material = sides[j]
            detail = d if details is None else details[j]
            face((rows[i][j], rows[i][k], rows[i+1][k], rows[i+1][j]),
                 material, detail)

    cd = d if capdetail is None else capdetail
    ca, cb = (mat, mat) if caps is None else caps
    face(reversed(rows[0]), ca, cd)
    face(rows[-1], cb, cd)

    for i, row in enumerate(rows):
        for j in range(n):
            if flat or i in (0, count-1) or i in creases:
                sharp(row[j], row[(j+1) % n])
            if i < count-1 and (flat or j in ridges):
                sharp(row[j], rows[i+1][j])
    return rows


def basis(axis):
    w = Vector(axis).normalized()
    ref = UP if abs(w.z) < .91 else Y
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def turned(a, b, profile, mat, n=10, d=1.0, bands=None,
           caps=None, creases=(), phase=0.0, foot=False):
    a, b = Vector(a), Vector(b)
    u, v, axis = basis(b-a)
    n = resolution(n)
    rings, wears, dirt = [], [], []
    for i, (t, radius) in enumerate(profile):
        center = a.lerp(b, t)
        ring = []
        for j in range(n):
            angle = TAU*j/n+phase
            ring.append(center+radius*(u*math.cos(angle)+v*math.sin(angle)))
        rings.append(ring)
        wears.append([.68 if i in (0, len(profile)-1) else .12]*n)
        dirt.append([max(0, 1-t*6.5) if foot else .05]*n)
    return loft(rings, mat, d, bands=bands, caps=caps, creases=creases,
                wears=wears, dirt=dirt, capdetail=max(.15, d*.83))


def rod(a, b, r, mat=GALV, n=7, d=1.0, r2=None):
    if (Vector(a)-Vector(b)).length < .00001:
        return
    turned(a, b, ((0, r), (1, r if r2 is None else r2)), mat, n, d)


def pipe(points, radius, mat=GALV, n=6, d=1.0):
    pts = []
    for p in points:
        p = Vector(p)
        if not pts or (p-pts[-1]).length > .00001:
            pts.append(p)
    if len(pts) < 2:
        return
    count = resolution(n)
    previous = None
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1]-p).normalized()
        elif i == len(pts)-1:
            tangent = (p-pts[i-1]).normalized()
        else:
            tangent = ((p-pts[i-1]).normalized() +
                       (pts[i+1]-p).normalized()).normalized()
            if tangent.length < .001:
                tangent = (pts[i+1]-p).normalized()
        if previous is None:
            u, v, axis = basis(tangent)
        else:
            u = previous-tangent*previous.dot(tangent)
            if u.length < .00001:
                u, v, axis = basis(tangent)
            else:
                u.normalize()
                v = tangent.cross(u).normalized()
        previous = u
        rings.append([p+radius*(u*math.cos(TAU*j/count) +
                                 v*math.sin(TAU*j/count))
                      for j in range(count)])
    return loft(rings, mat, d)


def bezier(a, b, c, d, steps, include_first=True):
    a, b, c, d = Vector(a), Vector(b), Vector(c), Vector(d)
    points = []
    for i in range(0 if include_first else 1, steps+1):
        t = i/steps
        q = 1-t
        points.append(a*q*q*q+b*(3*q*q*t)+c*(3*q*t*t)+d*t*t*t)
    return points


def cable(a, b, sag=.035, r=.009, mat=LINE, d=.3, segments=3):
    a, b = Vector(a), Vector(b)
    if LOD >= 6 and d <= .35 and sag <= .05:
        segments = 1
    pts = []
    for i in range(segments+1):
        t = i/segments
        p = a.lerp(b, t)
        p.z -= 4*sag*t*(1-t)
        pts.append(p)
    pipe(pts, r, mat, 4, d)


def rounded(w, h, radius, steps=1):
    x, y = w*.5, h*.5
    r = min(radius, x*.96, y*.96)
    if r < .0001:
        return [(-x, -y), (x, -y), (x, y), (-x, y)]
    points = []
    for cx, cy, a in (
        (x-r, y-r, 0), (-x+r, y-r, PI/2),
        (-x+r, -y+r, PI), (x-r, -y+r, 3*PI/2)
    ):
        for j in range(steps+1):
            angle = a+j*PI/(2*steps)
            points.append((cx+r*math.cos(angle), cy+r*math.sin(angle)))
    return points


def rect(c, u, v, w, h, r=0.0, steps=1):
    c, u, v = Vector(c), Vector(u), Vector(v)
    return [c+u*a+v*b for a, b in rounded(w, h, r, steps)]


def panel(c, u, v, w, h, t, r, mat, d=1.0,
          bevel=0.0, steps=1, top=None):
    c = Vector(c)
    u, v = Vector(u).normalized(), Vector(v).normalized()
    normal = u.cross(v).normalized()
    bevel = min(bevel, t*.44, w*.13, h*.13)
    levels = [(-t*.5, 0)]
    if bevel > .0005:
        levels.extend(((t*.5-bevel, 0), (t*.5, bevel)))
    else:
        levels.append((t*.5, 0))

    rings, wears = [], []
    for depth, inset in levels:
        ring = rect(c+normal*depth, u, v, w-2*inset, h-2*inset,
                    max(.001, r-inset) if r else 0, steps)
        rings.append(ring)
        wears.append([.89 if inset else .18]*len(ring))

    loft(rings, mat, d, caps=(mat, top or mat),
         ridges=range(len(rings[0])) if not r else (),
         creases=(1,) if bevel else (), wears=wears)


def pad(c, w, h, t, r, mat, d=1.0, bevel=0.0, steps=1, top=None):
    panel(c, X, Y, w, h, t, r, mat, d, bevel, steps, top)


def beam(a, b, w, h, mat, d=1.0, reference=None):
    a, b = Vector(a), Vector(b)
    u, v, axis = basis(b-a)
    if reference is not None:
        ref = Vector(reference)
        lateral = ref-axis*axis.dot(ref)
        if lateral.length > .00001:
            u = lateral.normalized()
            v = axis.cross(u).normalized()
    rings = []
    for p in (a, b):
        rings.append([p+u*x+v*y for x, y in
                      ((-w/2, -h/2), (w/2, -h/2),
                       (w/2, h/2), (-w/2, h/2))])
    loft(rings, mat, d, flat=True)


def oval(c, axis, radius, length, mat, n=10, d=1.0):
    c, axis = Vector(c), Vector(axis).normalized()
    turned(c-axis*length/2, c+axis*length/2,
           [(0, radius*.25), (.13, radius*.69),
            (.37, radius*.98), (.59, radius),
            (.85, radius*.72), (1, radius*.25)], mat, n, d)


# ---------------------------------------------------------------------------
# Fair hull, independently sampled guard curves and closed freeing ports
# ---------------------------------------------------------------------------

def hull():
    guard_x = set(SX)
    for i in range(2, 10):
        guard_x.add((SX[i]+SX[i+1])*.5)
    for i in (5, 6, 7):
        guard_x.add(SX[i]+(SX[i+1]-SX[i])*.25)
        guard_x.add(SX[i]+(SX[i+1]-SX[i])*.75)

    if LOD >= 2:
        guard_x.discard(SX[14])
    if LOD >= 4:
        for i in (11, 17, 22):
            guard_x.discard(SX[i])

    full_x = set(SX)
    lower_x = set(SX)
    inside_x = set(SX)
    deck_x = set(SX)

    if LOD >= 2:
        lower_x = {SX[i] for i in
                   (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 13,
                    15, 17, 18, 19, 20, 21, 22, 23, 24)}
        inside_x = {SX[i] for i in
                    (0, 2, 4, 6, 8, 9, 10, 12, 13, 15, 16,
                     18, 19, 20, 21, 23, 24)}
        deck_x = set(inside_x)

    if LOD >= 3:
        lower_x = {SX[i] for i in
                   (0, 1, 2, 3, 4, 5, 6, 7, 9, 11, 13,
                    15, 17, 19, 20, 22, 23, 24)}
        full_x = {SX[i] for i in
                  (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12,
                   13, 15, 16, 18, 19, 20, 21, 22, 23, 24)}

    if LOD >= 5:
        lower_x = {SX[i] for i in
                   (0, 2, 3, 4, 5, 6, 7, 9, 11, 13,
                    15, 17, 19, 21, 23, 24)}
        inside_x = {SX[i] for i in
                    (0, 3, 6, 9, 10, 12, 13, 15, 16,
                     18, 19, 20, 21, 24)}
        deck_x = {SX[i] for i in
                  (0, 3, 6, 9, 12, 15, 18, 20, 22, 24)}

    if LOD >= 7:
        lower_x = {SX[i] for i in
                   (0, 2, 4, 6, 8, 11, 14, 17, 19, 21, 23, 24)}
        deck_x = {SX[i] for i in (0, 4, 8, 12, 16, 20, 24)}

    port_indices = (9, 12, 15, 18, 20)
    port_intervals = {(SX[i], SX[i+1]) for i in port_indices}
    port_x = {q for pair in port_intervals for q in pair}

    def section(x):
        x, w, b, wl, sheer, deck, keel, rake = station(x)
        h = sheer-deck
        thick = min(.067, b*.72)
        capin = min(.112, w*.91)

        def point(t, offset=0):
            blend = max(0, min(1, t/h))
            breadth = max(.003, b+(w-b)*blend+offset)
            return (x-stem_rake(x)*blend, breadth, deck+t)

        half = [
            (x+rake, 0, keel),
            (x+rake*.94, wl*.359, keel*.899),
            (x+rake*.78, wl*.667, keel*.660),
            (x+rake*.59, wl*.861, keel*.430),
            (x+rake*.38, wl*.969, keel*.193),
            (x+rake*.245, wl, 0),
            point(.034), point(.160),
            point(h-.286), point(h-.265, .042),
            point(h-.179, .044), point(h-.161),
            point(h-.085), point(h-.077, .037),
            point(h-.009, .037), point(h+.005, -capin),
            point(h-.087, -thick),
            point(.160, -thick), point(-.001, -thick),
            (x, 0, deck+.056)
        ]
        return half+[(xx, -yy, zz) for xx, yy, zz in reversed(half[1:-1])]

    ws = [.12, .10, .09, .11, .16, .24, .31, .26, .53,
          .95, .98, .70, .46, .92, 1, .93, .43, .28, .61, .16]
    ds = [.08, .08, .08, .10, .12, .33, .38, .31, .51,
          .35, .33, .60, .44, .41, .21, .23, .42, .58, .96, .13]

    ge = {8: -.133, 9: -.086, 10: 0, 11: .048,
          12: -.109, 13: -.068, 14: 0, 15: .149, 16: .246}
    sections = {}
    paths = []
    lookup = []
    halfmats = [HULL]*19
    for j in (8, 9, 10, 12, 13, 14, 15):
        halfmats[j] = BLACK
    for j in (16, 17):
        halfmats[j] = CABIN
    halfmats[18] = DECK
    mats = halfmats+list(reversed(halfmats))

    hd = [.18, .21, .24, .27, .44, .96, 1, 1, 1,
          1, 1, 1, 1, 1, 1, .96, .82, .82, .5]
    details = hd+list(reversed(hd))
    ridges = {0, 18, 20}
    for j in range(8, 17):
        ridges.add(j)
        ridges.add(38-j)

    for j in range(38):
        k = min(j, 38-j)
        if 8 <= k <= 16:
            xs = guard_x
        elif k <= 5:
            xs = lower_x
        elif k in (6, 7):
            xs = full_x | port_x
        elif k in (17, 18):
            xs = inside_x | port_x
        else:
            xs = deck_x

        path = []
        ids = {}
        for x in sorted(xs):
            if x not in sections:
                sections[x] = section(x)
            p = sections[x][j]
            factor = .9+.16*random.random()
            if k in (6, 7, 8, 11, 12):
                for fitting in (-4.80, -3.89, -1.82, .56, 1.25,
                                2.95, 3.47, 4.28, 4.49, 5.09):
                    factor += .36*math.exp(-((x-fitting)/.28)**2)
            if p[1] > 0 and k in (8, 9, 10, 11):
                factor *= 1.18

            vi = vert(p, plank_course(p[0], p[2]),
                      min(1, ws[k]*factor), min(1, ds[k]*factor),
                      guard_edge=ge.get(k, 1.0),
                      guard_id=1.0 if 12 <= k <= 16 else 0.0)
            path.append((x, vi))
            ids[x] = vi

        paths.append(path)
        lookup.append(ids)
        if j in ridges:
            for a, b in zip(path, path[1:]):
                sharp(a[1], b[1])

    for j in range(38):
        k = (j+1) % 38
        a, b = paths[j], paths[k]
        ia = ib = 0
        while ia < len(a)-1 or ib < len(b)-1:
            xa = a[ia+1][0] if ia+1 < len(a) else 100.0
            xb = b[ib+1][0] if ib+1 < len(b) else 100.0
            va, vb = a[ia][1], b[ib][1]
            if abs(xa-xb) < 1e-8:
                ids = (va, vb, b[ib+1][1], a[ia+1][1])
                skip = (j in (6, 17, 20, 31) and
                        (a[ia][0], xa) in port_intervals)
                ia += 1
                ib += 1
                if skip:
                    continue
            elif xa < xb:
                ids = (va, vb, a[ia+1][1])
                ia += 1
            else:
                ids = (va, vb, b[ib+1][1])
                ib += 1
            face(ids, mats[j], details[j])

    for left, right in sorted(port_intervals):
        for a, b in ((6, 17), (31, 20)):
            aa, bb = (a+1) % 38, (b+1) % 38
            r = {j: lookup[j][left] for j in (a, aa, b, bb)}
            t = {j: lookup[j][right] for j in (a, aa, b, bb)}
            quads = (
                (r[a], r[aa], r[b], r[bb]),
                (t[aa], t[a], t[bb], t[b]),
                (t[a], r[a], r[bb], t[bb]),
                (r[aa], t[aa], t[b], r[b])
            )
            for q in quads:
                face(q, HULL, 1)
                for i in range(4):
                    sharp(q[i], q[(i+1) % 4])
                    VW[q[i]] = .98
                    VG[q[i]] = .94

    def hull_end(ids, reverse):
        def endface(indices, material=HULL, detail=.88):
            seq = [ids[j % 38] for j in indices]
            seq = list(dict.fromkeys(seq))
            if len(seq) >= 3:
                face(reversed(seq) if reverse else seq, material, detail)

        for j in range(6):
            endface((j, j+1, 38-j-1, 38-j), HULL, .24 if j < 4 else .88)

        endface((6, 18, 19, 20, 32), HULL, .91)
        for mirror in (False, True):
            def index(j):
                return (38-j) % 38 if mirror else j

            strips = (
                (6, 7, 17, 18), (7, 8, 16, 17),
                (8, 9, 10, 11, 12, 16), (12, 13, 14, 15, 16)
            )
            for k, strip in enumerate(strips):
                seq = [index(j) for j in strip]
                if mirror:
                    seq.reverse()
                endface(seq, BLACK if k == 3 else HULL, .94)

        for j in range(38):
            sharp(ids[j], ids[(j+1) % 38])

    hull_end([path[0][1] for path in paths], True)
    hull_end([path[-1][1] for path in paths], False)

    for s in (-1, 1):
        for x in FRAME_X:
            if LOD >= 2 and -2.60 < x < 1.34:
                continue
            if LOD >= 4 and x < -3.33:
                continue
            if LOD >= 7 and x in (-2.55, 1.49, 3.11):
                continue
            st = station(x)
            beam((x, s*(st[2]-.076), st[5]-.014),
                 (x, s*(st[1]-.078), st[4]-.057),
                 .068, .061, CABIN, .79, X)

    transom = []
    ys = (-1.014, -.55, 0, .55, 1.014) if LOD < 2 else (-1.014, 0, 1.014)
    for y in ys:
        t = abs(y)/1.014
        z = .557+.056*(1-t)
        h = 1.302+.012*(1-t)
        x = 5.891+.008*(1-t)
        transom.append([
            (x-.098, y, z-.047), (x+.003, y, z-.047),
            (x+.006, y, h-.260), (x+.036, y, h-.246),
            (x+.036, y, h-.169), (x+.006, y, h-.155),
            (x+.006, y, h-.083), (x+.034, y, h-.074),
            (x+.034, y, h+.002), (x-.122, y, h+.002),
            (x-.122, y, h-.073), (x-.080, y, h-.086)
        ])
    loft(transom, HULL,
         sides=(CABIN, HULL, BLACK, BLACK, BLACK, HULL,
                BLACK, BLACK, BLACK, BLACK, BLACK, CABIN),
         ridges=range(12),
         guard_edges=[[1, 1, -.110, -.077, 0, .033,
                       -.106, -.076, 0, .156, .231, .280]
                      for _ in transom],
         guard_ids=[[0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1]
                    for _ in transom],
         wears=[[.24, .71, .72, .96, .92, .52, .64, .93,
                 .92, .67, .53, .28] for _ in transom])

    stem = []
    for x, z, width, depth in (
        (-5.155, -.187, .071, .111), (-5.330, -.130, .085, .136),
        (-5.648, .005, .096, .143), (-5.758, .530, .109, .126),
        (-5.820, 1.143, .127, .129), (-5.910, 2.105, .148, .140)
    ):
        stem.append([(x-.020, -width/2, z), (x+depth, -width/2, z),
                     (x+depth, width/2, z), (x-.020, width/2, z)])
    loft(stem, HULL, bands=(RED, RED, HULL, HULL, HULL),
         caps=(RED, BLACK), ridges=range(4),
         wears=[[.97, .41, .43, .96] for _ in stem])

    keel = []
    for x, top, bottom, b in (
        (-5.220, -.110, -.251, .052), (-5.110, -.190, -.397, .057),
        (-4.912, -.324, -.628, .063), (-4.560, -.540, -.927, .071),
        (-3.510, -.820, -1.172, .079), (-2.070, -.950, -1.285, .085),
        (.550, -.950, -1.337, .089), (2.790, -.770, -1.312, .080),
        (4.090, -.500, -1.216, .066), (4.413, -.407, -1.158, .063),
        (4.600, -.360, -1.090, .058)
    ):
        keel.append([(x, -b, top), (x, -b, bottom+.028),
                     (x, -b*.60, bottom), (x, b*.60, bottom),
                     (x, b, bottom+.028), (x, b, top)])
    loft(keel, RED, .15, ridges=(0, 1, 4, 5))

    rod((4.08, 0, -.878), (4.99, 0, -.882), .043, STEEL, 8, .15)
    turned((4.63, 0, -.88), (4.94, 0, -.88),
           [(0, .057), (.30, .090), (.77, .079), (1, .035)],
           BRONZE, 9, .19)

    for j in range(3):
        angle = TAU*j/3+.36
        radial = Vector((0, math.cos(angle), math.sin(angle)))
        tangent = Vector((0, -math.sin(angle), math.cos(angle)))
        c = Vector((4.78, 0, -.88))
        blade = []
        for dist, width, bend in ((.041, .032, 0),
                                  (.174, .087, .036), (.274, .044, .070)):
            mid = c+radial*dist+tangent*bend
            v = tangent*width+X*.032
            q = X*.011
            blade.append([mid-v-q, mid+v-q, mid+v+q, mid-v+q])
        loft(blade, BRONZE, .19, ridges=range(4))

    rod((5.19, 0, -.10), (5.19, 0, -1.13), .045, STEEL, 7, .15)
    rudder = []
    for z, front, back, w in (
        (-1.187, 5.140, 5.550, .026), (-1.170, 5.115, 5.608, .029),
        (-1.117, 5.096, 5.665, .032), (-1.040, 5.090, 5.690, .033),
        (-.480, 5.090, 5.650, .038), (-.339, 5.107, 5.550, .034),
        (-.256, 5.130, 5.410, .029)
    ):
        rudder.append([(front, -w, z), (back, -w*.47, z),
                       (back, w*.47, z), (front, w, z)])
    loft(rudder, RED, .18, ridges=range(4))


# ---------------------------------------------------------------------------
# Wheelhouse, trunk cabin, varnished lights and doors
# ---------------------------------------------------------------------------

def window(c, u, v, width, height, seed):
    c = Vector(c)
    u, v = Vector(u).normalized(), Vector(v).normalized()
    normal = u.cross(v).normalized()
    rings, coords, wears, dirt = [], [], [], []

    stages = [(-.020, 0, .103), (.044, .045, .077), (.027, .065, .058)]
    if LOD == 0:
        stages = [(-.020, 0, .103), (.044, .027, .089),
                  (.032, .053, .067), (.027, .065, .058)]

    for k, (offset, inset, radius) in enumerate(stages):
        pts = rounded(width-2*inset, height-2*inset, radius, WINDOW_STEPS)
        rings.append([c+normal*offset+u*a+v*b for a, b in pts])
        coords.append(pts)
        wears.append([.83 if k == 1 else .21 for a, b in pts])
        dirt.append([max(0, min(1, -b*2.2)) for a, b in pts])

    bands = (FRAME, FRAME, RUBBER) if len(stages) == 4 else (FRAME, RUBBER)
    loft(rings, FRAME, bands=bands, caps=(FRAME, GLASS),
         creases=tuple(range(1, len(stages)-1)),
         coords=coords, wears=wears, dirt=dirt, variation=seed)


def handle(c, u, v):
    c, u, v = Vector(c), Vector(u).normalized(), Vector(v).normalized()
    n = u.cross(v).normalized()
    rod(c-n*.024, c+n*.040, .032, BRASS, 7)
    pipe([c+n*.025, c+n*.067, c+n*.071+u*.157,
          c+n*.050+u*.171], .014, BRASS, 5)


def door(c, u, width=.805, height=1.914, seed=.6):
    c = Vector(c)
    u = Vector(u).normalized()
    v = UP
    n = u.cross(v).normalized()

    outer = rect(c-n*.025, u, v, width+.082, height+.063, .055)
    rim = rect(c+n*.049, u, v, width+.052, height+.040, .049)
    inner = rect(c+n*.066, u, v, width, height, .042)
    loft([outer, rim, inner], FRAME, bands=(FRAME, FRAME),
         caps=(FRAME, CABIN), creases=(1,))

    window(c+n*.065+v*.452, u, v, width-.112, .755, seed)
    panel(c+n*.074-v*.460, u, v, width-.131, .570,
          .026, .045, WOOD, 1)
    handle(c+n*.079-u*(width*.365)-v*.064, u, v)

    for z in (-.698, .681):
        p = c+n*.068+u*(width*.488)+v*z
        rod(p-v*.070, p+v*.070, .023, GALV, 6)

    p = c+n*.079-u*(width*.40)-v*.690
    rod(p-n*.026, p+n*.035, .027, BRASS, 6)
    beam(p+n*.036-u*.021, p+n*.036+u*.105, .026, .032, BRASS)


def wheelhouse():
    trunk = []
    for z, fore, aft, w, r in (
        (.454, -4.265, -2.399, 1.650, .225),
        (1.474, -4.323, -2.387, 1.746, .235),
        (1.552, -4.358, -2.355, 1.825, .244),
        (1.605, -4.331, -2.373, 1.790, .235)
    ):
        trunk.append(rect(((fore+aft)/2, 0, z), X, Y, aft-fore, w, r,
                          2 if LOD < 2 else 1))
    loft(trunk, CABIN, bands=(CABIN, WOOD, ROOF),
         caps=(CABIN, ROOF), creases=(1, 2))

    if LOD < 3:
        pad((-3.525, 0, 1.642), .857, 1.193, .098, .096, WOOD, .68)
        pad((-3.525, 0, 1.705), .782, 1.120, .052, .080, GREEN, .68)

    for s in (-1, 1):
        for x in (-3.756, -3.106):
            turned((x, s*.833, 1.236), (x, s*.909, 1.236),
                   [(0, .145), (.84, .149), (1, .112)],
                   BRASS, 12, 1, bands=(BRASS, RUBBER),
                   caps=(BRASS, GLASS), creases=(1,))

    shell = []
    for z, fore, aft, w, r in (
        (.372, -2.631, 1.325, 2.256, .171),
        (1.592, -2.670, 1.317, 2.285, .177),
        (1.697, -2.693, 1.313, 2.307, .179),
        (2.814, -2.788, 1.301, 2.307, .185),
        (2.951, -2.804, 1.316, 2.340, .194)
    ):
        shell.append(rect(((fore+aft)/2, 0, z), X, Y,
                          aft-fore, w, r, 2 if LOD < 3 else 1))
    loft(shell, CABIN, bands=(CABIN, WOOD, CABIN, WOOD),
         caps=(GREEN, ROOF), creases=(1, 2, 3))

    roof = []
    for x, b, dz in (
        (-3.038, 1.061, -.021), (-2.995, 1.190, -.008),
        (-2.867, 1.284, 0), (-2.720, 1.310, 0),
        (1.176, 1.310, 0), (1.326, 1.284, -.002),
        (1.448, 1.190, -.009), (1.482, 1.067, -.018)
    ):
        roof.append([
            (x, -b+.035, 2.885+dz), (x, -b, 2.925+dz),
            (x, -b, 2.994+dz), (x, -b+.033, 3.018+dz),
            (x, -b*.53, 3.047+dz), (x, 0, 3.061+dz),
            (x, b*.53, 3.047+dz), (x, b-.033, 3.018+dz),
            (x, b, 2.994+dz), (x, b, 2.925+dz),
            (x, b-.035, 2.885+dz)
        ])
    loft(roof, WOOD, .58,
         sides=(WOOD, WOOD, ROOF, ROOF, ROOF, ROOF,
                ROOF, ROOF, WOOD, WOOD, WOOD),
         ridges=(0, 1, 2, 3, 7, 8, 9, 10),
         wears=[[.48, .82, .95, .69, .21, .12, .21, .69, .95, .82, .48]
                for _ in roof])

    front_v = Vector((-.085, 0, 1)).normalized()
    front_x = -2.693-(2.265-1.697)*.085
    for y, seed in ((-.671, .41), (0, .09), (.671, .76)):
        window((front_x-.002, y, 2.265), (0, -1, 0),
               front_v, .628, .917, seed)

    for s in (-1, 1):
        u = (-s, 0, 0)
        for k, (x, width) in enumerate(((-2.145, .792),
                                        (-1.295, .788), (.808, .621))):
            seed = ((.19, .65, .83) if s < 0 else (.37, .78, .59))[k]
            window((x, s*1.153, 2.256), u, UP, width, .912, seed)

        door((-.214, s*1.147, 1.636), u, .841, 1.935,
             .54 if s < 0 else .87)

        for x1, x2 in ((-2.528, -.702), (.273, 1.143)):
            beam((x1, s*1.145, .668), (x2, s*1.145, .668),
                 .058, .092, WOOD, 1, Y)

        for x1, x2 in ((-2.570, -.739), (.300, 1.106)):
            pipe([(x1, s*1.105, 1.625), (x1, s*1.221, 1.625),
                  (x2, s*1.221, 1.625), (x2, s*1.105, 1.625)],
                 .022, GALV, 5, 1)

        pad((-.214, s*1.248, .576), .878, .278, .093, .036, OAK, .97)
        for xx in (-.510, .082):
            beam((xx, s*1.151, .426), (xx, s*1.320, .550),
                 .047, .052, MACHINE, .92, X)

    door((1.315, -.226, 1.623), Y, .763, 1.906, .69)
    window((1.310, .637, 2.246), Y, UP, .633, .818, .93)

    for y in (-.671, .671):
        rod((-2.766, y, 2.763), (-2.854, y, 2.763), .026, STEEL, 6)
        rod((-2.846, y, 2.761), (-2.772, y+.111, 2.152), .009, STEEL, 4)
        rod((-2.773, y-.101, 2.137),
            (-2.775, y+.263, 2.164), .013, RUBBER, 4)


# ---------------------------------------------------------------------------
# Guard rails, ladder and roof equipment
# ---------------------------------------------------------------------------

def stanchion(a, b, r=.018, d=1.0, welded=True):
    length = (Vector(b)-Vector(a)).length
    if welded and LOD < 2:
        turned(a, b, [(0, r*1.92), (.025/length, r*2.12),
                      (.044/length, r), (1, r)],
               GALV, 5, d, creases=(1, 2), foot=True)
    elif welded and LOD < 4:
        turned(a, b, [(0, r*1.93), (.040/length, r), (1, r)],
               GALV, 5, d, creases=(1,), foot=True)
    else:
        turned(a, b, [(0, r*1.14), (1, r)], GALV, 5, d, foot=True)


def rails():
    for s in (-1, 1):
        bow = []
        for x in (-5.805, -5.259, -4.195, -2.789):
            p = rail_at(x, s)
            if x < -5.7:
                p.x = -5.862
                p.y = s*.036
            top = p+UP*.474
            stanchion(p-UP*.018, top, .018, .96, x > -5.7)
            bow.append(top)
        pipe(bow, .020, GALV, 6, .96)
        pipe([p-UP*.225 for p in bow], .012, GALV, 5, .93)

        aft = []
        for x in (1.326, 2.550, 3.779, 4.997):
            p = rail_at(x, s)
            q = p+UP*.385
            stanchion(p-UP*.017, q, .018, 1)
            aft.append(q)
        pipe(aft, .019, GALV, 6)
        pipe([p-UP*.193 for p in aft], .012, GALV, 5)

        roofrail = []
        for x in (-2.820, -.740, 1.340):
            p = Vector((x, s*1.050, 2.998))
            top = Vector((x, s*1.050, 3.500))
            stanchion(p, top, .017, .34, False)
            roofrail.append(top)
        pipe(roofrail, .017, GALV, 5, .32)
        pipe([p-UP*.233 for p in roofrail], .012, GALV, 4, .32)

    rod((-5.862, -.045, 2.579), (-5.862, .045, 2.579),
        .020, GALV, 5, .91)
    rod((-2.82, -1.061, 3.500), (-2.82, 1.061, 3.500),
        .017, GALV, 5, .34)
    rod((-2.82, -1.061, 3.267), (-2.82, 1.061, 3.267),
        .012, GALV, 4, .32)

    for y in (-1.091, -.711):
        pipe([(1.548, y, .407), (1.590, y, .607),
              (1.590, y, 2.819), (1.408, y, 2.993)],
             .024, GALV, 6, .93)
        rod((1.292, y, 1.695), (1.596, y, 1.695), .017, GALV, 5, .89)
    for i in range(7):
        z = .660+i*.303
        rod((1.591, -1.102, z), (1.591, -.700, z),
            .017, GALV, 5, .93)


def roof_equipment():
    for y in (-.875, -.311):
        pad((.724, y, 3.087), .470, .078, .106, 0, STEEL, .49)

    turned((.724, -1.006, 3.270), (.724, -.067, 3.270),
           [(0, .126), (.046, .193), (.125, .227),
            (.875, .227), (.954, .193), (1, .126)], RAFT, -14, .58)

    turned((1.132, .853, 3.005), (1.132, .853, 4.223),
           [(0, .132), (.069, .132), (.090, .087),
            (.885, .087), (.905, .108), (1, .108)],
           STEEL, 10, .39, bands=(GALV, GALV, STEEL, STEEL, STEEL),
           creases=(1, 2, 3, 4), foot=True)
    rod((1.132, .853, 4.185), (1.132, .853, 4.310),
        .050, STEEL, 7, .30)
    turned((1.132, .853, 4.279), (1.132, .853, 4.399),
           [(0, .173), (.25, .178), (1, .069)],
           GALV, 10, .36, creases=(1,))

    rod((-1.125, 0, 3.020), (-1.125, 0, 4.246),
        .056, WHITE, 8, .32, .045)
    rod((-1.127, 0, 3.762), (-.907, 0, 3.846),
        .032, GALV, 5, .29)
    turned((-1.115, 0, 4.183), (-1.115, 0, 4.383),
           [(0, .130), (.18, .175), (.76, .174), (1, .140)],
           WHITE, 9, .32)
    pad((-1.115, 0, 4.416), .174, 1.080, .094, .039, WHITE, .31)

    rod((-2.468, -.698, 3.025), (-2.468, -.698, 3.256),
        .048, GALV, 7, .66)
    rod((-2.468, -.845, 3.215), (-2.468, -.551, 3.215),
        .023, GALV, 6, .63)
    for s in (-1, 1):
        beam((-2.463, -.698+s*.136, 3.187),
             (-2.463, -.698+s*.136, 3.368), .032, .031, GALV, .62)
    rod((-2.463, -.850, 3.336), (-2.463, -.545, 3.336),
        .027, GALV, 7, .61)
    turned((-2.310, -.698, 3.339), (-2.656, -.698, 3.374),
           [(0, .072), (.17, .124), (.80, .142),
            (.91, .151), (1, .146), (.966, .124)],
           WHITE, -14, .69, bands=(WHITE, WHITE, STEEL, GALV, RUBBER),
           caps=(WHITE, LENS), creases=(2, 3, 4))

    rod((-2.309, .665, 3.025), (-2.309, .665, 3.168),
        .026, GALV, 6, .53)
    turned((-2.113, .665, 3.177), (-2.720, .665, 3.190),
           [(0, .052), (.21, .051), (.39, .029), (.72, .049),
            (1, .112), (.977, .096), (.74, .041)],
           GALV, -14, .57, caps=(GALV, STEEL),
           bands=(STEEL, GALV, GALV, GALV, GALV, STEEL),
           creases=(1, 4, 5))

    for s in (-1, 1):
        pad((-2.456, s*1.161, 3.055), .273, .165,
            .087, .025, WOOD, .63)
        turned((-2.456, s*1.158, 3.092), (-2.456, s*1.158, 3.247),
               [(0, .074), (.19, .079), (.76, .079), (1, .061)],
               STEEL, 8, .63,
               bands=(STEEL, NAVRED if s < 0 else NAVGREEN, STEEL),
               creases=(1, 2))

    rod((1.072, .384, 3.020), (1.085, .384, 4.838),
        .020, GALV, 5, .27, .009)


# ---------------------------------------------------------------------------
# Mast, folded trolling poles, stays and bell cords
# ---------------------------------------------------------------------------

def bell(p):
    p = Vector(p)
    rod(p+UP*.009, p-UP*.055, .013, BRASS, 5, .93)
    turned(p-UP*.034, p-UP*.178,
           [(0, .022), (.15, .041), (.65, .050),
            (1, .078), (.98, .063), (.76, .048)],
           BRASS, 11, .96, caps=(BRASS, STEEL), creases=(3, 4))
    rod(p-UP*.130, p-UP*.207, .013, BRASS, 5, .93)


def bell_cord(a, b, s):
    a, b = Vector(a), Vector(b)
    control_a = a+Vector((-.073, -s*.105, .177))
    control_b = b+Vector((-.166, -s*.058, -.298))
    points = bezier(a, control_a, control_b, b, 11)
    pipe(points, .009, ROPE, -4, .98)


def rigging():
    turned((-.985, 0, 3.001), (-.798, 0, 6.892),
           [(0, .127), (.043, .127), (.052, .083),
            (.78, .063), (.863, .070), (1, .049)],
           WHITE, 10, .29, bands=(GALV, GALV, WHITE, WOOD, WHITE),
           creases=(1, 2, 4))
    rod((-.834, -.956, 6.333), (-.834, .956, 6.333),
        .046, WOOD, 8, .26)

    for s in (-1, 1):
        rod((-.855, 0, 5.906), (-.834, s*.704, 6.338),
            .020, GALV, 5, .25)
        pad((-.830, s*.741, 6.389), .241, .278, .062, 0, STEEL, .25)
        turned((-.830, s*.741, 6.398), (-.830, s*.741, 6.647),
               [(0, .102), (.15, .112), (.75, .107), (1, .076)],
               GALV, 8, .25, bands=(STEEL, LENS, GALV), creases=(1, 2))
        cable((-.824, s*.899, 6.330), (-2.676, s*1.050, 3.500),
              .026, .008, LINE, .25, 2)
        cable((-.829, s*.720, 6.321), (1.340, s*1.050, 3.500),
              .035, .009, LINE, .25, 2)
        cable((-.806, 0, 6.817), (-.828, s*.902, 6.342),
              .010, .008, LINE, .23, 2)

    rod((-.800, 0, 6.848), (-.800, 0, 7.555),
        .040, GALV, 7, .22, .030)
    turned((-.800, 0, 7.461), (-.800, 0, 7.673),
           [(0, .070), (.22, .087), (.74, .087), (1, .059)],
           WHITE, 8, .22, bands=(GALV, LENS, WHITE))

    for y, top in ((-.741, 8.557), (.741, 8.224),
                   (-.940, 7.961), (.940, 7.687)):
        rod((-.834, y, 6.307), (-.798, y, top),
            .0115, GALV, 4, .18, .006)

    for s in (-1, 1):
        foot = Vector((1.475, s*1.330, .448))
        head = Vector((3.438, s*1.405, 8.275))
        delta = head-foot

        def pole(t):
            return foot+delta*t

        pad((1.478, s*1.330, .492), .322, .255, .153,
            .041, STEEL, .96)
        for y in (1.245, 1.415):
            beam((1.478, s*y, .525), (1.540, s*y, .857),
                 .066, .086, MACHINE, .98)
        rod((1.545, s*1.183, .755), (1.545, s*1.475, .755),
            .040, GALV, 8, .98)

        if LOD < 3:
            profile = [(0, .079), (.046, .091), (.083, .091), (.091, .066),
                       (.397, .061), (.713, .050), (.952, .037),
                       (.985, .041), (1, .034)]
            bands = (STEEL, GALV, STEEL, WOOD, WOOD, WOOD, GALV, STEEL)
            creases = (1, 2, 3, 6, 7)
        else:
            profile = [(0, .079), (.083, .091), (.091, .066),
                       (.713, .050), (.952, .037), (1, .034)]
            bands = (STEEL, GALV, WOOD, WOOD, GALV)
            creases = (1, 2, 4)

        turned(foot, head, profile, WOOD, 10, .33,
               bands=bands, creases=creases)

        for t, radius in ((.120, .079), (.739, .060), (.965, .051)):
            rod(pole(t-.005), pole(t+.005), radius, GALV, 7, .33)

        p = pole(.739)
        r = p+Vector((.507, s*.065, .024))
        rod(p-X*.060, r, .025, GALV, 5, .30)
        cable(pole(.963), r, .020, .009, LINE, .24, 2)
        cable(r, pole(.157), .027, .009, LINE, .29, 2)

        rod(head+Vector((0, -.046, -.033)),
            head+Vector((0, .046, -.033)), .065, STEEL, 8, .27)
        rod(head+Vector((0, -.056, -.033)),
            head+Vector((0, .056, -.033)), .022, BRASS, 6, .27)

        cross = Vector((-.830, s*.853, 6.365))
        cable(cross, head, .072+(.017 if s > 0 else 0),
              .012, LINE, .26, 3)
        cable((-.866, s*.041, 5.480), head-UP*.108,
              .105, .008, ROPE, .26, 3)
        cable((-.808, 0, 6.860), pole(.740), .084, .007, LINE, .24, 2)

        aft_eye = Vector((4.877, s*1.270, 1.389))
        high = head+Vector((.013, s*.018, -.045))
        cable(high, aft_eye, .077, .012, LINE, .34, 3)

        guide = Vector((4.187, s*1.416, 1.651))
        rod((4.187, s*1.390, 1.564), guide, .018, GALV, 5, .98)
        cable(r, guide, .060, .009, ROPE, .35, 3)

        eye = pole(.111)+Vector((-.112, -s*.081, 0))
        rod(pole(.111), eye, .017, GALV, 5, .81)
        cable(high, eye, .035, .007, LINE, .30, 2)

        rail = rail_at(1.249, s)
        post = rail+Vector((0, -s*.025, .163))
        pad((1.249, rail.y, rail.z+.039), .325, .105,
            .103, .024, STEEL, 1)
        rod((1.248, rail.y, rail.z-.012), post, .028, GALV, 6, .99)
        rod((1.047, post.y, post.z), (1.454, post.y, post.z),
            .025, GALV, 6, .99)

        upper = pole(.735)+Vector((-.082, -s*.055, -.032))
        lower = post+Vector((.003, -s*.035, .037))
        rod(pole(.735), upper, .015, GALV, 5, .55)
        rod(post, lower, .019, GALV, 5, .92)
        anchor = lower.lerp(upper, .158)
        cable(anchor, upper, .047, .010, LINE, .62, 3)

        bell_point = anchor+Vector((-.081, -s*.036, .016))
        rod(anchor, bell_point, .012, BRASS, 5, .95)
        bell(bell_point)
        bell_cord(lower, bell_point-UP*.199, s)

        spring_a = anchor.lerp(upper, .030)
        spring_b = anchor.lerp(upper, .077)
        turned(spring_a, spring_b,
               [(0, .016), (.13, .031), (.87, .031), (1, .016)],
               GALV, 6, .72, bands=(STEEL, GALV, STEEL), creases=(1, 2))

        cable((1.365, post.y, post.z), pole(.115),
              .026, .010, ROPE, .92, 2)
        rod((4.842, s*1.270, 1.185), aft_eye,
            .021, GALV, 6, .98)


# ---------------------------------------------------------------------------
# Fish hatch, processing troughs, trolling gurdies and floats
# ---------------------------------------------------------------------------

def hatch(x, y, length, width, bottom, height, big=True):
    steps = 3 if big else 2
    levels = [
        (bottom-.022, .012, .107),
        (bottom+height*.65, 0, .113),
        (bottom+height*.83, -.014, .119),
        (bottom+height, -.006, .113),
        (bottom+height+.019, .054, .084)
    ]
    if LOD >= 2:
        levels.pop(2)
    rings = []
    for z, inset, radius in levels:
        rings.append(rect((x, y, z), X, Y, length-2*inset,
                          width-2*inset, radius, steps))
    n = len(rings[0])
    rim = OAK if big else GALV
    bands = (GREEN, rim, rim, GREEN) if len(rings) == 5 else (GREEN, rim, GREEN)
    loft(rings, GREEN, .86, bands=bands, caps=(GREEN, HATCH),
         creases=tuple(range(1, len(rings)-1)),
         wears=[[.26 if i == 0 else .48 if i == len(rings)-1 else .96]*n
                for i in range(len(rings))])

    z = bottom+height+.022
    for s in (-1, 1):
        yy = y+s*(width*.5-.126)
        pipe([(x-.083, yy, z-.013), (x-.083, yy, z+.031),
              (x+.083, yy, z+.031), (x+.083, yy, z-.013)],
             .012, GALV, 5, .99)
        yy = y+s*width*.286
        rod((x-length*.5+.015, yy-.066, z-.029),
            (x-length*.5+.015, yy+.066, z-.029),
            .018, GALV, 6, .98)


def tray(a, b, width, height, d=.98):
    a, b = Vector(a), Vector(b)
    along = (b-a).normalized()
    across = Vector((-along.y, along.x, 0)).normalized()
    section = [
        (-width*.50, height), (-width*.53, height-.024),
        (-width*.45, .012), (-width*.39, 0),
        (width*.39, 0), (width*.45, .012),
        (width*.53, height-.024), (width*.50, height),
        (width*.46, height), (width*.415, .033),
        (-width*.415, .033), (-width*.46, height)
    ]
    rings = [[p+across*t+UP*z for t, z in section] for p in (a, b)]
    loft(rings, TROUGH, d, ridges=range(12),
         dirt=[[.18, .24, .37, .37, .38, .32, .22, .15,
                .53, .92, .95, .56] for _ in rings])
    for p in (a, b):
        panel(p+UP*(height*.49), across, UP,
              width*.954, height*.99, .028,
              .021 if LOD < 2 else 0, TROUGH, d)
    if LOD < 3:
        for t in (.16, .52, .86):
            p = a.lerp(b, t)
            beam(p-across*width*.44-UP*.013,
                 p+across*width*.44-UP*.013, .036, .043, STEEL, d)


def gurdy(x, y, z, s):
    pad((x, y, z-.326), .405, .350, .090, .041, MACHINE, 1)
    for yy in (-.143, .143):
        beam((x-.117, y+yy, z-.310), (x, y+yy, z+.024),
             .056, .085, MACHINE)
        beam((x+.119, y+yy, z-.310), (x, y+yy, z+.024),
             .056, .080, MACHINE)

    if LOD < 2:
        profile = [(0, .169), (.10, .181), (.15, .139), (.23, .120),
                   (.77, .120), (.85, .139), (.90, .181), (1, .169)]
        bands = (GALV, STEEL, STEEL, LINE, STEEL, STEEL, GALV)
    else:
        profile = [(0, .169), (.10, .181), (.19, .120),
                   (.81, .120), (.90, .181), (1, .169)]
        bands = (GALV, STEEL, LINE, STEEL, GALV)

    turned((x, y-.155, z), (x, y+.155, z),
           profile, STEEL, -14, 1, bands=bands,
           creases=tuple(range(1, len(profile)-1)))

    for k in (-1, 1):
        rod((x, y+k*.136, z), (x, y+k*.200, z), .070, MACHINE, 8)
        rod((x, y+k*.193, z), (x, y+k*.223, z), .032, BRASS, 7)

    a = Vector((x, y-s*.221, z))
    b = a+Vector((.111, 0, .113))
    beam(a, b, .025, .034, GALV)
    rod(b+Y*(s*.012), b-Y*(s*.108), .021, WOOD, 6)
    cable((x, y, z+.115), (4.877, s*1.270, 1.389),
          .026, .007, LINE, .98, 2)


def fishing_gear():
    hatch(3.420, 0, 1.376, 1.199, .458, .184)
    hatch(4.650, -.530, .658, .625, .493, .133, False)

    pad((1.896, .578, .575), .732, .815, .276, .074, MACHINE, .88)
    for y in (.269, .889):
        panel((1.896, y, .848), X, UP, .530, .425, .056,
              .108, GREEN, .96)
    turned((1.896, .283, .913), (1.896, .875, .913),
           [(0, .214), (.060, .224), (.105, .155),
            (.895, .155), (.940, .224), (1, .214)],
           GALV, -14, .98, bands=(GALV, STEEL, ROPE, STEEL, GALV),
           creases=(1, 2, 3, 4))
    rod((1.896, .192, .913), (1.896, .965, .913),
        .049, BRASS, 8, .98)

    for s in (-1, 1):
        a = Vector((1.392, s*1.397, 1.430))
        b = Vector((4.282, s*1.194, 1.487))
        tray(a, b, .433, .143)
        for t in (.039, .398, .784, .973):
            p = a.lerp(b, t)
            st = station(p.x)
            foot = Vector((p.x, s*(st[1]-.073), st[4]-.090))
            beam(foot, p+UP*.017, .043, .052, STEEL, .98)

        x, y = 4.704, s*1.038
        st = station(x)
        beam((x, s*(st[1]-.061), st[4]-.081),
             (x, s*.828, 1.157), .121, .107, GREEN, .98)
        beam((x, s*1.255, .738), (x, s*.872, 1.158),
             .064, .075, GREEN, .96)
        gurdy(x, y, 1.472, s)

    tray((5.352, -.852, 1.176), (5.352, .861, 1.194),
         .420, .178, .99)
    for y in (-.724, .724):
        beam((5.830, y, 1.034), (5.365, y, 1.206),
             .059, .057, GREEN, .94)
        beam((5.352, y, .515), (5.352, y, 1.192),
             .051, .055, GALV, .93)

    float_tops = []
    for k, x in enumerate((3.452, 3.803, 4.159, 4.511)):
        y = .817+(.017 if k % 2 else -.012)
        z = deck_z(x, y)+.151
        axis = Vector((.080*(k-1.4), .15*(-1)**k, 1)).normalized()
        c = Vector((x, y, z))
        oval(c, axis, .151, .332, ORANGE if k in (0, 3) else FLOAT,
             12 if LOD < 2 else -6, .93)
        rod(c+axis*.142, c+axis*.189, .033, RUBBER, 6, .94)
        float_tops.append(c+axis*.173)
    pipe([Vector((3.225, .864, deck_z(3.225, .864)+.006))]+float_tops+
         [Vector((4.730, .823, deck_z(4.730, .823)+.006))],
         .011, ROPE, 4, .89)


# ---------------------------------------------------------------------------
# Mooring fittings, bow roller and anchor
# ---------------------------------------------------------------------------

def cleat(p, direction=(1, 0, 0), scale=1.0):
    p = Vector(p)
    u = Vector(direction).normalized()
    v = UP.cross(u).normalized()
    panel(p+UP*(.012*scale), u, v, .254*scale, .097*scale,
          .039*scale, 0, GALV)
    for s in (-1, 1):
        a = p+u*(s*.065*scale)
        rod(a, a+UP*(.081*scale), .024*scale, GALV, 5)
    pipe([p-u*(.172*scale)+UP*(.103*scale),
          p-u*(.089*scale)+UP*(.083*scale),
          p+u*(.089*scale)+UP*(.083*scale),
          p+u*(.172*scale)+UP*(.103*scale)], .025*scale, GALV, 5)


def fairlead(p):
    p = Vector(p)
    pad(p+UP*.011, .294, .104, .043, 0, STEEL)
    for k in (-1, 1):
        a = p+Vector((k*.101, 0, .015))
        turned(a, a+Vector((-k*.027, 0, .128)),
               [(0, .030), (.72, .033), (1, .043)],
               GALV, 7, 1, creases=(1,), foot=True)


def mooring():
    for s in (-1, 1):
        for x, scale in ((-3.891, .93), (3.470, .91), (5.086, .99)):
            cleat(rail_at(x, s)-UP*.007, (1, -s*.105, 0), scale)
        for x in (-4.798, 4.278):
            fairlead(rail_at(x, s)-UP*.008)

        bx, by = -4.735, s*.327
        z = deck_z(bx, by)
        pad((bx, by, z+.012), .345, .204, .095,
            .031 if LOD < 2 else 0, STEEL, .96)
        for k in (-1, 1):
            a = (bx+k*.094, by, z+.032)
            b = (bx+k*.094, by, z+.327)
            profile = ([(0, .057), (.17, .063), (.23, .046),
                        (.82, .046), (1, .066)] if LOD < 2 else
                       [(0, .057), (.82, .046), (1, .066)])
            turned(a, b, profile, STEEL, 8, .98,
                   creases=tuple(range(1, len(profile)-1)), foot=True)

    pad((-5.476, 0, 1.926), .486, .767, .081, .069, WOOD, .96)
    for s in (-1, 1):
        beam((-5.305, s*.135, 1.957), (-5.802, s*.135, 2.028),
             .047, .155, GALV, 1, Y)

    turned((-5.733, -.167, 2.019), (-5.733, .167, 2.019),
           [(0, .093), (.157, .098), (.260, .063),
            (.740, .063), (.843, .098), (1, .093)],
           STEEL, 11, 1, creases=(1, 2, 3, 4))
    rod((-5.733, -.187, 2.019), (-5.733, .187, 2.019), .028, GALV, 7)
    beam((-5.830, 0, 1.426), (-5.711, 0, 2.076), .077, .082, STEEL)
    rod((-5.854, -.246, 1.462), (-5.854, .246, 1.462), .043, STEEL, 8)

    for s in (-1, 1):
        rings = []
        for x, y, z, width, depth in (
            (-5.851, .056, 1.467, .078, .067),
            (-5.888, .149, 1.444, .152, .081),
            (-5.866, .238, 1.548, .112, .063),
            (-5.788, .296, 1.668, .036, .035)
        ):
            rings.append([(x-depth/2, s*(y-width/2), z),
                          (x+depth/2, s*(y-width/2), z),
                          (x+depth/2, s*(y+width/2), z),
                          (x-depth/2, s*(y+width/2), z)])
        loft(rings, STEEL, ridges=range(4))

    pipe([(-5.727, 0, 2.045), (-5.505, 0, 2.089),
          (-5.270, 0, 1.882), (-4.987, 0, 1.420),
          (-4.751, 0, 1.183)], .027, STEEL, 6, .97)
    pad((-4.752, 0, .976), .338, .365, .255, .032, GREEN, .94)
    turned((-4.751, -.189, 1.170), (-4.751, .189, 1.170),
           [(0, .088), (.12, .130), (.25, .111),
            (.74, .111), (.88, .132), (1, .089)],
           GALV, 9, .96, bands=(GALV, STEEL, STEEL, STEEL, GALV))


# ---------------------------------------------------------------------------
# Dockside fenders
# ---------------------------------------------------------------------------

def fenders():
    specs = [
        (-3.955, 1.672, 1.070, .326, .699, ORANGE, -.115),
        (-1.819, 1.746, .539, .132, .474, FLOAT, .073),
        (.563, 1.834, .553, .137, .482, ORANGE, -.052),
        (2.955, 1.719, .438, .131, .433, FLOAT, .092),
        (4.493, 1.792, .915, .372, .751, ORANGE, .125)
    ]
    for i, (x, y, z, radius, length, mat, tilt) in enumerate(specs):
        c = Vector((x, y, z))
        big = i in (0, 4)
        axis = Vector((tilt, -.094-.015*(i % 3), 1)).normalized()
        a, b = c-axis*length/2, c+axis*length/2

        if big:
            if LOD < 2:
                profile = [(0, radius*.190), (.068, radius*.510),
                           (.213, radius*.821), (.370, radius*.969),
                           (.505, radius), (.683, radius*.933),
                           (.840, radius*.731), (.945, radius*.436),
                           (1, radius*.184)]
            else:
                profile = [(0, radius*.190), (.105, radius*.620),
                           (.274, radius*.906), (.505, radius),
                           (.737, radius*.883), (.915, radius*.544),
                           (1, radius*.184)]
            n = -14
        else:
            profile = [(0, radius*.286), (.105, radius*.768),
                       (.226, radius), (.752, radius),
                       (.891, radius*.779), (1, radius*.298)]
            n = 12 if LOD < 2 else -6

        turned(a, b, profile, mat, n, 1)
        neck = b+axis*(.073 if big else .062)
        turned(b-axis*.020, neck,
               [(0, radius*.258), (.57, radius*.218), (1, radius*.146)],
               RUBBER, 8, 1)

        tie = rail_at(x-tilt*.46, 1)
        hook = tie+Vector((0, -.047, .008))
        if big and neck.z >= tie.z-.025:
            outboard = Vector((neck.x-.030, neck.y-.130, neck.z+.081))
            pipe([tie+Vector((0, -.020, -.064)), hook,
                  tie+Vector((0, .072, .035)), outboard,
                  neck-axis*.019], .017, ROPE, 6, 1)
        else:
            mid = Vector((neck.x-.015, neck.y-.012, (neck.z+tie.z)*.5))
            pipe([tie+Vector((0, -.020, -.064)), hook,
                  tie+Vector((0, .086, .021)), mid,
                  neck-axis*.012], .015 if big else .011, ROPE, 5, 1)
        if big:
            for sign in (-1, 1):
                anchor_x = x+sign*.222
                st = station(anchor_x)
                inboard = Vector((anchor_x, st[1]-.036, st[4]-.186))
                out = c+Vector((sign*radius*.49, -radius*.65, radius*.342))
                cable(inboard, out, .033, .013, ROPE, .99, 2)


# ---------------------------------------------------------------------------
# Working coils. Six-sided sections and 24 stations per revolution.
# ---------------------------------------------------------------------------

def horizontal_coil(c, rx, ry, turns, radius, mat, phase,
                    mode="hatch", seed=0.0):
    c = Vector(c)
    steps = 24*turns
    pts = []
    for j in range(steps+1):
        rev = j/24
        a = phase+TAU*rev
        eccentric = (.026*math.sin(2*a+.37+seed) +
                     .014*math.sin(3*a+.72+seed) +
                     .008*math.cos(5*a+.17))
        drift_x = radius*.75*math.sin(rev*1.84+seed)
        drift_y = radius*.54*math.cos(rev*2.18+.31+seed)
        radial = radius*(.67*math.sin(rev*1.76+seed)+.19*math.cos(a+.31))
        xx = c.x+drift_x+(rx+radial)*(1+eccentric)*math.cos(a)
        yy = c.y+drift_y+(ry+radial)*(1-eccentric*.69)*math.sin(a)
        lap = int(math.floor(rev))
        f = rev-lap
        climb = max(0, min(1, (f-.69)/.31))
        climb = climb*climb*(3-2*climb)
        stack = lap+climb
        irregular = radius*(.085*math.sin(2*a+.57+seed) +
                            .105*math.sin(3*a+.73*rev))
        zz = c.z+stack*radius*1.89+irregular
        if mode == "stern":
            zz = deck_z(xx, yy)+radius*.87+stack*radius*1.89+irregular
        pts.append(Vector((xx, yy, zz)))

    first, last = pts[0], pts[-1]
    if mode == "hatch":
        start = Vector((3.206, -.126, .677))
        entry = bezier(start, (3.178, -.230, .676),
                       first-(pts[1]-first)*1.15, first, 4)
        exit_path = bezier(last, last+(last-pts[-2])*1.32,
                           (3.859, -.375, .716),
                           (4.014, -.334, .684), 5, False)
        exit_path += bezier(exit_path[-1], (4.129, -.295, .655),
                            (4.112, -.244, .541),
                            (4.254, -.205, deck_z(4.254, -.205)+radius),
                            5, False)
    elif mode == "stern":
        start = Vector((4.891, .221, deck_z(4.891, .221)+radius))
        entry = bezier(start, (4.835, .138, start.z),
                       first-(pts[1]-first)*1.13, first, 4)
        exit_path = bezier(last, last+(last-pts[-2])*1.23,
                           (5.145, .672, .651),
                           (5.153, .874, .725), 5, False)
        exit_path += bezier(exit_path[-1], (5.160, 1.091, .858),
                            (5.069, 1.135, 1.301),
                            (5.054, 1.191, 1.315), 6, False)
    else:
        start = c+Vector((-.054, -.014, .004))
        entry = bezier(start, c+Vector((-.083, -.046, .006)),
                       first-(pts[1]-first)*.83, first, 3)
        exit_path = bezier(last, last+(last-pts[-2])*.93,
                           c+Vector((.135, .088, .071)),
                           c+Vector((.084, .024, .078)), 4, False)

    pipe(entry[:-1]+pts+exit_path, radius, mat, -6,
         .99 if mode != "tote" else .87)


def hanging_coil():
    radius = .0132
    turns = 3
    pts = []
    for j in range(24*turns+1):
        rev = j/24
        a = TAU*rev+.24
        ca, sa = math.cos(a), math.sin(a)
        vertical = (1-ca)*.5
        rx = .136+.011*math.sin(rev*1.72+.33)
        taper = .71+.35*vertical
        xx = 2.674+rx*sa*taper+.010*math.sin(2*a+.42*rev)
        zz = 1.504-(.525+.022*math.sin(rev*1.81+.18))*vertical
        zz += .006*math.sin(3*a+.33*rev)
        yy = -1.579-.105*math.sin(PI*vertical*.76)
        yy -= .0242*rev
        yy += .0055*math.sin(2*a+.6*rev)
        pts.append(Vector((xx, yy, zz)))

    first, last = pts[0], pts[-1]
    entry = bezier((2.564, -1.677, 1.039),
                   (2.557, -1.667, 1.307),
                   (2.557, -1.573, 1.512), first, 7)
    exit_path = bezier(last, last+(last-pts[-2])*.90,
                       (2.854, -1.691, 1.362),
                       (2.839, -1.730, 1.145), 6, False)
    exit_path += bezier(exit_path[-1],
                        (2.830, -1.737, 1.064),
                        (2.871, -1.736, .976),
                        (2.858, -1.732, .905), 4, False)
    pipe(entry[:-1]+pts+exit_path, radius, ROPE, -6, 1)

    p = rail_at(2.662, -1)+UP*.385
    seizing = bezier(p+Vector((-.037, .012, -.067)),
                     p+Vector((-.055, -.149, .085)),
                     p+Vector((.044, -.160, .063)),
                     p+Vector((.039, -.061, -.083)), 7)
    pipe(seizing, .010, ROPE, -4, .99)


# ---------------------------------------------------------------------------
# Deck-supported equipment, hanging oilskins and loose fishing gear
# ---------------------------------------------------------------------------

def bucket(x, y, radius, height, mat, direction):
    bottom = deck_z(x, y)-.010
    profile = [(0, radius*.81), (.87, radius*.974),
               (1, radius*1.04), (.985, radius*.927),
               (.105, radius*.735)]
    turned((x, y, bottom), (x, y, bottom+height),
           profile, mat, -14, .95,
           bands=(mat, GALV, mat, mat),
           caps=(mat, RUBBER), creases=(1, 2, 3))

    c = Vector((x, y, bottom+height*.84))
    a = Vector((math.cos(direction), math.sin(direction), 0))
    b = UP.cross(a)
    points = []
    for j in range(7):
        angle = PI*j/6
        points.append(c-a*(radius*.945*math.cos(angle))+
                      b*(.083*math.sin(angle))+UP*(.176*math.sin(angle)))
    pipe(points, .008, GALV, 4, .99)


def open_tote(x, y):
    z = deck_z(x, y)-.014
    rings = []
    for h, w, b, radius in (
        (0, .521, .349, .059), (.251, .599, .421, .061),
        (.280, .625, .449, .066), (.291, .573, .400, .055),
        (.035, .481, .311, .047)
    ):
        rings.append(rect((x, y, z+h), X, Y, w, b, radius))
    loft(rings, TOTE, .91, creases=(1, 2, 3),
         caps=(TOTE, TOTE),
         wears=[[.34]*8, [.57]*8, [.98]*8, [.76]*8, [.23]*8],
         dirt=[[.32]*8, [.18]*8, [.10]*8, [.31]*8, [.96]*8])


def oilskins():
    hook = Vector((1.405, .338, 1.962))
    pipe([(1.292, .338, 1.990), (1.405, .338, 1.990),
          (1.421, .338, 2.028)], .014, GALV, 5, 1)

    rings, wrinkles, dirt, wear = [], [], [], []
    count = 24
    levels = (
        (1.067, 1.448, .383, .115, .333, .046, .026),
        (1.216, 1.447, .379, .129, .326, .022, .025),
        (1.526, 1.438, .363, .151, .312, .013, .022),
        (1.791, 1.431, .352, .151, .319, .010, .017),
        (1.887, 1.423, .342, .134, .303, .008, .012),
        (1.979, 1.410, .338, .057, .083, .004, .005)
    )

    for k, (z, cx, cy, depth, width, sag, amplitude) in enumerate(levels):
        ring, folds, grim, worn = [], [], [], []
        for j in range(count):
            a = TAU*j/count
            t = k/(len(levels)-1)
            phase = 6*a+.22*math.sin(a*2+.37)+.31*t
            fold = math.cos(phase)
            irregular = .78+.22*math.sin(3*a+.37)
            radial = amplitude*fold*irregular
            xx = cx+(depth*.5+radial)*math.cos(a)
            yy = cy+(width*.5+radial*.59)*math.sin(a)
            xx += .008*math.sin(2*a+.39*k)
            yy += .007*math.sin(3*a+.21*k)
            zz = z+sag*math.sin(3*a+.38)+.006*math.cos(5*a+.27)
            ring.append((xx, yy, zz))
            folds.append(.50-.50*fold)
            grim.append(.96 if k == 0 else .40 if k == 1 else .09)
            worn.append(.77 if k in (0, 4) else .23)
        rings.append(ring)
        wrinkles.append(folds)
        dirt.append(grim)
        wear.append(worn)

    loft(rings, OILSKIN, .99, variations=wrinkles,
         dirt=dirt, wears=wear, capdetail=.73)

    for s in (-1, 1):
        sleeve = []
        sleeve_dirt = []
        sleeve_levels = (
            (1.211 if s < 0 else 1.294, 1.501, .355+s*.197, .034, .044),
            (1.264 if s < 0 else 1.345, 1.507, .350+s*.198, .042, .050),
            (1.468, 1.515, .348+s*.206, .047, .055),
            (1.642, 1.496, .345+s*.179, .053, .060),
            (1.802, 1.459, .343+s*.140, .062, .072),
            (1.866, 1.431, .342+s*.108, .055, .067)
        )
        for k, (z, x, y, rx, ry) in enumerate(sleeve_levels):
            ring = []
            for j in range(7):
                a = TAU*j/7
                crease = .006*math.cos(3*a+.26*k)
                ring.append((x+(rx+crease)*math.cos(a),
                             y+(ry+crease)*math.sin(a),
                             z+.010*math.sin(a+.38*k)))
            sleeve.append(ring)
            sleeve_dirt.append([.85 if k == 0 else .31 if k == 1 else .08]*7)
        loft(sleeve, OILSKIN, .98, dirt=sleeve_dirt,
             caps=(OILSKIN, OILSKIN))

    collar = []
    for h, w, depth, cx in (
        (1.902, .174, .088, 1.428), (1.951, .153, .096, 1.429),
        (1.989, .111, .058, 1.419), (1.974, .075, .035, 1.416)
    ):
        collar.append([(cx+depth*.5*math.cos(TAU*j/8),
                        .338+w*.5*math.sin(TAU*j/8),
                        h+.011*math.cos(TAU*j/8+.37))
                       for j in range(8)])
    loft(collar, OILSKIN, .99, creases=(1, 2),
         caps=(OILSKIN, RUBBER))
    rod(hook-UP*.043, hook+UP*.034, .016, ROPE, 4, .98)


def forward_tarp():
    rings = []
    for k, (z, w, h, shift) in enumerate((
        (1.594, .902, 1.256, -.003),
        (1.697, .885, 1.225, .009),
        (1.774, .784, 1.085, .025),
        (1.824, .618, .879, .041)
    )):
        ring = []
        outline = rounded(w, h, .129, 2 if LOD < 3 else 1)
        for j, (a, b) in enumerate(outline):
            angle = TAU*j/len(outline)
            xx = -3.525+a+shift+.012*math.sin(3*angle+.4*k)
            yy = b-.019+.014*math.sin(4*angle+.73*k)
            zz = z+(.026 if k == 0 else .012)*math.sin(3*angle+.71*k)
            ring.append((xx, yy, zz))
        rings.append(ring)

    n = len(rings[0])
    loft(rings, TARP, .87,
         wears=[[.84]*n, [.46]*n, [.36]*n, [.23]*n])

    for x in (-3.774, -3.279):
        pipe([(x, -.611, 1.586), (x, -.590, 1.720),
              (x, -.423, 1.822), (x, .395, 1.820),
              (x, .567, 1.713), (x, .595, 1.585)],
             .011, ROPE, 4, .94)


def flashers():
    for i in range(4):
        x = 4.644+.009*i
        y = -.539+.018*i
        z = .648+.011*i
        angle = (-.21, -.085, .065, .167)[i]
        u = Vector((math.cos(angle), math.sin(angle), 0))
        v = UP.cross(u)
        rings = []
        for a, width, rise in ((-.179, .041, .009),
                               (.028, .065, 0),
                               (.169, .038, .019)):
            center = Vector((x, y, z+rise))+u*a
            rings.append([center-v*width-UP*.006,
                          center+v*width-UP*.006,
                          center+v*width+UP*.006,
                          center-v*width+UP*.006])
        loft(rings, FLASH if i % 2 == 0 else BRASS, .99, ridges=range(4))

    pts = bezier((4.476, -.516, .664), (4.321, -.363, .685),
                 (4.637, -.244, .640), (4.804, -.472, .693), 9)
    pipe(pts, .0065, LINE, 4, .98)


def working_clutter():
    forward_tarp()
    oilskins()
    bucket(2.194, -.474, .157, .309, WHITE, .48)
    bucket(2.463, -.177, .145, .282, TOTE, -.62)
    open_tote(3.188, -.950)
    flashers()

    horizontal_coil((3.357, -.053, .677), .304, .244,
                    3, .0175, HOSE, 5.34, "hatch", .43)
    hanging_coil()
    horizontal_coil((5.010, .265, deck_z(5.010, .265)+.012),
                    .217, .191, 3, .017, ROPE, .48, "stern", 1.14)

    tz = deck_z(3.188, -.950)+.032
    if LOD < 5:
        horizontal_coil((3.184, -.955, tz), .149, .093,
                        3, .009, LINE, .13, "tote", 2.72)
    else:
        lead = bezier((3.021, -.995, tz), (3.097, -.804, tz+.028),
                      (3.303, -1.082, tz+.040), (3.349, -.928, tz+.015), 9)
        pipe(lead, .009, LINE, -6, .86)


# ---------------------------------------------------------------------------
# Triangle budgeting and visible secondary fittings
# ---------------------------------------------------------------------------

def checkpoint():
    return len(V), len(F), TRIS


def rollback(state):
    global TRIS
    nv, nf, nt = state
    for array in (V, VC, VW, VG, VU, VV, VR, VE, VI):
        del array[nv:]
    for array in (F, FM, FD):
        del array[nf:]
    TRIS = nt
    for e in [e for e in SHARP if e[0] >= nv or e[1] >= nv]:
        SHARP.discard(e)


def attempt(fn):
    state = checkpoint()
    fn()
    if TRIS <= LIMIT:
        return True
    rollback(state)
    return False


def refinements():
    def bolt(p, axis, radius=.014, mat=GALV):
        p = Vector(p)
        axis = Vector(axis).normalized()
        rod(p-axis*.007, p+axis*.014, radius, mat, -6, 1)

    for x, y, z in ((3.420, 0, .663), (4.650, -.530, .646)):
        for s in (-1, 1):
            yy = y+s*(.344 if x < 4 else .171)
            xx = x-(.590 if x < 4 else .251)
            added = attempt(lambda xx=xx, yy=yy, z=z:
                            pad((xx, yy, z), .149, .047, .019,
                                .012, GALV))
            if added:
                attempt(lambda xx=xx, yy=yy, z=z:
                        bolt((xx+.043, yy, z+.005), UP))

    for s in (-1, 1):
        for x in (1.487, 2.573, 3.775, 4.198):
            t = (x-1.392)/(4.282-1.392)
            p = Vector((x, s*(1.397-.203*t+.213),
                        1.430+.057*t+.086))
            attempt(lambda p=p, s=s: bolt(p, (0, s, 0), .013))

        for x, z in ((4.704, 1.472), (1.543, .754)):
            y = s*(1.254 if x > 3 else 1.469)
            attempt(lambda x=x, y=y, s=s, z=z:
                    bolt((x, y, z), (0, s, 0), .025, BRASS))

        attempt(lambda s=s:
                cable((5.349, s*.842, 1.324),
                      (5.830, s*.797, 1.277),
                      .052, .010, ROPE, .93, 4))

    for x in (1.847, 2.670, 3.490, 4.275, 5.121, -2.355, -3.190):
        for s in (-1, 1):
            st = station(x)
            p = Vector((x, s*(st[1]-.080), st[4]-.161))
            attempt(lambda p=p, s=s:
                    pipe([p+Vector((-.038, s*.027, 0)),
                          p+Vector((-.038, -s*.052, .009)),
                          p+Vector((.038, -s*.052, .009)),
                          p+Vector((.038, s*.027, 0))],
                         .011, GALV, 4, .98))

    for x in (1.486, 2.372, 3.110, 3.971, 4.931):
        for s in (-1, 1):
            st = station(x)
            a = (x, s*(st[2]-.198), st[5]-.008)
            b = (x, s*(st[2]-.079), st[5]+.181)
            attempt(lambda a=a, b=b:
                    beam(a, b, .053, .048, GREEN, .82, X))

    for x in (-2.820, -.740, 1.340):
        for s in (-1, 1):
            p = (x, s*1.050, 3.033)
            attempt(lambda p=p: bolt(p, UP, .032))

    for x in (-2.931, -2.245, -1.335, -.432, .485,
              1.352, 2.248, 3.125, 3.932, 4.642):
        for s in (-1, 1):
            st = station(x)
            h = st[4]-st[5]
            breadth = st[2]+(st[1]-st[2])*(h-.218)/h
            p = (x, s*(breadth+.042), st[4]-.218)
            attempt(lambda p=p, s=s:
                    bolt(p, (0, s, 0), .013, STEEL))


def build(q, small, window_steps, lod):
    reset(q, small, window_steps, lod)
    hull()
    wheelhouse()
    rails()
    roof_equipment()
    rigging()
    fishing_gear()
    mooring()
    fenders()
    working_clutter()


quality_levels = (
    (1.00, 4, 3, 0),
    (.90, 4, 3, 1),
    (.80, 4, 3, 1),
    (.70, 4, 3, 1),
    (.64, 3, 3, 1),
    (.58, 3, 3, 1),
    (.52, 3, 3, 1),
    (.47, 3, 3, 1),
    (.66, 3, 3, 2),
    (.58, 3, 3, 2),
    (.52, 3, 3, 2),
    (.46, 3, 3, 2),
    (.40, 3, 3, 2),
    (.55, 3, 2, 2),
    (.48, 3, 2, 2),
    (.40, 3, 2, 2),
    (.34, 3, 2, 2),
    (.48, 3, 2, 3),
    (.40, 3, 2, 3),
    (.34, 3, 2, 3),
    (.27, 3, 2, 3),
    (.40, 3, 2, 4),
    (.31, 3, 2, 4),
    (.24, 3, 2, 4),
    (.42, 3, 2, 5),
    (.36, 3, 2, 5),
    (.31, 3, 2, 5),
    (.24, 3, 2, 5),
    (.33, 3, 2, 6),
    (.24, 3, 2, 6),
    (.24, 3, 2, 7)
)

selected = None
for settings in quality_levels:
    build(*settings)
    if TRIS <= LIMIT:
        selected = settings
        break


def compact_hidden_geometry():
    global TRIS, V, F, FM, FD, SHARP
    global VC, VW, VG, VU, VV, VR, VE, VI

    point_arrays = [VC, VW, VG, VU, VV, VR, VE, VI]
    bm = bmesh.new()

    for p in V:
        bm.verts.new(p)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()

    layers = [
        bm.verts.layers.float.new(key)
        for key in ("course", "chafe", "grime", "local_u", "local_v",
                    "variation", "guard_edge", "guard_id")
    ]
    detail_layer = bm.faces.layers.float.new("detail")

    for i, bv in enumerate(bm.verts):
        for layer, array in zip(layers, point_arrays):
            bv[layer] = array[i]

    for i, ids in enumerate(F):
        poly = bm.faces.new([bm.verts[j] for j in ids])
        poly.material_index = FM[i]
        poly[detail_layer] = FD[i]
        poly.smooth = True

    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        e.smooth = edge(e.verts[0].index, e.verts[1].index) not in SHARP

    bm.normal_update()
    protected = {material_index[k] for k in
                 (BLACK, HULL, FRAME, GLASS, ROPE, HOSE, OILSKIN,
                  TROUGH, RAFT, LENS, HATCH, DECK, ROOF)}
    target = LIMIT-8

    def count_triangles():
        return sum(len(f.verts)-2 for f in bm.faces)

    current = count_triangles()
    for max_detail, max_length in (
        (.30, .120), (.40, .135), (.58, .105),
        (.80, .080), (1.0, .052), (1.0, .090),
        (1.0, .160), (1.0, .300)
    ):
        if current <= target:
            break

        for iteration in range(6):
            if current <= target:
                break
            bm.verts.index_update()
            bm.edges.index_update()
            candidates = []
            for e in bm.edges:
                if len(e.link_faces) != 2:
                    continue
                a, b = e.verts
                if len(a.link_edges) < 3 or len(b.link_edges) < 3:
                    continue
                adjacent = set(a.link_faces) | set(b.link_faces)
                if any(f.material_index in protected for f in adjacent):
                    continue
                if any(f[detail_layer] > max_detail+.0001 for f in adjacent):
                    continue
                length = e.calc_length()
                if length > max_length:
                    continue
                if any(abs(v[layers[6]]) < .4 for v in (a, b)):
                    continue
                if min(a.co.z, b.co.z) < -.20:
                    continue
                if max(a.co.z, b.co.z) > 7.6:
                    continue
                if any(len(f.verts) <= 3 for f in e.link_faces):
                    continue
                if len(a.link_edges) == 3 and len(b.link_edges) == 3:
                    if all(len(f.verts) <= 4 for f in adjacent):
                        continue

                score = length*(1+max(f[detail_layer] for f in adjacent))
                candidates.append((score, e.index, e))

            if not candidates:
                break
            candidates.sort(key=lambda item: (item[0], item[1]))
            chosen = []
            excluded = set()
            for score, idx, e in candidates:
                if len(chosen)*2 >= current-target:
                    break
                if not e.is_valid:
                    continue
                a, b = e.verts
                if a in excluded or b in excluded:
                    continue
                na = {q.other_vert(a) for q in a.link_edges}
                nb = {q.other_vert(b) for q in b.link_edges}
                if na & nb:
                    continue
                chosen.append(e)
                excluded.update(na)
                excluded.update(nb)
                excluded.add(a)
                excluded.add(b)

            if not chosen:
                break

            bmesh.ops.collapse(bm, edges=chosen, uvs=False)
            bm.normal_update()
            new_count = count_triangles()
            if new_count >= current:
                break
            current = new_count

    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    V = [tuple(v.co) for v in bm.verts]
    arrays = [[float(v[layer]) for v in bm.verts] for layer in layers]
    VC, VW, VG, VU, VV, VR, VE, VI = arrays
    F = [tuple(v.index for v in f.verts) for f in bm.faces]
    FM = [f.material_index for f in bm.faces]
    FD = [float(f[detail_layer]) for f in bm.faces]
    SHARP = {edge(e.verts[0].index, e.verts[1].index)
             for e in bm.edges if not e.smooth}
    TRIS = sum(len(f)-2 for f in F)
    bm.free()


if selected is None:
    compact_hidden_geometry()
    selected = quality_levels[-1]

assert TRIS <= LIMIT, "DockBoatC exceeded its triangle allowance"

refinements()
assert TRIS <= LIMIT


# ---------------------------------------------------------------------------
# Single static mesh, smooth curved surfaces and outward closed shells
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("DockBoatC")
mesh.from_pydata(V, [], F)
mesh.update(calc_edges=True)

for m in materials:
    mesh.materials.append(m)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = FM[i]
    polygon.use_smooth = True

sharp_attr = mesh.attributes.get("sharp_edge")
if sharp_attr is None:
    sharp_attr = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
sharp_attr.data.foreach_set(
    "value",
    [edge(e.vertices[0], e.vertices[1]) in SHARP for e in mesh.edges]
)

for name, domain, values in (
    ("detail", "FACE", FD),
    ("course", "POINT", VC),
    ("chafe", "POINT", VW),
    ("grime", "POINT", VG),
    ("local_u", "POINT", VU),
    ("local_v", "POINT", VV),
    ("variation", "POINT", VR),
    ("guard_edge", "POINT", VE),
    ("guard_id", "POINT", VI)
):
    attribute = mesh.attributes.new(name, "FLOAT", domain)
    attribute.data.foreach_set("value", values)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.verts.ensure_lookup_table()
bm.verts.index_update()

for e in bm.edges:
    e.smooth = edge(e.verts[0].index, e.verts[1].index) not in SHARP

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

visited = set()
for seed in bm.faces:
    if seed in visited:
        continue
    group = []
    stack = [seed]
    visited.add(seed)
    while stack:
        f = stack.pop()
        group.append(f)
        for e in f.edges:
            for other in e.link_faces:
                if other not in visited:
                    visited.add(other)
                    stack.append(other)

    origin = group[0].verts[0].co.copy()
    volume = 0.0
    for f in group:
        points = [vertex.co-origin for vertex in f.verts]
        a = points[0]
        for j in range(1, len(points)-1):
            volume += a.dot(points[j].cross(points[j+1]))
    if volume < 0:
        bmesh.ops.reverse_faces(bm, faces=group)

bm.normal_update()

assert all(len(e.link_faces) == 2 for e in bm.edges), \
    "A non-manifold edge was found in DockBoatC"

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= LIMIT
assert mesh.attributes["detail"].domain == "FACE"
assert mesh.attributes["detail"].data_type == "FLOAT"

boat = bpy.data.objects.new("DockBoatC", mesh)
bpy.context.scene.collection.objects.link(boat)
boat.location = (0.0, 0.0, 0.0)
boat.rotation_euler = (0.0, 0.0, 0.0)
boat.scale = (1.0, 1.0, 1.0)

boat["triangle_count"] = len(mesh.loop_triangles)
boat["waterline_z"] = 0.0
boat["texture_resolution"] = 2048
boat["texture_sets"] = 1
boat["bow_direction"] = "-X"
boat["centreline_y"] = CY

bpy.context.view_layer.objects.active = boat
boat.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-7.1, -8.1, 1.3), (7.1, -2.5, 6), 1), ((-12.1, -2.1, 1.3), (-6.5, 2.1, 6), 1), ((-6.1, -7.1, -3.4), (6.1, -2.6, -0.4), 0.35), ((-7.1, 2.5, 1.3), (7.1, 8.1, 6), 1), ((6.5, -2.1, 1.3), (12.1, 2.1, 6), 1), ((-6.1, 2.6, -3.4), (6.1, 7.1, -0.4), 0.35), ((-6.1, -2.1, -5.4), (6.1, 2.1, -2.4), 0.35), ((-9.1, -5.1, 14), (9.1, 5.1, 18), 0.5)]
