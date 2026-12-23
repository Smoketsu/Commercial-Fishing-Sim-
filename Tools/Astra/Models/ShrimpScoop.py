import bpy
import math
import random
from mathutils import Vector, Matrix

# ShrimpScoop
# Eleven raw northern pink shrimp.
# Construction coordinates are millimetres. Final mesh units are metres.
# One mesh, one material, 5994 triangles.

random.seed(843791)

V = Vector
PI = math.pi
sin = math.sin
cos = math.cos
rad = math.radians
rnd = random.uniform

verts = []
faces = []
pigments = []
anatomy = []
finishes = []
specimens = []
analytic_normals = []
flat_faces = set()
sharp_edges = set()


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def blend(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def scale_color(color, strength):
    return tuple(c * strength for c in color)


def perpendicular(axis, hint):
    p = hint - axis * hint.dot(axis)
    if p.length_squared < 1.0e-12:
        p = axis.orthogonal()
    return p.normalized()


def vertex(p, color, body=(0.0, 0.5, 0.5),
           finish=(0.0, 0.0, 0.18),
           details=(0.0, 0.0, 0.0), normal=None):
    index = len(verts)
    verts.append(V(p))
    pigments.append(tuple(color))
    anatomy.append(tuple(body))
    finishes.append(tuple(finish))
    specimens.append(tuple(details))
    analytic_normals.append(
        normal.normalized() if normal is not None else None
    )
    return index


def triangle(a, b, c, flat=False):
    if flat:
        flat_faces.add(len(faces))
    faces.append((a, b, c))


def sharp_ring(ring):
    for j, a in enumerate(ring):
        b = ring[(j + 1) % len(ring)]
        sharp_edges.add(tuple(sorted((a, b))))


def cap(ring, reverse=False):
    r = ring[::-1] if reverse else ring
    for j in range(1, len(r) - 1):
        triangle(r[0], r[j], r[j + 1], True)
    sharp_ring(ring)


def bridge(a, b, flat=False):
    na = len(a)
    nb = len(b)

    if na == 1:
        for j in range(nb):
            triangle(a[0], b[(j + 1) % nb], b[j], flat)
        return

    if nb == 1:
        for j in range(na):
            triangle(a[j], a[(j + 1) % na], b[0], flat)
        return

    i = 0
    j = 0

    while i < na or j < nb:
        ta = (i + 1) / na if i < na else 2.0
        tb = (j + 1) / nb if j < nb else 2.0

        if abs(ta - tb) < 1.0e-8:
            p = a[i % na]
            q = a[(i + 1) % na]
            r = b[(j + 1) % nb]
            s = b[j % nb]

            if (verts[p] - verts[r]).length_squared < (
                    verts[q] - verts[s]).length_squared:
                triangle(p, q, r, flat)
                triangle(p, r, s, flat)
            else:
                triangle(p, q, s, flat)
                triangle(q, r, s, flat)

            i += 1
            j += 1

        elif ta < tb:
            triangle(a[i % na], a[(i + 1) % na], b[j % nb], flat)
            i += 1
        else:
            triangle(a[i % na], b[(j + 1) % nb], b[j % nb], flat)
            j += 1


def orient(first_face):
    origin = verts[faces[first_face][0]]
    volume = 0.0

    for a, b, c in faces[first_face:]:
        volume += (verts[a] - origin).dot(
            (verts[b] - origin).cross(verts[c] - origin)
        )

    if volume < 0.0:
        for i in range(first_face, len(faces)):
            a, b, c = faces[i]
            faces[i] = (a, c, b)


def loft(rings, returns=()):
    first = len(faces)

    if len(rings[0]) >= 3:
        cap(rings[0], True)

    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        bridge(a, b, j in returns)

    if len(rings[-1]) >= 3:
        cap(rings[-1])

    orient(first)


def compress_component(first):
    lowest = min(p.z for p in verts[first:])

    if lowest < 0.0:
        ceiling = 0.80
        factor = ceiling / (ceiling - lowest)

        for p in verts[first:]:
            if p.z < ceiling:
                p.z = (p.z - lowest) * factor


def soft_floor(p, minimum=0.15):
    q = p.copy()

    if q.z < minimum + 0.55:
        q.z = minimum + 0.55 * math.exp(
            max(-12.0, (q.z - minimum - 0.55) / 0.55)
        )

    return q


# ---------------------------------------------------------------------------
# Wet raw shell material
# ---------------------------------------------------------------------------

material = bpy.data.materials.new("ShrimpScoop_RawAtlantic")

if material.node_tree is None:
    material.use_nodes = True

material.diffuse_color = (0.545, 0.315, 0.266, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, name, x, y):
    n = nodes.new(kind)
    n.name = name
    n.label = name
    n.location = (x, y)
    return n


def connect(value, socket):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def op(operation, a, b, x, y, name):
    n = node("ShaderNodeMath", name, x, y)
    n.operation = operation
    connect(a, n.inputs[0])

    if b is not None:
        connect(b, n.inputs[1])

    return n.outputs[0]


def mul(a, b, x, y, name):
    return op('MULTIPLY', a, b, x, y, name)


def add(a, b, x, y, name):
    return op('ADD', a, b, x, y, name)


def sub(a, b, x, y, name):
    return op('SUBTRACT', a, b, x, y, name)


def absolute(a, x, y, name):
    return op('ABSOLUTE', a, None, x, y, name)


def inverse(a, x, y, name):
    return sub(1.0, a, x, y, name)


def smooth(value, low, high, x, y, name):
    n = node("ShaderNodeMapRange", name, x, y)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHERSTEP'
    n.clamp = True

    connect(value, n.inputs["Value"])

    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0

    return n.outputs[0]


def mix(factor, a, b, x, y, name):
    n = node("ShaderNodeMixRGB", name, x, y)
    n.blend_type = 'MIX'
    n.use_clamp = False

    connect(factor, n.inputs[0])
    connect(a, n.inputs[1])
    connect(b, n.inputs[2])

    return n.outputs[0]


def attribute(name, x, y):
    n = node("ShaderNodeAttribute", name, x, y)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector"]


def separate(value, x, y, name):
    n = node("ShaderNodeSeparateXYZ", name, x, y)
    connect(value, n.inputs[0])
    return tuple(n.outputs[i] for i in range(3))


def noise(coords, scale, detail, roughness, distortion, x, y, name):
    n = node("ShaderNodeTexNoise", name, x, y)
    n.noise_dimensions = '3D'

    connect(coords, n.inputs["Vector"])

    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion

    return n.outputs["Fac"]


out = node("ShaderNodeOutputMaterial", "Material Output", 3620, 540)
bsdf = node("ShaderNodeBsdfPrincipled", "Glassy wet chitin", 3300, 540)

bsdf.inputs["Metallic"].default_value = 0.0
links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

coords = node("ShaderNodeTexCoord", "Metric coordinates", -3360, -850)
position = coords.outputs["Object"]

base = attribute("ShellPigment", -3360, 1740)

longitudinal, dorsal01, lateral01 = separate(
    attribute("ShellAnatomy", -3360, 1430),
    -3110, 1430, "Anatomical fields"
)

edge, shell, gloss = separate(
    attribute("ShellFinish", -3360, 1090),
    -3110, 1090, "Surface fields"
)

viscera, back_line, dot_strength = separate(
    attribute("ShellSpecimen", -3360, 750),
    -3110, 750, "Individual pigmentation"
)

s = sub(
    mul(longitudinal, 80.0, -2860, 1550, "Shell length"),
    30.0, -2630, 1550, "First abdominal plate"
)

dorsal = sub(
    mul(dorsal01, 2.0, -2860, 1330, "Shell depth"),
    1.0, -2630, 1330, "Dorsal coordinate"
)

side = sub(
    mul(lateral01, 2.0, -2860, 1120, "Shell width"),
    1.0, -2630, 1120, "Lateral coordinate"
)

cloud = noise(
    position, 103.0, 3.7, 0.62, 0.46,
    -3090, -430, "Grey flesh beneath shell"
)

patch = noise(
    position, 237.0, 3.4, 0.61, 0.43,
    -3090, -720, "Uneven tissue patches"
)

grain = noise(
    position, 592.0, 3.0, 0.60, 0.18,
    -3090, -1010, "Chitin pigmentation"
)

fine = noise(
    position, 1760.0, 2.0, 0.55, 0.12,
    -3090, -1300, "Microstructure"
)

cloud_weight = mul(
    cloud, 0.74, -2760, -360, "Broad tissue distribution"
)

patch_weight = mul(
    patch, 0.26, -2760, -560, "Tissue boundary breakup"
)

tissue = add(
    cloud_weight, patch_weight,
    -2530, -360, "Irregular flesh distribution"
)

flesh = smooth(
    tissue, 0.342, 0.655, -2300, -360, "Pearly flesh windows"
)

flesh = mul(flesh, shell, -2070, -360, "Flesh within shell")
flesh = mul(flesh, 0.59, -1840, -360, "Glassy shell depth")

grey_variation = smooth(
    patch, 0.29, 0.69, -2290, -640, "Cold tissue variation"
)

grey_tissue = mix(
    grey_variation,
    (0.360, 0.370, 0.365, 1.0),
    (0.526, 0.483, 0.442, 1.0),
    -2050, -640, "Pearly grey tissue"
)

color = mix(
    flesh, base, grey_tissue,
    -1760, 1810, "Cool flesh showing through"
)

blush = smooth(
    patch, 0.44, 0.72, -1790, -800, "Warm natural blush"
)

blush = mul(blush, shell, -1560, -800, "Shell blush mask")
blush = mul(blush, 0.148, -1330, -800, "Faint orange pigment")

color = mix(
    blush, color, (0.639, 0.237, 0.143, 1.0),
    -1510, 1810, "Pink-orange chitin"
)

hx = add(s, 15.5, -2380, 1510, "Visceral centre")
hx = mul(hx, 0.096, -2150, 1510, "Visceral longitudinal size")
hx = mul(hx, hx, -1920, 1510, "Visceral length falloff")

hy = sub(dorsal, 0.16, -2380, 1280, "Visceral dorsal position")
hy = mul(hy, 1.36, -2150, 1280, "Visceral height")
hy = mul(hy, hy, -1920, 1280, "Visceral depth falloff")

head_shape = add(hx, hy, -1690, 1440, "Internal head silhouette")
head_noise = sub(cloud, 0.5, -1920, 1050, "Uneven tissue boundary")
head_noise = mul(head_noise, 0.93, -1690, 1050, "Tissue boundary strength")

head_shape = add(
    head_shape, head_noise, -1460, 1380, "Soft digestive mass"
)

head_mask = smooth(
    head_shape, 0.15, 1.25, -1230, 1380, "Visceral falloff"
)

head_mask = inverse(head_mask, -1000, 1380, "Internal head mask")
head_mask = mul(head_mask, viscera, -770, 1380, "Visible head contents")
head_mask = mul(head_mask, shell, -540, 1380, "Enclosed head contents")

green_mix = smooth(
    patch, 0.30, 0.66, -1000, 1110, "Olive tissue mottling"
)

green_color = mix(
    green_mix,
    (0.083, 0.078, 0.046, 1.0),
    (0.237, 0.242, 0.115, 1.0),
    -760, 1110, "Muted olive and grey-brown tissue"
)

color = mix(
    head_mask, color, green_color,
    -490, 1810, "Internal cephalothorax detail"
)

side_distance = absolute(
    side, -2330, 790, "Distance from dorsal ridge"
)

width_noise = mul(grain, 0.068, -2330, 580, "Uneven vein width")

side_distance = add(
    side_distance, width_noise, -2100, 790, "Irregular dorsal thread"
)

vein = smooth(
    side_distance, 0.067, 0.225, -1870, 790, "Digestive thread width"
)

vein = inverse(vein, -1640, 790, "Narrow dorsal thread")

upper = smooth(dorsal, 0.64, 0.92, -1870, 560, "Dorsal plates")
vein = mul(vein, upper, -1410, 790, "Dorsal tissue")
vein = mul(vein, back_line, -1180, 790, "Individual vein visibility")

vein_break = smooth(
    patch, 0.235, 0.53, -1410, 560, "Broken vein mask"
)

vein = mul(vein, vein_break, -950, 790, "Irregular vein strength")

color = mix(
    vein, color, (0.128, 0.056, 0.035, 1.0),
    -230, 1810, "Dark material along selected backs"
)

head_selection = smooth(
    s, -6.0, 0.8, -1450, 290, "Head shield boundary"
)

head_selection = inverse(
    head_selection, -1220, 290, "Head shield only"
)

lateral_depth = add(dorsal, 0.35, -1450, 60, "Gill height")

lateral_depth = absolute(
    lateral_depth, -1220, 60, "Gill band distance"
)

gills = smooth(
    lateral_depth, 0.03, 0.31, -990, 60, "Gill tissue falloff"
)

gills = inverse(gills, -760, 60, "Gill tissue strip")
gills = mul(gills, head_selection, -530, 60, "Gill tissue position")
gills = mul(gills, shell, -300, 60, "Gill shell mask")

gill_noise = smooth(
    grain, 0.34, 0.67, -530, -160, "Broken gill pigment"
)

gills = mul(gills, gill_noise, -70, 60, "Irregular gill detail")
gills = mul(gills, 0.31, 160, 60, "Subtle gill opacity")

color = mix(
    gills, color, (0.415, 0.144, 0.087, 1.0),
    30, 1810, "Carapace gill shadow"
)

edge_noise = sub(grain, 0.5, -1110, -470, "Edge colour breakup")
edge_noise = mul(edge_noise, 0.125, -880, -470, "Rim irregularity")
edge_coord = add(edge, edge_noise, -650, -470, "Plate edge contour")

rim = smooth(
    edge_coord, 0.814, 0.987, -420, -470, "Thin shell lip"
)

rim = mul(rim, shell, -190, -470, "Pigmented margins")
rim_color = mul(rim, 0.62, 40, -470, "Red edge colour strength")

color = mix(
    rim_color, color, (0.585, 0.113, 0.060, 1.0),
    290, 1810, "Fine red segment edges"
)

vor = node(
    "ShaderNodeTexVoronoi", "Red chromatophores", -2370, -1700
)

vor.voronoi_dimensions = '3D'
vor.feature = 'F1'
vor.distance = 'EUCLIDEAN'

connect(position, vor.inputs["Vector"])

vor.inputs["Scale"].default_value = 665.0
vor.inputs["Randomness"].default_value = 1.0

spot_warp = mul(
    fine, 0.115, -2090, -1440, "Irregular pigment cells"
)

spot_distance = add(
    vor.outputs["Distance"], spot_warp,
    -1860, -1590, "Chromatophore shape"
)

spots = smooth(
    spot_distance, 0.158, 0.316,
    -1630, -1590, "Soft pigment cell boundary"
)

spots = inverse(spots, -1400, -1590, "Fine red pigment cells")

clusters = smooth(
    patch, 0.337, 0.585, -1630, -1320, "Chromatophore clusters"
)

clusters = mul(clusters, dot_strength, -1400, -1320, "Pigment density")
clusters = mul(clusters, shell, -1170, -1320, "Pigmented shell only")
spots = mul(spots, clusters, -940, -1560, "Uneven scattered dots")

color = mix(
    spots, color, (0.388, 0.032, 0.016, 1.0),
    550, 1810, "Red chromatophore detail"
)

flecks = smooth(grain, 0.33, 0.72, -650, -1050, "Flesh grain")
flecks = mul(flecks, shell, -420, -1050, "Flecks inside shell")
flecks = mul(flecks, 0.112, -190, -1050, "Pale tissue flecks")

color = mix(
    flecks, color, (0.767, 0.583, 0.463, 1.0),
    810, 1810, "Fine pale shell flecks"
)

links.new(color, bsdf.inputs["Base Color"])

micro = sub(fine, 0.5, 430, -270, "Micro gloss breakup")
micro = mul(micro, 0.074, 660, -270, "Micro roughness strength")

wet_patches = sub(patch, 0.5, 430, -510, "Uneven water film")
wet_patches = mul(wet_patches, 0.109, 660, -510, "Water film variation")

wetness = add(micro, wet_patches, 890, -270, "Combined gloss breakup")
wetness = mul(wetness, shell, 1120, -270, "Shell gloss mask")
wetness = add(wetness, gloss, 1350, -270, "Wet surface roughness")

lip_gloss = mul(rim, -0.026, 1350, -510, "Wet plate highlights")
wetness = add(wetness, lip_gloss, 1580, -270, "Wet shell finish")

wetness = op(
    'MAXIMUM', wetness, 0.045,
    1810, -270, "Minimum wet roughness"
)

links.new(wetness, bsdf.inputs["Roughness"])

micro_height = mul(fine, 0.080, 660, -1030, "Minute shell relief")
grain_height = mul(grain, 0.210, 660, -1280, "Natural chitin relief")

height = add(micro_height, grain_height, 890, -1030, "Chitin texture")
height = mul(height, shell, 1120, -1030, "Shell normal restriction")

lip_height = mul(rim, 0.62, 1120, -1270, "Raised plate lip")
height = add(height, lip_height, 1350, -1030, "Segment normal detail")

bump = node("ShaderNodeBump", "Fine wet shell normal", 2390, -780)
bump.inputs["Strength"].default_value = 0.29
bump.inputs["Distance"].default_value = 0.000105

connect(height, bump.inputs["Height"])
links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


# ---------------------------------------------------------------------------
# Anatomical frames
# ---------------------------------------------------------------------------

class Spine:
    def __init__(self, curl, twist, lateral_bend):
        self.lengths = [
            6.50 * rnd(0.97, 1.03),
            7.40 * rnd(0.97, 1.03),
            8.55 * rnd(0.97, 1.03),
            6.40 * rnd(0.97, 1.03),
            5.80 * rnd(0.97, 1.03),
            8.55 * rnd(0.97, 1.03),
        ]

        weights = [
            rnd(0.046, 0.068),
            rnd(0.118, 0.143),
            rnd(0.329, 0.363),
            rnd(0.195, 0.218),
            rnd(0.128, 0.151),
            rnd(0.094, 0.112),
        ]

        self.angles = [
            rad(curl) * w / sum(weights) for w in weights
        ]

        self.twist = rad(twist)
        self.lateral_bend = lateral_bend
        self.bounds = [0.0]

        for length in self.lengths:
            self.bounds.append(self.bounds[-1] + length)

        self.end = self.bounds[-1]
        self.head_scale = 1.145
        self.abdomen_scale = 1.125

    def frame(self, s):
        if s <= 0.0:
            f = clamp(-s / 29.0, 0.0, 1.8)
            a = 0.061 * f
            x = s * self.head_scale

            if s < -28.6:
                x = -28.6 * self.head_scale + (s + 28.6)

            p = V((x, -0.88 * f * f, 0.0))
            lateral_slope = 0.0

        else:
            p = V((0.0, 0.0, 0.0))
            a = 0.0
            remaining = s

            for length, angle in zip(self.lengths, self.angles):
                travel = min(length, max(0.0, remaining))

                if travel > 0.0:
                    k = angle / length
                    end_angle = a - travel * k

                    p.x += (
                        (sin(a) - sin(end_angle)) / k
                    ) * self.abdomen_scale

                    p.y += (
                        (cos(end_angle) - cos(a)) / k
                    ) * self.abdomen_scale

                    a = end_angle

                remaining -= travel

            if remaining > 0.0:
                p += V((cos(a), sin(a), 0.0)) * remaining

            f = clamp(s / self.end, 0.0, 1.0)
            p.z += self.lateral_bend * f * f

            lateral_slope = (
                2.0 * self.lateral_bend * f /
                (self.end * self.abdomen_scale)
                if s < self.end else 0.0
            )

        tangent = V((cos(a), sin(a), lateral_slope)).normalized()
        dorsal = V((-sin(a), cos(a), 0.0))
        side = tangent.cross(dorsal).normalized()

        f = clamp((s + 15.0) / (self.end + 15.0), 0.0, 1.0)
        twist = self.twist * f * f

        up = dorsal * cos(twist) + side * sin(twist)
        across = side * cos(twist) - dorsal * sin(twist)

        return p, tangent, up, across

    def point(self, s, d=0.0, b=0.0):
        p, t, up, side = self.frame(s)
        return p + up * d + side * b


def body_fields(s, d, b):
    return (
        clamp((s + 30.0) / 80.0, 0.0, 1.0),
        clamp(0.5 + 0.5 * d, 0.0, 1.0),
        clamp(0.5 + 0.5 * b, 0.0, 1.0),
    )


def make_body(spine, tint, breadth, green, vein, dots):
    rings = []
    returns = []
    phase = rnd(-0.8, 0.8)

    def ring(s, depth, width, edge_value, strength,
             centre=0.0, skirt=0.0, rear=0.0,
             sides=8, slope=0.0, sharp=False):

        ring_ids = []

        for j in range(sides):
            angle = 2.0 * PI * j / sides
            d = cos(angle)
            b = sin(angle)

            if d < 0.0:
                d *= 0.914 + 0.044 * abs(b)

            radius = 1.0 + 0.011 * sin(
                angle * 3.0 + phase + 0.026 * s
            )

            flap = abs(b) * max(0.0, 0.38 - d)
            offset = skirt * flap + rear * abs(b)
            offset += 0.066 * sin(j * 1.71 + phase) * abs(b)

            station = s + offset
            p, t, up, side = spine.frame(station)

            local_d = d * depth * radius + centre
            local_b = b * width * breadth * radius

            q = p + up * local_d + side * local_b

            normal = (
                up * (d / max(0.1, depth)) +
                side * (b / max(0.1, width * breadth))
            ).normalized()

            normal = (normal - t * slope).normalized()

            if d > 0.0:
                col = blend(
                    (0.606, 0.367, 0.295),
                    (0.591, 0.258, 0.177), d
                )
            else:
                col = blend(
                    (0.606, 0.367, 0.295),
                    (0.517, 0.421, 0.389), -d
                )

            if s < -1.0:
                head_depth = math.exp(-((s + 15.5) / 9.8) ** 2)

                head_depth *= 0.50 + 0.50 * (
                    1.0 - abs(d - 0.1) * 0.67
                )

                col = blend(
                    col, (0.424, 0.262, 0.194),
                    0.265 * head_depth
                )

                col = blend(
                    col, (0.206, 0.194, 0.121),
                    0.38 * head_depth * green
                )

                if d < -0.3:
                    col = blend(col, (0.628, 0.223, 0.142), 0.18)

            if s > spine.end * 0.68:
                col = blend(col, (0.620, 0.209, 0.121), 0.25)

            if d > 0.9:
                col = blend(
                    col, (0.390, 0.141, 0.086), vein * 0.22
                )

            col = scale_color(col, tint * strength)

            ring_ids.append(vertex(
                q, col,
                body_fields(station, d, b),
                (edge_value, 1.0, 0.145 + (1.0 - d) * 0.013),
                (green, vein, dots),
                normal
            ))

        rings.append(ring_ids)

        if sharp:
            sharp_ring(ring_ids)

    ring(-28.60, 3.50, 2.95, 0.07, 0.90,
         centre=0.92, slope=0.56)

    ring(-23.95, 6.03, 5.30, 0.12, 0.97,
         centre=0.57, slope=0.31)

    ring(-14.75, 8.04, 6.76, 0.20, 1.02,
         centre=0.24, slope=0.043)

    ring(-5.52, 7.65, 6.76, 0.46, 1.00,
         centre=-0.08, slope=-0.055)

    ring(0.24, 7.17, 6.48, 1.00, 0.99,
         skirt=0.54, rear=0.58, slope=-0.075, sharp=True)

    depths = [6.96, 6.92, 6.75, 6.08, 5.02, 3.92, 2.48]
    widths = [6.12, 6.12, 5.96, 5.31, 4.31, 3.29, 1.96]
    skirts = [0.61, 0.76, 0.91, 0.69, 0.53, 0.38, 0.24]

    for i in range(6):
        a = spine.bounds[i]
        b = spine.bounds[i + 1]
        sides = 8 if i < 4 else 6

        taper = (
            0.5 * (depths[i + 1] - depths[i]) +
            0.5 * (widths[i + 1] - widths[i])
        ) / max(1.0, (b - a) * spine.abdomen_scale)

        returns.append(len(rings) - 1)

        ring(
            a - 0.075,
            depths[i] * 0.948, widths[i] * 0.945,
            0.025, 0.940,
            skirt=skirts[i] * 0.73,
            rear=0.56 if i == 0 else 0.0,
            sides=sides, slope=taper, sharp=True
        )

        if i == 2:
            ring(
                lerp(a, b, 0.485),
                lerp(depths[i], depths[i + 1], 0.43) * 1.040,
                lerp(widths[i], widths[i + 1], 0.43) * 1.035,
                0.38, 1.024, skirt=0.66,
                sides=8, slope=taper
            )

        ring(
            b + 0.120,
            depths[i + 1] * 1.021,
            widths[i + 1] * 1.028,
            1.0, 1.0,
            skirt=skirts[i + 1] * 0.84,
            sides=sides, slope=taper, sharp=True
        )

    loft(rings, returns)


def make_eye(spine, side_sign):
    root = spine.point(-25.75, 1.85, side_sign * 2.28)

    axis = V((-0.69, 0.20, side_sign * 0.696)).normalized()
    centre = root + axis * rnd(2.12, 2.38)

    u = perpendicular(axis, V((0.0, 1.0, 0.0)))
    v = axis.cross(u).normalized()
    radius = rnd(1.095, 1.205)

    rings = [[vertex(
        root, (0.162, 0.064, 0.038),
        finish=(0.0, 0.0, 0.148),
        normal=-axis
    )]]

    for k, (along, size) in enumerate(
            ((-0.58, 0.825), (0.42, 0.935))):
        ring = []

        for j in range(5):
            angle = 2.0 * PI * j / 5.0 + 0.18
            radial = u * cos(angle) + v * sin(angle)

            q = centre + axis * (along * radius)
            q += radial * (radius * size)

            normal = (axis * along + radial * size).normalized()

            col = (
                (0.0062, 0.0048, 0.0039)
                if k == 0 else (0.0024, 0.0021, 0.0019)
            )

            ring.append(vertex(
                q, col,
                finish=(0.0, 0.0, 0.066),
                normal=normal
            ))

        rings.append(ring)

    rings.append([vertex(
        centre + axis * radius,
        (0.0020, 0.0018, 0.0017),
        finish=(0.0, 0.0, 0.055),
        normal=axis
    )])

    loft(rings)


# ---------------------------------------------------------------------------
# Shell contact maps
# ---------------------------------------------------------------------------

GRID = 1.0

support = {}
surface_support = {}
placed_samples = []
individual_support = []
animals = []


def raster(points, polygons, offset, target, upper, restrict=None):
    for ia, ib, ic in polygons:
        a = points[ia - offset]
        b = points[ib - offset]
        c = points[ic - offset]

        ax, ay, az = a
        bx, by, bz = b
        cx, cy, cz = c

        den = (
            (by - cy) * (ax - cx) +
            (cx - bx) * (ay - cy)
        )

        if abs(den) < 1.0e-9:
            continue

        inv = 1.0 / den

        x0 = math.ceil(min(ax, bx, cx) / GRID)
        x1 = math.floor(max(ax, bx, cx) / GRID)
        y0 = math.ceil(min(ay, by, cy) / GRID)
        y1 = math.floor(max(ay, by, cy) / GRID)

        for ix in range(x0, x1 + 1):
            x = ix * GRID

            for iy in range(y0, y1 + 1):
                key = (ix, iy)

                if restrict is not None and key not in restrict:
                    continue

                y = iy * GRID

                wa = (
                    (by - cy) * (x - cx) +
                    (cx - bx) * (y - cy)
                ) * inv

                wb = (
                    (cy - ay) * (x - cx) +
                    (ax - cx) * (y - cy)
                ) * inv

                wc = 1.0 - wa - wb

                if min(wa, wb, wc) < -0.00001:
                    continue

                z = wa * az + wb * bz + wc * cz

                if upper:
                    if z > target.get(key, -10000.0):
                        target[key] = z
                elif z < target.get(key, 10000.0):
                    target[key] = z


def support_height(x, y):
    ix = round(x / GRID)
    iy = round(y / GRID)

    return max(
        surface_support.get((ix + dx, iy + dy), 0.0)
        for dx, dy in (
            (0, 0), (-1, 0), (1, 0),
            (0, 1), (0, -1)
        )
    )


def rotation_matrix(yaw, roll, pitch):
    return (
        Matrix.Rotation(rad(yaw), 3, 'Z') @
        Matrix.Rotation(rad(-pitch), 3, 'Y') @
        Matrix.Rotation(rad(roll), 3, 'X')
    )


SAMPLE_STATIONS = (
    (-26.0, 4.3), (-21.0, 5.9), (-15.0, 6.9),
    (-9.0, 6.9), (-3.0, 6.6), (3.0, 6.3),
    (9.0, 6.1), (15.0, 5.8), (21.0, 5.4),
    (27.0, 4.6), (33.0, 3.7), (39.0, 2.8),
    (43.0, 2.1)
)


def spine_samples(spine, rotation, centre, size):
    result = []

    for station, radius in SAMPLE_STATIONS:
        q = (rotation @ spine.point(station)) * size + centre
        result.append((q.x, q.y, radius * size))

    return result


def sample_clearance(a, b, dx=0.0, dy=0.0):
    best = 10000.0

    for ax, ay, ar in a:
        for bx, by, br in b:
            x = ax + dx - bx
            y = ay + dy - by

            clearance = math.sqrt(x * x + y * y) - ar - br

            if clearance < best:
                best = clearance

    return best


def fit_connections(spine, centre, yaw, roll, pitch,
                    size, targets, freedom):

    base = V((centre[0], centre[1], 0.0))

    if not targets or freedom <= 0.0:
        return base

    rotation = rotation_matrix(yaw, roll, pitch)
    samples = spine_samples(spine, rotation, base, size)

    best = None

    for ix in range(-5, 6):
        for iy in range(-5, 6):
            dx = freedom * ix / 5.0
            dy = freedom * iy / 5.0

            if dx * dx + dy * dy > freedom * freedom * 1.05:
                continue

            score = 0.055 * (dx * dx + dy * dy)

            for target in targets:
                gap = sample_clearance(
                    samples, placed_samples[target], dx, dy
                )

                score += 5.2 * max(0.0, gap + 1.7) ** 2
                score += 0.024 * max(0.0, -gap - 8.0) ** 2

            if best is None or score < best[0]:
                best = (score, dx, dy)

    return base + V((best[1], best[2], 0.0))


class Pose:
    def __init__(self, rotation, translation, size, floor_low):
        self.rotation = rotation.copy()
        self.translation = translation.copy()
        self.size = size
        self.floor_low = floor_low

    def floor_curve(self, value):
        if value >= 0.95:
            return value

        return max(
            0.0,
            0.95 * (value - self.floor_low) /
            (0.95 - self.floor_low)
        )

    def world(self, p):
        return (self.rotation @ p) * self.size + self.translation

    def attached(self, p):
        q = self.world(p)
        q.z = self.floor_curve(q.z)
        return q


def settle(first_v, first_f, centre, yaw, roll, pitch,
           size, spine, elevated, back_pose, targets):

    local = verts[first_v:]
    polygons = faces[first_f:]
    best = None

    roll_choices = (
        (0.0, -5.0, 5.0, -10.0, 10.0)
        if not back_pose else
        (0.0, -5.0, 5.0, -9.0, 9.0)
    )

    pitch_choices = (
        (0.0, -4.0, 4.0, -8.0, 8.0, -13.0, 13.0, -17.0, 17.0)
        if not back_pose else
        (0.0, -4.0, 4.0, -8.0, 8.0, -12.0, 12.0)
    )

    local_centres = [
        spine.point(station)
        for station in (-24.0, -14.0, -3.0, 10.0, 22.0, 36.0)
    ]

    offsets = [(0.0, 0.0)]

    if elevated:
        offsets.extend([
            (-3.0, 0.0), (3.0, 0.0),
            (0.0, -3.0), (0.0, 3.0)
        ])

    for dr in roll_choices:
        for dp in pitch_choices:
            rotation = rotation_matrix(
                yaw, roll + dr, pitch + dp
            )

            rotated = [(rotation @ p) * size for p in local]

            lowest = min(q.z for q in rotated)
            highest = max(q.z for q in rotated)

            mass_heights = [
                (rotation @ p).z * size for p in local_centres
            ]

            tail = (rotation @ spine.point(spine.end)) * size
            head = (rotation @ spine.point(-25.0)) * size

            for dx, dy in offsets:
                candidate_centre = centre + V((dx, dy, 0.0))

                points = [
                    q + candidate_centre for q in rotated
                ]

                bottom = {}

                if support:
                    raster(
                        points, polygons, first_v,
                        bottom, False, support
                    )

                table_height = -lowest - 0.45
                other_height = -10000.0

                if bottom:
                    other_height = max(
                        support[key] - value
                        for key, value in bottom.items()
                    ) - 1.18

                z = max(table_height, other_height)

                score = sum(mass_heights) / len(mass_heights) + z
                score += 0.0055 * dr * dr + 0.0033 * dp * dp
                score += 0.08 * (dx * dx + dy * dy)

                tail_z = tail.z + z
                head_z = head.z + z

                score += max(
                    0.0, highest + z - 48.0
                ) ** 2 * 0.42

                score += max(
                    0.0, tail_z - (34.0 if elevated else 18.0)
                ) * 0.52

                score += max(
                    0.0, head_z - (38.0 if elevated else 20.0)
                ) * 0.22

                contacts = []

                if bottom and other_height > table_height:
                    contacts.extend(
                        (key[0] * GRID, key[1] * GRID)
                        for key, value in bottom.items()
                        if value + z - support[key] < 0.90
                    )

                contacts.extend(
                    (q.x, q.y) for q in points
                    if q.z + z < 0.78
                )

                if contacts:
                    spread = (
                        max(q[0] for q in contacts) -
                        min(q[0] for q in contacts) +
                        max(q[1] for q in contacts) -
                        min(q[1] for q in contacts)
                    )

                    score -= min(1.3, len(contacts) * 0.030)
                    score -= min(2.1, spread * 0.047)

                if targets:
                    overlapping = 0
                    close_supports = 0

                    for target in targets:
                        target_map = individual_support[target]

                        overlap = 0
                        minimum_gap = 10000.0

                        for key, value in bottom.items():
                            h = target_map.get(key)

                            if h is not None:
                                overlap += 1
                                minimum_gap = min(
                                    minimum_gap, value + z - h
                                )

                        if overlap >= 4:
                            overlapping += 1

                        if minimum_gap <= 1.0:
                            close_supports += 1

                    score += 2.25 * (len(targets) - overlapping)
                    score -= 0.65 * close_supports

                if best is None or score < best[0]:
                    best = (
                        score, rotation, z, points,
                        lowest, candidate_centre
                    )

    _, rotation, z, points, lowest, chosen_centre = best

    translation = chosen_centre.copy()
    translation.z = z

    pose = Pose(
        rotation, translation, size, min(0.0, lowest + z)
    )

    for i, q in enumerate(points):
        q.z = pose.floor_curve(q.z + z)
        verts[first_v + i] = q

        normal = analytic_normals[first_v + i]

        if normal is not None:
            analytic_normals[first_v + i] = (
                rotation @ normal
            ).normalized()

    return pose


# ---------------------------------------------------------------------------
# Closed appendages
# ---------------------------------------------------------------------------

def strip(points, widths, thicknesses, colors, hint,
          roughness=0.17, pointed_start=False):

    first = len(verts)
    rings = []
    previous = None

    for i, p in enumerate(points):
        if i == len(points) - 1 or (i == 0 and pointed_start):
            rings.append([vertex(
                p, colors[i], finish=(0.0, 0.0, roughness)
            )])
            continue

        if i == 0:
            direction = points[1] - p
        else:
            direction = points[i + 1] - points[i - 1]

        if direction.length_squared < 1.0e-10:
            direction = V((1.0, 0.0, 0.0))

        direction.normalize()

        u = perpendicular(
            direction, previous if previous is not None else hint
        )

        if previous is not None and u.dot(previous) < 0.0:
            u.negate()

        v = direction.cross(u).normalized()
        previous = u
        ring = []

        for du, dv in (
            (1.0, -0.47),
            (-1.0, -0.47),
            (0.0, 0.93)
        ):
            q = (
                p +
                u * (du * widths[i]) +
                v * (dv * thicknesses[i])
            )

            ring.append(vertex(
                q, colors[i], finish=(0.0, 0.0, roughness)
            ))

        rings.append(ring)

    loft(rings)
    compress_component(first)


def tetrahedron(points, color):
    first_v = len(verts)
    first_f = len(faces)

    a, b, c, d = [
        vertex(p, color, finish=(0.0, 0.0, 0.152))
        for p in points
    ]

    triangle(a, c, b)
    triangle(a, b, d)
    triangle(b, c, d)
    triangle(c, a, d)

    orient(first_f)
    compress_component(first_v)


def make_rostrum(spine, pose):
    size = pose.size
    rotation = pose.rotation

    root = pose.attached(spine.point(-23.1, 4.65, 0.0))

    middle = soft_floor(
        pose.world(spine.point(-34.7, 6.65, 0.04)), 0.76
    )

    tip = soft_floor(
        pose.world(
            spine.point(-45.8 + rnd(-0.85, 0.85), 8.13, 0.08)
        ),
        0.20
    )

    dorsal = rotation @ V((0.0, 1.0, 0.0))
    across = rotation @ V((0.0, 0.0, 1.0))

    strip(
        [root, middle, tip],
        [1.01 * size, 0.625 * size, 0.0],
        [0.69 * size, 0.405 * size, 0.0],
        [
            (0.607, 0.205, 0.119),
            (0.573, 0.106, 0.050),
            (0.407, 0.052, 0.023)
        ],
        dorsal, 0.145
    )

    for f, height in (
        (0.243, 1.66),
        (0.437, 1.39),
        (0.644, 1.02)
    ):
        if f < 0.52:
            p = root.lerp(middle, f / 0.52)
            axis = (middle - root).normalized()
        else:
            p = middle.lerp(tip, (f - 0.52) / 0.48)
            axis = (tip - middle).normalized()

        d = perpendicular(axis, dorsal)
        b = axis.cross(d).normalized()

        if b.dot(across) < 0.0:
            b.negate()

        base_point = p + d * (0.20 * size)

        tetrahedron(
            [
                base_point - axis * 1.05 * size + b * 0.21 * size,
                base_point - axis * 0.72 * size - b * 0.21 * size,
                base_point + axis * 0.65 * size,
                base_point + d * height * size + axis * 0.69 * size
            ],
            (0.533, 0.094, 0.045)
        )

    return tip


def make_fan(spine, pose, tint, spread, fan_roll):
    size = pose.size
    rotation = pose.rotation

    p, tangent, dorsal, across = spine.frame(spine.end - 0.18)
    joint = pose.attached(p)

    tangent = (rotation @ tangent).normalized()
    across = (rotation @ across).normalized()
    dorsal = (rotation @ dorsal).normalized()

    projected = V((tangent.x, tangent.y, 0.0))

    if projected.length_squared < 1.0e-8:
        projected = V((-across.y, across.x, 0.0))

    if projected.length_squared < 1.0e-8:
        projected = V((1.0, 0.0, 0.0))

    projected.normalize()

    lower_limit = -max(0.0, joint.z - 0.76) / (16.8 * size)
    lower_limit = max(-0.78, lower_limit)

    probe = joint + projected * (11.0 * size)
    nearby = support_height(probe.x, probe.y)

    if nearby > joint.z + 3.0:
        nearby = 0.0

    drape = (nearby + 0.50 - joint.z) / (15.2 * size)

    target_z = clamp(
        min(tangent.z - 0.18, drape + 0.10),
        lower_limit, 0.13
    )

    target_z = min(
        target_z, (48.8 - joint.z) / (16.4 * size)
    )

    target_z = clamp(target_z, -0.84, 0.18)

    new_t = projected * math.sqrt(1.0 - target_z * target_z)
    new_t.z = target_z

    turn = tangent.rotation_difference(new_t)

    tangent = new_t
    across = turn @ across
    dorsal = turn @ dorsal

    flat_axis = V((-tangent.y, tangent.x, 0.0)).normalized()

    if flat_axis.dot(across) < 0.0:
        flat_axis.negate()

    flatten = clamp(1.0 - joint.z / 21.0, 0.46, 0.98)
    flatten *= 0.80 + 0.20 * spread

    across = perpendicular(
        tangent, across.lerp(flat_axis, flatten)
    )

    roll_matrix = Matrix.Rotation(
        rad(fan_roll) * (1.0 - 0.55 * flatten), 3, tangent
    )

    across = (roll_matrix @ across).normalized()
    dorsal = across.cross(tangent).normalized()

    first_fan_vertex = len(verts)
    angles = (-35.5, -17.5, 0.0, 18.2, 35.8)

    for k, base_angle in enumerate(angles):
        a = rad(base_angle * spread + rnd(-1.65, 1.65))

        axis = (
            tangent * cos(a) + across * sin(a)
        ).normalized()

        width_axis = (
            across * cos(a) - tangent * sin(a)
        ).normalized()

        fold = rad(
            (k - 2) * (1.0 - spread) * 13.0 + rnd(-3.8, 3.8)
        )

        width_axis = (
            Matrix.Rotation(fold, 3, axis) @ width_axis
        ).normalized()

        normal = axis.cross(width_axis).normalized()

        length = (12.1, 14.5, 16.1, 14.3, 12.0)[k]
        length *= size * rnd(0.958, 1.042)

        width = (2.01, 2.24, 1.72, 2.20, 2.03)[k]
        width *= size * rnd(0.95, 1.045)
        width *= 0.82 + 0.18 * spread

        root = joint - tangent * (1.12 * size)
        root += across * ((k - 2) * 0.378 * size)

        root += dorsal * (
            (k - 2) * 0.095 * (1.0 - spread) * size
        )

        outline = (
            (0.00, -0.07),
            (0.47, -0.95),
            (0.88, -0.65),
            (1.00, 0.19),
            (0.57, 0.92),
        )

        first_v = len(verts)

        rim_points = [
            root + axis * (f * length) + width_axis * (w * width)
            for f, w in outline
        ]

        centre = root + axis * (0.54 * length)

        if min(q.z for q in rim_points) < 0.23:
            horizontal = V((-axis.y, axis.x, 0.0))

            if horizontal.length_squared > 1.0e-9:
                horizontal.normalize()

                if horizontal.dot(width_axis) < 0.0:
                    horizontal.negate()

                width_axis = perpendicular(
                    axis, width_axis.lerp(horizontal, 0.86)
                )

                normal = axis.cross(width_axis).normalized()

                rim_points = [
                    root +
                    axis * (f * length) +
                    width_axis * (w * width)
                    for f, w in outline
                ]

        rim = []

        for q, (f, w) in zip(rim_points, outline):
            col = blend(
                (0.629, 0.284, 0.193),
                (0.520, 0.104, 0.056),
                f * 0.87
            )

            rim.append(vertex(
                q, scale_color(col, tint),
                body_fields(spine.end + f * length, 0.0, w),
                (0.77 + 0.23 * f, 0.70, 0.143),
                (0.0, 0.0, 0.75)
            ))

        upper = vertex(
            centre + normal * 0.315 * size,
            scale_color((0.672, 0.377, 0.265), tint),
            body_fields(spine.end + 4.7, 0.48, 0.0),
            (0.07, 0.78, 0.132),
            (0.0, 0.0, 0.69),
            normal
        )

        lower = vertex(
            centre - normal * 0.285 * size,
            scale_color((0.530, 0.252, 0.176), tint),
            body_fields(spine.end + 4.7, -0.54, 0.0),
            (0.12, 0.68, 0.166),
            (0.0, 0.0, 0.63),
            -normal
        )

        first_f = len(faces)

        for j in range(5):
            m = (j + 1) % 5
            triangle(rim[j], rim[m], upper)
            triangle(rim[m], rim[j], lower)

        orient(first_f)
        sharp_ring(rim)
        compress_component(first_v)

    return first_fan_vertex


def folded_paddle(root, middle, tip, hint,
                  width, thickness, colors, full):

    first_v = len(verts)
    first_f = len(faces)

    axis = tip - root

    if axis.length_squared < 1.0e-10:
        axis = V((1.0, 0.0, 0.0))

    axis.normalize()

    u = perpendicular(axis, hint)
    normal = axis.cross(u).normalized()

    if full:
        centre_line = root.lerp(tip, 0.56)
        bend = clamp((middle - centre_line).dot(u), -0.52, 0.52)
        shoulder = centre_line + u * bend

        a = vertex(
            root, colors[0], finish=(0.0, 0.0, 0.169)
        )

        b = vertex(
            shoulder - u * width,
            colors[1], finish=(0.0, 0.0, 0.166)
        )

        c = vertex(
            tip, colors[2], finish=(0.0, 0.0, 0.164)
        )

        d = vertex(
            shoulder + u * width * 0.87,
            colors[1], finish=(0.0, 0.0, 0.166)
        )

        centre = root.lerp(tip, 0.51).lerp(shoulder, 0.32)

        upper = vertex(
            centre + normal * thickness,
            colors[1], finish=(0.0, 0.0, 0.151)
        )

        lower = vertex(
            centre - normal * thickness,
            colors[0], finish=(0.0, 0.0, 0.176)
        )

        rim = (a, b, c, d)

        for j in range(4):
            m = (j + 1) % 4
            triangle(rim[j], rim[m], upper)
            triangle(rim[m], rim[j], lower)

        orient(first_f)
        sharp_ring(rim)
        compress_component(first_v)

    else:
        strip(
            [root, middle, tip],
            [0.0, width, 0.0],
            [0.0, thickness * 1.40, 0.0],
            colors, u, 0.168, True
        )


def make_legs(spine, pose, tint):
    rotation = pose.rotation
    size = pose.size

    root_color = scale_color((0.599, 0.239, 0.161), tint)
    paddle_color = scale_color((0.597, 0.166, 0.094), tint)
    tip_color = scale_color((0.485, 0.087, 0.045), tint)

    near_side = (
        1.0 if (rotation @ V((0.0, 0.0, 1.0))).z >= 0.0
        else -1.0
    )

    far_side = -near_side

    arrangement = (
        (near_side, -21.3, 4.30, True, False),
        (near_side, -15.7, 5.58, True, False),
        (near_side, -8.75, 5.75, True, False),
        (far_side, -18.5, 4.95, False, False),
        (far_side, -10.8, 5.67, False, False),
        (near_side, 3.1, 5.63, True, True),
        (near_side, 11.1, 5.45, True, True),
        (near_side, 20.0, 4.92, False, True),
        (far_side, 8.2, 5.38, False, True),
    )

    direction_bias = rnd(-0.75, 0.75)

    for side_sign, station, depth, full, pleopod in arrangement:
        station += rnd(-0.78, 0.78)

        if pleopod:
            reach = rnd(4.45, 6.85)
            outward = rnd(2.35, 3.65)
            breadth = rnd(0.93, 1.27)
            lateral = rnd(2.2, 3.25)

        else:
            reach = rnd(5.45, 8.10) + direction_bias
            outward = rnd(2.80, 4.30)
            breadth = rnd(0.72, 1.04)
            lateral = rnd(2.55, 3.65)

        root = pose.attached(spine.point(
            station, -depth * 0.76,
            side_sign * lateral * 0.72
        ))

        middle = pose.world(spine.point(
            station + reach * rnd(0.42, 0.59),
            -depth - outward * 0.89,
            side_sign * (lateral + rnd(0.48, 1.21))
        ))

        tip = pose.world(spine.point(
            station + reach,
            -depth - outward * rnd(0.76, 1.12),
            side_sign * (lateral + rnd(0.32, 1.43))
        ))

        middle = soft_floor(middle, 0.30)
        tip = soft_floor(tip, 0.16)

        p, t, d, b = spine.frame(station + reach * 0.48)

        hint = rotation @ (
            d * 0.84 + b * side_sign * 0.54
        )

        colors = [
            root_color,
            blend(paddle_color, root_color, rnd(0.05, 0.31)),
            blend(tip_color, paddle_color, rnd(0.20, 0.61)),
        ]

        folded_paddle(
            root, middle, tip, hint,
            breadth * size,
            rnd(0.17, 0.245) * size,
            colors, full
        )


def make_short_feelers(spine, pose, tint, index, rostrum_tip):
    rotation = pose.rotation
    size = pose.size

    for j, side_sign in enumerate((-1.0, 1.0)):
        root = pose.attached(
            spine.point(-25.32, -0.48, side_sign * 2.15)
        )

        middle = soft_floor(
            pose.world(spine.point(
                -32.1, -0.75, side_sign * rnd(3.45, 4.55)
            )), 0.36
        )

        tip = soft_floor(
            pose.world(spine.point(
                -rnd(39.5, 44.6), rnd(-2.20, 0.65),
                side_sign * rnd(4.90, 7.45)
            )), 0.13
        )

        strip(
            [root, middle, tip],
            [0.0, rnd(0.38, 0.61) * size, 0.0],
            [0.0, 0.235 * size, 0.0],
            [
                scale_color((0.607, 0.222, 0.133), tint),
                scale_color((0.590, 0.142, 0.075), tint),
                scale_color((0.431, 0.063, 0.030), tint)
            ],
            rotation @ V((0.0, 1.0, 0.0)),
            0.155, True
        )


# ---------------------------------------------------------------------------
# Asymmetric, interlocking heap
# ---------------------------------------------------------------------------

# Two overlapping outside pairs form the irregular ends of the spill.
# Two more animals nest against those pairs and extend under the centre.
# Five crossing animals occupy the broad middle and cover the junctions.
#
# Centre, yaw, roll, pitch, curl, twist, size, breadth,
# head pigmentation, dorsal line, fan spread, fan roll,
# antenna intervals, supporting neighbours, lateral freedom.

# Arranged by hand: five below, four across them, one on top and two at the rim.
layout = [
    ((-38.0, 70.0), 200.0, 175.0, 1.0, 78.0, 10.0, 1.012, 1.06, 0.62, 0.43, 0.69, -13.0, (5, 4), (), 0.0),
    ((40.0, 62.0), 75.0, 6.0, -2.0, 60.0, -12.0, 1.0, 1.06, 0.33, 0.23, 0.72, 19.0, (5, 4), (), 0.0),
    ((-52.0, -14.0), 95.0, 174.0, 0.0, 86.0, 13.0, 1.015, 1.06, 0.57, 0.48, 0.77, -8.0, (5, 4), (), 0.0),
    ((44.0, -20.0), -60.0, 8.0, 1.0, 71.0, -10.0, 0.99, 1.06, 0.4, 0.27, 0.52, 12.0, (5, 4), (), 0.0),
    ((-6.0, -78.0), 165.0, 174.0, -3.0, 62.0, 15.0, 1.008, 1.06, 0.68, 0.47, 0.88, -18.0, (5, 4), (), 0.0),
    ((-8.0, 28.0), 150.0, 4.0, 4.0, 81.0, 12.0, 1.012, 1.06, 0.37, 0.32, 0.39, 23.0, (5, 4), (), 0.0),
    ((8.0, -30.0), 25.0, 176.0, 1.0, 72.0, 17.0, 0.995, 1.06, 0.53, 0.22, 0.62, 11.0, (5, 4), (), 0.0),
    ((-24.0, -46.0), -120.0, -6.0, -4.0, 88.0, -13.0, 1.006, 1.06, 0.31, 0.39, 0.82, -14.0, (5, 4), (), 0.0),
    ((30.0, 30.0), -160.0, 173.0, 2.0, 66.0, 9.0, 0.996, 1.06, 0.67, 0.52, 0.47, 17.0, (5, 4), (), 0.0),
    ((-4.0, 2.0), -50.0, -103.0, -14.0, 48.0, 11.0, 1.0, 1.06, 0.45, 0.34, 0.74, -10.0, (5, 4), (), 0.0),
    ((-64.0, -110.0), -150.0, 5.0, 3.0, 94.0, -14.0, 0.985, 1.06, 0.5, 0.3, 0.6, 9.0, (5, 4), (), 0.0),
    ((56.0, 97.0), 15.0, 172.0, -3.0, 78.0, -16.0, 0.991, 1.06, 0.49, 0.42, 0.4, 15.0, (5, 4), (), 0.0),
]


for index, data in enumerate(layout):
    (
        centre, yaw, roll, pitch, curl, twist, size, breadth,
        green, vein, fan_spread, fan_roll, sections,
        targets, freedom
    ) = data

    first_v = len(verts)
    first_f = len(faces)

    spine = Spine(curl, twist, rnd(-1.75, 1.75))
    tint = rnd(0.973, 1.024)
    dots = rnd(0.78, 0.98)

    make_body(spine, tint, breadth, green, vein, dots)
    make_eye(spine, -1.0)
    make_eye(spine, 1.0)

    shell_end_v = len(verts)
    shell_end_f = len(faces)

    fitted_centre = fit_connections(
        spine, centre, yaw, roll, pitch, size, targets, freedom
    )

    nominal_rotation = rotation_matrix(yaw, roll, pitch)

    nominal_tip = (
        nominal_rotation @ spine.point(-45.8, 8.13, 0.08)
    ) * size

    pose = settle(
        first_v, first_f, fitted_centre,
        yaw, roll, pitch, size, spine,
        index >= 7, index == 11, targets
    )

    rostrum_tip = make_rostrum(spine, pose)

    fan_start = make_fan(
        spine, pose, tint, fan_spread, fan_roll
    )

    fan_end = len(verts)

    # Rigid translations establish the body envelope without changing
    # the anatomical proportions or the curl of individual shrimp.

    shift = V((0.0, 0.0, 0.0))

    if shift.length_squared > 1.0e-12:
        for p in verts[first_v:]:
            p += shift

        pose.translation += shift
        rostrum_tip += shift

    if index <= 3:
        bottom = {}

        if support:
            raster(
                verts[first_v:shell_end_v],
                faces[first_f:shell_end_f],
                first_v, bottom, False, support
            )

        table_adjust = -min(
            p.z for p in verts[first_v:shell_end_v]
        )

        other_adjust = -10000.0

        if bottom:
            other_adjust = max(
                support[key] - value
                for key, value in bottom.items()
            ) - 1.12

        adjust = max(table_adjust, other_adjust)

        if abs(adjust) > 0.0001:
            for p in verts[first_v:]:
                p.z += adjust

            pose.translation.z += adjust
            rostrum_tip.z += adjust

            compress_component(first_v)

    make_legs(spine, pose, tint)

    make_short_feelers(
        spine, pose, tint, index, rostrum_tip
    )

    animal_support = {}

    raster(
        verts[first_v:shell_end_v],
        faces[first_f:shell_end_f],
        first_v, animal_support, True
    )

    individual_support.append(animal_support)

    for key, value in animal_support.items():
        if value > support.get(key, -10000.0):
            support[key] = value

    raster(
        verts[first_v:],
        faces[first_f:],
        first_v, surface_support, True
    )

    placed_samples.append(
        spine_samples(
            spine, pose.rotation, pose.translation, size
        )
    )

    animals.append({
        "spine": spine,
        "pose": pose,
        "size": size,
        "tint": tint,
        "sections": sections,
        "first_v": first_v,
        "last_v": len(verts),
        "first_f": first_f,
        "last_f": len(faces),
    })

    assert len(faces) - first_f == 456


# ---------------------------------------------------------------------------
# Draped, swept-back antennae
# ---------------------------------------------------------------------------

def bezier(a, b, c, d, t):
    u = 1.0 - t

    return (
        a * (u * u * u) +
        b * (3.0 * u * u * t) +
        c * (3.0 * u * t * t) +
        d * (t * t * t)
    )


def path_length(points):
    return sum(
        (b - a).length for a, b in zip(points, points[1:])
    )


def inside_limit(value, low, high, margin=5.0):
    if value < low + margin:
        return low + margin * math.exp(
            max(-15.0, (value - low - margin) / margin)
        )

    if value > high - margin:
        return high - margin * math.exp(
            max(-15.0, (high - margin - value) / margin)
        )

    return value


def antenna_candidate(root, forward, lateral, reach, sweep,
                      return_amount, sections, arch):

    a = root.copy()
    a.z = 0.0

    b = (
        a +
        forward * (reach * 0.095) +
        lateral * (sweep * 0.68)
    )

    c = (
        a +
        forward * (reach * 0.58) +
        lateral * (sweep * 1.18)
    )

    d = (
        a +
        forward * reach +
        lateral * (sweep * return_amount)
    )

    points = []

    for j in range(sections + 1):
        f = j / sections
        t = 0.73 * f + 0.27 * f * f

        q = bezier(a, b, c, d, t)

        q.x = inside_limit(q.x, -116.0, 119.0, 7.0)
        q.y = inside_limit(q.y, -150.0, 151.0, 8.0)

        q.z = 0.20 + (root.z - 0.20) * (1.0 - t) ** 1.65
        q.z += arch * sin(PI * t) * (1.0 - t)

        points.append(q)

    points[0] = root.copy()

    return points


def drape_antenna(points, root, sections):
    heights = [root.z]
    obstacles = [root.z]

    for j in range(1, len(points)):
        p = points[j]

        nearby = support_height(p.x, p.y)
        f = j / sections

        if j == 1:
            nearby = min(nearby, root.z + 2.4)

        if j == 2:
            nearby = min(nearby, root.z + 5.5)

        obstacle = nearby + 0.19 if nearby > 0.0 else 0.15
        obstacles.append(obstacle)

        z = max(p.z, obstacle)

        if f < 0.2:
            z = min(z, root.z + 3.2)

        heights.append(z)

    for _ in range(5):
        old = heights[:]

        for j in range(1, len(heights) - 1):
            smooth_z = (
                old[j - 1] * 0.27 +
                old[j] * 0.46 +
                old[j + 1] * 0.27
            )

            contact = obstacles[j]

            if j <= 2:
                contact = min(contact, root.z + j * 2.45)

            heights[j] = max(contact - 0.18, smooth_z)

    for _ in range(2):
        for j in range(1, len(points)):
            horizontal = math.hypot(
                points[j].x - points[j - 1].x,
                points[j].y - points[j - 1].y
            )

            limit = max(1.7, horizontal * 0.82)

            heights[j] = clamp(
                heights[j],
                heights[j - 1] - limit,
                heights[j - 1] + limit
            )

        for j in range(len(points) - 2, 0, -1):
            horizontal = math.hypot(
                points[j + 1].x - points[j].x,
                points[j + 1].y - points[j].y
            )

            limit = max(1.7, horizontal * 0.82)

            heights[j] = clamp(
                heights[j],
                heights[j + 1] - limit,
                heights[j + 1] + limit
            )

    for j, p in enumerate(points):
        p.z = max(0.14, heights[j])

    points[0] = root.copy()

    return points


def make_long_feelers(animal, animal_index):
    spine = animal["spine"]
    pose = animal["pose"]
    rotation = pose.rotation
    size = animal["size"]
    tint = animal["tint"]

    forward = rotation @ V((1.0, 0.0, 0.0))
    forward.z = 0.0

    if forward.length_squared < 1.0e-8:
        forward = V((1.0, 0.0, 0.0))

    forward.normalize()

    lateral = V((-forward.y, forward.x, 0.0))
    projected_dorsal = rotation @ V((0.0, 1.0, 0.0))

    dorsal_sign = (
        1.0 if projected_dorsal.dot(lateral) >= 0.0 else -1.0
    )

    for j, sections in enumerate(animal["sections"]):
        side_sign = -1.0 if j == 0 else 1.0

        root = pose.attached(spine.point(
            -26.35, -0.27, side_sign * 2.16
        ))

        root.z = max(0.23, root.z)
        broken = sections <= 5

        if broken:
            reach = rnd(13.0, 23.0)
            sweep = rnd(4.7, 8.7)
            return_amount = rnd(0.48, 1.05)

        elif sections <= 6:
            reach = rnd(25.5, 34.0)
            sweep = rnd(7.4, 11.7)
            return_amount = rnd(0.32, 0.91)

        else:
            reach = rnd(42.0, 55.5)
            sweep = rnd(9.0, 16.5)
            return_amount = rnd(-0.14, 0.84)

        sign = side_sign * dorsal_sign

        if animal_index in (0, 3, 6, 9) and j == 1:
            sign = -dorsal_sign
            sweep *= 0.68
            return_amount += 0.23

        if animal_index in (2, 5, 8) and j == 0:
            sign = dorsal_sign
            sweep *= 0.76

        turn = rad(rnd(-11.0, 11.0))

        heading = (
            forward * cos(turn) + lateral * sin(turn)
        ).normalized()

        sideways = V((-heading.y, heading.x, 0.0)) * sign
        inward = V((-root.x, -root.y, 0.0))

        if inward.length_squared > 1.0e-8:
            inward.normalize()

            if animal_index <= 3 and sideways.dot(inward) < -0.22:
                sideways.negate()
                sweep *= 0.81

        arch = rnd(0.8, 2.3)

        points = None

        for attempt in range(7):
            candidate = antenna_candidate(
                root, heading, sideways, reach, sweep,
                return_amount, sections, arch
            )

            candidate = drape_antenna(
                candidate, root, sections
            )

            length = path_length(candidate)
            points = candidate

            if length <= 67.5:
                break

            factor = clamp(65.5 / length, 0.66, 0.96)

            reach *= factor
            sweep *= factor
            arch *= 0.88

        length = path_length(points)

        if length > 67.5:
            factor = 67.5 / length

            points = [
                root + (p - root) * factor for p in points
            ]

        widths = []
        thicknesses = []
        colors = []

        for k in range(len(points)):
            f = k / sections

            widths.append(
                size * lerp(
                    0.218,
                    0.076 if not broken else 0.112,
                    f ** 0.84
                )
            )

            thicknesses.append(
                size * lerp(0.151, 0.057, f ** 0.84)
            )

            colors.append(scale_color(
                blend(
                    (0.614, 0.135, 0.068),
                    (0.405, 0.047, 0.020),
                    f
                ),
                tint
            ))

        hint = V((0.0, 0.0, 1.0)).cross(
            (points[1] - points[0]).normalized()
        )

        if hint.length_squared < 1.0e-10:
            hint = lateral.copy()

        strip(
            points, widths, thicknesses, colors,
            hint, 0.151, True
        )


for animal_index, animal in enumerate(animals):
    first_f = len(faces)

    make_long_feelers(animal, animal_index)

    expected = sum(
        6 * (sections - 1)
        for sections in animal["sections"]
    )

    assert len(faces) - first_f == expected


# ---------------------------------------------------------------------------
# Final closed mesh and material attributes
# ---------------------------------------------------------------------------

expected_body_triangles = 456 * len(animals)

expected_antenna_triangles = sum(
    6 * (sections - 1)
    for animal in animals
    for sections in animal["sections"]
)

expected_triangles = (
    expected_body_triangles + expected_antenna_triangles
)

assert len(faces) == expected_triangles
assert len(faces) <= 6000

assert len(verts) == len(pigments)
assert len(verts) == len(anatomy)
assert len(verts) == len(finishes)
assert len(verts) == len(specimens)
assert len(verts) == len(analytic_normals)

edge_counts = {}

for a, b, c in faces:
    for u, v in ((a, b), (b, c), (c, a)):
        key = (min(u, v), max(u, v))

        count, winding = edge_counts.get(key, (0, 0))

        edge_counts[key] = (
            count + 1,
            winding + (1 if u < v else -1)
        )

assert all(
    count == 2 and winding == 0
    for count, winding in edge_counts.values()
)

xmin = min(p.x for p in verts)
xmax = max(p.x for p in verts)
ymin = min(p.y for p in verts)
ymax = max(p.y for p in verts)
zmin = min(p.z for p in verts)
zmax = max(p.z for p in verts)

centre_x = (xmin + xmax) * 0.5
centre_y = (ymin + ymax) * 0.5

height_scale = 1.0    # by hand: no stretching, it fattened the shrimp

metric_vertices = [
    (
        (p.x - centre_x) * 0.001,
        (p.y - centre_y) * 0.001,
        (p.z - zmin) * height_scale * 0.001
    )
    for p in verts
]

mesh = bpy.data.meshes.new("ShrimpScoop")
mesh.from_pydata(metric_vertices, [], faces)
mesh.update(calc_edges=True)

for polygon in mesh.polygons:
    polygon.use_smooth = polygon.index not in flat_faces

for edge_data in mesh.edges:
    key = tuple(sorted(edge_data.vertices))

    if key in sharp_edges:
        edge_data.use_edge_sharp = True

mesh.update()

loop_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for polygon in mesh.polygons:
    face_normal = polygon.normal.copy()

    for li in polygon.loop_indices:
        vi = mesh.loops[li].vertex_index
        normal = analytic_normals[vi]

        if polygon.index in flat_faces:
            loop_normals[li] = tuple(face_normal)

        elif normal is not None:
            transformed = V((
                normal.x,
                normal.y,
                normal.z / height_scale
            ))

            if transformed.length_squared > 1.0e-15:
                transformed.normalize()

                if transformed.dot(face_normal) > 0.04:
                    loop_normals[li] = tuple(transformed)
                else:
                    loop_normals[li] = tuple(face_normal)

mesh.normals_split_custom_set(loop_normals)

for name, values in (
    ("ShellPigment", pigments),
    ("ShellAnatomy", anatomy),
    ("ShellFinish", finishes),
    ("ShellSpecimen", specimens),
):
    attr = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )

    attr.data.foreach_set(
        "vector",
        [
            component
            for value in values
            for component in value
        ]
    )

mesh.materials.append(material)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == expected_triangles
assert len(mesh.loop_triangles) <= 6000
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("ShrimpScoop", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
