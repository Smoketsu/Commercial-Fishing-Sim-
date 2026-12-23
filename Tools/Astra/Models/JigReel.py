import bpy
import bmesh
import mathutils
import math
import random

random.seed(731904)

V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI

X_AXIS = V((1.0, 0.0, 0.0))
Y_AXIS = V((0.0, 1.0, 0.0))
Z_AXIS = V((0.0, 0.0, 1.0))

AXLE = V((0.0, 0.030, 0.160))

PAINT = 0
ALUMINIUM = 1
STEEL = 2
IRON = 3
WOOD = 4
MONO = 5
GUIDE = 6
THREAD = 7

CRANK_ANGLE = 1.415
CRANK_LENGTH = 0.084
CRANK_Y = AXLE.y + CRANK_LENGTH * math.cos(CRANK_ANGLE)
CRANK_Z = AXLE.z + CRANK_LENGTH * math.sin(CRANK_ANGLE)


# ---------------------------------------------------------------------------
# Shared bake material
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("JigReel_Atlantic_Working_Gear")
mat.use_nodes = True
mat.diffuse_color = (0.16, 0.22, 0.19, 1.0)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_rows = {}


def node(node_type, label="", column=0):
    n = nodes.new(node_type)
    row = node_rows.get(column, 0)
    node_rows[column] = row + 1
    n.location = (column * 235, -row * 190)
    if label:
        n.label = label
    return n


def put(socket, value):
    if isinstance(value, (tuple, list, int, float)):
        socket.default_value = value
    else:
        links.new(value, socket)


def attr(name):
    n = node("ShaderNodeAttribute", name, -12)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector"]


def separate(vector, column=-11):
    n = node("ShaderNodeSeparateXYZ", "", column)
    put(n.inputs[0], vector)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine(x, y, z, column=-9):
    n = node("ShaderNodeCombineXYZ", "", column)
    put(n.inputs[0], x)
    put(n.inputs[1], y)
    put(n.inputs[2], z)
    return n.outputs[0]


def scalar(op, a, b=None, c=None, column=-4, clamp=False):
    n = node("ShaderNodeMath", "", column)
    n.operation = op
    n.use_clamp = clamp
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if c is not None:
        put(n.inputs[2], c)
    return n.outputs[0]


def add(a, b):
    return scalar('ADD', a, b)


def sub(a, b):
    return scalar('SUBTRACT', a, b)


def mul(a, b):
    return scalar('MULTIPLY', a, b)


def maximum(a, b):
    return scalar('MAXIMUM', a, b)


def minimum(a, b):
    return scalar('MINIMUM', a, b)


def saturate(a):
    return scalar('MULTIPLY', a, 1.0, clamp=True)


def absolute(a):
    return scalar('ABSOLUTE', a)


def sine(a):
    return scalar('SINE', a)


def power(a, b):
    return scalar('POWER', a, b)


def remap(a, low, high):
    return saturate(mul(sub(a, low), 1.0 / (high - low)))


def lerp(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def vector_math(op, a, b=None, column=-9):
    n = node("ShaderNodeVectorMath", "", column)
    n.operation = op
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    if op in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs["Value"]
    return n.outputs["Vector"]


def vscale(a, weights):
    return vector_math('MULTIPLY', a, weights)


def voffset(a, offset):
    return vector_math('ADD', a, offset)


def noise(vector, scale, detail=3.0, rough=0.63, distortion=0.0):
    n = node("ShaderNodeTexNoise", "Irregular surface variation", -7)
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vector)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], rough)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"]


def mix_color(a, b, factor, label=""):
    n = node("ShaderNodeMixRGB", label, 2)
    n.blend_type = 'MIX'
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def multiply_color(a, b, factor=1.0):
    n = node("ShaderNodeMixRGB", "", 3)
    n.blend_type = 'MULTIPLY'
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]


def rgba(r, g, b):
    return (r, g, b, 1.0)


P = attr("reel_rest")
L = attr("reel_local")
SURFACE = attr("reel_surface")

px, py, pz = separate(P)
lx, ly, lz = separate(L)
kind, edge, recess = separate(SURFACE)


def is_kind(value):
    return scalar('COMPARE', kind, float(value), 0.15)


def ellipsoid(center, radii, inner=0.32, outer=1.0):
    offset = vector_math('SUBTRACT', P, center)
    q = vscale(offset, tuple(1.0 / r for r in radii))
    distance = vector_math('LENGTH', q)
    return sub(1.0, remap(distance, inner, outer))


paint_mask = is_kind(PAINT)
al_mask = is_kind(ALUMINIUM)
steel_mask = is_kind(STEEL)
iron_mask = is_kind(IRON)
wood_mask = is_kind(WOOD)
mono_mask = is_kind(MONO)
guide_mask = is_kind(GUIDE)
thread_mask = is_kind(THREAD)

painted = maximum(paint_mask, guide_mask)
ferrous = maximum(iron_mask, thread_mask)
hard_surface = sub(1.0, maximum(wood_mask, mono_mask))

broad = noise(P, 14.0, 3.6, 0.67, 0.31)
patch = noise(voffset(P, (0.714, -0.159, 1.827)), 59.0, 4.5, 0.71, 0.32)
fine = noise(voffset(P, (-1.731, 0.835, 0.117)), 329.0, 3.1, 0.68)
micro = noise(P, 1860.0, 2.0, 0.61)
salt_noise = noise(voffset(P, (2.123, 0.551, -0.753)), 154.0, 4.0, 0.72, 0.39)

run_vector = vscale(P, (197.0, 225.0, 14.0))
runs = noise(run_vector, 1.0, 3.2, 0.68, 0.23)

scratch_vector = combine(
    mul(add(px, mul(pz, 0.23)), 1030.0),
    mul(add(py, mul(pz, 0.37)), 53.0),
    mul(sub(pz, mul(py, 0.37)), 1480.0)
)
scratch_noise = noise(scratch_vector, 1.0, 1.1, 0.51)

cross_vector = combine(
    mul(add(px, mul(py, 0.17)), 760.0),
    mul(sub(py, mul(pz, 0.84)), 1290.0),
    mul(add(pz, mul(py, 0.84)), 65.0)
)
cross_noise = noise(cross_vector, 1.0, 1.3, 0.48)

scratches = maximum(
    mul(remap(scratch_noise, 0.665, 0.753), remap(patch, 0.39, 0.64)),
    mul(remap(cross_noise, 0.699, 0.787), remap(broad, 0.43, 0.65))
)
scratches = mul(scratches, hard_surface)


# ---------------------------------------------------------------------------
# Casting, old enamel, primer and exposed metal
# ---------------------------------------------------------------------------

foot_region = sub(1.0, remap(pz, 0.0082, 0.0140))
foot_region = mul(foot_region, remap(pz, -0.0010, 0.0010))

foot_edge_x = remap(absolute(px), 0.034, 0.0446)
foot_edge_y = remap(absolute(py), 0.040, 0.0496)
foot_corners = mul(foot_region, mul(foot_edge_x, foot_edge_y))

exposure = add(edge, mul(foot_corners, 0.47))

wear_field = add(
    add(mul(patch, 0.43), mul(fine, 0.27)),
    add(mul(broad, 0.30), mul(exposure, 0.236))
)
wear_field = add(wear_field, mul(scratches, 0.146))

primer = mul(painted, remap(wear_field, 0.670, 0.733))
bare = mul(painted, remap(wear_field, 0.726, 0.805))

groove_rub = mul(guide_mask, remap(edge, 0.87, 1.30))
bare = maximum(bare, groove_rub)

paint_variation = remap(
    add(mul(broad, 0.77), mul(patch, 0.23)), 0.31, 0.69
)

paint_color = mix_color(
    rgba(0.062, 0.095, 0.087),
    rgba(0.185, 0.257, 0.215),
    paint_variation,
    "Weathered marine enamel"
)

primer_color = mix_color(
    rgba(0.115, 0.055, 0.030),
    rgba(0.278, 0.140, 0.071),
    patch
)

cast_metal = mix_color(
    rgba(0.145, 0.160, 0.154),
    rgba(0.433, 0.452, 0.425),
    fine
)

color = mix_color(paint_color, primer_color, primer, "Oxide primer")
color = mix_color(color, cast_metal, bare, "Exposed casting")

# Irregular oxidation, circumferential working marks and scouring on aluminium.
flange_radius = vector_math('LENGTH', combine(0.0, ly, lz))
flange_angle = scalar('ARCTAN2', lz, ly)

scour_phase = add(
    mul(flange_radius, 8720.0),
    add(mul(patch, 3.9), mul(sine(mul(flange_angle, 2.0)), 1.7))
)
scour = mul(
    remap(sine(scour_phase), 0.690, 0.986),
    remap(broad, 0.41, 0.67)
)
scour = mul(scour, al_mask)

oxidation_field = add(
    mul(noise(voffset(P, (0.24, 0.71, -0.31)), 27.0, 3.8, 0.73, 0.48), 0.68),
    mul(salt_noise, 0.32)
)
oxidation = mul(al_mask, remap(oxidation_field, 0.452, 0.657))

al_color = mix_color(
    rgba(0.292, 0.319, 0.324),
    rgba(0.619, 0.663, 0.655),
    remap(add(mul(broad, 0.67), mul(fine, 0.33)), 0.32, 0.69),
    "Salt-weathered aluminium"
)
al_color = mix_color(
    al_color,
    rgba(0.258, 0.294, 0.295),
    mul(oxidation, 0.67)
)
color = mix_color(color, al_color, al_mask)

steel_color = mix_color(
    rgba(0.136, 0.153, 0.151),
    rgba(0.427, 0.468, 0.474),
    remap(add(mul(patch, 0.67), mul(fine, 0.33)), 0.27, 0.73),
    "Worked steel"
)
color = mix_color(color, steel_color, steel_mask)

iron_color = mix_color(
    rgba(0.047, 0.054, 0.052),
    rgba(0.229, 0.238, 0.217),
    remap(add(mul(patch, 0.63), mul(micro, 0.37)), 0.30, 0.72),
    "Blackened fasteners"
)
color = mix_color(color, iron_color, ferrous)

color = mix_color(
    color,
    rgba(0.463, 0.492, 0.453),
    mul(groove_rub, 0.91),
    "Burnished guide groove"
)

metallic = add(
    mul(painted, mul(bare, 0.86)),
    add(mul(al_mask, 0.87), add(mul(steel_mask, 0.91), mul(ferrous, 0.83)))
)
metallic = lerp(metallic, 0.54, oxidation)

roughness = add(0.365, mul(fine, 0.243))
roughness = lerp(roughness, add(0.253, mul(patch, 0.206)), al_mask)
roughness = lerp(roughness, 0.535, oxidation)
roughness = lerp(roughness, add(0.210, mul(fine, 0.217)), steel_mask)
roughness = lerp(roughness, add(0.298, mul(patch, 0.284)), ferrous)
roughness = lerp(roughness, 0.207, groove_rub)


# ---------------------------------------------------------------------------
# Turned hardwood handle
# ---------------------------------------------------------------------------

wood_vector = vscale(L, (22.0, 297.0, 297.0))
wood_noise = noise(wood_vector, 1.0, 3.8, 0.68, 0.29)
wood_fibre = noise(vscale(L, (33.0, 1480.0, 1480.0)), 1.0, 2.3, 0.54)

wood_radius = vector_math(
    'LENGTH',
    combine(0.0, add(ly, 0.0091), sub(lz, 0.0047))
)
wood_phase = add(
    mul(wood_radius, 2840.0),
    add(mul(wood_noise, 8.3), mul(broad, 2.5))
)
grain = add(0.5, mul(sine(wood_phase), 0.5))
wood_value = add(
    mul(wood_noise, 0.46),
    add(mul(grain, 0.24), mul(wood_fibre, 0.30))
)

wood_color = mix_color(
    rgba(0.040, 0.024, 0.014),
    rgba(0.190, 0.118, 0.066),
    remap(wood_value, 0.17, 0.86),
    "Aged hardwood grain"
)

hand_contact = sub(1.0, remap(absolute(sub(lx, 0.046)), 0.009, 0.032))
hand_contact = mul(hand_contact, add(0.59, mul(patch, 0.39)))

wood_color = multiply_color(
    wood_color,
    rgba(0.315, 0.334, 0.302),
    hand_contact
)

wood_end_wear = maximum(
    sub(1.0, remap(lx, 0.012, 0.019)),
    remap(lx, 0.073, 0.081)
)
wood_end_wear = mul(wood_end_wear, remap(fine, 0.34, 0.69))

wood_color = mix_color(
    wood_color,
    rgba(0.270, 0.190, 0.120),
    mul(wood_end_wear, 0.34)
)

color = mix_color(color, wood_color, wood_mask)
roughness = lerp(
    roughness,
    sub(add(0.560, mul(wood_fibre, 0.18)), mul(hand_contact, 0.170)),
    wood_mask
)
metallic = lerp(metallic, 0.0, wood_mask)


# ---------------------------------------------------------------------------
# Wound green-white monofilament
# ---------------------------------------------------------------------------

line_angle = scalar('ARCTAN2', lz, ly)

line_wander = noise(
    vscale(L, (49.0, 5.0, 5.0)), 1.0, 2.6, 0.57
)
line_density = noise(
    vscale(L, (312.0, 3.2, 3.2)), 1.0, 2.1, 0.57
)

line_phase = add(
    mul(lx, TAU / 0.000825),
    add(line_angle, mul(sub(line_wander, 0.5), 3.1))
)

line_wave = add(0.5, mul(sine(line_phase), 0.5))
line_ridge = power(line_wave, 0.54)
line_valley = power(sub(1.0, line_wave), 3.1)

# The occasional crossing return is wider and slightly brighter.
return_phase = add(
    sub(mul(lx, TAU / 0.00565), mul(line_angle, 4.0)),
    mul(line_wander, 3.2)
)
return_strand = mul(
    remap(sine(return_phase), 0.824, 0.992),
    remap(patch, 0.41, 0.62)
)

secondary_phase = add(
    add(mul(lx, TAU / 0.0093), mul(line_angle, 7.0)),
    mul(line_wander, 2.3)
)
secondary_strand = mul(
    remap(sine(secondary_phase), 0.951, 0.998),
    remap(broad, 0.46, 0.67)
)

crossing = maximum(return_strand, mul(secondary_strand, 0.79))
line_detail = maximum(line_ridge, crossing)

line_element = add(
    add(mul(line_ridge, 0.42), mul(line_density, 0.29)),
    add(mul(line_wander, 0.19), mul(fine, 0.10))
)

line_color = mix_color(
    rgba(0.150, 0.195, 0.178),
    rgba(0.560, 0.610, 0.550),
    remap(line_element, 0.12, 0.90),
    "Translucent-looking wound monofilament"
)

line_color = multiply_color(
    line_color,
    rgba(0.430, 0.500, 0.465),
    mul(line_valley, 0.58)
)
line_color = mix_color(
    line_color,
    rgba(0.640, 0.690, 0.630),
    mul(crossing, 0.59)
)
line_color = multiply_color(
    line_color,
    rgba(0.535, 0.644, 0.563),
    mul(recess, 0.65)
)

color = mix_color(color, line_color, mono_mask)

line_roughness = sub(
    add(0.308, mul(line_density, 0.061)),
    mul(line_detail, 0.163)
)
roughness = lerp(roughness, line_roughness, mono_mask)
metallic = lerp(metallic, 0.0, mono_mask)


# ---------------------------------------------------------------------------
# Corrosion, runoff, dried salt, handling marks and squid ink
# ---------------------------------------------------------------------------

rust_sources = [
    ((-0.074, 0.030, 0.137), (0.022, 0.011, 0.048)),
    ((-0.085, 0.030, 0.155), (0.011, 0.015, 0.020)),
    ((0.055, 0.030, 0.143), (0.021, 0.009, 0.039)),
    ((0.065, CRANK_Y, CRANK_Z - 0.011), (0.014, 0.007, 0.023)),
    ((-0.019, -0.0975, 0.086), (0.009, 0.005, 0.025)),
    ((0.005, -0.0975, 0.087), (0.008, 0.005, 0.024)),
    ((0.000, 0.001, -0.044), (0.022, 0.020, 0.027)),
    ((0.000, 0.043, -0.026), (0.017, 0.017, 0.031)),
]

runoff = 0.0
for center, radii in rust_sources:
    runoff = maximum(runoff, ellipsoid(center, radii, 0.23, 1.0))

rust_pattern = add(
    mul(patch, 0.32),
    add(mul(runs, 0.48), mul(fine, 0.20))
)
rust_streaks = mul(runoff, remap(rust_pattern, 0.358, 0.610))

fastener_rust = mul(
    ferrous,
    remap(add(mul(patch, 0.68), mul(fine, 0.32)), 0.407, 0.662)
)
paint_rust = mul(
    mul(bare, painted),
    remap(add(mul(runs, 0.56), mul(patch, 0.44)), 0.492, 0.695)
)

rust = maximum(mul(rust_streaks, 0.89), mul(fastener_rust, 0.87))
rust = maximum(rust, mul(paint_rust, 0.76))
rust = mul(rust, hard_surface)
rust = mul(rust, sub(1.0, mul(groove_rub, 0.95)))

rust_color = mix_color(
    rgba(0.054, 0.016, 0.005),
    rgba(0.323, 0.090, 0.020),
    remap(add(mul(fine, 0.55), mul(patch, 0.45)), 0.30, 0.72),
    "Rust around wet fasteners"
)
color = mix_color(color, rust_color, rust)
metallic = lerp(metallic, 0.020, rust)
roughness = lerp(roughness, 0.756, rust)

corner_field = maximum(
    ellipsoid((-0.023, 0.002, 0.009), (0.044, 0.048, 0.012)),
    ellipsoid((-0.061, 0.030, 0.141), (0.021, 0.033, 0.018))
)
corner_field = maximum(
    corner_field,
    ellipsoid((-0.007, -0.0975, 0.074), (0.034, 0.015, 0.010))
)
corner_field = maximum(
    corner_field,
    ellipsoid((0.000, 0.041, -0.036), (0.021, 0.019, 0.016))
)
corner_field = maximum(
    corner_field,
    ellipsoid((0.045, 0.030, 0.160), (0.012, 0.028, 0.028))
)

cavity = maximum(recess, corner_field)
dirt = mul(mul(cavity, hard_surface), add(0.12, mul(patch, 0.29)))
color = multiply_color(color, rgba(0.240, 0.268, 0.228), dirt)

salt_field = add(
    add(mul(salt_noise, 0.45), mul(fine, 0.19)),
    add(mul(patch, 0.23), mul(micro, 0.13))
)
salt_field = add(
    salt_field,
    add(mul(cavity, 0.146), mul(al_mask, 0.043))
)
salt_field = add(salt_field, mul(oxidation, 0.057))

salt = mul(remap(salt_field, 0.623, 0.744), hard_surface)
salt = mul(salt, sub(1.0, mul(groove_rub, 0.93)))

salt_color = mix_color(
    rgba(0.459, 0.500, 0.451),
    rgba(0.784, 0.818, 0.759),
    micro
)

color = mix_color(color, salt_color, mul(salt, 0.77), "Dried salt deposits")
metallic = lerp(metallic, 0.0, salt)
roughness = lerp(roughness, 0.812, salt)

scratch_strength = mul(
    scratches,
    add(0.16, mul(al_mask, 0.52))
)
scratch_strength = maximum(scratch_strength, mul(scour, 0.24))

color = mix_color(
    color, rgba(0.611, 0.638, 0.602), scratch_strength,
    "Fine scuffs and rubbed edges"
)
roughness = lerp(roughness, 0.251, scratch_strength)

# Years of salt on the side plates: grey-brown film, white bloom eating in, pits, runs from the nut, a rubbed rim.
plate_film = noise(voffset(P, (0.91, -0.44, 0.37)), 21.0, 4.6, 0.72, 0.55)
plate_bloom = noise(voffset(P, (-0.52, 0.83, 1.41)), 47.0, 5.0, 0.76, 0.62)
plate_side = noise(voffset(P, (3.1, 0.2, -0.9)), 8.0, 1.5, 0.50)
rim = remap(flange_radius, 0.0945, 0.0968)
film = mul(al_mask, remap(add(mul(plate_film, 0.72), mul(plate_side, 0.28)), 0.435, 0.600))
film = maximum(film, mul(al_mask, mul(sub(1.0, remap(flange_radius, 0.021, 0.047)), remap(patch, 0.33, 0.58))))
film = mul(film, sub(1.0, mul(rim, 0.85)))
color = mix_color(color, rgba(0.098, 0.098, 0.082), mul(film, 0.66), "Grey-brown film on the side plates")
metallic = lerp(metallic, 0.38, film)
roughness = lerp(roughness, 0.60, film)

run_field = noise(combine(mul(px, 40.0), mul(ly, 330.0), mul(lz, 19.0)), 1.0, 3.0, 0.66, 0.35)
fold = sub(scalar('FLOORED_MODULO', add(flange_angle, PI / 6.0 - 0.032 + TAU), PI / 3.0), PI / 6.0)
hole_y = sub(mul(flange_radius, scalar('COSINE', fold)), 0.0740)
hole_z = mul(flange_radius, sine(fold))
hole_edge = vector_math('LENGTH', combine(0.0, hole_y, hole_z))
hole_rust = mul(mul(al_mask, sub(1.0, remap(hole_edge, 0.0188, 0.0232))), remap(add(mul(patch, 0.55), mul(plate_film, 0.45)), 0.445, 0.585))
hub_rust = mul(mul(al_mask, sub(1.0, remap(flange_radius, 0.0205, 0.0300))), remap(patch, 0.38, 0.60))
light_rust = maximum(mul(hole_rust, 0.72), mul(hub_rust, 0.66))
color = mix_color(color, rgba(0.215, 0.092, 0.036), light_rust, "Light rust at the holes and axle")
metallic = lerp(metallic, 0.12, light_rust)
roughness = lerp(roughness, 0.72, light_rust)
nut_run = mul(sub(1.0, remap(absolute(add(ly, mul(sub(patch, 0.5), 0.016))), 0.004, 0.019)), remap(mul(lz, -1.0), 0.006, 0.018))
nut_run = mul(mul(nut_run, sub(1.0, remap(mul(lz, -1.0), 0.052, 0.094))), mul(al_mask, remap(run_field, 0.40, 0.60)))
color = mix_color(color, rgba(0.175, 0.066, 0.021), mul(nut_run, 0.80), "Rust run from the nut")
metallic = lerp(metallic, 0.10, nut_run)

bloom_field = add(add(mul(plate_bloom, 0.60), mul(salt_noise, 0.25)), add(mul(plate_side, 0.15), mul(rim, 0.012)))
bloom = mul(al_mask, remap(bloom_field, 0.545, 0.615))
bloom = mul(bloom, add(0.45, mul(fine, 0.85)))
color = mix_color(color, rgba(0.520, 0.540, 0.500), mul(bloom, 0.78), "White salt corrosion")
metallic = lerp(metallic, 0.04, bloom)
roughness = lerp(roughness, 0.84, bloom)
pits = mul(al_mask, remap(add(mul(fine, 0.68), mul(plate_bloom, 0.32)), 0.590, 0.650))
color = mix_color(color, rgba(0.060, 0.060, 0.052), mul(pits, 0.62), "Corrosion pits")

arc_band = mul(remap(flange_radius, 0.0760, 0.0815), sub(1.0, remap(flange_radius, 0.0880, 0.0930)))
arc_lines = noise(combine(mul(px, 60.0), mul(flange_radius, 2100.0), mul(flange_angle, 1.1)), 1.0, 2.0, 0.55)
arcs = mul(mul(al_mask, arc_band), mul(remap(arc_lines, 0.50, 0.63), remap(sine(add(flange_angle, mul(plate_side, 5.0))), -0.15, 0.45)))
ring_top = mul(remap(flange_radius, 0.0275, 0.0300), sub(1.0, remap(flange_radius, 0.0405, 0.0430)))
rubbed = mul(mul(al_mask, rim), remap(add(mul(patch, 0.6), mul(fine, 0.4)), 0.36, 0.54))
rubbed = maximum(rubbed, maximum(mul(arcs, 0.85), mul(mul(al_mask, ring_top), mul(remap(patch, 0.46, 0.62), 0.60))))
color = mix_color(color, rgba(0.560, 0.585, 0.570), mul(rubbed, 0.70), "Rim rubbed bright by hands")
metallic = lerp(metallic, 0.92, rubbed)
roughness = lerp(roughness, 0.27, rubbed)

slime = mul(al_mask, remap(noise(combine(mul(px, 30.0), mul(ly, 120.0), mul(lz, 26.0)), 1.0, 3.0, 0.6, 0.9), 0.575, 0.640))
color = mix_color(color, rgba(0.235, 0.225, 0.140), mul(slime, 0.42), "Dried line slime")
roughness = lerp(roughness, 0.24, mul(slime, 0.75))

# Uneven dampness around lower surfaces and the guide.
wet_field = noise(voffset(P, (0.173, 1.127, -0.719)), 34.0, 3.5, 0.63, 0.39)
wet_area = maximum(
    ellipsoid((-0.023, -0.061, 0.081), (0.088, 0.071, 0.057)),
    ellipsoid((0.003, -0.019, 0.008), (0.057, 0.047, 0.016))
)
wet_area = mul(wet_area, remap(wet_field, 0.397, 0.595))
wet_area = mul(wet_area, hard_surface)
wet_area = mul(wet_area, sub(1.0, salt))

color = multiply_color(color, rgba(0.704, 0.743, 0.724), mul(wet_area, 0.56))
roughness = lerp(roughness, 0.194, mul(wet_area, 0.73))

ink_spots = [
    ((0.0241, -0.0209, 0.0080), (0.0032, 0.0026, 0.0014)),
    ((0.0282, -0.0243, 0.0080), (0.00087, 0.0011, 0.0012)),
    ((0.0189, -0.0175, 0.0080), (0.0012, 0.00078, 0.0012)),
    ((0.0445, 0.0103, 0.1834), (0.0016, 0.0025, 0.0032)),
    ((0.0445, 0.0140, 0.1787), (0.0014, 0.00085, 0.0011)),
    ((-0.0445, 0.0451, 0.1300), (0.0015, 0.0015, 0.0019)),
    ((-0.0738, 0.0140, 0.1053), (0.0021, 0.0024, 0.0034)),
]

ink = 0.0
for center, radii in ink_spots:
    ink = maximum(ink, ellipsoid(center, radii, 0.61, 1.14))

ink = remap(add(ink, mul(sub(micro, 0.5), 0.41)), 0.17, 0.83)
ink = mul(ink, hard_surface)

color = mix_color(
    color,
    rgba(0.009, 0.007, 0.011),
    mul(ink, 0.94),
    "Dried squid ink"
)
roughness = lerp(roughness, 0.475, ink)
metallic = lerp(metallic, 0.0, ink)


# ---------------------------------------------------------------------------
# Baked normal detail
# ---------------------------------------------------------------------------

cast_height = add(mul(fine, 0.205), mul(micro, 0.165))
cast_height = add(cast_height, mul(patch, 0.085))
cast_height = sub(cast_height, mul(bare, 0.34))
cast_height = sub(cast_height, mul(primer, 0.11))
cast_height = add(cast_height, mul(rust, 0.22))
cast_height = add(cast_height, mul(salt, 0.23))
cast_height = sub(cast_height, mul(scratches, 0.28))

metal_height = add(mul(micro, 0.09), mul(fine, 0.057))
metal_height = add(metal_height, mul(salt, 0.21))
metal_height = add(metal_height, mul(rust, 0.24))
metal_height = sub(metal_height, mul(scratches, 0.25))
metal_height = sub(metal_height, mul(scour, 0.085))
metal_height = add(metal_height, sub(mul(bloom, 0.34), mul(pits, 0.62)))
metal_height = add(metal_height, mul(mul(al_mask, ring_top), 5.2))

height = lerp(
    cast_height,
    metal_height,
    maximum(al_mask, maximum(ferrous, steel_mask))
)
wood_height = add(mul(wood_fibre, 0.15), mul(grain, 0.078))
height = lerp(height, wood_height, wood_mask)

wrapped_height = add(mul(line_ridge, 0.72), mul(crossing, 0.24))
wrapped_height = add(wrapped_height, mul(line_density, 0.054))
height = lerp(height, wrapped_height, mono_mask)

bump = node("ShaderNodeBump", "Baked surface normals", 7)
bump.inputs["Strength"].default_value = 0.79
bump.inputs["Distance"].default_value = 0.000265
put(bump.inputs["Height"], height)

bsdf = node("ShaderNodeBsdfPrincipled", "Marine working gear", 9)
put(bsdf.inputs["Base Color"], color)
put(bsdf.inputs["Metallic"], saturate(metallic))
put(bsdf.inputs["Roughness"], saturate(roughness))
put(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "", 11)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])


# ---------------------------------------------------------------------------
# Closed mesh construction
# ---------------------------------------------------------------------------

class Assembly:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.groups = []
        self.rest = []
        self.local = []
        self.surface = []

    def vertex(self, position, surface_kind, wear=0.0, dirt=0.0, local=None):
        p = V(position)
        index = len(self.vertices)
        self.vertices.append(tuple(p))
        self.rest.append(tuple(p))
        self.local.append(tuple(p if local is None else V(local)))
        self.surface.append((float(surface_kind), float(wear), float(dirt)))
        return index

    def face(self, indices, group=0):
        self.faces.append(tuple(indices))
        self.groups.append(group)

    def bridge(self, a, b, group=1):
        count = len(a)
        assert count == len(b)
        for i in range(count):
            j = (i + 1) % count
            self.face((a[i], a[j], b[j], b[i]), group)

    def solid_loft(self, rings, group=1, cap_group=0):
        self.face(tuple(reversed(rings[0])), cap_group)
        for a, b in zip(rings[:-1], rings[1:]):
            self.bridge(a, b, group)
        self.face(rings[-1], cap_group)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def build(self, name, origin):
        origin = V(origin)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        points = [tuple(V(p) - origin) for p in self.vertices]
        mesh.from_pydata(points, [], self.faces)
        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        group_layer = bm.faces.layers.int.new("surface_group")
        for f in bm.faces:
            f[group_layer] = self.groups[f.index]

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        for face in bm.faces:
            face.smooth = face[group_layer] != 0

        for edge_item in bm.edges:
            adjacent = list(edge_item.link_faces)
            if len(adjacent) != 2:
                bm.free()
                raise RuntimeError("Non-manifold surface encountered in " + name)

            a, b = adjacent
            ga = a[group_layer]
            gb = b[group_layer]

            if ga == 0 or gb == 0 or ga != gb:
                edge_item.smooth = False
            else:
                threshold = 0.625
                if ga == 3:
                    threshold = 0.76
                elif ga == 4:
                    threshold = 0.89
                edge_item.smooth = a.normal.dot(b.normal) > threshold

        bm.faces.layers.int.remove(group_layer)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        for attr_name, values in (
            ("reel_rest", self.rest),
            ("reel_local", self.local),
            ("reel_surface", self.surface),
        ):
            attribute = mesh.attributes.new(attr_name, 'FLOAT_VECTOR', 'POINT')
            attribute.data.foreach_set(
                "vector", [component for value in values for component in value]
            )

        mesh.materials.append(mat)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin
        return obj


fixed = Assembly()
drum = Assembly()


def axis_basis(axis):
    axis = V(axis).normalized()
    ref = Y_AXIS if abs(axis.dot(Y_AXIS)) < 0.94 else X_AXIS
    u = (ref - axis * axis.dot(ref)).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def lathe(builder, origin, axis, profile, sides, surface_kind, phase=0.0,
          group=1, distortion=None):
    axis, u, v = axis_basis(axis)
    origin = V(origin)
    rings = []

    for ring_index, sample in enumerate(profile):
        t = sample[0]
        radius = sample[1]
        wear = sample[2] if len(sample) > 2 else 0.14
        dirt = sample[3] if len(sample) > 3 else 0.0
        ring = []

        for i in range(sides):
            a = phase + TAU * i / sides
            effective_radius = radius
            effective_t = t

            if distortion is not None:
                dr, dt = distortion(ring_index, a, t, radius)
                effective_radius += dr
                effective_t += dt

            c = math.cos(a)
            s = math.sin(a)

            position = (
                origin + axis * effective_t
                + u * (effective_radius * c)
                + v * (effective_radius * s)
            )
            local = (effective_t, effective_radius * c, effective_radius * s)
            ring.append(builder.vertex(position, surface_kind, wear, dirt, local))

        rings.append(ring)

    builder.solid_loft(rings, group)
    return rings


def rounded_rectangle(x0, x1, y0, y1, radius, segments):
    radius = min(radius, (x1 - x0) * 0.49, (y1 - y0) * 0.49)
    result = []

    corners = (
        (x1 - radius, y1 - radius, 0.0),
        (x0 + radius, y1 - radius, PI * 0.5),
        (x0 + radius, y0 + radius, PI),
        (x1 - radius, y0 + radius, PI * 1.5),
    )

    for cx, cy, start in corners:
        for j in range(segments + 1):
            a = start + (PI * 0.5) * j / segments
            result.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))

    return result


def vertical_casting(builder, sections, surface_kind, segments=3):
    rings = []

    for z, x0, x1, y0, y1, radius, wear, dirt in sections:
        outline = rounded_rectangle(x0, x1, y0, y1, radius, segments)
        ring = []

        for x, y in outline:
            exposure = wear
            if x < x0 + radius * 0.35:
                exposure += 0.12
            ring.append(builder.vertex((x, y, z), surface_kind, exposure, dirt))

        rings.append(ring)

    builder.solid_loft(rings, 1)


def signed_area(poly):
    return 0.5 * sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1]
        - poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )


def inset_polygon(poly, distance):
    if distance == 0.0:
        return list(poly)

    result = []
    count = len(poly)

    for i in range(count):
        a = V(poly[(i - 1) % count])
        b = V(poly[i])
        c = V(poly[(i + 1) % count])

        ab = (b - a).normalized()
        bc = (c - b).normalized()
        n0 = V((-ab.y, ab.x))
        n1 = V((-bc.y, bc.x))
        denom = 1.0 + n0.dot(n1)

        if abs(denom) < 0.00001:
            offset = n1 * distance
        else:
            offset = (n0 + n1) * (distance / denom)

        p = b + offset
        result.append((p.x, p.y))

    return result


def extrude_x(builder, polygon, x0, x1, surface_kind, bevel=0.0,
              edge_wear=0.77, dirt=0.05, group=1):
    polygon = list(polygon)

    if signed_area(polygon) < 0.0:
        polygon.reverse()

    if bevel > 0.0:
        inner = inset_polygon(polygon, bevel)
        sections = (
            (x0, inner, 0.22),
            (x0 + bevel, polygon, edge_wear),
            (x1 - bevel, polygon, edge_wear),
            (x1, inner, 0.22),
        )
    else:
        sections = ((x0, polygon, edge_wear), (x1, polygon, edge_wear))

    rings = []
    for x, loop, wear in sections:
        ring = [
            builder.vertex((x, y, z), surface_kind, wear, dirt)
            for y, z in loop
        ]
        rings.append(ring)

    builder.solid_loft(rings, group)


# ---------------------------------------------------------------------------
# Rounded foot plate and curved cast pedestal
# ---------------------------------------------------------------------------

vertical_casting(
    fixed,
    [
        (0.0000, -0.0438, 0.0438, -0.0488, 0.0488, 0.0070, 0.57, 0.35),
        (0.0012, -0.0450, 0.0450, -0.0500, 0.0500, 0.0082, 1.04, 0.18),
        (0.0067, -0.0450, 0.0450, -0.0500, 0.0500, 0.0082, 0.89, 0.10),
        (0.0080, -0.0437, 0.0437, -0.0487, 0.0487, 0.0069, 0.31, 0.13),
    ],
    PAINT,
    segments=3
)

vertical_casting(
    fixed,
    [
        (0.0053, -0.0430,  0.0000, -0.0410, 0.0410, 0.0080, 0.20, 0.83),
        (0.0120, -0.0475, -0.0070, -0.0390, 0.0410, 0.0090, 0.39, 0.54),
        (0.0290, -0.0610, -0.0280, -0.0340, 0.0400, 0.0090, 0.47, 0.26),
        (0.0510, -0.0720, -0.0510, -0.0250, 0.0390, 0.0060, 0.55, 0.14),
        (0.0820, -0.0740, -0.0520, -0.0130, 0.0440, 0.0060, 0.37, 0.10),
        (0.1220, -0.0740, -0.0520,  0.0020, 0.0500, 0.0060, 0.38, 0.18),
        (0.1630, -0.0730, -0.0530,  0.0100, 0.0500, 0.0060, 0.27, 0.60),
    ],
    PAINT,
    segments=3
)

# Outer strengthening spine.
vertical_casting(
    fixed,
    [
        (0.0080, -0.0450, -0.0340, -0.0060, 0.0110, 0.0030, 0.30, 0.71),
        (0.0270, -0.0655, -0.0525, -0.0040, 0.0120, 0.0030, 0.67, 0.34),
        (0.0520, -0.0783, -0.0650,  0.0001, 0.0150, 0.0030, 0.78, 0.20),
        (0.0860, -0.0810, -0.0680,  0.0080, 0.0212, 0.0030, 0.72, 0.12),
        (0.1230, -0.0800, -0.0675,  0.0160, 0.0287, 0.0030, 0.62, 0.23),
        (0.1470, -0.0770, -0.0670,  0.0230, 0.0340, 0.0028, 0.29, 0.63),
    ],
    PAINT,
    segments=2
)

# Inner gusset returning into the foot.
vertical_casting(
    fixed,
    [
        (0.0065, -0.0380,  0.0220, -0.0090, 0.0070, 0.0035, 0.24, 0.69),
        (0.0105, -0.0430,  0.0190, -0.0080, 0.0072, 0.0030, 0.57, 0.37),
        (0.0210, -0.0510, -0.0040, -0.0065, 0.0075, 0.0030, 0.64, 0.25),
        (0.0385, -0.0600, -0.0300, -0.0040, 0.0080, 0.0025, 0.56, 0.25),
        (0.0558, -0.0620, -0.0510, -0.0010, 0.0090, 0.0025, 0.31, 0.54),
    ],
    PAINT,
    segments=1
)

# Bearing casting and retaining fastener.
lathe(
    fixed, AXLE, X_AXIS,
    [
        (-0.0860, 0.0215, 0.31, 0.32),
        (-0.0834, 0.0250, 0.93, 0.13),
        (-0.0523, 0.0250, 0.61, 0.24),
        (-0.0495, 0.0234, 0.83, 0.25),
        (-0.0470, 0.0197, 0.40, 0.48),
    ],
    20, PAINT, phase=PI / 20
)

lathe(
    fixed, AXLE, X_AXIS,
    [
        (-0.0955, 0.0090, 0.48, 0.16),
        (-0.0941, 0.0108, 0.94, 0.10),
        (-0.0852, 0.0108, 0.42, 0.60),
    ],
    6, IRON, phase=0.21, group=0
)


# ---------------------------------------------------------------------------
# Inboard C-jaw, threaded spindle, pressure shoe and sliding T-handle
# ---------------------------------------------------------------------------

jaw_outline = [
    (-0.0130, -0.0465),
    (-0.0100, -0.0500),
    ( 0.0420, -0.0500),
    ( 0.0508, -0.0467),
    ( 0.0560, -0.0400),
    ( 0.0560, -0.0030),
    ( 0.0537,  0.0030),
    ( 0.0495,  0.0060),
    ( 0.0330,  0.0060),
    ( 0.0330,  0.0010),
    ( 0.0410, -0.0015),
    ( 0.0420, -0.0295),
    ( 0.0375, -0.0356),
    ( 0.0315, -0.0375),
    (-0.0100, -0.0375),
    (-0.0130, -0.0405),
]

extrude_x(
    fixed, jaw_outline, -0.0140, 0.0140,
    PAINT, bevel=0.00135, edge_wear=0.87, dirt=0.23
)

screw_origin = V((0.0, 0.001, 0.0))

lathe(
    fixed, screw_origin, Z_AXIS,
    [
        (-0.0316, 0.0060, 0.33, 0.54),
        (-0.0281, 0.0093, 0.54, 0.37),
        (-0.0264, 0.0123, 0.81, 0.19),
        (-0.0237, 0.0123, 0.43, 0.26),
    ],
    12, STEEL, phase=0.14
)


def threaded_spindle(builder, origin, root_radius, crest_radius,
                      start_z, pitch, sides, turns):
    origin = V(origin)
    count = sides * turns
    root = []
    crest = []

    for i in range(count + sides + 1):
        a = TAU * (i % sides) / sides
        z = start_z + pitch * i / sides
        p = origin + V((root_radius * math.cos(a), root_radius * math.sin(a), z))
        root.append(builder.vertex(p, THREAD, 0.18, 0.64))

    for i in range(count + 1):
        a = TAU * (i % sides) / sides
        z = start_z + pitch * (i / sides + 0.5)
        p = origin + V((crest_radius * math.cos(a), crest_radius * math.sin(a), z))
        crest.append(builder.vertex(p, THREAD, 0.92, 0.12))

    for i in range(count):
        builder.face((root[i], root[i + 1], crest[i + 1], crest[i]), 4)
        builder.face(
            (crest[i], crest[i + 1], root[i + sides + 1], root[i + sides]), 4
        )

    bottom_center = builder.vertex(
        origin + V((0.0, 0.0, start_z + pitch * 0.5)),
        THREAD, 0.12, 0.53
    )
    top_center = builder.vertex(
        origin + V((0.0, 0.0, start_z + pitch * (turns + 0.5))),
        THREAD, 0.12, 0.53
    )

    for i in range(sides):
        builder.face((bottom_center, root[i + 1], root[i]), 0)
        builder.face((top_center, root[count + i], root[count + i + 1]), 0)

    builder.face((bottom_center, root[0], crest[0], root[sides]), 0)
    builder.face(
        (top_center, root[count + sides], crest[count], root[count]), 0
    )


threaded_spindle(
    fixed, screw_origin,
    root_radius=0.00410,
    crest_radius=0.00528,
    start_z=-0.0598,
    pitch=0.00265,
    sides=8,
    turns=11
)

lathe(
    fixed, screw_origin, Z_AXIS,
    [
        (-0.0694, 0.0056, 0.55, 0.25),
        (-0.0683, 0.0068, 0.93, 0.12),
        (-0.0564, 0.0068, 0.43, 0.45),
    ],
    10, IRON, phase=0.17
)

lathe(
    fixed, (0.0, 0.001, -0.0637), X_AXIS,
    [
        (-0.0345, 0.00335, 0.70, 0.13),
        (-0.0313, 0.00335, 0.92, 0.09),
        (-0.0301, 0.00205, 0.53, 0.12),
        ( 0.0262, 0.00205, 0.52, 0.11),
        ( 0.0276, 0.00330, 0.82, 0.10),
        ( 0.0309, 0.00330, 0.68, 0.14),
    ],
    8, STEEL, phase=PI / 8
)


# ---------------------------------------------------------------------------
# Bent guide support and fork
# ---------------------------------------------------------------------------

def bent_guide_arm(builder):
    path = [
        (-0.0625,  0.0230, 0.1030,  0.0),
        (-0.0625, -0.0210, 0.0900,  0.0),
        (-0.0625, -0.0660, 0.0730,  0.0),
        (-0.0583, -0.0818, 0.0714, 30.0),
        (-0.0468, -0.0933, 0.0705, 60.0),
        (-0.0310, -0.0975, 0.0700, 90.0),
        ( 0.0082, -0.0975, 0.0700, 90.0),
    ]

    section = [
        (-0.0069, -0.0035),
        ( 0.0069, -0.0035),
        ( 0.0080, -0.0024),
        ( 0.0080,  0.0024),
        ( 0.0069,  0.0035),
        (-0.0069,  0.0035),
        (-0.0080,  0.0024),
        (-0.0080, -0.0024),
    ]

    rings = []

    for index, (x, y, z, degrees) in enumerate(path):
        a = math.radians(degrees)
        width_axis = V((math.cos(a), math.sin(a), 0.0))
        center = V((x, y, z))
        ring = []

        for j, (w, h) in enumerate(section):
            p = center + width_axis * w + Z_AXIS * h
            wear = 0.77 if j in (1, 2, 4, 5) else 0.46
            dirt = 0.58 if index in (0, len(path) - 1) else 0.12
            ring.append(builder.vertex(p, PAINT, wear, dirt))

        rings.append(ring)

    builder.solid_loft(rings, 1)


bent_guide_arm(fixed)

guide_y = -0.0975
guide_z = 0.1000

cheek_outline = [
    (guide_y - 0.0076, 0.0690),
    (guide_y + 0.0076, 0.0690),
    (guide_y + 0.0087, 0.0990),
    (guide_y + 0.0076, 0.1044),
    (guide_y + 0.0044, 0.1076),
    (guide_y,          0.1088),
    (guide_y - 0.0044, 0.1076),
    (guide_y - 0.0076, 0.1044),
    (guide_y - 0.0087, 0.0990),
]

extrude_x(
    fixed, cheek_outline, -0.0217, -0.0170,
    STEEL, edge_wear=0.66, dirt=0.19, group=3
)
extrude_x(
    fixed, cheek_outline, 0.0026, 0.0073,
    STEEL, edge_wear=0.63, dirt=0.22, group=3
)

# The outboard rim contains the exact line attachment point.
guide_rings = lathe(
    fixed, (0.0, guide_y, guide_z), X_AXIS,
    [
        (-0.0150, 0.0189, 0.33, 0.44),
        (-0.0140, 0.0225, 0.91, 0.15),
        (-0.0120, 0.0225, 0.86, 0.14),
        (-0.0090, 0.0181, 1.49, 0.19),
        (-0.0050, 0.0181, 1.55, 0.16),
        (-0.0020, 0.0225, 0.89, 0.11),
        ( 0.0000, 0.0225, 0.95, 0.13),
        ( 0.0009, 0.0195, 0.34, 0.40),
    ],
    20, GUIDE, group=1
)

guide_attachment = V(fixed.vertices[guide_rings[6][10]])
assert (guide_attachment - V((0.0, -0.120, 0.100))).length < 0.000001

lathe(
    fixed, (0.0, guide_y, guide_z), X_AXIS,
    [
        (-0.0242, 0.0051, 0.55, 0.22),
        (-0.0229, 0.0058, 0.86, 0.19),
        (-0.0210, 0.0036, 0.35, 0.53),
        ( 0.0066, 0.0036, 0.38, 0.47),
        ( 0.0081, 0.0057, 0.92, 0.16),
        ( 0.0096, 0.0047, 0.57, 0.21),
    ],
    12, IRON, phase=0.13
)


# ---------------------------------------------------------------------------
# Perforated aluminium flanges with rolled outer edges
# ---------------------------------------------------------------------------

def flange(builder, center_x, rotation, bent=False):
    radius = 0.1000
    face_radius = 0.0948
    half_thickness = 0.0020
    chamfer = 0.00072

    hole_radius = 0.0189
    hole_distance = 0.0740
    sector_count = 6
    outer_count = 48
    hole_count = 18

    def bend_offset(y, z):
        if not bent:
            return 0.0

        r = math.hypot(y, z)
        a = math.atan2(z, y)
        target = rotation + 2.0 * TAU / sector_count + 0.037
        delta = math.atan2(math.sin(a - target), math.cos(a - target))

        angular = max(0.0, 1.0 - (delta / 0.418) ** 2)
        radial = max(0.0, min(1.0, (r - 0.083) / 0.017))

        return -0.00315 * angular * angular * radial * radial

    def make_vertex(x, y, z, wear, dirt):
        point = V((x + bend_offset(y, z), AXLE.y + y, AXLE.z + z))
        return builder.vertex(
            point, ALUMINIUM, wear, dirt,
            (x - center_x, y, z)
        )

    def dent(a):
        """How far the rim is knocked in at angle a, in metres."""
        knocks = ((0.62, 0.075, 0.0013), (1.93, 0.13, 0.0008), (3.31, 0.06, 0.0017), (4.44, 0.10, 0.0010), (5.52, 0.08, 0.0014))
        shift = 1.27 if bent else 0.0
        total = 0.0
        for place, width, depth in knocks:
            d = math.atan2(math.sin(a - place - shift), math.cos(a - place - shift))
            total += depth * max(0.0, 1.0 - abs(d) / (width + 0.066))
        return total

    face_rings = []
    bead_rings = []
    rim_rings = []
    openings = []

    for side in (-1.0, 1.0):
        x = center_x + side * half_thickness
        center = make_vertex(x, 0.0, 0.0, 0.06, 0.35)
        outer = []
        bead = []
        rim = []

        for i in range(outer_count):
            a = rotation - PI / 6.0 + TAU * i / outer_count
            c = math.cos(a)
            s = math.sin(a)

            local_wear = 0.54 + 0.15 * math.sin(3.0 * a + center_x * 21.0)

            outer.append(make_vertex(
                x, face_radius * c, face_radius * s, local_wear, 0.07
            ))
            knock = dent(a)
            bead.append(make_vertex(
                x + side * (0.0012 - 0.45 * knock), (0.0973 - 0.6 * knock) * c, (0.0973 - 0.6 * knock) * s,
                0.90 + 0.09 * math.sin(5.0 * a + side), 0.05
            ))
            rim.append(make_vertex(
                x - side * chamfer * 0.4, (radius - knock) * c, (radius - knock) * s,
                0.94 + 0.055 * math.sin(7.0 * a), 0.09
            ))

        face_rings.append(outer)
        bead_rings.append(bead)
        rim_rings.append(rim)
        side_holes = []

        for sector in range(sector_count):
            a = rotation + TAU * sector / sector_count
            cy = hole_distance * math.cos(a)
            cz = hole_distance * math.sin(a)
            hole = []

            for k in range(hole_count):
                h = a + math.radians(-80.0 + 20.0 * k)
                y = cy + hole_radius * math.cos(h)
                z = cz + hole_radius * math.sin(h)

                hole.append(make_vertex(
                    x, y, z,
                    0.53 + 0.09 * math.sin(5.0 * h + 1.7 * sector),
                    0.25
                ))

            side_holes.append(hole)
            sector_outer = [
                outer[(sector * 8 + k) % outer_count] for k in range(9)
            ]

            for k in range(8):
                builder.face(
                    (sector_outer[k], sector_outer[k + 1], hole[k + 1], hole[k]),
                    2
                )

            builder.face((sector_outer[8], hole[9], hole[8]), 2)
            builder.face((sector_outer[8], hole[10], hole[9]), 2)
            builder.face((sector_outer[8], center, hole[10]), 2)

            for k in range(10, 16):
                builder.face((center, hole[k + 1], hole[k]), 2)

            builder.face((center, sector_outer[0], hole[16]), 2)
            builder.face((sector_outer[0], hole[17], hole[16]), 2)
            builder.face((sector_outer[0], hole[0], hole[17]), 2)

        openings.append(side_holes)

    builder.bridge(face_rings[0], bead_rings[0], 1)
    builder.bridge(bead_rings[0], rim_rings[0], 1)
    builder.bridge(rim_rings[0], rim_rings[1], 1)
    builder.bridge(rim_rings[1], bead_rings[1], 1)
    builder.bridge(bead_rings[1], face_rings[1], 1)

    for sector in range(sector_count):
        builder.bridge(openings[0][sector], openings[1][sector], 1)


flange(drum, -0.0425, 0.032, bent=False)
flange(drum,  0.0425, 0.032, bent=True)

for side in (-1.0, 1.0):                                     # rivets through the pressed ring round the hub
    for i in range(6):
        a = 0.032 + PI / 6.0 + TAU * i / 6.0 + 0.02 * math.sin(4.7 * i + side)
        place = AXLE + V((side * 0.0444, 0.0355 * math.cos(a), 0.0355 * math.sin(a)))
        lathe(drum, place, X_AXIS * side, [(-0.0004, 0.0034, 0.3, 0.6), (0.0011, 0.0029, 0.7, 0.2), (0.0018, 0.0013, 0.95, 0.0)],
              6, STEEL, phase=0.4 * i)


# ---------------------------------------------------------------------------
# Uneven wound pack and rotating hub
# ---------------------------------------------------------------------------

def pack_distortion(index, a, t, radius):
    ripple = (
        0.00061 * math.sin(3.0 * a + 0.62 + t * 27.0)
        + 0.00038 * math.sin(5.0 * a - 0.40 + t * 41.0)
        + 0.00023 * math.sin(9.0 * a + index * 0.73)
    )

    if index in (0, 6):
        ripple *= 0.55

    wandering = 0.0
    if index not in (0, 6):
        wandering = 0.00043 * math.sin(2.0 * a + 0.81 * index)

    return ripple, wandering


lathe(
    drum, AXLE, X_AXIS,
    [
        (-0.04072, 0.0653, 0.08, 0.86),
        (-0.03720, 0.0677, 0.12, 0.44),
        (-0.02250, 0.0669, 0.10, 0.17),
        (-0.00110, 0.0687, 0.12, 0.11),
        ( 0.02220, 0.0712, 0.11, 0.17),
        ( 0.03730, 0.0728, 0.14, 0.41),
        ( 0.04072, 0.0691, 0.09, 0.83),
    ],
    32, MONO, phase=0.029, group=1, distortion=pack_distortion
)

lathe(
    drum, AXLE, X_AXIS,
    [
        (-0.0510, 0.0115, 0.20, 0.64),
        ( 0.0408, 0.0115, 0.19, 0.48),
        ( 0.0435, 0.0210, 0.38, 0.53),
        ( 0.0472, 0.0210, 0.84, 0.15),
        ( 0.0501, 0.0171, 0.56, 0.29),
        ( 0.0576, 0.0153, 0.33, 0.52),
    ],
    16, STEEL, phase=PI / 16
)


# ---------------------------------------------------------------------------
# Crank, washer, nut and turned wooden handgrip
# ---------------------------------------------------------------------------

def crank_outline():
    forward = V((math.cos(CRANK_ANGLE), math.sin(CRANK_ANGLE)))
    across = V((-forward.y, forward.x))

    start = V((AXLE.y, AXLE.z))
    end = V((CRANK_Y, CRANK_Z))

    points = []

    for i in range(7):
        a = -PI * 0.5 + PI * i / 6.0
        p = (
            end + forward * (0.0105 * math.cos(a))
            + across * (0.0105 * math.sin(a))
        )
        points.append((p.x, p.y))

    for i in range(7):
        a = PI * 0.5 + PI * i / 6.0
        p = (
            start + forward * (0.0144 * math.cos(a))
            + across * (0.0144 * math.sin(a))
        )
        points.append((p.x, p.y))

    return points


extrude_x(
    drum, crank_outline(), 0.0560, 0.0630,
    STEEL, bevel=0.00085, edge_wear=0.91, dirt=0.12
)

lathe(
    drum, AXLE, X_AXIS,
    [
        (0.0626, 0.0127, 0.45, 0.51),
        (0.0653, 0.0127, 0.91, 0.18),
    ],
    16, STEEL, phase=0.11
)

lathe(
    drum, AXLE, X_AXIS,
    [
        (0.0649, 0.0091, 0.34, 0.56),
        (0.0662, 0.0107, 0.88, 0.15),
        (0.0728, 0.0107, 0.79, 0.16),
        (0.0741, 0.0091, 0.53, 0.21),
    ],
    6, IRON, phase=0.264, group=0
)

lathe(
    drum, AXLE, X_AXIS,
    [
        (0.0733, 0.0052, 0.39, 0.44),
        (0.0764, 0.0052, 0.85, 0.12),
        (0.0772, 0.0045, 0.56, 0.19),
    ],
    10, STEEL, phase=0.18
)

grip_origin = V((0.0624, CRANK_Y, CRANK_Z))
grip_axis = V((1.0, 0.031, -0.052)).normalized()

lathe(
    drum, grip_origin, grip_axis,
    [
        (-0.0010, 0.0071, 0.29, 0.56),
        ( 0.0038, 0.0071, 0.73, 0.18),
        ( 0.0052, 0.0055, 0.55, 0.34),
        ( 0.0156, 0.0055, 0.28, 0.59),
    ],
    10, IRON, phase=0.12
)


def handle_distortion(index, a, t, radius):
    eccentricity = (
        0.00019 * math.sin(2.0 * a + 0.67)
        + 0.00011 * math.cos(3.0 * a + t * 39.0)
    )
    return eccentricity, 0.0


lathe(
    drum, grip_origin, grip_axis,
    [
        (0.0108, 0.0080, 0.35, 0.52),
        (0.0121, 0.0108, 0.63, 0.32),
        (0.0162, 0.0122, 0.58, 0.17),
        (0.0240, 0.0118, 0.32, 0.12),
        (0.0370, 0.0141, 0.22, 0.11),
        (0.0535, 0.0163, 0.26, 0.09),
        (0.0670, 0.0166, 0.29, 0.10),
        (0.0752, 0.0152, 0.43, 0.14),
        (0.0796, 0.0124, 0.63, 0.19),
        (0.0810, 0.0085, 0.42, 0.25),
    ],
    18, WOOD, phase=0.169, group=4, distortion=handle_distortion
)

lathe(
    drum, grip_origin, grip_axis,
    [
        (0.0803, 0.0056, 0.24, 0.51),
        (0.0821, 0.0056, 0.76, 0.21),
        (0.0833, 0.0039, 0.51, 0.15),
    ],
    10, IRON, phase=0.29
)


# ---------------------------------------------------------------------------
# Final hierarchy and validation
# ---------------------------------------------------------------------------

triangle_count = fixed.triangles() + drum.triangles()

if triangle_count > 6000:
    raise RuntimeError("JigReel exceeds the 6000 triangle budget")

if min(p[2] for p in fixed.vertices) < -0.070001:
    raise RuntimeError("Clamp exceeds the permitted depth below the rail")

body_object = fixed.build("JigReel", (0.0, 0.0, 0.0))
drum_object = drum.build("Move_Drum", AXLE)

drum_object.parent = body_object
drum_object.matrix_parent_inverse = mathutils.Matrix.Identity(4)
drum_object.location = AXLE
drum_object.rotation_mode = 'XYZ'
drum_object.rotation_euler = (0.0, 0.0, 0.0)

actual_triangles = 0

for obj in (body_object, drum_object):
    obj.data.calc_loop_triangles()
    actual_triangles += len(obj.data.loop_triangles)

    if len(obj.data.materials) != 1 or obj.data.materials[0] != mat:
        raise RuntimeError("Both meshes must share one material")

if actual_triangles > 6000:
    raise RuntimeError("Final triangulation exceeds the permitted budget")
