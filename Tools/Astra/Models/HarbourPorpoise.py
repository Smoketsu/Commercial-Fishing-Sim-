import bpy
import bmesh
import mathutils
import math
import random

random.seed(731904)

# Harbour porpoise, Phocoena phocoena
# All dimensions are in metres. The neutral swimming axis is +Y.
# The two meshes share one material and continuous rest-space coordinates.

PI = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
Vector = mathutils.Vector

PIVOT_Y = 0.627
PIVOT_Z = -0.034
PIVOT = Vector((0.0, PIVOT_Y, PIVOT_Z))

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def lerp(a, b, t):
    return a + (b - a) * t

def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)

# ------------------------------------------------------------
# Mesh construction
# ------------------------------------------------------------

class Sculpt:
    def __init__(self):
        self.points = []
        self.faces = []
        self.latitude = []
        self.appendage = []

    def vertex(self, xyz, latitude=0.0, appendage=0.0):
        i = len(self.points)
        self.points.append(tuple(xyz))
        self.latitude.append(float(latitude))
        self.appendage.append(float(appendage))
        return i

    def face(self, *indices):
        if len(set(indices)) >= 3:
            self.faces.append(tuple(indices))

    def bridge(self, a, b):
        # Stitch circular sections, including changes in section density.
        na = len(a)
        nb = len(b)
        i = 0
        j = 0
        while i < na or j < nb:
            ai = a[i % na]
            bj = b[j % nb]
            advance_a = (i + 1) * nb
            advance_b = (j + 1) * na

            if advance_a == advance_b:
                self.face(
                    ai,
                    a[(i + 1) % na],
                    b[(j + 1) % nb],
                    bj
                )
                i += 1
                j += 1
            elif advance_a < advance_b:
                self.face(ai, a[(i + 1) % na], bj)
                i += 1
            else:
                self.face(ai, b[(j + 1) % nb], bj)
                j += 1

    def close_tip(self, ring, tip):
        for i in range(len(ring)):
            self.face(ring[i], ring[(i + 1) % len(ring)], tip)

    def finish(self, name, origin, material):
        # Discard unused grid vertices inside the sculpted fin openings.
        used = sorted({i for f in self.faces for i in f})
        remap = {old: new for new, old in enumerate(used)}
        points = [
            tuple(Vector(self.points[i]) - origin)
            for i in used
        ]
        faces = [
            tuple(remap[i] for i in f)
            for f in self.faces
        ]

        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(points, [], faces)
        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        if bm.calc_volume(signed=True) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
            bm.normal_update()

        assert all(e.is_manifold for e in bm.edges), (
            "Open or non-manifold surface in " + name
        )

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        for polygon in mesh.polygons:
            polygon.use_smooth = True

        rest = mesh.attributes.new(
            name="SkinRest",
            type='FLOAT_VECTOR',
            domain='POINT'
        )
        lat = mesh.attributes.new(
            name="SkinLatitude",
            type='FLOAT',
            domain='POINT'
        )
        fin = mesh.attributes.new(
            name="SkinFin",
            type='FLOAT',
            domain='POINT'
        )

        for j, old in enumerate(used):
            rest.data[j].vector = self.points[old]
            lat.data[j].value = self.latitude[old]
            fin.data[j].value = self.appendage[old]

        mesh.materials.append(material)

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin

        return obj


# ------------------------------------------------------------
# Shared procedural skin
# ------------------------------------------------------------

def make_skin():
    mat = bpy.data.materials.new("HarbourPorpoise_WetSkin")
    mat.use_nodes = True
    mat.diffuse_color = (0.075, 0.087, 0.093, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    layout_index = [0]

    def node(kind, label=""):
        n = nodes.new(kind)
        index = layout_index[0]
        layout_index[0] += 1
        n.location = (
            -3600 + (index // 12) * 205,
            1450 - (index % 12) * 185
        )
        if label:
            n.label = label
        return n

    def connect(socket, value):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(operation, a, b=None, label=""):
        n = node("ShaderNodeMath", label)
        n.operation = operation
        connect(n.inputs[0], a)
        if b is not None:
            connect(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return math_node('ADD', a, b)

    def sub(a, b):
        return math_node('SUBTRACT', a, b)

    def mul(a, b):
        return math_node('MULTIPLY', a, b)

    def div(a, b):
        return math_node('DIVIDE', a, b)

    def absolute(a):
        return math_node('ABSOLUTE', a)

    def maximum(a, b):
        return math_node('MAXIMUM', a, b)

    def minimum(a, b):
        return math_node('MINIMUM', a, b)

    def sq(a):
        return mul(a, a)

    def inverse(a):
        return sub(1.0, a)

    def ramp(a, low, high, label=""):
        n = node("ShaderNodeMapRange", label)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        connect(n.inputs[0], a)
        n.inputs[1].default_value = low
        n.inputs[2].default_value = high
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def inside(a, low, high):
        return inverse(ramp(a, low, high))

    def interval(a, low, high, feather):
        return mul(
            ramp(a, low - feather, low),
            inside(a, high, high + feather)
        )

    def mix(factor, a, b, label=""):
        n = node("ShaderNodeMixRGB", label)
        n.blend_type = 'MIX'
        n.use_clamp = False
        connect(n.inputs[0], factor)
        connect(n.inputs[1], a)
        connect(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(color, factor):
        n = node("ShaderNodeVectorMath")
        n.operation = 'SCALE'
        connect(n.inputs[0], color)
        connect(n.inputs['Scale'], factor)
        return n.outputs[0]

    def vector_scale(vec, scales):
        n = node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        connect(n.inputs[0], vec)
        connect(n.inputs[1], scales)
        return n.outputs[0]

    def attribute(name, output):
        n = node("ShaderNodeAttribute", name)
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs[output]

    def noise(vec, scale, detail, roughness, distortion, label=""):
        n = node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        connect(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def ellipse(u, v, cu, cv, ru, rv):
        return add(
            sq(div(sub(u, cu), ru)),
            sq(div(sub(v, cv), rv))
        )

    rest = attribute("SkinRest", "Vector")
    latitude = attribute("SkinLatitude", "Fac")
    fin_weight = attribute("SkinFin", "Fac")

    separate = node("ShaderNodeSeparateXYZ", "Anatomical coordinates")
    connect(separate.inputs[0], rest)
    x, y, z = separate.outputs[0:3]
    ax = absolute(x)

    # Overlapping irregular pigmentation at several physical scales.
    clouds = noise(rest, 7.8, 3.2, 0.61, 0.28, "Diffuse pigment clouds")
    mottling = noise(rest, 25.0, 3.8, 0.58, 0.36, "Subdermal mottling")
    fine = noise(rest, 104.0, 2.0, 0.52, 0.16, "Fine skin variation")

    streak_coordinates = vector_scale(rest, (1.22, 0.27, 1.75))
    streaks = noise(
        streak_coordinates, 43.0, 3.4, 0.61, 0.42,
        "Longitudinal flank streaks"
    )

    grain_coordinates = vector_scale(rest, (1.0, 0.74, 1.12))
    grain = noise(
        grain_coordinates, 285.0, 2.4, 0.58, 0.11,
        "Very fine epidermal grain"
    )

    cloud_delta = sub(clouds, 0.5)
    mottle_delta = sub(mottling, 0.5)
    streak_delta = sub(streaks, 0.5)

    pigment_variation = add(
        add(mul(cloud_delta, 0.225), mul(mottle_delta, 0.115)),
        mul(streak_delta, 0.30)
    )

    # The dark mantle descends behind the shoulder and breaks softly
    # into silver-grey, longitudinally streaked flanks.
    shoulder = mul(
        interval(y, -0.49, -0.13, 0.205),
        0.115
    )
    rear_cape = mul(ramp(y, 0.11, 0.53), 0.19)

    mantle_level = add(
        sub(add(latitude, shoulder), rear_cape),
        pigment_variation
    )
    mantle = ramp(mantle_level, -0.10, 0.27, "Dark dorsal mantle")

    belly_level = add(
        latitude,
        add(mul(cloud_delta, 0.19), mul(streak_delta, 0.085))
    )
    belly = inside(belly_level, -0.60, -0.23)

    brown_back = (0.0125, 0.0135, 0.0145, 1.0)
    slate_back = (0.021, 0.026, 0.030, 1.0)
    back_color = mix(
        ramp(clouds, 0.26, 0.74),
        brown_back, slate_back,
        "Charcoal and brown-black back"
    )

    flank_color = mix(
        ramp(add(streaks, mul(mottle_delta, 0.37)), 0.24, 0.79),
        (0.185, 0.205, 0.215, 1.0),
        (0.350, 0.372, 0.375, 1.0),
        "Broken silver-grey lateral field"
    )
    underside_color = mix(
        ramp(clouds, 0.24, 0.77),
        (0.610, 0.625, 0.610, 1.0),
        (0.760, 0.770, 0.745, 1.0),
        "Warm pale ventral field"
    )

    color = mix(mantle, flank_color, back_color)
    color = mix(belly, color, underside_color)

    # Rounded dark melon, paler chin, and a subdued postocular field.
    head = inside(y, -0.694, -0.475)
    head_upper = ramp(z, -0.065, 0.037)
    color = mix(
        mul(mul(head, head_upper), 0.88),
        color, back_color,
        "Dark head"
    )

    mouth_t = ramp(y, -0.847, -0.677)
    mouth_z = add(
        -0.0434,
        add(
            mul(sq(mouth_t), 0.0105),
            mul(mouth_t, -0.0032)
        )
    )
    mouth_distance = sub(z, mouth_z)

    chin = mul(
        inside(y, -0.703, -0.557),
        inside(mouth_distance, -0.024, -0.0025)
    )
    color = mix(
        mul(chin, 0.79),
        color,
        (0.407, 0.427, 0.415, 1.0),
        "Pale lower jaw"
    )

    # The narrow dark bridle runs from the rear of the mouth to
    # the anterior insertion of each pectoral flipper.
    bridle_t = ramp(y, -0.704, -0.454)
    bridle_z = add(
        -0.0356,
        add(
            mul(bridle_t, -0.023),
            mul(sq(bridle_t), -0.009)
        )
    )
    bridle_z = add(bridle_z, mul(streak_delta, 0.0045))
    bridle_width = add(0.0034, mul(bridle_t, 0.0034))

    bridle = mul(
        interval(y, -0.683, -0.464, 0.034),
        inside(div(absolute(sub(z, bridle_z)), bridle_width), 0.18, 1.3)
    )
    bridle = mul(bridle, ramp(ax, 0.060, 0.100))
    color = mix(
        mul(bridle, 0.95),
        color,
        (0.020, 0.024, 0.027, 1.0),
        "Mouth-to-flipper stripe"
    )

    # Continuous pigmentation over the tail articulation.
    tail_mask = ramp(y, 0.33, 0.578)
    tail_shade = mix(
        ramp(z, -0.106, -0.009),
        (0.030, 0.036, 0.039, 1.0),
        (0.015, 0.018, 0.021, 1.0)
    )
    color = mix(tail_mask, color, tail_shade, "Peduncle and flukes")

    fin_color = mix(
        ramp(add(clouds, mul(mottle_delta, 0.35)), 0.25, 0.74),
        (0.0115, 0.0135, 0.0150, 1.0),
        (0.024, 0.029, 0.032, 1.0)
    )
    color = mix(
        mul(fin_weight, 0.98),
        color, fin_color,
        "Dorsal and pectoral pigmentation"
    )

    # Uneven tonal modulation, kept subtle on the white underside.
    tone = add(
        1.0,
        add(
            add(mul(cloud_delta, 0.23), mul(mottle_delta, 0.21)),
            mul(sub(fine, 0.5), 0.058)
        )
    )
    color = scale_color(color, tone)

    # A small collection of healed, tapered skin marks.
    # Each path is continuous and has softly dwindling ends.
    # The paths use signed coordinates, avoiding mirrored scars.
    def healed_mark(
        along, across, center, half_length, offset,
        slope, bow, radius, gate, irregularity
    ):
        q = div(sub(along, center), half_length)
        curve = add(
            offset,
            add(mul(q, slope), mul(sq(q), bow))
        )
        curve = add(curve, mul(mottle_delta, irregularity))
        perpendicular = div(sub(across, curve), radius)
        d = add(sq(q), sq(perpendicular))
        return mul(gate, inside(d, 0.16, 1.10))

    dorsal_gate = ramp(z, 0.076, 0.135)
    left_gate = inside(x, -0.100, -0.042)
    right_gate = ramp(x, 0.055, 0.115)

    marks = [
        (
            healed_mark(
                y, x, -0.265, 0.090, -0.048,
                0.034, 0.008, 0.0035, dorsal_gate, 0.0025
            ),
            0.23
        ),
        (
            healed_mark(
                y, x, -0.227, 0.052, -0.075,
                0.014, -0.006, 0.0030, dorsal_gate, 0.0022
            ),
            0.14
        ),
        (
            healed_mark(
                y, z, -0.108, 0.081, 0.027,
                -0.031, 0.006, 0.0039, left_gate, 0.0032
            ),
            0.20
        ),
        (
            healed_mark(
                y, z, 0.255, 0.056, 0.026,
                0.018, -0.009, 0.0035, right_gate, 0.0022
            ),
            0.17
        ),
        (
            healed_mark(
                y, x, 0.356, 0.043, 0.022,
                -0.020, 0.004, 0.0031,
                ramp(z, 0.035, 0.073), 0.0019
            ),
            0.18
        ),
        (
            healed_mark(
                y, z, -0.469, 0.034, 0.068,
                0.017, 0.003, 0.0036, right_gate, 0.0020
            ),
            0.115
        )
    ]

    scar = 0.0
    for path, strength in marks:
        scar = maximum(scar, mul(path, strength))

    scar = mul(scar, add(0.78, mul(mottling, 0.44)))
    color = mix(
        scar, color,
        (0.445, 0.465, 0.438, 1.0),
        "Old pale abrasions and rake marks"
    )

    # Short mouth seam, including its slight upward turn.
    mouth_extent = inside(y, -0.686, -0.669)
    lip_shadow = mul(
        mouth_extent,
        inside(absolute(mouth_distance), 0.0040, 0.0095)
    )
    mouth = mul(
        mouth_extent,
        inside(absolute(mouth_distance), 0.00045, 0.00215)
    )
    color = mix(
        mul(lip_shadow, 0.92), color,
        (0.020, 0.024, 0.026, 1.0)
    )
    color = mix(
        mul(mouth, 0.97), color,
        (0.006, 0.0075, 0.0078, 1.0),
        "Closed mouth"
    )

    # Eyes and eyelids are embedded in the skin material.
    # Their relief is carried by the baked normal.
    eye_y = -0.649
    eye_z = -0.0105
    ey = sub(y, eye_y)
    ez = sub(sub(z, eye_z), mul(ey, 0.105))

    eye_gate = ramp(ax, 0.084, 0.111)
    eye_shape = add(sq(div(ey, 0.0091)), sq(div(ez, 0.00545)))
    eye_socket_shape = add(
        sq(div(ey, 0.020)),
        sq(div(ez, 0.0125))
    )

    socket = mul(eye_gate, inside(eye_socket_shape, 0.20, 1.30))
    eyelid = mul(eye_gate, inside(eye_shape, 0.80, 1.90))
    eye = mul(eye_gate, inside(eye_shape, 0.57, 1.03))
    pupil = mul(
        eye_gate,
        inside(
            add(
                sq(div(add(ey, 0.0009), 0.0062)),
                sq(div(ez, 0.0042))
            ),
            0.45, 1.03
        )
    )

    # By hand: a faint paler ring, so that the eye reads from the side.
    pale_ring = mul(eye_gate, mul(ramp(eye_shape, 1.5, 2.6), inside(eye_shape, 3.6, 7.5)))
    color = mix(mul(pale_ring, 0.55), color, (0.165, 0.182, 0.185, 1.0))
    color = mix(
        mul(eyelid, 0.88), color,
        (0.013, 0.016, 0.016, 1.0),
        "Pigmented eyelids"
    )
    color = mix(
        eye, color,
        (0.014, 0.010, 0.0075, 1.0)
    )
    color = mix(
        pupil, color,
        (0.0022, 0.0027, 0.0030, 1.0),
        "Dark eye"
    )

    # Single transverse crescent on the crown.
    blow_x = div(x, 0.0225)
    blow_center = add(
        -0.556,
        add(mul(sq(blow_x), 0.0068), mul(blow_x, 0.0006))
    )
    blow_dy = sub(y, blow_center)
    blow_gate = ramp(z, 0.116, 0.140)

    blow_shape = add(
        sq(blow_x),
        sq(div(blow_dy, 0.00325))
    )
    blow_lip_shape = add(
        sq(div(x, 0.026)),
        sq(div(blow_dy, 0.0072))
    )
    blow_socket_shape = ellipse(
        x, y, 0.0, -0.553, 0.033, 0.015
    )

    blowhole = mul(blow_gate, inside(blow_shape, 0.30, 1.05))
    blow_lip = mul(blow_gate, inside(blow_lip_shape, 0.32, 1.08))
    blow_socket = mul(
        blow_gate, inside(blow_socket_shape, 0.15, 1.25)
    )

    color = mix(
        mul(blow_socket, 0.31), color,
        (0.022, 0.027, 0.028, 1.0)
    )
    color = mix(
        mul(blow_lip, 0.54), color,
        (0.021, 0.025, 0.026, 1.0)
    )
    color = mix(
        blowhole, color,
        (0.0035, 0.0043, 0.0045, 1.0),
        "Closed crescent blowhole"
    )

    # Broad, irregular wet-skin sheen.
    # By hand: an even gloss, with small scattered water beads.
    bead_cells = node("ShaderNodeTexVoronoi", "Water beads")
    bead_cells.voronoi_dimensions = '3D'
    connect(bead_cells.inputs['Vector'], rest)
    bead_cells.inputs['Scale'].default_value = 78.0
    bead_split = node("ShaderNodeSeparateXYZ", "Bead variety")
    connect(bead_split.inputs[0], bead_cells.outputs['Color'])
    bead_size = add(0.10, mul(bead_split.outputs[1], 0.20))
    beads = inside(div(bead_cells.outputs['Distance'], bead_size), 0.35, 1.0)
    beads = mul(beads, ramp(add(bead_split.outputs[0], mul(cloud_delta, 0.9)), 0.60, 0.70))
    roughness = add(0.205, add(mul(cloud_delta, 0.07), mul(sub(fine, 0.5), 0.03)))
    roughness = sub(roughness, mul(beads, 0.09))
    roughness = add(roughness, mul(belly, 0.024))
    roughness = add(roughness, mul(scar, 0.115))
    roughness = sub(roughness, mul(eye, 0.155))
    roughness = add(roughness, mul(blowhole, 0.079))
    roughness = minimum(0.43, maximum(0.095, roughness))

    # Small changes in height produce the baked skin normal.
    height = mul(sub(grain, 0.5), 0.000043)
    height = add(height, mul(sub(fine, 0.5), 0.000060))
    height = add(height, mul(mottle_delta, 0.000050))
    height = add(height, mul(beads, 0.00065))
    height = sub(height, mul(scar, 0.00029))
    height = sub(height, mul(lip_shadow, 0.00032))
    height = sub(height, mul(mouth, 0.00081))
    height = sub(height, mul(socket, 0.00072))
    height = add(height, mul(eyelid, 0.00051))
    height = add(
        height,
        mul(
            mul(eye_gate, inside(eye_shape, 0.00, 1.02)),
            0.00145
        )
    )
    height = sub(height, mul(blow_socket, 0.00075))
    height = add(height, mul(blow_lip, 0.00096))
    height = sub(height, mul(blowhole, 0.00174))

    bump = node("ShaderNodeBump", "Skin, eyelids, mouth and blowhole")
    bump.inputs['Strength'].default_value = 0.82
    bump.inputs['Distance'].default_value = 1.0
    connect(bump.inputs['Height'], height)

    shader = node("ShaderNodeBsdfPrincipled", "Wet harbour porpoise skin")
    output = node("ShaderNodeOutputMaterial", "Surface")

    connect(shader.inputs['Base Color'], color)
    shader.inputs['Metallic'].default_value = 0.0
    connect(shader.inputs['Roughness'], roughness)
    connect(shader.inputs['Normal'], bump.outputs['Normal'])
    links.new(shader.outputs['BSDF'], output.inputs['Surface'])

    shader.location = (5500, 320)
    output.location = (5830, 320)
    bump.location = (5250, -240)

    return mat


skin = make_skin()
body = Sculpt()

# ------------------------------------------------------------
# Main body loft
# ------------------------------------------------------------
# Each entry gives longitudinal position, half-width, crown height
# and keel height. The melon and neck follow one continuous curve.
# The widest section is 0.340 m across and 0.380 m deep.

sections = [
    (-0.846, 0.0230, -0.0220, -0.0580),
    (-0.838, 0.0390, -0.0090, -0.0700),
    (-0.826, 0.0540,  0.0050, -0.0810),
    (-0.809, 0.0685,  0.0190, -0.0910),
    (-0.790, 0.0810,  0.0350, -0.1000),
    (-0.767, 0.0930,  0.0550, -0.1090),
    (-0.740, 0.1040,  0.0750, -0.1175),
    (-0.708, 0.1130,  0.0945, -0.1250),
    (-0.676, 0.1210,  0.1105, -0.1315),
    (-0.642, 0.1280,  0.1240, -0.1375),
    (-0.607, 0.1340,  0.1370, -0.1435),
    (-0.570, 0.1400,  0.1490, -0.1495),
    (-0.536, 0.1450,  0.1585, -0.1545),
    (-0.506, 0.1495,  0.1655, -0.1590),
    (-0.480, 0.1530,  0.1710, -0.1625),
    (-0.450, 0.1570,  0.1770, -0.1660),
    (-0.420, 0.1605,  0.1820, -0.1690),
    (-0.390, 0.1630,  0.1860, -0.1720),
    (-0.360, 0.1650,  0.1895, -0.1750),
    (-0.310, 0.1680,  0.1935, -0.1790),
    (-0.250, 0.1697,  0.1960, -0.1820),
    (-0.185, 0.1700,  0.1970, -0.1830),
    (-0.115, 0.1680,  0.1950, -0.1820),
    (-0.052, 0.1635,  0.1900, -0.1790),
    (-0.010, 0.1595,  0.1855, -0.1760),
    ( 0.033, 0.1545,  0.1795, -0.1720),
    ( 0.078, 0.1485,  0.1715, -0.1670),
    ( 0.124, 0.1415,  0.1620, -0.1610),
    ( 0.174, 0.1335,  0.1490, -0.1540),
    ( 0.222, 0.1240,  0.1350, -0.1460),
    ( 0.273, 0.1125,  0.1195, -0.1370),
    ( 0.323, 0.0995,  0.1035, -0.1285),
    ( 0.372, 0.0840,  0.0875, -0.1200),
    ( 0.422, 0.0660,  0.0705, -0.1110),
    ( 0.467, 0.0500,  0.0540, -0.1015),
    ( 0.509, 0.0370,  0.0380, -0.0915),
    ( 0.547, 0.0283,  0.0230, -0.0820),
    ( 0.580, 0.0238,  0.0100, -0.0735),
    ( 0.607, 0.0222,  0.0010, -0.0675),
    ( 0.627, 0.0220, -0.0020, -0.0660)
]

def section_at(y):
    if y <= sections[0][0]:
        return sections[0][1:]
    for a, b in zip(sections[:-1], sections[1:]):
        if y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return tuple(lerp(a[k], b[k], t) for k in (1, 2, 3))
    return sections[-1][1:]


def body_sample(y, width, crown, keel, angle):
    s = sin(angle)
    c = cos(angle)
    center = (crown + keel) * 0.5
    radius = (crown - keel) * 0.5

    # The melon is fuller above the jaw. Its lower corners draw in
    # gently toward the short mouth.
    melon = 1.0 - smooth(-0.802, -0.490, y)
    cheek = 1.0 + melon * (
        0.029 * c - 0.052 * max(0.0, -c) ** 2
    )

    # The peduncle becomes laterally compressed, with smoothly
    # rounded dorsal and ventral longitudinal ridges.
    stalk = smooth(0.235, 0.502, y)
    stalk *= 1.0 - smooth(0.555, 0.627, y)

    xx = width * s * cheek
    xx *= 1.0 - stalk * (0.22 * c ** 4 + 0.055 * c ** 2)

    zz = center + radius * c
    zz -= radius * c * stalk * 0.135 * s ** 2

    # Very shallow eye sockets in the underlying head sculpt.
    socket = math.exp(
        -((y + 0.649) / 0.022) ** 2
        -((zz + 0.0105) / 0.019) ** 2
    )
    xx *= 1.0 - 0.010 * socket

    # A shallow saddle around the breathing aperture.
    saddle = math.exp(
        -((y + 0.555) / 0.035) ** 2
        -(xx / 0.035) ** 2
    )
    zz -= 0.0010 * saddle * max(0.0, c) ** 4

    lat = (zz - center) / max(0.057, radius)
    return (xx, y, zz), lat


rings = []

for index, (y, width, crown, keel) in enumerate(sections):
    count = 32 if index <= 31 else 20
    ring = []
    for j in range(count):
        angle = 2.0 * PI * j / count
        xyz, lat = body_sample(y, width, crown, keel, angle)
        ring.append(body.vertex(xyz, lat, 0.0))
    rings.append(ring)

# Rounded blunt snout.
nose = body.vertex((0.0, -0.850, -0.0405), -0.01, 0.0)
body.close_tip(rings[0], nose)

# Leave welded openings for the dorsal and pectoral surfaces.
DORSAL_START = 23
DORSAL_END = 31
PECTORAL_START = 13
PECTORAL_END = 18

for i in range(len(rings) - 1):
    a = rings[i]
    b = rings[i + 1]

    if len(a) != len(b) or len(a) != 32:
        body.bridge(a, b)
        continue

    for j in range(32):
        if DORSAL_START <= i < DORSAL_END and j in (31, 0):
            continue

        if PECTORAL_START <= i < PECTORAL_END:
            if j in (9, 10, 21, 22):
                continue

        k = (j + 1) % 32
        body.face(a[j], a[k], b[k], b[j])


def opening(start, end, center_index, direction=1):
    boundary = [rings[start][center_index % 32]]
    boundary.extend(
        rings[i][(center_index + direction) % 32]
        for i in range(start, end + 1)
    )
    boundary.append(rings[end][center_index % 32])
    boundary.extend(
        rings[i][(center_index - direction) % 32]
        for i in range(end, start - 1, -1)
    )
    return boundary


# ------------------------------------------------------------
# Dorsal fin
# ------------------------------------------------------------
# Nested airfoil sections replace the opening in the back.
# The broad insertion narrows continuously into the rounded apex.

dorsal_boundary = opening(DORSAL_START, DORSAL_END, 0)
dorsal_loops = [dorsal_boundary]

# Front Y, rear Y, front Z, rear Z, upper curvature, half-thickness.
dorsal_profiles = [
    (-0.0250, 0.3000, 0.1915, 0.1160, 0.0120, 0.0215),
    ( 0.0000, 0.2760, 0.1980, 0.1315, 0.0110, 0.0168),
    ( 0.0210, 0.2550, 0.2100, 0.1480, 0.0090, 0.0141),
    ( 0.0450, 0.2350, 0.2275, 0.1690, 0.0075, 0.0121),
    ( 0.0730, 0.2190, 0.2490, 0.1925, 0.0055, 0.0105),
    ( 0.1010, 0.2050, 0.2710, 0.2195, 0.0040, 0.0090),
    ( 0.1270, 0.1940, 0.2905, 0.2460, 0.0025, 0.0074),
    ( 0.1440, 0.1860, 0.3015, 0.2740, 0.0015, 0.0059),
    ( 0.1550, 0.1790, 0.3065, 0.2940, 0.0010, 0.0040),
    ( 0.1620, 0.1740, 0.3080, 0.3040, 0.0008, 0.0021)
]

for level, profile in enumerate(dorsal_profiles):
    yf, yr, zf, zr, curvature, thickness = profile
    longitudinal = []
    blend = smooth(0.0, 3.0, float(level))

    for j in range(9):
        linear = (j + 0.52) / 9.04
        cosine = 0.5 - 0.5 * cos(PI * (j + 1) / 10.0)
        longitudinal.append(lerp(linear, cosine, blend))

    weight = smooth(-0.6, 3.0, level) * 0.88
    ring = [body.vertex((0.0, yf, zf), 1.0, weight)]

    def dorsal_side(t, sign):
        yy = lerp(yf, yr, t)
        zz = lerp(zf, zr, t) + curvature * 4.0 * t * (1.0 - t)

        # Thicker rounded leading edge, finer trailing edge.
        factor = max(0.0, sin(PI * t)) ** 0.63
        factor *= 1.13 - 0.31 * t
        xx = sign * thickness * factor

        # Subtle convexity keeps the upper side of the foil rounded.
        zz -= thickness * 0.055 * factor

        return body.vertex((xx, yy, zz), 1.0, weight)

    for t in longitudinal:
        ring.append(dorsal_side(t, 1.0))

    ring.append(body.vertex((0.0, yr, zr), 1.0, weight))

    for t in reversed(longitudinal):
        ring.append(dorsal_side(t, -1.0))

    dorsal_loops.append(ring)


def bridge_with_tubercle(a, b, fraction, size, span):
    # Insert a low rounded tubercle into the actual leading edge.
    # Both sides share the same new silhouette vertices.
    count = len(a)
    for j in range(1, count - 1):
        body.face(a[j], a[j + 1], b[j + 1], b[j])

    p0 = Vector(body.points[a[0]])
    p1 = Vector(body.points[b[0]])
    tangent = (p1 - p0).normalized()
    outward = Vector((0.0, -tangent.z, tangent.y)).normalized()

    t_values = [
        fraction - span,
        fraction - span * 0.49,
        fraction,
        fraction + span * 0.51,
        fraction + span
    ]
    elevations = (0.0, 0.55, 1.0, 0.51, 0.0)

    edge = [a[0]]
    for t, elevation in zip(t_values, elevations):
        p = p0.lerp(p1, t) + outward * (size * elevation)
        edge.append(body.vertex(p, 1.0, 0.87))
    edge.append(b[0])

    for side in (1, count - 1):
        for k in range(3):
            body.face(a[side], edge[k], edge[k + 1])
        body.face(a[side], edge[3], b[side])
        for k in range(3, 6):
            body.face(b[side], edge[k], edge[k + 1])


tubercles = {
    2: (0.60, 0.00105, 0.165),
    3: (0.37, 0.00140, 0.151),
    4: (0.70, 0.00122, 0.126),
    5: (0.41, 0.00091, 0.144)
}

for level in range(len(dorsal_loops) - 1):
    a = dorsal_loops[level]
    b = dorsal_loops[level + 1]
    if level in tubercles:
        bridge_with_tubercle(a, b, *tubercles[level])
    else:
        body.bridge(a, b)

# Close the rounded, slightly back-swept upper edge.
top = dorsal_loops[-1]
body.face(top[0], top[1], top[19])
for j in range(1, 9):
    body.face(top[j], top[j + 1], top[19 - j], top[20 - j])
body.face(top[9], top[10], top[11])


# ------------------------------------------------------------
# Pectoral flippers
# ------------------------------------------------------------
# Each flipper grows from a shared body perimeter. The root is
# fleshy and rounded, becoming thin towards the swept oval tip.

pectoral_profiles = [
    (0.009, -0.493, -0.372, 0.0235),
    (0.026, -0.475, -0.364, 0.0178),
    (0.061, -0.447, -0.334, 0.0144),
    (0.107, -0.405, -0.295, 0.0117),
    (0.156, -0.350, -0.258, 0.0084),
    (0.1865, -0.312, -0.2465, 0.0060),
    (0.2035, -0.288, -0.2575, 0.0038)
]

def build_pectoral(sign):
    center_index = 10 if sign > 0 else 22
    previous = opening(
        PECTORAL_START, PECTORAL_END, center_index, sign
    )

    anchor_angle = 10.0 * 2.0 * PI / 32.0
    lateral = 0.765
    downward = sqrt(1.0 - lateral ** 2)

    def centerline(y, span):
        transition = smooth(0.0, 0.058, span)
        source_y = lerp(
            clamp(y, -0.506, -0.360),
            -0.429,
            transition
        )
        width, crown, keel = section_at(source_y)
        center = 0.5 * (crown + keel)
        radius = 0.5 * (crown - keel)

        xx = width * sin(anchor_angle)
        zz = center + radius * cos(anchor_angle)

        xx += lateral * span
        zz -= downward * span
        zz -= 0.012 * (span / 0.21) ** 2

        # A slight natural difference in resting pitch.
        zz += sign * 0.0035 * (span / 0.21) ** 2
        return xx, zz

    for level, (span, yf, yr, thickness) in enumerate(pectoral_profiles):
        weight = smooth(-0.55, 2.0, level)
        ring = []

        def foil_vertex(t, side):
            yy = lerp(yf, yr, t)
            xx, zz = centerline(yy, span)

            factor = max(0.0, sin(PI * t)) ** 0.68
            factor *= 1.14 - 0.32 * t
            h = side * thickness * factor

            xx -= downward * h
            zz -= lateral * h

            # Gentle spanwise twist and a softer trailing margin.
            zz += (t - 0.42) * span * 0.043
            xx -= 0.0035 * (span / 0.21) ** 2 * t

            return body.vertex(
                (sign * xx, yy, zz),
                -0.39 - 0.12 * side * factor,
                weight
            )

        ts = []
        for k in range(6):
            linear = (k + 0.51) / 6.02
            cosine = 0.5 - 0.5 * cos(PI * (k + 1) / 7.0)
            ts.append(lerp(linear, cosine, smooth(0, 2, level)))

        ring.append(foil_vertex(0.0, 0.0))
        for t in ts:
            ring.append(foil_vertex(t, 1.0))

        ring.append(foil_vertex(1.0, 0.0))
        for t in reversed(ts):
            ring.append(foil_vertex(t, -1.0))

        body.bridge(previous, ring)
        previous = ring

    tip_y = -0.272
    tx, tz = centerline(tip_y, 0.2085)
    tip = body.vertex(
        (sign * (tx - 0.002), tip_y, tz + 0.0008),
        -0.4, 1.0
    )
    body.close_tip(previous, tip)

build_pectoral(1)
build_pectoral(-1)


# ------------------------------------------------------------
# Closed tail stalk and articulation
# ------------------------------------------------------------
# Ellipsoidal end cap centred on the transverse hinge axis.
# The matching fluke root penetrates this volume through its
# entire angular travel.

previous = rings[-1]
for angle_degrees in (22.5, 45.0, 67.5):
    angle = math.radians(angle_degrees)
    rr = cos(angle)
    yy = PIVOT_Y + 0.032 * sin(angle)
    cap = []

    for j in range(20):
        a = 2.0 * PI * j / 20.0
        xx = 0.022 * rr * sin(a)
        zz = PIVOT_Z + 0.032 * rr * cos(a)
        cap.append(body.vertex(
            (xx, yy, zz),
            rr * cos(a), 0.0
        ))

    body.bridge(previous, cap)
    previous = cap

stalk_tip = body.vertex(
    (0.0, PIVOT_Y + 0.032, PIVOT_Z), 0.0, 0.0
)
body.close_tip(previous, stalk_tip)


# ------------------------------------------------------------
# Horizontal flukes
# ------------------------------------------------------------
# One closed moving mesh. Cross-sections run fore-and-aft across
# each wing and incorporate the short rounded root.
#
# The central leading profiles are elliptical about the hinge.
# The rear edge turns forwards at the midline to form the notch.

flukes = Sculpt()

# Transverse distance, forward offset, trailing offset, thickness,
# vertical displacement of the wing section.
wing_profiles = [
    (0.0000, -0.03170, 0.1990, 0.0318,  0.0000),
    (0.0090, -0.02885, 0.2110, 0.0291,  0.0000),
    (0.0160, -0.02170, 0.2180, 0.0227,  0.0000),
    (0.0205, -0.01145, 0.2210, 0.0185,  0.0000),
    (0.0225,  0.00500, 0.2220, 0.0170,  0.0000),
    (0.0280,  0.02350, 0.2230, 0.0156,  0.0001),
    (0.0440,  0.04200, 0.2220, 0.0152,  0.0003),
    (0.0740,  0.06300, 0.2150, 0.0146,  0.0006),
    (0.1090,  0.08500, 0.2055, 0.0126,  0.0008),
    (0.1440,  0.10900, 0.1980, 0.0101,  0.0001),
    (0.1740,  0.13500, 0.1950, 0.0077, -0.0019),
    (0.1950,  0.15900, 0.1960, 0.0051, -0.0046),
    (0.2060,  0.17900, 0.1980, 0.0029, -0.0071)
]

def wing_section(index, sign):
    x_abs, front, rear, thickness, drop = wing_profiles[index]
    xx = x_abs * sign

    # The inner sections retain a rounded root deep inside the
    # closed body cap, then spread into the broad horizontal wings.
    if index <= 3:
        root_radius = sqrt(
            max(0.0, 1.0 - (x_abs / 0.02215) ** 2)
        ) * 0.0318

        y_values = [
            front,
            front * 0.75,
            front * 0.285,
            0.0050,
            0.0480,
            0.1110,
            rear - 0.0200,
            rear
        ]

        heights = [
            0.0,
            root_radius * 0.658,
            root_radius * 0.956,
            root_radius * 0.994,
            (0.0255, 0.0240, 0.0210, 0.0183)[index],
            (0.0172, 0.0169, 0.0161, 0.0152)[index],
            0.0051,
            0.0
        ]

    elif index == 4:
        y_values = [
            front, 0.0120, 0.0230, 0.0390,
            0.0630, 0.1150, rear - 0.0200, rear
        ]
        heights = [
            0.0, 0.0066, 0.0115, 0.0151,
            0.0170, 0.0148, 0.0050, 0.0
        ]

    else:
        # A rounded leading shoulder, broad cambered interior,
        # and a thin, softly bevelled trailing edge.
        fractions = (0.0, 0.041, 0.135, 0.300, 0.510, 0.730, 0.937, 1.0)
        values = (0.0, 0.485, 0.805, 1.0, 0.933, 0.673, 0.254, 0.0)

        y_values = [lerp(front, rear, t) for t in fractions]
        heights = [thickness * h for h in values]

    def wing_vertex(k, side):
        dy = y_values[k]
        t = (dy - front) / (rear - front)
        blend = smooth(0.013, 0.075, dy)

        # Thin cambered foil, with modest trailing-edge lift.
        camber = (
            0.0028 * sin(PI * t)
            + 0.0030 * t ** 2
        ) * blend
        camber *= 1.0 - 0.66 * (x_abs / 0.21) ** 2

        # Minimal asymmetry in the flexible outer tips.
        asymmetry = sign * 0.0009 * (x_abs / 0.21) ** 3
        zz = PIVOT_Z + drop + camber + asymmetry
        zz += side * heights[k]

        # The body and wing root use identical pigmentation inputs.
        return flukes.vertex(
            (xx, PIVOT_Y + dy, zz),
            side * heights[k] / 0.032,
            0.0
        )

    ring = [wing_vertex(0, 0.0)]
    for k in range(1, 7):
        ring.append(wing_vertex(k, 1.0))

    ring.append(wing_vertex(7, 0.0))

    for k in range(6, 0, -1):
        ring.append(wing_vertex(k, -1.0))

    return ring


middle = wing_section(0, 1)

for sign in (-1, 1):
    previous = middle

    for index in range(1, len(wing_profiles)):
        current = wing_section(index, sign)
        flukes.bridge(previous, current)
        previous = current

    wing_tip = flukes.vertex(
        (
            sign * 0.210,
            PIVOT_Y + 0.1955,
            PIVOT_Z - 0.0081 + sign * 0.0009
        ),
        0.0, 0.0
    )
    flukes.close_tip(previous, wing_tip)


# ------------------------------------------------------------
# Final objects
# ------------------------------------------------------------

animal = body.finish(
    "HarbourPorpoise",
    Vector((0.0, 0.0, 0.0)),
    skin
)

moving_flukes = flukes.finish(
    "Move_Flukes",
    PIVOT,
    skin
)

moving_flukes.parent = animal
moving_flukes.matrix_parent_inverse = mathutils.Matrix.Identity(4)
moving_flukes.location = PIVOT
moving_flukes.rotation_mode = 'XYZ'
moving_flukes.rotation_euler = (0.0, 0.0, 0.0)
moving_flukes.lock_rotation = (False, True, True)
moving_flukes.lock_location = (True, True, True)
moving_flukes.lock_scale = (True, True, True)

# The flukes rotate about local X, with a working travel of +/-20°.
# No modifiers, duplicate material slots, UV layers or auxiliary
# objects are needed.

triangle_count = sum(
    len(polygon.vertices) - 2
    for obj in (animal, moving_flukes)
    for polygon in obj.data.polygons
)

assert triangle_count <= 4000, (
    "Triangle budget exceeded: " + str(triangle_count)
)

assert animal.data.materials[0] == moving_flukes.data.materials[0]
assert len(animal.data.uv_layers) == 0
assert len(moving_flukes.data.uv_layers) == 0

bpy.context.view_layer.update()
