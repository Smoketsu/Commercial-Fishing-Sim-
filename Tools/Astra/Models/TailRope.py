import bpy
import math
import random
from mathutils import Vector

random.seed(73194)

# TailRope
# Dimensions are in metres. The origin is directly beneath the sliding eye.
# One closed mesh, one bake material, 900 triangles, no UV generation.

PI = math.pi
TAU = math.tau
R = 0.006
H = R * math.cos(PI / 6.0)
Z = Vector((0.0, 0.0, 1.0))

vertices = []
faces = []
corner_data = []
corner_normals = []
surface_types = []
smooth_faces = []


def vertex(p):
    vertices.append(Vector(p))
    return len(vertices) - 1


def face(ids, data=None, normals=None, surface=0.0, smooth=False):
    ids = tuple(ids)
    faces.append(ids)
    if data is None:
        data = [(0.0, 0.0, 0.0)] * len(ids)
    if normals is None:
        normals = [(0.0, 0.0, 0.0)] * len(ids)
    corner_data.extend([tuple(d) for d in data])
    corner_normals.extend([tuple(n) for n in normals])
    surface_types.extend([surface] * len(ids))
    smooth_faces.append(smooth)


def orient_shell(first_face):
    # Make each independently closed component consistently outward-facing.
    volume = 0.0
    origin = vertices[faces[first_face][0]]
    for f in faces[first_face:]:
        a = vertices[f[0]] - origin
        for k in range(1, len(f) - 1):
            b = vertices[f[k]] - origin
            c = vertices[f[k + 1]] - origin
            volume += a.dot(b.cross(c))
    if volume < 0.0:
        offset = sum(len(f) for f in faces[:first_face])
        for i in range(first_face, len(faces)):
            n = len(faces[i])
            faces[i] = tuple(reversed(faces[i]))
            corner_data[offset:offset + n] = reversed(
                corner_data[offset:offset + n]
            )
            corner_normals[offset:offset + n] = reversed(
                corner_normals[offset:offset + n]
            )
            surface_types[offset:offset + n] = reversed(
                surface_types[offset:offset + n]
            )
            offset += n


def point(x, y, z):
    return Vector((x, y, z))


# The short tucked end is buried in the swollen splice. The rope then
# runs around the thimble, out along the noose and back through the bore.
path = [
    point(-0.0600,  0.0000, 0.0068),
    point(-0.0400,  0.0000, 0.0155),
    point(-0.0210,  0.0000, 0.0316),
    point(-0.0067,  0.0000, 0.0384),
    point( 0.0067,  0.0000, 0.0384),
    point( 0.0162,  0.0000, 0.0289),
    point( 0.0162,  0.0000, 0.0155),
    point( 0.0067,  0.0000, 0.0053),
    point(-0.0067,  0.0000, 0.0053),
    point(-0.0210,  0.0000, 0.0058),
    point(-0.0440,  0.0000, 0.0067),
    point(-0.0710, -0.0020, 0.0062),

    # Irregular, settled noose.
    point(-0.1200, -0.0120, H + 0.0003),
    point(-0.1630, -0.0390, H),
    point(-0.1910, -0.0800, H + 0.0006),
    point(-0.2040, -0.1290, H + 0.0018),
    point(-0.2050, -0.1820, H + 0.0010),
    point(-0.1940, -0.2350, H),
    point(-0.1740, -0.2840, H),
    point(-0.1420, -0.3250, H + 0.0004),
    point(-0.1000, -0.3570, H + 0.0009),
    point(-0.0520, -0.3770, H),
    point( 0.0010, -0.3830, H),
    point( 0.0550, -0.3770, H + 0.0007),
    point( 0.1050, -0.3590, H + 0.0014),
    point( 0.1460, -0.3280, H + 0.0005),
    point( 0.1760, -0.2870, H),
    point( 0.1900, -0.2410, H),
    point( 0.1890, -0.1950, H + 0.0005),
    point( 0.1730, -0.1550, H + 0.0010),
    point( 0.1440, -0.1230, H),
    point( 0.1060, -0.1010, H),
    point( 0.0660, -0.0850, H + 0.0004),
    point( 0.0320, -0.0680, H + 0.0015),
    point( 0.0090, -0.0470, 0.0092),
    point( 0.0000, -0.0230, 0.0146),

    # The running part bears against the lower inside of the thimble.
    point( 0.0000,  0.0000, 0.01752),
]

eye_index = len(path) - 1

# The two turns have different centres and different curvature.
# Horizontal bearing surfaces meet at the two crossovers.
coil = [
    ( 0.000, 0.023, 0.0146),
    ( 0.000, 0.048, H),
    (-0.002, 0.099, H),
    ( 0.004, 0.146, H + 0.0003),
    ( 0.029, 0.177, H),
    ( 0.064, 0.188, H),
    ( 0.097, 0.181, H),
    ( 0.123, 0.164, H),
    ( 0.139, 0.136, H + 0.0007),
    ( 0.144, 0.106, H + 0.0012),
    ( 0.134, 0.076, H + 0.0003),
    ( 0.112, 0.053, H),
    ( 0.082, 0.043, H),
    ( 0.052, 0.042, H + 0.0007),

    # First crossover.
    ( 0.023, 0.047, 3.0 * H),
    ( 0.000, 0.061, 3.0 * H),
    (-0.023, 0.082, 3.0 * H),

    (-0.034, 0.112, H + 0.0007),
    (-0.035, 0.142, H),
    (-0.025, 0.172, H),
    (-0.005, 0.197, H + 0.0006),
    ( 0.024, 0.209, H),
    ( 0.054, 0.208, H + 0.0014),

    # Second crossover.
    ( 0.082, 0.198, 3.0 * H),
    ( 0.101, 0.178, 3.0 * H),
    ( 0.110, 0.150, 3.0 * H),

    ( 0.108, 0.119, H + 0.0012),
    ( 0.096, 0.095, H),
    ( 0.073, 0.078, H),
    ( 0.046, 0.070, H),
]

# Solve for a one-metre free part, including its short exposed fibres.
def coil_points(scale):
    return [point(x * scale, y * scale, z) for x, y, z in coil]


def polyline_length(points):
    return sum((b - a).length for a, b in zip(points, points[1:]))


lo, hi = 0.80, 1.25
for _ in range(32):
    mid = (lo + hi) * 0.5
    length = polyline_length([path[-1]] + coil_points(mid))
    if length < 0.993:
        lo = mid
    else:
        hi = mid

path.extend(coil_points((lo + hi) * 0.5))

distances = [0.0]
for a, b in zip(path, path[1:]):
    distances.append(distances[-1] + (b - a).length)

total_length = distances[-1]


def rope_radius(i):
    # Rounded tuck, enlarged splice and slightly compressed eye.
    radii = {
        0: 0.0036,
        1: 0.00555,
        2: 0.00595,
        3: 0.00600,
        4: 0.00600,
        5: 0.00600,
        6: 0.00600,
        7: 0.00600,
        8: 0.00600,
        9: 0.00655,
        10: 0.00765,
        11: 0.00705,
    }
    return radii.get(i, R)


def abrasion(i):
    if i <= 1:
        return 0.72
    if i <= 9:
        return 0.95
    if i <= 11:
        return 0.68
    if abs(i - eye_index) <= 1:
        return 1.0
    if abs(i - eye_index) == 2:
        return 0.65
    if i - eye_index in (15, 16, 17, 24, 25, 26):
        return 0.72
    if i >= len(path) - 2:
        return 0.56
    return 0.16 + random.uniform(0.0, 0.18)


# Generate a six-sided tube with a continuous, longitudinal material frame.
# Corner attributes provide conventional arc distance and angular position.
# The angular seam is exactly periodic in the material.
rings = []
radials = []
frames = []
wear_values = []

for i, p in enumerate(path):
    incoming = (
        (p - path[i - 1]).normalized()
        if i > 0 else (path[1] - p).normalized()
    )
    outgoing = (
        (path[i + 1] - p).normalized()
        if i < len(path) - 1 else incoming
    )
    tangent = (incoming + outgoing).normalized()

    if i <= 9:
        u = Vector((0.0, -1.0, 0.0))
        v = tangent.cross(u).normalized()
    else:
        # A level hexagonal underside gives the laid rope real contact.
        u = Vector((-tangent.y, tangent.x, 0.0)).normalized()
        v = Z.copy()

    r = rope_radius(i)
    radial = [
        u * math.cos(TAU * j / 6.0) +
        v * math.sin(TAU * j / 6.0)
        for j in range(6)
    ]

    # Preserve the ground plane at the curved underside of the eye.
    low = min((p + n * r).z for n in radial)
    if low < 0.0:
        p.z -= low

    rings.append([vertex(p + n * r) for n in radial])
    radials.append(radial)
    frames.append((u, v, tangent))
    wear_values.append(abrasion(i))


def rope_data(i, j):
    return (distances[i], TAU * j / 6.0, wear_values[i])


first = len(faces)

for i in range(len(rings) - 1):
    for j in range(6):
        k = (j + 1) % 6
        ids = [
            rings[i][j],
            rings[i][k],
            rings[i + 1][k],
            rings[i + 1][j]
        ]
        data = [
            rope_data(i, j),
            rope_data(i, j + 1),
            rope_data(i + 1, j + 1),
            rope_data(i + 1, j)
        ]

        # Radial custom normals keep the silhouette economical and the
        # section smoothly shaded through the splice and raised crossings.
        ns = []
        for ri, rj in ((i, j), (i, k), (i + 1, k), (i + 1, j)):
            n = radials[ri][rj].copy()
            t = frames[ri][2]
            n -= t * n.dot(t)
            ns.append(n.normalized())

        face(ids, data, ns, smooth=True)

face(
    list(reversed(rings[0])),
    [rope_data(0, j) for j in reversed(range(6))]
)
last = len(rings) - 1
face(
    rings[-1],
    [rope_data(last, j) for j in range(6)]
)
orient_shell(first)


# Worn galvanised thimble. The five-point section forms a solid channel
# with two proud rolled edges, sloping shoulders and a flat bearing bore.
# The rope sits between the edges of the channel.
bore = [
    (-0.0150, 0.0274),
    (-0.0053, 0.0320),
    ( 0.0041, 0.0320),
    ( 0.0099, 0.0262),
    ( 0.0099, 0.0182),
    ( 0.0041, 0.0117),
    (-0.0053, 0.0117),
    (-0.0150, 0.0127),
]

profile = [
    (-0.00480, 0.00000),
    (-0.00665, 0.00435),
    ( 0.00000, 0.00105),
    ( 0.00665, 0.00435),
    ( 0.00480, 0.00000),
]

steel_rings = []
steel_directions = []

for i, (x, z) in enumerate(bore):
    prev = Vector(bore[(i - 1) % len(bore)])
    curr = Vector(bore[i])
    nxt = Vector(bore[(i + 1) % len(bore)])

    a = (curr - prev).normalized()
    b = (nxt - curr).normalized()
    na = Vector((-a.y, a.x))
    nb = Vector((-b.y, b.x))
    outward = (na + nb).normalized()
    miter = 1.0 / max(0.75, outward.dot(na))

    outward3 = Vector((outward.x, 0.0, outward.y))
    steel_directions.append(outward3)

    ring = []
    for y, offset in profile:
        p = Vector((x, y, z)) + outward3 * (offset * miter)
        ring.append(vertex(p))
    steel_rings.append(ring)

first = len(faces)

for i in range(len(bore)):
    k = (i + 1) % len(bore)
    for j in range(len(profile)):
        l = (j + 1) % len(profile)
        ids = [
            steel_rings[i][j],
            steel_rings[k][j],
            steel_rings[k][l],
            steel_rings[i][l]
        ]

        # Distinct shoulders preserve the narrow wet-metal highlights.
        y0, q0 = profile[j]
        y1, q1 = profile[l]
        dy = y1 - y0
        dq = q1 - q0
        ns = []
        for ri in (i, k, k, i):
            n = steel_directions[ri] * dy - Vector((0.0, dq, 0.0))
            ns.append(n.normalized())

        steel_wear = (0.82, 1.0, 0.30, 1.0, 0.82)
        data = [
            (0.0, 0.0, steel_wear[j]),
            (0.0, 0.0, steel_wear[j]),
            (0.0, 0.0, steel_wear[l]),
            (0.0, 0.0, steel_wear[l])
        ]

        face(ids, data, ns, surface=1.0, smooth=True)

orient_shell(first)


# Three short separated fibre bundles emerge from the whipped end.
# The buried bases make each bundle solid and keep the cut face closed.
end = path[-1]
end_u, end_v, end_t = frames[-1]
end_t = Vector((end_t.x, end_t.y, 0.0)).normalized()


def fibre_bundle(angle, length, splay, full_tip):
    a = end_u * math.cos(angle) + end_v * math.sin(angle)
    b = -end_u * math.sin(angle) + end_v * math.cos(angle)

    base = end - end_t * 0.0011
    tip = end + end_t * length + a * splay

    base_positions = [
        base + a * 0.00015,
        base + a * 0.00340 + b * 0.00205,
        base + a * 0.00340 - b * 0.00205,
    ]

    tip_positions = [
        tip + a * 0.0014 + b * 0.00075,
        tip + a * 0.0011 - b * 0.00065,
    ]

    if full_tip:
        tip_positions.append(
            tip - a * 0.00045 + end_t * 0.00075
        )

    for p in tip_positions:
        p.z = max(p.z, 0.0003)

    ids = [vertex(p) for p in base_positions + tip_positions]
    first_face = len(faces)

    def bundle_face(indices):
        d = []
        for n in indices:
            s = total_length + (vertices[ids[n]] - end).dot(end_t)
            d.append((s, angle + n * 0.23, 0.85))
        face([ids[n] for n in indices], d, surface=-1.0)

    bundle_face([0, 2, 1])

    if full_tip:
        bundle_face([0, 1, 3, 5])
        bundle_face([1, 2, 4, 3])
        bundle_face([2, 0, 5, 4])
        bundle_face([5, 3, 4])
    else:
        bundle_face([0, 1, 3])
        bundle_face([1, 2, 4, 3])
        bundle_face([2, 0, 4])
        bundle_face([0, 3, 4])

    orient_shell(first_face)


fibre_bundle(0.32, 0.0079, 0.0033, True)
fibre_bundle(2.37, 0.0054, 0.0039, False)
fibre_bundle(4.49, 0.0066, 0.0028, False)


# Construct the final single mesh directly.
mesh = bpy.data.meshes.new("TailRope")
mesh.from_pydata([tuple(p) for p in vertices], [], faces)
mesh.update()

for poly, smooth in zip(mesh.polygons, smooth_faces):
    poly.use_smooth = smooth

lay_attr = mesh.attributes.new(
    name="RopeLay", type='FLOAT_VECTOR', domain='CORNER'
)
lay_attr.data.foreach_set(
    "vector", [component for d in corner_data for component in d]
)

kind_attr = mesh.attributes.new(
    name="GearSurface", type='FLOAT', domain='CORNER'
)
kind_attr.data.foreach_set("value", surface_types)

mesh.normals_split_custom_set(corner_normals)
mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 900, "TailRope triangle budget exceeded"

obj = bpy.data.objects.new("TailRope", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

obj["rope_diameter_m"] = 0.012
obj["free_end_length_m"] = 1.0
obj["triangle_count"] = triangle_count
obj["bake_resolution"] = 512
obj["target_atlas_coverage"] = 0.60


# ---------------------------------------------------------------------
# One procedural bake material. All visible variation feeds the four
# retained Principled inputs. No UV layer or image is created.
# ---------------------------------------------------------------------

mat = bpy.data.materials.new("TailRope_WeatheredMarineGear")
mat.use_nodes = True
mat.diffuse_color = (0.095, 0.185, 0.224, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_count = {}


def node(kind, label, column):
    n = nodes.new(kind)
    index = node_count.get(column, 0)
    node_count[column] = index + 1
    n.location = (column * 245, 560 - index * 195)
    n.label = label
    return n


def plug(value, socket):
    if isinstance(value, (int, float, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def operation(op, a, b=None, label="", column=3):
    n = node("ShaderNodeMath", label or op.title(), column)
    n.operation = op
    plug(a, n.inputs[0])
    if b is not None:
        plug(b, n.inputs[1])
    return n.outputs[0]


def add(a, b, column=3):
    return operation('ADD', a, b, "Add", column)


def sub(a, b, column=3):
    return operation('SUBTRACT', a, b, "Subtract", column)


def mul(a, b, column=3):
    return operation('MULTIPLY', a, b, "Multiply", column)


def sine(a, column=3):
    return operation('SINE', a, None, "Sine", column)


def cosine(a, column=3):
    return operation('COSINE', a, None, "Cosine", column)


def smooth_range(value, low, high, label, column=4):
    n = node("ShaderNodeMapRange", label, column)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    plug(value, n.inputs['Value'])
    n.inputs['From Min'].default_value = low
    n.inputs['From Max'].default_value = high
    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0
    return n.outputs[0]


def mix_color(factor, a, b, label, column=6):
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = 'MIX'
    plug(factor, n.inputs[0])
    plug(a, n.inputs[1])
    plug(b, n.inputs[2])
    return n.outputs[0]


def mix_value(factor, a, b, column=7):
    return add(a, mul(factor, sub(b, a, column), column), column)


def combine(x, y, z, label, column=3):
    n = node("ShaderNodeCombineXYZ", label, column)
    for index, value in enumerate((x, y, z)):
        plug(value, n.inputs[index])
    return n.outputs[0]


def noise(vector, scale, detail, roughness, distortion, label, column=2):
    n = node("ShaderNodeTexNoise", label, column)
    n.noise_dimensions = '3D'
    plug(vector, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = roughness
    n.inputs['Distortion'].default_value = distortion
    return n.outputs['Fac']


tex = node("ShaderNodeTexCoord", "Local metre coordinates", -3)
local = tex.outputs['Object']

lay = node("ShaderNodeAttribute", "Continuous rope frame", -3)
lay.attribute_name = "RopeLay"

split = node("ShaderNodeSeparateXYZ", "Distance / angle / abrasion", -2)
links.new(lay.outputs['Vector'], split.inputs[0])
distance = split.outputs['X']
theta = split.outputs['Y']
wear = split.outputs['Z']

kind = node("ShaderNodeAttribute", "Steel and loose fibre masks", -3)
kind.attribute_name = "GearSurface"

steel = operation(
    'GREATER_THAN', kind.outputs['Fac'], 0.5, "Thimble", -1
)
fray = operation(
    'LESS_THAN', kind.outputs['Fac'], -0.5, "Exposed fibres", -1
)

# Low-frequency contamination is continuous across contacting surfaces.
damp = noise(local, 9.5, 3.0, 0.58, 0.32, "Uneven dampness", -1)
soil = noise(local, 34.0, 3.0, 0.62, 0.48, "Old grime", -1)
mineral = noise(local, 116.0, 2.0, 0.55, 0.29, "Salt deposits", -1)
grain = noise(local, 230.0, 1.5, 0.54, 0.17, "Surface grain", -1)

# The lay follows the path around the noose and through both crossings.
# Three broad helical lobes form the individual load-bearing strands.
pitch = 0.048
phase = sub(theta, mul(distance, TAU / pitch, 0), 1)
phase = add(phase, mul(sub(soil, 0.5, 0), 0.34, 1), 2)

triple = mul(phase, 3.0, 3)
round_lobe = add(mul(cosine(triple, 3), 0.5, 4), 0.5, 4)
strand = operation(
    'POWER', round_lobe, 0.48, "Rounded three-strand crown", 5
)
groove = sub(1.0, strand, 5)

# Noise sampled in a rotating material frame traces long, irregular
# fibres along each strand without using mesh UV coordinates.
fibre_coordinates = combine(
    mul(cosine(phase, 3), 3.1, 4),
    mul(sine(phase, 3), 3.1, 4),
    mul(distance, 73.0, 4),
    "Helically aligned fibre coordinates",
    5
)
fibres = noise(
    fibre_coordinates, 1.0, 2.0, 0.57, 0.24,
    "Weathered yarn bundles", 6
)

strand_variation = add(
    mul(cosine(add(phase, 0.61, 4), 4), 0.5, 5), 0.5, 5
)

blue_dark = (0.044, 0.095, 0.126, 1.0)
blue_light = (0.151, 0.263, 0.302, 1.0)
blue_faded = (0.245, 0.335, 0.346, 1.0)
deep_grime = (0.036, 0.052, 0.046, 1.0)
salt_color = (0.423, 0.446, 0.390, 1.0)

rope_color = mix_color(
    add(mul(fibres, 0.67, 6), mul(strand_variation, 0.26, 6), 7),
    blue_dark, blue_light, "Aged blue-grey poly rope", 8
)

bleach = mul(
    smooth_range(soil, 0.37, 0.72, "Sun and handling wear", 6),
    add(0.18, mul(wear, 0.48, 6), 7),
    8
)
rope_color = mix_color(
    bleach, rope_color, blue_faded, "Faded exposed yarn", 9
)

recess = mul(groove, 0.66, 7)
rope_color = mix_color(
    recess, rope_color, (0.019, 0.043, 0.052, 1.0),
    "Dirt in strand valleys", 10
)

slime = smooth_range(
    add(mul(damp, 0.67, 3), mul(soil, 0.33, 3), 4),
    0.40, 0.67, "Patchy marine residue", 5
)
rope_color = mix_color(
    mul(slime, 0.51, 8),
    rope_color, deep_grime, "Wet old deck grime", 11
)

salt_field = add(
    add(mul(mineral, 0.68, 4), mul(soil, 0.24, 4), 5),
    add(mul(groove, 0.085, 5), mul(wear, 0.06, 5), 6), 7
)
salt = smooth_range(
    salt_field, 0.565, 0.735, "Irregular dried salt", 8
)
rope_color = mix_color(
    mul(salt, 0.49, 9),
    rope_color, salt_color, "Salt caught in fibres", 12
)

# A short compact whipping is carried by the material. The winding is
# interrupted by worn fibres and dirt, with only gentle relief.
remaining = sub(total_length, distance, 1)
whip_start = smooth_range(
    remaining, 0.0010, 0.0034, "Whipping cut edge", 2
)
whip_end = sub(
    1.0,
    smooth_range(remaining, 0.0200, 0.0230, "Whipping shoulder", 2),
    3
)
whip = mul(mul(whip_start, whip_end, 4), sub(1.0, fray, 3), 5)

wrap_coordinates = combine(
    mul(cosine(theta, 3), 0.72, 4),
    mul(sine(theta, 3), 0.72, 4),
    add(mul(distance, 385.0, 4), mul(soil, 0.65, 4), 5),
    "Twine winding coordinates", 6
)
wrap_fibre = noise(
    wrap_coordinates, 1.0, 2.0, 0.48, 0.18,
    "Compressed twine grain", 7
)
twine_color = mix_color(
    wrap_fibre,
    (0.126, 0.133, 0.100, 1.0),
    (0.335, 0.313, 0.217, 1.0),
    "Dirty flax whipping", 8
)
twine_color = mix_color(
    mul(slime, 0.45, 8), twine_color,
    (0.062, 0.071, 0.055, 1.0),
    "Whipping contamination", 9
)
rope_color = mix_color(
    whip, rope_color, twine_color, "End whipping", 13
)

fray_color = mix_color(
    grain,
    (0.095, 0.157, 0.168, 1.0),
    (0.328, 0.375, 0.345, 1.0),
    "Exposed pale fibre ends", 10
)
rope_color = mix_color(
    fray, rope_color, fray_color, "Frayed cut", 14
)

# Worn, wet galvanised channel with patchy exposed steel and oxidation.
metal_mottle = noise(
    local, 155.0, 2.0, 0.55, 0.36, "Worn galvanising", 2
)
oxide_field = add(
    mul(soil, 0.48, 4), mul(metal_mottle, 0.52, 4), 5
)
oxide = smooth_range(
    oxide_field, 0.52, 0.72, "Local oxidation", 6
)
oxide = mul(oxide, sub(1.0, mul(wear, 0.65, 6), 7), 8)

metal_color = mix_color(
    metal_mottle,
    (0.132, 0.163, 0.170, 1.0),
    (0.376, 0.407, 0.397, 1.0),
    "Dull worn zinc", 9
)
metal_color = mix_color(
    mul(wear, 0.43, 8),
    metal_color, (0.405, 0.428, 0.416, 1.0),
    "Polished bearing edges", 10
)
metal_color = mix_color(
    oxide, metal_color, (0.128, 0.061, 0.029, 1.0),
    "Old brown oxidation", 11
)

metal_salt = mul(
    smooth_range(mineral, 0.53, 0.75, "Salt in the channel", 7),
    sub(1.0, mul(wear, 0.74, 7), 8), 9
)
metal_color = mix_color(
    mul(metal_salt, 0.48, 10),
    metal_color, (0.420, 0.431, 0.373, 1.0),
    "Mineral film", 12
)

base_color = mix_color(
    steel, rope_color, metal_color, "Finished base colour", 15
)

# Surface response.
rope_roughness = add(
    0.60, mul(sub(fibres, 0.5, 7), 0.18, 8), 9
)
rope_roughness = sub(
    rope_roughness, mul(slime, 0.28, 8), 10
)
rope_roughness = add(
    rope_roughness, mul(salt, 0.15, 9), 11
)
rope_roughness = mix_value(whip, rope_roughness, 0.57, 12)
rope_roughness = mix_value(fray, rope_roughness, 0.76, 13)

metal_roughness = add(
    sub(0.41, mul(wear, 0.17, 8), 9),
    add(mul(oxide, 0.26, 9), mul(metal_salt, 0.20, 9), 10),
    11
)

roughness = mix_value(
    steel, rope_roughness, metal_roughness, 14
)
metallic = mul(
    steel,
    mul(
        sub(0.94, mul(oxide, 0.76, 10), 11),
        sub(1.0, mul(metal_salt, 0.58, 10), 11),
        12
    ),
    13
)

# The principal fibre relief and the shallow surface grain are evaluated
# together, so all materials can be baked through a single normal output.
rope_height = add(
    mul(strand, 0.72, 8),
    add(mul(fibres, 0.17, 8), mul(grain, 0.045, 8), 9),
    10
)
rope_height = add(
    rope_height, mul(salt, 0.038, 9), 11
)
wrap_height = add(
    0.61, mul(wrap_fibre, 0.19, 9), 10
)
rope_height = mix_value(
    whip, rope_height, wrap_height, 12
)
rope_height = mix_value(
    fray, rope_height, mul(grain, 0.16, 10), 13
)

steel_height = add(
    mul(metal_mottle, 0.036, 9),
    add(mul(oxide, 0.052, 9), mul(metal_salt, 0.065, 9), 10),
    11
)
height = mix_value(steel, rope_height, steel_height, 14)

bump = node("ShaderNodeBump", "Three-strand lay and wear", 16)
bump.inputs['Strength'].default_value = 0.82
bump.inputs['Distance'].default_value = 0.00155
plug(height, bump.inputs['Height'])

bsdf = node("ShaderNodeBsdfPrincipled", "Marine gear", 18)
plug(base_color, bsdf.inputs['Base Color'])
plug(metallic, bsdf.inputs['Metallic'])
plug(roughness, bsdf.inputs['Roughness'])
links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Bake surface", 20)
links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

mesh.update()
