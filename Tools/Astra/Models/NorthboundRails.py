import bpy
import bmesh
import math
import random
from mathutils import Vector

# NORTHBOUND | Main-deck bulwarks, guardrails and boarding ladder
# Ship coordinates in metres. The ship's origin is retained.
# All geometry is built directly into a single closed-component mesh.

random.seed(341206)
rng = random.Random(341206)

PI = math.pi
TAU = 2.0 * PI
Z = Vector((0.0, 0.0, 1.0))
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))

verts = []
faces = []
face_mats = []
face_detail = []
face_smooth = []
rib_phase = []
sharp_edges = set()
materials = []


# ---------------------------------------------------------------------------
# Painted marine steel
# ---------------------------------------------------------------------------

def marine_material(name, paint, patch, kind):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = (*paint, 1.0)

    tree = material.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    columns = {}

    def node(type_name, column, label=""):
        n = nodes.new(type_name)
        row = columns.get(column, 0)
        n.location = (column * 225, -row * 235)
        columns[column] = row + 1
        if label:
            n.label = label
        return n

    def put(socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            links.new(value, socket)

    def math_node(operation, a, b=None, column=4, clamp=False):
        n = node("ShaderNodeMath", column)
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, column=5):
        return math_node("ADD", a, b, column)

    def sub(a, b, column=5):
        return math_node("SUBTRACT", a, b, column)

    def mul(a, b, column=5):
        return math_node("MULTIPLY", a, b, column)

    def absolute(a, column=3):
        return math_node("ABSOLUTE", a, None, column)

    def invert(a, column=5):
        return sub(1.0, a, column)

    def ramp(a, lo, hi, column=4):
        n = node("ShaderNodeMapRange", column)
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        put(n.inputs["Value"], a)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs[0]

    def mix(fac, a, b, column=9, label=""):
        n = node("ShaderNodeMixRGB", column, label)
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(n.inputs[0], fac)
        if isinstance(a, tuple):
            a = (*a, 1.0) if len(a) == 3 else a
        if isinstance(b, tuple):
            b = (*b, 1.0) if len(b) == 3 else b
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def scalar_mix(fac, a, b, column=10):
        return add(a, mul(fac, sub(b, a, column), column), column + 1)

    def scale_vector(v, scale):
        n = node("ShaderNodeVectorMath", 1)
        n.operation = 'MULTIPLY'
        put(n.inputs[0], v)
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def noise(v, scale, detail, roughness, distortion, label):
        n = node("ShaderNodeTexNoise", 2, label)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    coord = node("ShaderNodeTexCoord", 0, "Ship-space coordinates")
    geometry = node("ShaderNodeNewGeometry", 0)

    xyz = node("ShaderNodeSeparateXYZ", 1)
    put(xyz.inputs[0], coord.outputs["Object"])
    z = xyz.outputs["Z"]

    normal_xyz = node("ShaderNodeSeparateXYZ", 1)
    put(normal_xyz.inputs[0], geometry.outputs["Normal"])
    nz = normal_xyz.outputs["Z"]

    position = coord.outputs["Object"]

    cloud = noise(position, 0.83, 4.0, 0.65, 0.18, "Old paint batches")
    field = noise(position, 5.8, 5.0, 0.68, 0.24, "Salt and oxidation")
    crust = noise(position, 29.0, 4.0, 0.71, 0.28, "Broken enamel")
    grain = noise(position, 151.0, 2.5, 0.66, 0.12, "Pitted steel")
    fine = noise(position, 440.0, 2.0, 0.56, 0.05, "Fine surface tooth")

    runs = noise(
        scale_vector(position, (38.0, 38.0, 2.1)),
        1.0, 3.5, 0.65, 0.31, "Rain and rust trails"
    )

    if kind in {'skid', 'tread'}:
        scratch_scale = (7.0, 136.0, 28.0)
    elif kind in {'post', 'ladder'}:
        scratch_scale = (105.0, 105.0, 4.2)
    else:
        scratch_scale = (4.5, 4.5, 166.0)

    scratches = noise(
        scale_vector(position, scratch_scale),
        1.0, 3.0, 0.62, 0.13, "Directional abrasion"
    )

    top = ramp(nz, 0.26, 0.93)
    vertical = invert(ramp(absolute(nz), 0.18, 0.88), 5)
    deck_dirt = invert(ramp(absolute(z), 0.025, 0.205), 5)

    touchup = ramp(
        add(cloud, mul(sub(field, 0.5), 0.25)),
        0.525, 0.574, 6
    )
    color = mix(touchup, paint, patch, 7, "Overlapping maintenance coats")

    chalk = ramp(field, 0.46, 0.73, 5)
    pale_paint = tuple(min(0.85, c * 1.24 + 0.021) for c in paint)
    color = mix(mul(chalk, 0.36, 6), color, pale_paint, 8, "Chalked paint")

    joint = 0.0
    run_mask = 0.0
    weld = 0.0

    if kind in {'shell', 'rail'}:
        attr = node("ShaderNodeAttribute", 0, "Actual stanchion spacing")
        attr.attribute_type = 'GEOMETRY'
        attr.attribute_name = "rib_phase"
        phase = attr.outputs["Fac"]

        drift = mul(sub(runs, 0.5, 3), 0.066, 4)
        wandering = add(phase, drift, 4)
        distance = math_node("PINGPONG", wandering, 0.5, 5)
        straight_distance = math_node("PINGPONG", phase, 0.5, 4)

        joint = invert(ramp(straight_distance, 0.012, 0.072, 5), 6)

        if kind == 'shell':
            trail = invert(ramp(distance, 0.003, 0.068, 6), 7)
            broken = ramp(runs, 0.405, 0.625, 5)
            under_cap = invert(ramp(z, 0.555, 0.635, 5), 6)
            run_mask = mul(
                mul(trail, broken, 7),
                mul(under_cap, vertical, 7), 8
            )

            panel_dist = math_node("PINGPONG", phase, 1.5, 5)
            weld = invert(ramp(panel_dist, 0.0010, 0.0045, 6), 7)
            weld = mul(weld, vertical, 8)

    elif kind == 'post':
        upper_weld = invert(
            ramp(absolute(sub(z, 0.962, 3), 4), 0.005, 0.032, 5), 6
        )
        mid_weld = invert(
            ramp(absolute(sub(z, 0.640, 3), 4), 0.030, 0.061, 5), 6
        )
        lower_weld = invert(ramp(z, 0.085, 0.132, 5), 6)
        joint = math_node(
            "MAXIMUM", lower_weld,
            math_node("MAXIMUM", upper_weld, mid_weld, 7), 8
        )
        run_mask = mul(
            mul(ramp(runs, 0.52, 0.67, 5), vertical, 6),
            invert(ramp(z, 0.58, 0.70, 5), 6), 7
        )

    elif kind == 'foot':
        joint = 0.74
        run_mask = mul(ramp(runs, 0.48, 0.70), 0.44, 6)

    elif kind == 'ladder':
        rung_phase = math_node(
            "PINGPONG", add(z, 1.70, 3), 0.14, 4
        )
        joint = invert(ramp(rung_phase, 0.024, 0.054, 5), 6)
        joint = mul(joint, invert(ramp(z, 0.30, 0.43, 5), 6), 7)

    elif kind == 'iron':
        joint = 0.48

    # Broad contact polish is broken into irregular islands and fine scoring.
    contact_field = ramp(
        add(cloud, mul(sub(scratches, 0.5), 0.47)), 0.38, 0.64, 6
    )

    if kind == 'rail':
        contact = add(
            mul(top, 0.73, 6),
            mul(ramp(scratches, 0.52, 0.69, 5), 0.28, 6), 7
        )
        contact = mul(contact, add(0.39, mul(contact_field, 0.61, 7), 8), 9)
    elif kind in {'skid', 'tread'}:
        contact = mul(top, add(0.47, mul(contact_field, 0.53, 6), 7), 8)
    elif kind == 'ladder':
        grip = ramp(z, 0.23, 0.84, 5)
        contact = mul(add(0.22, mul(grip, 0.67, 6), 7), contact_field, 8)
    elif kind == 'post':
        contact = mul(
            ramp(z, 0.45, 0.89, 5),
            mul(contact_field, 0.62, 6), 7
        )
    elif kind == 'shell':
        contact = mul(
            add(mul(ramp(z, 0.47, 0.64, 5), 0.36, 6), 0.10, 7),
            contact_field, 8
        )
    elif kind == 'iron':
        contact = add(0.18, mul(top, 0.39, 6), 7)
    else:
        contact = mul(top, 0.18, 6)

    erosion = add(
        add(mul(crust, 0.43, 4), mul(grain, 0.19, 4), 5),
        add(mul(field, 0.24, 4), mul(scratches, 0.14, 4), 5), 6
    )

    erosion = add(erosion, mul(joint, 0.060, 8), 9)
    erosion = add(erosion, mul(contact, 0.136, 9), 10)

    if kind in {'foot', 'shell', 'post'}:
        erosion = add(erosion, mul(deck_dirt, 0.041, 7), 11)
    elif kind in {'iron', 'skid', 'tread'}:
        erosion = add(erosion, 0.050, 11)

    primer = ramp(erosion, 0.565, 0.588, 12)
    oxide = ramp(erosion, 0.592, 0.620, 12)

    metal_break = add(erosion, mul(contact, 0.103, 10), 12)
    if kind in {'iron', 'skid', 'tread'}:
        metal_break = add(metal_break, 0.034, 13)
    bare = ramp(metal_break, 0.647, 0.684, 14)

    primer_color = (0.176, 0.066, 0.031)
    oxide_color = mix(
        ramp(crust, 0.37, 0.68, 6),
        (0.051, 0.020, 0.009),
        (0.255, 0.079, 0.022),
        9, "Dark scale and fresh oxide"
    )

    steel_color = mix(
        ramp(scratches, 0.32, 0.70, 6),
        (0.227, 0.249, 0.257),
        (0.474, 0.501, 0.511),
        9, "Bright line-polished steel"
    )

    color = mix(mul(primer, 0.84, 12), color, primer_color, 13)
    color = mix(oxide, color, oxide_color, 14)

    runoff = mul(run_mask, add(0.14, mul(field, 0.55, 7), 8), 10)
    color = mix(runoff, color, (0.163, 0.055, 0.019), 15, "Iron runoff")

    salt = mul(
        ramp(add(mul(field, 0.59, 4), mul(grain, 0.41, 4), 5),
             0.574, 0.675, 6),
        ramp(runs, 0.36, 0.62, 5), 7
    )
    salt = mul(salt, 0.24 if kind != 'iron' else 0.13, 8)
    color = mix(salt, color, (0.535, 0.564, 0.535), 16, "Salt bloom")

    dirt = mul(
        deck_dirt,
        add(0.13, mul(invert(ramp(field, 0.36, 0.64, 5), 6), 0.37, 7), 8),
        9
    )

    if kind in {'tread', 'skid', 'iron'}:
        dirt = mul(dirt, 0.56, 10)

    color = mix(dirt, color, (0.018, 0.024, 0.021), 17, "Deck grime")
    color = mix(bare, color, steel_color, 18, "Chafed metal")

    base_metal = 0.04
    if kind == 'iron':
        base_metal = 0.49
    elif kind in {'skid', 'tread'}:
        base_metal = 0.26

    metallic = scalar_mix(bare, base_metal, 0.93, 15)

    wet = invert(ramp(cloud, 0.30, 0.61, 6), 7)
    roughness = add(0.495, mul(field, 0.205, 7), 8)
    roughness = sub(roughness, mul(wet, 0.115, 8), 9)
    roughness = scalar_mix(oxide, roughness, 0.796, 12)
    roughness = scalar_mix(
        bare, roughness,
        add(0.205, mul(scratches, 0.158, 8), 9), 15
    )

    height = add(
        mul(fine, 0.105, 7),
        mul(grain, 0.155, 7), 8
    )
    height = add(height, mul(crust, 0.085, 8), 9)
    height = sub(height, mul(primer, 0.155, 12), 13)
    height = sub(height, mul(bare, 0.110, 14), 15)
    height = add(height, mul(weld, 0.42, 10), 16)

    bump = node("ShaderNodeBump", 18, "Coating edges and corrosion pits")
    bump.inputs["Strength"].default_value = 0.53
    bump.inputs["Distance"].default_value = 0.0021
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 20, name)
    put(bsdf.inputs["Base Color"], color)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], roughness)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    output = node("ShaderNodeOutputMaterial", 22)
    put(output.inputs["Surface"], bsdf.outputs["BSDF"])

    materials.append(material)
    return len(materials) - 1


SHELL = marine_material(
    "Northbound | Blue-black bulwark steel",
    (0.029, 0.052, 0.068), (0.045, 0.075, 0.089), 'shell'
)

RAIL = marine_material(
    "Northbound | Worn ivory rail enamel",
    (0.472, 0.485, 0.450), (0.548, 0.550, 0.505), 'rail'
)

POST = marine_material(
    "Northbound | Stanchion enamel",
    (0.394, 0.420, 0.407), (0.477, 0.485, 0.450), 'post'
)

FOOT = marine_material(
    "Northbound | Socket and mounting steel",
    (0.071, 0.097, 0.110), (0.106, 0.135, 0.143), 'foot'
)

IRON = marine_material(
    "Northbound | Weathered galvanised bolts",
    (0.161, 0.172, 0.168), (0.209, 0.218, 0.207), 'iron'
)

LADDER = marine_material(
    "Northbound | Boarding ladder ochre",
    (0.503, 0.192, 0.046), (0.602, 0.258, 0.066), 'ladder'
)

TREAD = marine_material(
    "Northbound | Abraded ladder treads",
    (0.159, 0.176, 0.177), (0.209, 0.219, 0.211), 'tread'
)

SKID = marine_material(
    "Northbound | Deck skid steel",
    (0.107, 0.132, 0.143), (0.148, 0.167, 0.171), 'skid'
)


# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

def vertex(p, phase=0.0):
    index = len(verts)
    verts.append(tuple(p))
    rib_phase.append(float(phase))
    return index


def polygon(indices, material, detail=1.0, smooth=False):
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError("Degenerate polygon")
    faces.append(tuple(indices))
    face_mats.append(material)
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))


def sharp(a, b):
    sharp_edges.add((min(a, b), max(a, b)))


def section_center(points):
    total = Vector((0.0, 0.0, 0.0))
    for p in points:
        total += p
    return total / len(points)


def loft(sections, material, detail=1.0, smooth=False,
         phases=None, sharp_profile=False, hard_rings=(),
         cap_detail=0.25, side_materials=None, side_details=None):
    """Close and orient a family of equally sampled cross sections."""
    count = len(sections[0])
    if len(sections) < 2:
        raise ValueError("A loft needs two or more sections")

    for section in sections:
        if len(section) != count:
            raise ValueError("Inconsistent section sampling")

    if phases is None:
        phases = [0.0] * len(sections)

    c0 = section_center(sections[0])
    c1 = section_center(sections[1])

    section_normal = Vector((0.0, 0.0, 0.0))
    for j in range(count):
        section_normal += (
            (sections[0][j] - c0).cross(
                sections[0][(j + 1) % count] - c0
            )
        )

    forward = section_normal.dot(c1 - c0) > 0.0

    rings = []
    for section, phase in zip(sections, phases):
        rings.append([vertex(p, phase) for p in section])

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]

        if isinstance(material, (tuple, list)):
            seg_mat = material[i]
        else:
            seg_mat = material

        if isinstance(detail, (tuple, list)):
            seg_detail = detail[i]
        else:
            seg_detail = detail

        for j in range(count):
            k = (j + 1) % count
            indices = (a[j], a[k], b[k], b[j])

            if not forward:
                indices = indices[::-1]

            mat = side_materials[j] if side_materials is not None else seg_mat
            density = side_details[j] if side_details is not None else seg_detail
            polygon(indices, mat, density, smooth)

            if sharp_profile:
                sharp(a[j], b[j])

    first_mat = material[0] if isinstance(material, (tuple, list)) else material
    last_mat = material[-1] if isinstance(material, (tuple, list)) else material

    polygon(
        rings[0][::-1] if forward else rings[0],
        first_mat, cap_detail, False
    )
    polygon(
        rings[-1] if forward else rings[-1][::-1],
        last_mat, cap_detail, False
    )

    for i in set((0, len(rings) - 1, *hard_rings)):
        r = rings[i]
        for j in range(count):
            sharp(r[j], r[(j + 1) % count])

    return rings


def ellipse(center, a, b, ra, rb, sides, rotation=0.0):
    return [
        center
        + a * (ra * math.cos(rotation + TAU * j / sides))
        + b * (rb * math.sin(rotation + TAU * j / sides))
        for j in range(sides)
    ]


def round_loft(records, sides, material, detail=1.0,
               hard_rings=(), cap_detail=0.25):
    sections = []
    phases = []

    for center, a, b, ra, rb, phase in records:
        sections.append(ellipse(center, a, b, ra, rb, sides))
        phases.append(phase)

    return loft(
        sections, material, detail, True,
        phases=phases, hard_rings=hard_rings,
        cap_detail=cap_detail
    )


def vertical_turning(x, y, profile, sides, material,
                     detail=1.0, hard_rings=(), cap_detail=0.3):
    records = []
    for z, radius in profile:
        records.append((
            Vector((x, y, z)), X, Y,
            radius, radius, 0.0
        ))

    return round_loft(
        records, sides, material, detail,
        hard_rings=hard_rings, cap_detail=cap_detail
    )


def horizontal_profile(a, b, width_axis, profile, material,
                       detail=1.0, cap_detail=0.5):
    return loft(
        [
            [a + width_axis * u + Z * h for u, h in profile],
            [b + width_axis * u + Z * h for u, h in profile]
        ],
        material, detail, False, cap_detail=cap_detail
    )


def hex_head(center, radius=0.0175, height=0.014):
    angle = rng.uniform(0.0, PI / 3.0)
    sections = [
        ellipse(center, X, Y, radius, radius, 6, angle),
        ellipse(center + Z * height, X, Y, radius, radius, 6, angle)
    ]
    loft(sections, IRON, 0.85, False, cap_detail=1.0)


# ---------------------------------------------------------------------------
# Flanged stanchion feet
# ---------------------------------------------------------------------------

def mounting_foot(p, out, terminal=None, ladder_foot=False):
    tangent = Vector((-out.y, out.x, 0.0))

    if terminal is not None:
        tangent = terminal.normalized()
        center = p - tangent * 0.075
        bolt_positions = (-0.089, 0.003)
    else:
        center = p
        bolt_positions = (-0.083, 0.083)

    half_length = 0.116
    inner = -0.077
    outer = 0.064
    clip = 0.018

    outline = [
        (-half_length + clip, inner),
        ( half_length - clip, inner),
        ( half_length, inner + clip),
        ( half_length, outer - clip),
        ( half_length - clip, outer),
        (-half_length + clip, outer),
        (-half_length, outer - clip),
        (-half_length, inner + clip)
    ]

    def plate_section(h):
        return [
            center + tangent * along + out * across + Z * h
            for along, across in outline
        ]

    loft(
        [plate_section(-0.0007), plate_section(0.026)],
        FOOT, 0.76, False, cap_detail=0.85
    )

    for offset in bolt_positions:
        location = (
            center
            + tangent * offset
            - out * 0.054
            + Z * 0.0245
        )
        hex_head(location, 0.017 if ladder_foot else 0.0175, 0.015)


# ---------------------------------------------------------------------------
# Master runs
#
# Each station stores its plate centre, outward direction, fitting type,
# accumulated bay coordinate, local lean and small height variations.
# ---------------------------------------------------------------------------

def make_station(x, y, out, fitting="post", terminal=None):
    return {
        "p": Vector((x, y, 0.0)),
        "out": out.normalized(),
        "fitting": fitting,
        "terminal": terminal,
        "phase": 0.0,
        "lean": 0.0,
        "dh": 0.0,
        "dm": 0.0
    }


def stern_run(side):
    stations = []

    if side < 0:
        stern_x = [1.474, 0.05, -1.35, -2.75, -3.92]
        side_y = [-0.65 - 1.4 * i for i in range(13)]
        side_y.append(-18.558)
    else:
        stern_x = [2.526, 3.92]
        side_y = [-0.65]
        side_y.extend([-1.66 - 1.4 * i for i in range(18)])
        side_y.append(-26.820)

    for i, x in enumerate(stern_x):
        stations.append(
            make_station(x, 0.0, Y, "ladder" if i == 0 else "post")
        )

    # Six tangent-continuous samples around each rolled stern corner.
    for i in range(1, 6):
        angle = (PI * 0.5) * i / 6.0
        x = side * (3.92 + 0.58 * math.sin(angle))
        y = -0.65 + 0.65 * math.cos(angle)
        out = Vector((
            side * 0.65 * math.sin(angle),
            0.58 * math.cos(angle),
            0.0
        )).normalized()
        stations.append(make_station(x, y, out, "corner"))

    for i, y in enumerate(side_y):
        is_end = i == len(side_y) - 1
        stations.append(make_station(
            side * 4.5, y, X * side,
            "return" if is_end else "post",
            -Y if is_end else None
        ))

    return stations


def forward_starboard_run():
    ys = [-21.442, -22.68, -24.08, -25.48, -26.820]
    stations = []

    for i, y in enumerate(ys):
        end = i == 0 or i == len(ys) - 1
        terminal = Y if i == 0 else (-Y if end else None)

        stations.append(make_station(
            -4.5, y, -X,
            "return" if end else "post", terminal
        ))

    return stations


def finish_stations(stations):
    phase = 0.0
    previous_real = 0

    for i, station in enumerate(stations):
        if station["fitting"] == "corner":
            continue

        if i > 0:
            phase += 1.0
            span = i - previous_real
            for j in range(previous_real + 1, i):
                stations[j]["phase"] = (
                    phase - 1.0 + (j - previous_real) / span
                )

        station["phase"] = phase
        previous_real = i

        if station["fitting"] == "post":
            station["lean"] = rng.uniform(-0.0045, 0.0045)
            station["dh"] = rng.uniform(-0.0035, 0.0035)
            station["dm"] = rng.uniform(-0.0016, 0.0016)

    # Interpolate the bend between the two fully supported tangent points.
    for i, station in enumerate(stations):
        if station["fitting"] != "corner":
            continue

        left = i - 1
        right = i + 1

        while stations[left]["fitting"] == "corner":
            left -= 1
        while stations[right]["fitting"] == "corner":
            right += 1

        t = (i - left) / (right - left)
        for key in ("lean", "dh", "dm"):
            station[key] = (
                stations[left][key] * (1.0 - t)
                + stations[right][key] * t
            )


runs = [
    stern_run(-1),
    stern_run(1),
    forward_starboard_run()
]

for run in runs:
    finish_stations(run)

# Isolated impacts in long bays. The silhouette remains within the fit envelope.
impact_maps = [
    {
        11: (0.56, -0.013, -0.011),
        17: (0.38,  0.009, -0.008),
        21: (0.64, -0.012, -0.014)
    },
    {
        9:  (0.41, -0.011, -0.008),
        14: (0.68,  0.010, -0.007),
        20: (0.46, -0.014, -0.012),
        24: (0.58, -0.009, -0.006)
    },
    {
        1: (0.43, -0.012, -0.010)
    }
]


# ---------------------------------------------------------------------------
# Solid rolled bulwark plating
# ---------------------------------------------------------------------------

def bulwark(run):
    sections = []
    phases = []

    # Slightly recessed inner plating leaves the welded frames exposed.
    profile = [
        ( 0.049, 0.0000),
        ( 0.049, 0.6130),
        ( 0.032, 0.6360),
        (-0.024, 0.6360),
        (-0.024, 0.0000)
    ]

    for station in run:
        p = station["p"].copy()
        out = station["out"]

        if station["fitting"] == "return":
            if abs(p.y + 18.558) < 0.001:
                p.y = -18.600
            elif abs(p.y + 21.442) < 0.001:
                p.y = -21.400
            else:
                p.y = -26.860

        section = [p + out * offset + Z * h for offset, h in profile]
        sections.append(section)
        phases.append(station["phase"])

    loft(
        sections, SHELL, 0.65, True,
        phases=phases,
        sharp_profile=True,
        cap_detail=0.85,
        side_details=[0.5, 0.85, 0.8, 1.0, 0.15]
    )


# ---------------------------------------------------------------------------
# Longitudinal tubes, impact bends and continuous terminal returns
# ---------------------------------------------------------------------------

TOP_R = 0.042
MID_R = 0.038
RETURN_R = 0.066


def rail_center(station, upper):
    out = station["out"]

    if upper:
        offset = -0.009 + station["lean"]
        h = 1.0 + station["dh"]
    else:
        offset = -0.008 + 0.45 * station["lean"]
        h = 0.640 + station["dm"]

    return station["p"] + out * offset + Z * h


def return_records(station):
    # The handrail bends down into the end stanchion as one continuous tube.
    out = station["out"]
    end_direction = station["terminal"]
    outer_center = rail_center(station, True)
    phase = station["phase"]

    center = outer_center - end_direction * RETURN_R - Z * RETURN_R
    records = []

    for j in range(6):
        angle = (PI * 0.5) * j / 5.0
        radial = (
            Z * math.cos(angle)
            + end_direction * math.sin(angle)
        )
        c = center + radial * RETURN_R
        records.append((c, out, radial, TOP_R, TOP_R, phase))

    axis_center = outer_center.copy()
    axis_center.z = 0.0

    # Socket enlargement stays inside the clear gate limits.
    for h, ra, rb in (
        (0.113, TOP_R, TOP_R),
        (0.087, 0.053, TOP_R),
        (0.020, 0.053, TOP_R)
    ):
        records.append((
            axis_center + Z * h, out, end_direction,
            ra, rb, phase
        ))

    return records


def build_tube(run, impact_map, upper):
    radius = TOP_R if upper else MID_R
    sides = 12 if upper else 10
    records = []
    socket_intervals = set()
    hard = set()

    for i, station in enumerate(run):
        if upper and station["fitting"] == "return":
            special = return_records(station)

            if i == 0:
                special.reverse()
                records.extend(special)
                socket_intervals.update((0, 1))
                hard.update((1, 2))
            else:
                start = len(records)
                records.extend(special)
                socket_intervals.update((start + 6, start + 7))
                hard.update((start + 6, start + 7))
        else:
            records.append((
                rail_center(station, upper),
                station["out"], Z, radius, radius, station["phase"]
            ))

        if i not in impact_map or i + 1 >= len(run):
            continue

        following = run[i + 1]
        t, inward, sag = impact_map[i]
        center = rail_center(station, upper).lerp(
            rail_center(following, upper), t
        )
        out = station["out"].lerp(following["out"], t).normalized()

        if upper:
            center += out * inward + Z * sag
        else:
            center += out * (inward * 0.49) + Z * (sag * 0.31)

        phase = (
            station["phase"] * (1.0 - t)
            + following["phase"] * t
        )
        records.append((center, out, Z, radius, radius, phase))

    segment_mats = []
    densities = []

    for i in range(len(records) - 1):
        if i in socket_intervals:
            segment_mats.append(FOOT)
            densities.append(0.8)
        else:
            segment_mats.append(RAIL)
            densities.append(1.0 if upper else 0.92)

    round_loft(
        records, sides, segment_mats, densities,
        hard_rings=tuple(hard), cap_detail=0.4
    )


def supported_post(station):
    p = station["p"]
    out = station["out"]
    along = Vector((-out.y, out.x, 0.0))
    phase = station["phase"]

    base = p - out * 0.011
    top = rail_center(station, True)

    records = [
        (base + Z * 0.019, out, along, 0.0530, 0.0520, phase),
        (base + Z * 0.086, out, along, 0.0530, 0.0520, phase),
        (base + Z * 0.109, out, along, 0.0385, 0.0385, phase),
        (top, out, along, 0.0385, 0.0385, phase)
    ]

    round_loft(
        records, 10, [FOOT, FOOT, POST],
        [0.78, 0.88, 1.0],
        hard_rings=(1, 2), cap_detail=0.2
    )


for run_index, run in enumerate(runs):
    bulwark(run)
    build_tube(run, impact_maps[run_index], True)
    build_tube(run, impact_maps[run_index], False)

    for station in run:
        kind = station["fitting"]

        if kind == "post":
            mounting_foot(station["p"], station["out"])
            supported_post(station)

        elif kind == "return":
            mounting_foot(
                station["p"], station["out"], station["terminal"]
            )


# ---------------------------------------------------------------------------
# Stern boarding ladder
# ---------------------------------------------------------------------------

for side, x in ((-1, 1.5), (1, 2.5)):
    # Rolled-over end faces on the continuous ladder side tubes.
    vertical_turning(
        x, 0.0,
        [
            (-1.800, 0.046),
            (-1.790, 0.055),
            ( 1.289, 0.055),
            ( 1.300, 0.045)
        ],
        12, LADDER, 1.0,
        hard_rings=(1, 2), cap_detail=0.9
    )

    # Landing flange ties the ladder to the ends of the stern plating.
    mounting_foot(
        Vector((x + side * 0.146, 0.0, 0.0)),
        Y, ladder_foot=True
    )

    # Eccentric welded ferrules preserve the clear climbing width.
    for h in (0.640, 1.000):
        records = []

        for dz, radius, eccentricity in (
            (-0.055, 0.054, 0.000),
            (-0.041, 0.068, 0.013),
            ( 0.041, 0.068, 0.013),
            ( 0.055, 0.054, 0.000)
        ):
            center = Vector((x + side * eccentricity, 0.0, h + dz))
            records.append((center, X, Y, radius, radius, 0.0))

        round_loft(
            records, 12, FOOT, 0.95,
            hard_rings=(1, 2), cap_detail=0.2
        )


# Eight flattened steel rungs, with rolled upper and lower noses.
rung_profile = [
    (-0.060, -0.019),
    (-0.049, -0.030),
    ( 0.049, -0.030),
    ( 0.060, -0.019),
    ( 0.060,  0.017),
    ( 0.047,  0.030),
    (-0.047,  0.030),
    (-0.060,  0.017)
]

rung_heights = [-1.70 + 0.28 * i for i in range(8)]

for h in rung_heights:
    horizontal_profile(
        Vector((1.500, 0.0, h)),
        Vector((2.500, 0.0, h)),
        Y, rung_profile, TREAD, 1.0, 0.4
    )


# ---------------------------------------------------------------------------
# Deck runners, transverse traction bars and guide cleats
# ---------------------------------------------------------------------------

# Long raised skid runners beside the pot-working lane.
runner_profile = [
    (-0.025, -0.0004),
    ( 0.025, -0.0004),
    ( 0.025,  0.0210),
    ( 0.017,  0.0300),
    (-0.017,  0.0300),
    (-0.025,  0.0210)
]

for x in (4.35, 2.75):
    horizontal_profile(
        Vector((x, -25.890, 0.0)),
        Vector((x, -0.390, 0.0)),
        X, runner_profile, SKID, 1.0, 0.7
    )

# Shallow welded transverse traction bars.
cross_bar_profile = [
    (-0.010, -0.0002),
    ( 0.010, -0.0002),
    ( 0.010,  0.0150),
    (-0.010,  0.0150)
]

for i in range(14):
    y = -0.5 - 1.9 * i
    horizontal_profile(
        Vector((-4.500, y, 0.0)),
        Vector(( 4.500, y, 0.0)),
        Y, cross_bar_profile, SKID, 0.95, 0.3
    )


# Paired welded herringbone cleats between the two long skid runners.
# Shared crest and mitred centre are built as a continuous solid.
cleat_profile = [
    (-0.051, -0.0006),
    ( 0.051, -0.0006),
    ( 0.051,  0.0190),
    ( 0.040,  0.0300),
    (-0.040,  0.0300),
    (-0.051,  0.0190)
]

for i in range(11):
    cy = -1.0 - 2.5 * i
    sections = []

    for x, y_offset in (
        (3.310, -0.119),
        (3.550,  0.119),
        (3.790, -0.119)
    ):
        sections.append([
            Vector((x, cy + y_offset + u, h))
            for u, h in cleat_profile
        ])

    loft(sections, SKID, 1.0, False, cap_detail=0.7)


# Tangential wear bars following the sweep of the working-deck machinery.
arc_centers = [
    (-4.10, -16.65),
    (-3.71, -16.55),
    (-3.30, -16.51),
    (-2.90, -16.51),
    (-2.49, -16.55),
    (-2.10, -16.65),
    (-1.71, -16.79),
    (-1.35, -16.97),
    (-1.01, -17.19),
    (-0.70, -17.45),
    (-0.42, -17.75),
    (-0.18, -18.08),
    ( 0.03, -18.43),
    ( 0.19, -18.80),
    ( 0.31, -19.19),
    ( 0.38, -19.59),
    ( 0.40, -20.00)
]

arc_origin = Vector((-3.10, -20.00, 0.0))

wear_bar_profile = [
    (-0.035, -0.0005),
    ( 0.035, -0.0005),
    ( 0.035,  0.0190),
    ( 0.025,  0.0300),
    (-0.025,  0.0300),
    (-0.035,  0.0190)
]

for x, y in arc_centers:
    center = Vector((x, y, 0.0))
    radial = (center - arc_origin).normalized()
    tangent = Vector((radial.y, -radial.x, 0.0))

    horizontal_profile(
        center - tangent * 0.105,
        center + tangent * 0.105,
        radial, wear_bar_profile, SKID, 1.0, 0.65
    )


# ---------------------------------------------------------------------------
# Assemble the single stationary asset
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)

if triangle_count > 12000:
    raise RuntimeError(
        "NorthboundRails exceeds the triangle budget: "
        + str(triangle_count)
    )

mesh = bpy.data.meshes.new("NorthboundRails")
mesh.from_pydata(verts, [], faces)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for index, poly in enumerate(mesh.polygons):
    poly.material_index = face_mats[index]
    poly.use_smooth = face_smooth[index]

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_detail)

phase_attr = mesh.attributes.new(
    name="rib_phase", type='FLOAT', domain='POINT'
)
phase_attr.data.foreach_set("value", rib_phase)

# Closed swept solids have independent topology at welded intersections.
# Recalculate winding per connected component and preserve the rolled edges.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bm.verts.index_update()

for edge in bm.edges:
    a = edge.verts[0].index
    b = edge.verts[1].index
    edge.smooth = (min(a, b), max(a, b)) not in sharp_edges

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if any(len(edge.link_faces) != 2 for edge in bm.edges):
    bm.free()
    raise RuntimeError("An open boundary was found in NorthboundRails")

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > 12000:
    raise RuntimeError("Final triangulated mesh exceeds 12,000 triangles")

asset = bpy.data.objects.new("NorthboundRails", mesh)
bpy.context.scene.collection.objects.link(asset)

asset.location = (0.0, 0.0, 0.0)
asset.rotation_euler = (0.0, 0.0, 0.0)
asset.scale = (1.0, 1.0, 1.0)

asset["triangle_count"] = len(mesh.loop_triangles)
asset["ship_coordinates"] = True
asset["texture_resolution"] = 2048
asset["starboard_gate_y_min"] = -21.4
asset["starboard_gate_y_max"] = -18.6
