import bpy
import bmesh
import mathutils
import math
import random

random.seed(731904)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt
Vector = mathutils.Vector

# All dimensions are metres. The rod centreline passes through the
# foregrip origin. Positive Y runs towards the gimbal.
ORIGIN = (0.0, 0.0, 0.0)
AXLE_Y = 0.200
AXLE_Z = 0.082
AXLE = (0.0, AXLE_Y, AXLE_Z)
CRANK_PIVOT = (-0.061, AXLE_Y, AXLE_Z)

# --------------------------------------------------------------------
# Shared PBR material
#
# Corner attributes carry the finish of each physical surface.
# The entire assembly uses a single material and a single Principled
# shader. Coordinates are metric object coordinates, without UVs.
# Atlas packing and texture baking belong to the downstream pipeline.
# --------------------------------------------------------------------

material = bpy.data.materials.new("TunaRod_WeatheredMarine")
material.use_nodes = True
material.diffuse_color = (0.25, 0.15, 0.045, 1.0)
material["texture_resolution"] = 2048
material["minimum_atlas_coverage"] = 0.60

tree = material.node_tree
tree.nodes.clear()
nodes = tree.nodes
links = tree.links


def node(kind, name, x, y):
    n = nodes.new(kind)
    n.name = name
    n.label = name
    n.location = (x, y)
    return n


def connect(value, socket):
    if isinstance(value, (float, int, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def scalar(op, a, b, name, x, y, clamp=False):
    n = node("ShaderNodeMath", name, x, y)
    n.operation = op
    connect(a, n.inputs[0])
    connect(b, n.inputs[1])
    n.use_clamp = clamp
    return n.outputs[0]


def multiply(a, b, name, x, y):
    return scalar("MULTIPLY", a, b, name, x, y)


def add(a, b, name, x, y):
    return scalar("ADD", a, b, name, x, y)


def remap(value, low, high, out_low, out_high, name, x, y):
    n = node("ShaderNodeMapRange", name, x, y)
    n.data_type = "FLOAT"
    n.interpolation_type = "SMOOTHERSTEP"
    n.clamp = True
    connect(value, n.inputs[0])
    n.inputs[1].default_value = low
    n.inputs[2].default_value = high
    n.inputs[3].default_value = out_low
    n.inputs[4].default_value = out_high
    return n.outputs[0]


def mix_color(a, b, factor, name, x, y):
    n = node("ShaderNodeMix", name, x, y)
    n.data_type = "RGBA"
    n.blend_type = "MIX"
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(a, n.inputs[6])
    connect(b, n.inputs[7])
    return n.outputs[2]


def vector_math(op, a, b, name, x, y):
    n = node("ShaderNodeVectorMath", name, x, y)
    n.operation = op
    connect(a, n.inputs[0])
    connect(b, n.inputs[1])
    return n.outputs[0]


def noise(coords, scale, detail, roughness, distortion, name, x, y):
    n = node("ShaderNodeTexNoise", name, x, y)
    n.noise_dimensions = "3D"
    connect(coords, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n


def attribute(name, x, y):
    n = node("ShaderNodeAttribute", name, x, y)
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name
    return n.outputs["Color"]


def separate(color, name, x, y):
    n = node("ShaderNodeSeparateXYZ", name, x, y)
    connect(color, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


tex = node("ShaderNodeTexCoord", "Metric surface coordinates", -2350, 100)
coord = tex.outputs["Object"]

base_color = attribute("FinishColor", -2350, 1120)
worn_color = attribute("ExposedColor", -2350, 940)
finish_data = attribute("FinishProperties", -2350, 720)
weather_data = attribute("WeatherProperties", -2350, 490)

metal, rough, exposure = separate(
    finish_data, "Metal roughness exposure", -2120, 720
)
salt_affinity, relief, grain_weight = separate(
    weather_data, "Salt relief grain", -2120, 490
)

broad = noise(
    coord, 18.0, 3.0, 0.58, 0.26,
    "Uneven handling and environmental exposure", -2100, 140
)
medium = noise(
    coord, 92.0, 2.5, 0.55, 0.34,
    "Oxide and worn finish", -2100, -140
)
fine = noise(
    coord, 330.0, 1.3, 0.48, 0.12,
    "Fine surface grain", -2100, -420
)

warp = vector_math(
    "MULTIPLY", broad.outputs["Color"], (0.012, 0.007, 0.009),
    "Broken grain direction", -1880, -700
)
warped = vector_math(
    "ADD", coord, warp, "Distorted surface position", -1660, -700
)
stretched = vector_math(
    "MULTIPLY", warped, (1.0, 0.24, 0.83),
    "Lengthwise abrasion", -1440, -700
)
scuff_noise = noise(
    stretched, 265.0, 1.6, 0.48, 0.44,
    "Soft irregular rub marks", -1220, -700
)

line_coord = vector_math(
    "MULTIPLY", warped, (1.0, 0.12, 0.12),
    "Wound fibre direction", -1440, -1020
)
line_noise = noise(
    line_coord, 590.0, 1.0, 0.44, 0.22,
    "Uneven monofilament grain", -1220, -1020
)

broad_fac = broad.outputs["Fac"]
medium_fac = medium.outputs["Fac"]
fine_fac = fine.outputs["Fac"]

oxidation = remap(
    medium_fac, 0.27, 0.74, 0.0, 1.0,
    "Oxidation patches", -1700, 180
)
handling = remap(
    broad_fac, 0.29, 0.71, 0.08, 1.0,
    "Hand contact variation", -1700, 20
)
rub_marks = remap(
    scuff_noise.outputs["Fac"], 0.55, 0.76, 0.0, 1.0,
    "Tapered abrasion ends", -970, -630
)
rub_marks = multiply(
    rub_marks, handling, "Localized rubbing", -750, -630
)

wear_field = add(
    multiply(oxidation, 0.58, "Oxide contribution", -1450, 280),
    multiply(handling, 0.42, "Contact contribution", -1450, 100),
    "Combined wear field", -1220, 250
)
wear_field = add(
    wear_field,
    multiply(rub_marks, 0.42, "Scraped finish", -510, -500),
    "Broken wear pattern", -260, 320
)
wear_factor = scalar(
    "MULTIPLY", wear_field, exposure,
    "Exposed substrate amount", -40, 320, True
)
surface_color = mix_color(
    base_color, worn_color, wear_factor,
    "Worn coating and exposed material", 190, 870
)

salt_cloud = remap(
    broad_fac, 0.39, 0.68, 0.0, 1.0,
    "Salt accumulation regions", -1470, -160
)
salt_crust = remap(
    medium_fac, 0.48, 0.72, 0.0, 1.0,
    "Broken salt deposits", -1470, -340
)
salt_pattern = multiply(
    salt_cloud, salt_crust, "Irregular salt bloom", -1220, -180
)
salt_mask = multiply(
    salt_pattern, salt_affinity, "Salt retained in corners", -970, -180
)

grain = remap(
    line_noise.outputs["Fac"], 0.23, 0.77, 0.0, 0.34,
    "Fibre colour variation", -970, -1020
)
grain = multiply(grain, grain_weight, "Fibre finish mask", -750, -1020)
surface_color = mix_color(
    surface_color, worn_color, grain,
    "Worn fibres and brushed grain", 430, 870
)

darkening = remap(
    broad_fac, 0.20, 0.80, 0.15, 0.008,
    "Uneven wet darkening", -710, 50
)
dark_tint = vector_math(
    "MULTIPLY", surface_color, (0.32, 0.36, 0.37),
    "Water-darkened finish", 660, 700
)
surface_color = mix_color(
    surface_color, dark_tint, darkening,
    "Wet handling patches", 880, 870
)
surface_color = mix_color(
    surface_color, (0.55, 0.585, 0.548, 1.0), salt_mask,
    "Chalky marine residue", 1100, 870
)

rough_variation = remap(
    medium_fac, 0.23, 0.75, -0.075, 0.082,
    "Weathered roughness", -690, -130
)
roughness = add(
    rough, rough_variation, "Surface roughness", -460, -130
)
polish = multiply(
    handling, exposure, "Contact polish", -460, -300
)
polish = multiply(
    polish, 0.105, "Polish depth", -230, -300
)
roughness = scalar(
    "SUBTRACT", roughness, polish, "Rubbed smooth areas", 0, -130
)
roughness = scalar(
    "ADD", roughness,
    multiply(salt_mask, 0.43, "Dry salt roughness", 0, -350),
    "Final roughness", 250, -130, True
)

metallic = multiply(
    metal,
    scalar(
        "SUBTRACT", 1.0, salt_mask, "Nonmetallic residue",
        250, -380, True
    ),
    "Final metallic response", 480, -300
)

fine_height = multiply(
    fine_fac, 0.55, "Surface tooth", -720, -1250
)
medium_height = multiply(
    medium_fac, 0.32, "Small pits", -720, -1410
)
height = add(
    fine_height, medium_height, "Marine surface grain", -490, -1260
)
height = add(
    height,
    multiply(grain, 0.55, "Raised fibre grain", -490, -1440),
    "Grain height", -250, -1260
)
height = multiply(
    height, relief, "Finish-specific relief", 0, -1260
)
height = add(
    height,
    multiply(salt_mask, 0.38, "Crusted salt height", 0, -1450),
    "Final microrelief", 250, -1260
)

bump = node("ShaderNodeBump", "Fine weathered surface", 720, -440)
bump.inputs["Strength"].default_value = 0.43
bump.inputs["Distance"].default_value = 0.00023
connect(height, bump.inputs["Height"])

bsdf = node("ShaderNodeBsdfPrincipled", "Marine PBR finish", 1430, 560)
connect(surface_color, bsdf.inputs["Base Color"])
connect(metallic, bsdf.inputs["Metallic"])
connect(roughness, bsdf.inputs["Roughness"])
connect(bump.outputs["Normal"], bsdf.inputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Material output", 1750, 560)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

# --------------------------------------------------------------------
# Material table
# Base colour, exposed colour, metallic, roughness, wear, salt,
# microrelief and directional grain. Colours are scene-linear.
# --------------------------------------------------------------------

FINISH = {}


def finish(key, color, exposed, metallic, roughness,
           wear, salt, microrelief, grain=0.0):
    FINISH[key] = (
        (*color, 1.0),
        (*exposed, 1.0),
        (metallic, roughness, wear, 1.0),
        (salt, microrelief, grain, 1.0)
    )


finish("gold",
       (0.585, 0.292, 0.054), (0.455, 0.458, 0.414),
       0.91, 0.285, 0.23, 0.19, 0.34)
finish("gold_edge",
       (0.655, 0.373, 0.094), (0.53, 0.548, 0.514),
       0.94, 0.265, 0.93, 0.13, 0.29)
finish("gold_joint",
       (0.325, 0.153, 0.032), (0.334, 0.331, 0.283),
       0.87, 0.385, 0.36, 0.54, 0.60)
finish("gold_dark",
       (0.278, 0.124, 0.022), (0.39, 0.359, 0.276),
       0.88, 0.35, 0.30, 0.29, 0.42)
finish("steel",
       (0.305, 0.339, 0.355), (0.54, 0.566, 0.556),
       0.94, 0.29, 0.38, 0.21, 0.32)
finish("steel_edge",
       (0.405, 0.439, 0.442), (0.67, 0.685, 0.661),
       0.96, 0.235, 0.64, 0.12, 0.24)
finish("steel_joint",
       (0.133, 0.152, 0.155), (0.27, 0.253, 0.20),
       0.85, 0.415, 0.30, 0.57, 0.61)
finish("oxide",
       (0.077, 0.089, 0.091), (0.228, 0.205, 0.158),
       0.82, 0.45, 0.35, 0.36, 0.61)
finish("butt",
       (0.148, 0.177, 0.19), (0.42, 0.441, 0.431),
       0.89, 0.335, 0.46, 0.24, 0.42)
finish("butt_edge",
       (0.253, 0.287, 0.291), (0.54, 0.555, 0.535),
       0.92, 0.28, 0.79, 0.22, 0.38)
finish("seat",
       (0.037, 0.047, 0.050), (0.235, 0.258, 0.256),
       0.84, 0.365, 0.39, 0.32, 0.52)
finish("lock",
       (0.079, 0.096, 0.103), (0.365, 0.379, 0.367),
       0.88, 0.37, 0.52, 0.36, 0.68, 0.14)
finish("blank",
       (0.019, 0.029, 0.035), (0.061, 0.080, 0.083),
       0.08, 0.255, 0.32, 0.075, 0.18)
finish("binding",
       (0.045, 0.025, 0.016), (0.124, 0.064, 0.029),
       0.075, 0.24, 0.27, 0.13, 0.31, 0.24)
finish("grip",
       (0.016, 0.022, 0.023), (0.048, 0.052, 0.049),
       0.0, 0.565, 0.56, 0.125, 0.91)
finish("grip_polish",
       (0.019, 0.025, 0.025), (0.060, 0.063, 0.058),
       0.0, 0.435, 0.78, 0.085, 0.82)
finish("rubber",
       (0.013, 0.018, 0.019), (0.043, 0.049, 0.047),
       0.0, 0.465, 0.66, 0.11, 0.78)
finish("line",
       (0.088, 0.195, 0.116), (0.243, 0.337, 0.189),
       0.0, 0.29, 0.23, 0.085, 0.76, 1.0)
finish("line_dark",
       (0.066, 0.151, 0.093), (0.183, 0.276, 0.155),
       0.0, 0.32, 0.22, 0.12, 0.70, 1.0)
finish("recess",
       (0.018, 0.023, 0.024), (0.076, 0.079, 0.072),
       0.71, 0.48, 0.28, 0.31, 0.51)

# --------------------------------------------------------------------
# Mesh construction
# --------------------------------------------------------------------

BASIS = {
    "X": (
        Vector((1, 0, 0)),
        Vector((0, 1, 0)),
        Vector((0, 0, 1))
    ),
    "-X": (
        Vector((-1, 0, 0)),
        Vector((0, 1, 0)),
        Vector((0, 0, -1))
    ),
    "Y": (
        Vector((0, 1, 0)),
        Vector((1, 0, 0)),
        Vector((0, 0, -1))
    ),
    "Z": (
        Vector((0, 0, 1)),
        Vector((1, 0, 0)),
        Vector((0, 1, 0))
    ),
}


class Assembly:
    def __init__(self, name, pivot):
        self.name = name
        self.pivot = Vector(pivot)
        self.vertices = []
        self.faces = []
        self.finishes = []
        self.smoothing = []
        self.sharp = set()

    def vertex(self, p):
        self.vertices.append(tuple(Vector(p) - self.pivot))
        return len(self.vertices) - 1

    def face(self, ids, finish_key, smooth=False):
        self.faces.append(tuple(ids))
        self.finishes.append(finish_key)
        self.smoothing.append(smooth)

    def sharp_loop(self, ring):
        for j in range(len(ring)):
            self.sharp.add(tuple(sorted((ring[j], ring[(j + 1) % len(ring)]))))

    def connect_rings(self, a, b, finish_key, smooth=False):
        count = len(a)
        for i in range(count):
            j = (i + 1) % count
            self.face((a[i], a[j], b[j], b[i]), finish_key, smooth)

    def turn(self, origin, axis, profile, segments, finish_key,
             bands=None, caps=None, phase=0.0, warp=None, smooth=True):
        o = Vector(origin)
        w, u, v = BASIS[axis]
        rings = []

        for k, (distance, radius) in enumerate(profile):
            ring = []
            for j in range(segments):
                angle = phase + TAU * j / segments
                r = radius
                if warp is not None:
                    r = warp(k, angle, distance, radius)
                p = o + w * distance + (u * cos(angle) + v * sin(angle)) * r
                ring.append(self.vertex(p))
            rings.append(ring)

        for k in range(len(rings) - 1):
            key = bands[k] if bands is not None else finish_key
            self.connect_rings(rings[k], rings[k + 1], key, smooth)

        cap_keys = caps if caps is not None else (finish_key, finish_key)
        self.face(tuple(reversed(rings[0])), cap_keys[0])
        self.face(rings[-1], cap_keys[1])
        self.sharp_loop(rings[0])
        self.sharp_loop(rings[-1])

        for k in range(1, len(profile) - 1):
            a = Vector((
                profile[k][0] - profile[k - 1][0],
                profile[k][1] - profile[k - 1][1]
            ))
            b = Vector((
                profile[k + 1][0] - profile[k][0],
                profile[k + 1][1] - profile[k][1]
            ))
            if a.length > 0.0 and b.length > 0.0:
                if a.normalized().dot(b.normalized()) < 0.59:
                    self.sharp_loop(rings[k])

    def slab(self, origin, axis, low, high, polygon, finish_key,
             bevel=0.0, inset=0.0, edge_key=None, caps=None):
        o = Vector(origin)
        w, u, v = BASIS[axis]
        poly = list(polygon)

        area = sum(
            poly[i][0] * poly[(i + 1) % len(poly)][1] -
            poly[(i + 1) % len(poly)][0] * poly[i][1]
            for i in range(len(poly))
        )
        if area < 0.0:
            poly.reverse()

        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)

        if bevel > 0.0:
            levels = [
                (low, 1.0),
                (high - bevel, 1.0),
                (high, 1.0 - inset)
            ]
        else:
            levels = [(low, 1.0), (high, 1.0)]

        rings = []
        for distance, factor in levels:
            ring = []
            for a, b in poly:
                q = (o + w * distance +
                     u * (cx + (a - cx) * factor) +
                     v * (cy + (b - cy) * factor))
                ring.append(self.vertex(q))
            rings.append(ring)

        for k in range(len(rings) - 1):
            key = finish_key
            if k > 0 and edge_key is not None:
                key = edge_key
            self.connect_rings(rings[k], rings[k + 1], key)

        cap_keys = caps if caps is not None else (finish_key, finish_key)
        self.face(tuple(reversed(rings[0])), cap_keys[0])
        self.face(rings[-1], cap_keys[1])

    def eye(self, origin, axis, low, high, outer, inner,
            segments, finish_key, inside_key):
        o = Vector(origin)
        w, u, v = BASIS[axis]
        rings = []
        for distance, radius in (
            (low, outer), (high, outer),
            (high, inner), (low, inner)
        ):
            ring = []
            for i in range(segments):
                t = TAU * i / segments
                p = o + w * distance + radius * (u * cos(t) + v * sin(t))
                ring.append(self.vertex(p))
            rings.append(ring)

        self.connect_rings(rings[0], rings[1], finish_key, True)
        self.connect_rings(rings[1], rings[2], finish_key)
        self.connect_rings(rings[2], rings[3], inside_key, True)
        self.connect_rings(rings[3], rings[0], finish_key)

        for ring in rings:
            self.sharp_loop(ring)

    def triangle_count(self):
        return sum(len(f) - 2 for f in self.faces)

    def build(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update(calc_edges=True)

        for poly, smooth in zip(mesh.polygons, self.smoothing):
            poly.use_smooth = smooth

        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp:
                edge.use_edge_sharp = True

        names = (
            "FinishColor", "ExposedColor",
            "FinishProperties", "WeatherProperties"
        )

        for channel, attr_name in enumerate(names):
            attr = mesh.color_attributes.new(
                name=attr_name, type="FLOAT_COLOR", domain="CORNER"
            )
            values = []
            for face, key in zip(self.faces, self.finishes):
                values.extend(FINISH[key][channel] * len(face))
            attr.data.foreach_set("color", values)

        mesh.materials.append(material)
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.pivot
        obj["triangles"] = len(mesh.loop_triangles)
        return obj


def clipped_rectangle(hx, hy, clip):
    return [
        (-hx + clip, -hy),
        (hx - clip, -hy),
        (hx, -hy + clip),
        (hx, hy - clip),
        (hx - clip, hy),
        (-hx + clip, hy),
        (-hx, hy - clip),
        (-hx, -hy + clip)
    ]


def translated(poly, dx, dy):
    return [(a + dx, b + dy) for a, b in poly]


def rotated(poly, angle):
    c = cos(angle)
    s = sin(angle)
    return [(u * c - v * s, u * s + v * c) for u, v in poly]


body = Assembly("TunaRod", ORIGIN)
spool = Assembly("Move_Spool", AXLE)
crank = Assembly("Move_Crank", CRANK_PIVOT)

# --------------------------------------------------------------------
# Anodised aluminium butt and actual cross-slotted gimbal end.
# Maximum insertion diameter is 38 mm.
# --------------------------------------------------------------------

body.turn(
    ORIGIN, "Y",
    [
        (0.2740, 0.0152),
        (0.2810, 0.0171),
        (0.3020, 0.0175),
        (0.4490, 0.0184),
        (0.4810, 0.0187),
        (0.4880, 0.0190),
        (0.5058, 0.0190),
        (0.5080, 0.0184)
    ], 16, "butt",
    bands=[
        "butt_edge", "butt", "butt", "butt",
        "butt_edge", "butt", "butt_edge"
    ],
    caps=("steel_joint", "oxide")
)

slot_half = 0.00325
gimbal_r = 0.01888
start_angle = math.asin(slot_half / gimbal_r)

for quadrant in range(4):
    tooth = [(slot_half, slot_half)]
    for j in range(5):
        a = start_angle + (PI * 0.5 - 2.0 * start_angle) * j / 4.0
        tooth.append((gimbal_r * cos(a), gimbal_r * sin(a)))

    tooth = rotated(tooth, quadrant * PI * 0.5)
    body.slab(
        ORIGIN, "Y", 0.5075, 0.5200, tooth, "butt",
        bevel=0.00125, inset=0.105, edge_key="butt_edge",
        caps=("oxide", "butt_edge")
    )

# --------------------------------------------------------------------
# Reel seat, front hood and two independent locking collars.
# --------------------------------------------------------------------

body.turn(
    ORIGIN, "Y",
    [(0.1230, 0.01435), (0.2850, 0.01435)],
    12, "seat", caps=("steel_joint", "steel_joint")
)

body.turn(
    ORIGIN, "Y",
    [
        (0.1280, 0.0155),
        (0.1310, 0.0186),
        (0.1495, 0.0186),
        (0.1550, 0.0158)
    ], 16, "lock",
    bands=["steel_edge", "seat", "lock"],
    caps=("steel_joint", "steel_joint")
)

for low, high, radius in (
    (0.2440, 0.2605, 0.01875),
    (0.2613, 0.2780, 0.01895)
):
    body.turn(
        ORIGIN, "Y",
        [
            (low, radius - 0.0021),
            (low + 0.0020, radius),
            (high - 0.0018, radius),
            (high, radius - 0.0017)
        ], 16, "lock",
        bands=["butt_edge", "lock", "steel_edge"],
        caps=("steel_joint", "steel_joint")
    )

# --------------------------------------------------------------------
# Long EVA foregrip. Local compression dents are built into its
# silhouette and vary around the circumference.
# --------------------------------------------------------------------

dents = [
    (-0.111, 0.62, 0.00116, 0.023, 0.65),
    (-0.064, 2.34, 0.00142, 0.029, 0.58),
    (-0.013, 4.83, 0.00112, 0.024, 0.77),
    (0.036, 3.61, 0.00124, 0.025, 0.60),
    (0.082, 1.26, 0.00095, 0.022, 0.76)
]


def grip_shape(k, angle, distance, radius):
    amount = 0.0
    for y, direction, depth, length, width in dents:
        da = math.atan2(sin(angle - direction), cos(angle - direction))
        amount += depth * math.exp(
            -((distance - y) / length) ** 2 - (da / width) ** 2
        )
    irregularity = (
        0.00012 * sin(3.0 * angle + distance * 25.0) +
        0.00007 * cos(5.0 * angle - distance * 39.0)
    )
    return radius - amount + irregularity


body.turn(
    ORIGIN, "Y",
    [
        (-0.1700, 0.0133),
        (-0.1670, 0.0168),
        (-0.1580, 0.0178),
        (-0.1120, 0.0181),
        (-0.0650, 0.0180),
        (-0.0140, 0.0181),
        (0.0370, 0.0180),
        (0.0830, 0.0181),
        (0.1170, 0.0179),
        (0.1260, 0.0172),
        (0.1300, 0.0154)
    ], 16, "grip", warp=grip_shape,
    bands=[
        "grip", "grip", "grip", "grip_polish", "grip_polish",
        "grip_polish", "grip_polish", "grip", "grip", "grip"
    ],
    caps=("grip", "grip")
)

body.turn(
    ORIGIN, "Y",
    [
        (-0.1775, 0.0093),
        (-0.1735, 0.0135),
        (-0.1680, 0.0135)
    ], 14, "steel",
    bands=["steel_edge", "seat"],
    caps=("steel_joint", "steel_joint")
)

# --------------------------------------------------------------------
# Glass blank. Diameter tapers from 16 mm to 7 mm.
# --------------------------------------------------------------------

def blank_radius(y):
    t = max(0.0, min(1.0, (-y - 0.170) / 0.992))
    return 0.0080 - 0.0045 * t


body.turn(
    ORIGIN, "Y",
    [
        (-1.1620, 0.00350),
        (-0.6700, blank_radius(-0.6700)),
        (-0.1660, 0.00800)
    ], 12, "blank",
    caps=("binding", "blank")
)

# --------------------------------------------------------------------
# Five roller guides and a roller tip.
# Each has two solid frame cheeks, a saddle, a waisted roller,
# a transverse spindle and a keeper above the line path.
# --------------------------------------------------------------------

def roller_guide(y, scale, tip=False):
    s = scale
    r = 0.00505 if tip else blank_radius(y)

    if not tip:
        for sign in (-1.0, 1.0):
            center = y + sign * 0.0320 * s
            low = center - 0.0090 * s
            high = center + 0.0090 * s
            body.turn(
                ORIGIN, "Y",
                [
                    (low, blank_radius(low) + 0.00106 * s),
                    (high, blank_radius(high) + 0.00106 * s)
                ],
                10, "binding",
                caps=("binding", "binding")
            )

    z_seat = r + 0.00065 * s
    front = -0.0300 * s
    if tip:
        front = -0.0115

    saddle = [
        (-0.0036 * s, front),
        (0.0036 * s, front),
        (0.0095 * s, -0.0200 * s),
        (0.0095 * s, 0.0200 * s),
        (0.0036 * s, 0.0300 * s),
        (-0.0036 * s, 0.0300 * s),
        (-0.0095 * s, 0.0200 * s),
        (-0.0095 * s, -0.0200 * s)
    ]

    body.slab(
        (0.0, y, 0.0), "Z",
        r * 0.59, r + 0.00170 * s,
        saddle, "steel_joint",
        caps=("steel_joint", "steel")
    )

    outline = [
        (-0.0230, 0.0000),
        (-0.0220, 0.0038),
        (-0.0112, 0.0150),
        (-0.0061, 0.0334),
        (-0.0023, 0.0360),
        (0.0053, 0.0352),
        (0.0101, 0.0293),
        (0.0126, 0.0132),
        (0.0230, 0.0000)
    ]

    if tip:
        outline[0] = (-0.0200, 0.0000)
        outline[1] = (-0.0193, 0.0050)

    cheek = [(a * s, b * s) for a, b in outline]

    for side in (-1, 1):
        x1, x2 = sorted((side * 0.0066 * s, side * 0.0091 * s))
        body.slab(
            (0.0, y, z_seat), "X", x1, x2,
            cheek, "steel",
            caps=("steel", "steel")
        )

    roller_center = (0.0, y, z_seat + 0.0172 * s)
    body.turn(
        roller_center, "X",
        [
            (-0.00655 * s, 0.00835 * s),
            (-0.00340 * s, 0.00595 * s),
            (0.00340 * s, 0.00595 * s),
            (0.00655 * s, 0.00835 * s)
        ], 10, "steel_edge",
        bands=["steel", "steel_edge", "steel"],
        caps=("oxide", "oxide")
    )

    body.turn(
        roller_center, "X",
        [
            (-0.0106 * s, 0.00285 * s),
            (0.0106 * s, 0.00285 * s)
        ], 8, "oxide",
        caps=("steel_edge", "steel_edge"),
        phase=PI / 8.0
    )

    body.turn(
        (0.0, y + 0.0006 * s, z_seat + 0.0320 * s), "X",
        [
            (-0.00865 * s, 0.00202 * s),
            (0.00865 * s, 0.00202 * s)
        ], 8, "steel",
        caps=("steel_joint", "steel_joint")
    )


for guide_y, guide_scale in (
    (-0.246, 1.00),
    (-0.457, 0.89),
    (-0.665, 0.79),
    (-0.855, 0.69),
    (-1.022, 0.60)
):
    roller_guide(guide_y, guide_scale)

body.turn(
    ORIGIN, "Y",
    [
        (-1.1800, 0.00430),
        (-1.1784, 0.00510),
        (-1.1510, 0.00510),
        (-1.1430, 0.00430)
    ], 10, "steel",
    bands=["steel_edge", "steel", "binding"],
    caps=("steel_joint", "binding")
)

roller_guide(-1.1685, 0.54, True)

# --------------------------------------------------------------------
# Reel foot, retaining bridge, clamp, studs and hexagonal nuts.
# --------------------------------------------------------------------

body.slab(
    (0.0, AXLE_Y, 0.0), "Z", 0.0105, 0.0195,
    clipped_rectangle(0.0262, 0.0466, 0.0060),
    "steel", caps=("steel_joint", "gold_dark")
)

body.slab(
    (0.0, AXLE_Y, 0.0), "Z", 0.0180, 0.0323,
    clipped_rectangle(0.0465, 0.0172, 0.0040),
    "gold_dark", caps=("gold_joint", "gold")
)

body.slab(
    (0.0, AXLE_Y, 0.0), "Z", -0.0210, -0.0108,
    clipped_rectangle(0.0260, 0.0145, 0.0038),
    "steel", caps=("steel", "steel_joint")
)

for side in (-1, 1):
    x = side * 0.0209
    body.turn(
        (x, AXLE_Y, 0.0), "Z",
        [(-0.0300, 0.00275), (0.0160, 0.00275)],
        8, "steel_joint",
        caps=("steel_edge", "steel_joint")
    )
    body.turn(
        (x, AXLE_Y, 0.0), "Z",
        [
            (-0.0287, 0.00445),
            (-0.0275, 0.00535),
            (-0.0206, 0.00535)
        ], 6, "steel",
        bands=["steel_edge", "steel"],
        caps=("steel_edge", "steel_joint"),
        phase=0.17 + side * 0.21, smooth=False
    )

# --------------------------------------------------------------------
# Solid reel side plates. The closed inner faces continue behind the
# moving spool and crank. The outer lands are left clear for decals.
# --------------------------------------------------------------------

for side in (-1, 1):
    axis = "X" if side > 0 else "-X"

    body.turn(
        AXLE, axis,
        [
            (0.0420, 0.0554),
            (0.0444, 0.0580),
            (0.0567, 0.0580),
            (0.0595, 0.0551),
            (0.0595, 0.0500),
            (0.0610, 0.0477)
        ], 24, "gold",
        bands=[
            "gold_joint", "gold", "gold_edge",
            "gold_dark", "gold_edge"
        ],
        caps=("gold_joint", "gold")
    )

    # Perimeter fasteners have a recessed centre and a bright steel rim.
    for i in range(6):
        t = TAU * i / 6.0
        center = (
            0.0,
            AXLE_Y + 0.0526 * cos(t),
            AXLE_Z + 0.0526 * sin(t)
        )
        body.turn(
            center, axis,
            [
                (0.05915, 0.00300),
                (0.06155, 0.00300),
                (0.06155, 0.00143)
            ], 6, "steel",
            bands=["steel", "steel_edge"],
            caps=("steel_joint", "recess"),
            phase=random.uniform(0.0, PI / 3.0),
            smooth=False
        )

# Three load-bearing cross posts leave a clear opening towards the tip.
for degrees in (0.0, 60.0, 180.0):
    angle = math.radians(degrees)
    post_center = (
        0.0,
        AXLE_Y + 0.0526 * cos(angle),
        AXLE_Z + 0.0526 * sin(angle)
    )
    body.turn(
        post_center, "X",
        [(-0.0443, 0.00515), (0.0443, 0.00515)],
        12, "gold",
        caps=("gold_joint", "gold_joint")
    )

# Harness lugs with open bores.
for side in (-1, 1):
    x1, x2 = sorted((side * 0.0464, side * 0.0524))
    body.eye(
        (0.0, AXLE_Y + 0.0005, 0.1450),
        "X", x1, x2, 0.01065, 0.00515,
        10, "gold_edge", "steel_joint"
    )

# Opposite-side bearing housing.
body.turn(
    AXLE, "X",
    [
        (0.0605, 0.0190),
        (0.0632, 0.0190),
        (0.0654, 0.0161),
        (0.0661, 0.0128)
    ], 14, "gold",
    bands=["gold_joint", "gold_edge", "gold"],
    caps=("gold_joint", "gold_dark")
)

# --------------------------------------------------------------------
# Right-side lever drag. The raised quadrant is a mechanical guide
# rail with end stops, without lettering, ticks or gauge geometry.
# --------------------------------------------------------------------

sector_start = math.radians(38.0)
sector_end = math.radians(157.0)
sector_angles = [
    sector_start + (sector_end - sector_start) * i / 10.0
    for i in range(11)
]

quadrant = [(0.0445 * cos(a), 0.0445 * sin(a)) for a in sector_angles]
quadrant += [
    (0.0358 * cos(a), 0.0358 * sin(a))
    for a in reversed(sector_angles)
]

body.slab(
    AXLE, "X", -0.0644, -0.0606, quadrant,
    "gold_dark", caps=("gold_edge", "gold_joint")
)

for a in (sector_start, sector_end):
    center = (
        0.0,
        AXLE_Y + 0.0402 * cos(a),
        AXLE_Z + 0.0402 * sin(a)
    )
    body.turn(
        center, "X",
        [(-0.0681, 0.00345), (-0.0633, 0.00345)],
        6, "steel", caps=("steel_edge", "oxide"), smooth=False
    )

drag_angle = math.radians(111.0)
drag_profile = [
    (-0.0055, -0.0057),
    (0.0080, -0.0067),
    (0.0340, -0.0038),
    (0.0440, -0.0046),
    (0.0450, 0.0040),
    (0.0340, 0.0043),
    (0.0080, 0.0072),
    (-0.0055, 0.0055)
]
body.slab(
    AXLE, "X", -0.0694, -0.0639,
    rotated(drag_profile, drag_angle),
    "gold_edge", caps=("gold", "gold_dark")
)

drag_pad = translated(
    clipped_rectangle(0.0073, 0.0083, 0.0024),
    0.0430, 0.0
)
body.slab(
    AXLE, "X", -0.0730, -0.0681,
    rotated(drag_pad, drag_angle),
    "rubber", caps=("rubber", "oxide")
)

# --------------------------------------------------------------------
# Moving spool. The flanges are closed and integral with the wound
# line. Only the small axial journals overlap the fixed side plates.
# Flange radius 46 mm, minimum frame-post clearance 1.45 mm.
# --------------------------------------------------------------------

spool_profile = [
    (-0.0435, 0.0125),
    (-0.0404, 0.0125),
    (-0.0404, 0.0440),
    (-0.0388, 0.0460),
    (-0.0355, 0.0460),
    (-0.0339, 0.0397),
    (-0.0220, 0.04055),
    (-0.0010, 0.04100),
    (0.0205, 0.04035),
    (0.0339, 0.0399),
    (0.0355, 0.0460),
    (0.0388, 0.0460),
    (0.0404, 0.0440),
    (0.0404, 0.0125),
    (0.0435, 0.0125)
]


def wound_line_shape(k, angle, distance, radius):
    if 5 <= k <= 9:
        return (
            radius +
            0.00032 * sin(3.0 * angle + 43.0 * distance + 0.8) +
            0.00019 * cos(5.0 * angle - 81.0 * distance) +
            0.00012 * sin(7.0 * angle + k * 0.74)
        )
    return radius


spool.turn(
    AXLE, "X", spool_profile, 20, "line",
    bands=[
        "steel_joint",
        "gold_dark",
        "gold_edge",
        "gold",
        "gold_edge",
        "line_dark",
        "line",
        "line",
        "line_dark",
        "gold_edge",
        "gold",
        "gold_edge",
        "gold_dark",
        "steel_joint"
    ],
    caps=("steel_joint", "steel_joint"),
    warp=wound_line_shape
)

# --------------------------------------------------------------------
# Moving crank. Its pivot is on the outer face of the right plate.
# The arm runs outside the lever and its entire quadrant.
# --------------------------------------------------------------------

crank.turn(
    AXLE, "-X",
    [
        (0.0604, 0.0146),
        (0.0634, 0.0162),
        (0.0757, 0.0162),
        (0.0824, 0.0137),
        (0.0840, 0.0115)
    ], 16, "gold",
    bands=["gold_joint", "gold", "gold_edge", "gold"],
    caps=("steel_joint", "gold_dark")
)

# Two-speed push button integrated into the hub.
crank.turn(
    AXLE, "-X",
    [
        (0.0833, 0.0079),
        (0.0867, 0.0079),
        (0.0882, 0.0062)
    ], 12, "steel",
    bands=["oxide", "steel_edge"],
    caps=("steel_joint", "steel")
)

crank_angle = math.radians(-32.0)
arm_length = 0.0660

arm_profile = [
    (-0.0080, -0.0065),
    (0.0045, -0.0092),
    (0.0200, -0.0065),
    (0.0530, -0.0052),
    (0.0620, -0.0081),
    (0.0705, -0.0070),
    (0.0740, -0.0025),
    (0.0730, 0.0058),
    (0.0660, 0.0085),
    (0.0530, 0.0059),
    (0.0170, 0.0074),
    (-0.0050, 0.0090)
]

# The bevel is on the outward face. The -X basis reverses the
# cross-section's vertical coordinate.
arm_polygon = [
    (a, -b) for a, b in rotated(arm_profile, crank_angle)
]
crank.slab(
    AXLE, "-X", 0.0765, 0.0833,
    arm_polygon, "gold",
    bevel=0.0013, inset=0.062, edge_key="gold_edge",
    caps=("gold_joint", "gold")
)

knob_center = (
    0.0,
    AXLE_Y + arm_length * cos(crank_angle),
    AXLE_Z + arm_length * sin(crank_angle)
)

crank.turn(
    knob_center, "-X",
    [(0.0757, 0.00525), (0.1010, 0.00525)],
    10, "steel",
    caps=("steel_edge", "steel_joint")
)


def knob_shape(k, angle, distance, radius):
    if 2 <= k <= 6:
        return radius + (
            0.00019 * sin(angle * 3.0 + distance * 56.0) -
            0.00031 * math.exp(
                -((distance - 0.112) / 0.012) ** 2
            ) * (0.5 + 0.5 * cos(angle - 1.4))
        )
    return radius


crank.turn(
    knob_center, "-X",
    [
        (0.0890, 0.0094),
        (0.0910, 0.0145),
        (0.0968, 0.0189),
        (0.1045, 0.0210),
        (0.1154, 0.0214),
        (0.1240, 0.0198),
        (0.1300, 0.0156),
        (0.1326, 0.0093),
        (0.1326, 0.0055)
    ], 14, "rubber",
    bands=[
        "oxide", "rubber", "rubber", "rubber",
        "rubber", "rubber", "rubber", "steel_joint"
    ],
    caps=("steel_joint", "steel_edge"),
    warp=knob_shape
)

# --------------------------------------------------------------------
# Final assembly. No modifiers, curves, UVs, auxiliary objects, lights
# or cameras. All static components are already in a single mesh.
# --------------------------------------------------------------------

assemblies = (body, spool, crank)
planned_triangles = sum(a.triangle_count() for a in assemblies)

assert planned_triangles <= 6000, (
    "Triangle limit exceeded: " + str(planned_triangles)
)

rod_object = body.build()
spool_object = spool.build()
crank_object = crank.build()

for moving_object in (spool_object, crank_object):
    moving_object.parent = rod_object
    moving_object.rotation_mode = "XYZ"
    moving_object["rotation_axis"] = "X"

rod_object["overall_length_m"] = 1.70
rod_object["foregrip_origin"] = True
rod_object["texture_resolution"] = 2048
rod_object["texture_sets"] = 1
rod_object["forward_axis"] = "-Y"
rod_object["up_axis"] = "+Z"

total_triangles = sum(
    len(obj.data.loop_triangles)
    for obj in (rod_object, spool_object, crank_object)
)

rod_object["total_triangles"] = total_triangles

assert total_triangles <= 6000
assert all(
    len(obj.data.materials) == 1 and obj.data.materials[0] == material
    for obj in (rod_object, spool_object, crank_object)
)
assert all(
    len(obj.data.uv_layers) == 0
    for obj in (rod_object, spool_object, crank_object)
)

# Verify that every physical component is closed and consistently
# wound. Recalculate any inconsistent normals without changing topology.
for obj in (rod_object, spool_object, crank_object):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()

    assert all(e.is_manifold for e in bm.edges), (
        "Open mesh component in " + obj.name
    )

    if any(not e.is_contiguous for e in bm.edges):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(obj.data)
        obj.data.update()
        obj.data.calc_loop_triangles()

    bm.free()
