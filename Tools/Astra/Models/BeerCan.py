import bpy
import math
import random
from mathutils import Vector

random.seed(330118)

# BeerCan
# Dimensions in millimetres during construction, converted to metres on input.
# Local origin is the centre of the can.
# Closed body: 768 triangles
# Formed pull tab: 104 triangles
# Rivet: 28 triangles
# Total: 900 triangles

MM = 0.001
TAU = math.tau
N = 28

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def make_material(name, kind):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(node_type, x=0, y=0, label=""):
        n = nodes.new(node_type)
        n.location = (x, y)
        if label:
            n.label = label
        return n

    def put(sock, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, sock)
        else:
            sock.default_value = value

    def mathop(operation, a, b=None):
        n = node("ShaderNodeMath", -450, 0)
        n.operation = operation
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b):
        return mathop('ADD', a, b)

    def sub(a, b):
        return mathop('SUBTRACT', a, b)

    def mul(a, b):
        return mathop('MULTIPLY', a, b)

    def maximum(a, b):
        return mathop('MAXIMUM', a, b)

    def minimum(a, b):
        return mathop('MINIMUM', a, b)

    def absolute(a):
        return mathop('ABSOLUTE', a)

    def saturate(a):
        return minimum(maximum(a, 0.0), 1.0)

    def ramp(a, lo, hi):
        return saturate(mul(sub(a, lo), 1.0 / (hi - lo)))

    def band(a, center, halfwidth, softness):
        return sub(
            1.0,
            ramp(absolute(sub(a, center)), halfwidth, halfwidth + softness)
        )

    def mix(factor, a, b):
        n = node("ShaderNodeMixRGB", 100, 100)
        n.blend_type = 'MIX'
        n.use_clamp = False
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def scalar_mix(factor, a, b):
        return add(a, mul(factor, sub(b, a)))

    def vecop(operation, a, b=None):
        n = node("ShaderNodeVectorMath", -1100, 0)
        n.operation = operation
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
            return n.outputs['Value']
        return n.outputs['Vector']

    def vscale(v, factors):
        return vecop('MULTIPLY', v, factors)

    def offset(v, xyz):
        return vecop('ADD', v, xyz)

    def noise(v, scale, detail=3.0, roughness=0.6, distortion=0.0):
        n = node("ShaderNodeTexNoise", -850, 300)
        n.noise_dimensions = '3D'
        put(n.inputs['Vector'], v)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def bump(height, distance, strength, previous=None, label=""):
        n = node("ShaderNodeBump", 550, -200, label)
        n.inputs['Distance'].default_value = distance
        n.inputs['Strength'].default_value = strength
        put(n.inputs['Height'], height)
        if previous is not None:
            put(n.inputs['Normal'], previous)
        return n.outputs['Normal']

    output = node("ShaderNodeOutputMaterial", 1250, 200)
    bsdf = node("ShaderNodeBsdfPrincipled", 950, 200)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    coord = node("ShaderNodeTexCoord", -1650, 450)
    p = vscale(coord.outputs['Object'], (1000.0, 1000.0, 1000.0))

    separate = node("ShaderNodeSeparateXYZ", -1400, 500)
    put(separate.inputs[0], p)
    x = separate.outputs['X']
    y = separate.outputs['Y']
    z = separate.outputs['Z']

    xy = vscale(p, (1.0, 1.0, 0.0))
    radius = vecop('LENGTH', xy)

    broad = noise(offset(p, (12.7, -5.6, 8.1)), 0.115, 4.0, 0.63)
    uneven = noise(offset(p, (-9.4, 13.8, 6.3)), 0.52, 4.0, 0.68)
    fine = noise(p, 4.7, 3.0, 0.63)

    silver = (0.665, 0.704, 0.735, 1.0)
    bright_silver = (0.810, 0.842, 0.855, 1.0)
    dark_silver = (0.425, 0.474, 0.502, 1.0)

    base = silver
    metallic = 1.0
    roughness = 0.30
    micro_height = fine
    micro_distance = 0.000012
    micro_strength = 0.26

    if kind == 'INK':
        # The field and the two colour boundaries exist only in the shader.
        cream = (0.835, 0.758, 0.590, 1.0)
        teal = (0.008, 0.158, 0.155, 1.0)

        teal_mask = mathop('GREATER_THAN', absolute(z), 40.0)
        printed = mix(teal_mask, cream, teal)

        # Very slight variation from the transparent protective lacquer.
        printed = mix(
            mul(ramp(broad, 0.29, 0.76), 0.025),
            printed,
            (0.670, 0.590, 0.460, 1.0)
        )

        # Local abrasion follows the actual dent on the right-front wall.
        dent_angle = -math.pi * 0.5 + 3.0 * TAU / N
        dent_center = (
            30.9 * math.cos(dent_angle),
            30.9 * math.sin(dent_angle),
            -36.6
        )
        dent_vec = vecop('SUBTRACT', p, dent_center)
        dent_dist = vecop('LENGTH', vscale(dent_vec, (1.0, 1.0, 0.76)))
        dent_zone = sub(1.0, ramp(dent_dist, 3.0, 11.6))

        upper = ramp(z, 48.6, 55.8)
        lower = sub(1.0, ramp(z, -52.65, -47.2))
        edge_zone = maximum(upper, lower)

        graze_coord = vscale(
            offset(p, (1.42, 8.94, -2.4)),
            (0.49, 0.65, 6.8)
        )
        graze = noise(graze_coord, 1.0, 3.0, 0.65, 0.28)
        narrow_scratches = ramp(graze, 0.645, 0.767)

        cross_scratches = noise(
            vscale(offset(p, (2.8, 1.6, 3.1)), (5.1, 3.8, 0.51)),
            1.0, 2.5, 0.62, 0.16
        )
        cross_scratches = ramp(cross_scratches, 0.692, 0.8)

        rub = maximum(
            mul(narrow_scratches, 0.95),
            mul(cross_scratches, 0.64)
        )
        chips = ramp(add(mul(uneven, 0.69), mul(fine, 0.31)), 0.62, 0.73)

        local_wear = mul(
            dent_zone,
            maximum(mul(chips, 0.95), mul(rub, 0.94))
        )
        rim_wear = mul(
            edge_zone,
            maximum(mul(chips, 0.84), mul(rub, 0.78))
        )

        # Irregular exposed aluminium at the ends of the printed shell.
        top_break = ramp(
            add(z, mul(sub(uneven, 0.5), 1.25)),
            55.32, 55.79
        )
        foot_break = sub(
            1.0,
            ramp(add(z, mul(sub(uneven, 0.5), 0.74)), -52.75, -52.18)
        )
        wear = saturate(maximum(
            maximum(local_wear, rim_wear),
            maximum(top_break, foot_break)
        ))

        salt = mul(
            mul(edge_zone, ramp(uneven, 0.59, 0.735)),
            mul(ramp(fine, 0.39, 0.68), 0.32)
        )

        base = mix(wear, printed, silver)
        base = mix(salt, base, (0.795, 0.810, 0.753, 1.0))

        metallic = mul(wear, sub(1.0, salt))
        roughness = add(0.304, mul(sub(broad, 0.5), 0.075))
        roughness = add(roughness, mul(uneven, 0.038))
        roughness = add(roughness, mul(wear, 0.078))
        roughness = add(roughness, mul(salt, 0.27))

        micro_height = add(
            mul(fine, 0.22),
            sub(mul(salt, 0.40), mul(wear, 0.48))
        )
        micro_distance = 0.000022
        micro_strength = 0.31

    elif kind == 'FORMED':
        # Rolled seam and drawn lower foot.
        grain = noise(
            vscale(p, (0.59, 0.59, 22.0)),
            1.0, 2.3, 0.53, 0.08
        )
        scratch = noise(
            vscale(offset(p, (1.25, -2.2, 3.8)), (0.32, 0.32, 9.8)),
            1.0, 3.0, 0.63, 0.21
        )

        seam = mul(ramp(z, 54.0, 56.0), band(radius, 26.0, 1.3, 1.5))
        contact = sub(1.0, ramp(z, -59.0, -57.5))
        outer_wear = maximum(seam, contact)

        groove = maximum(
            mul(band(z, 55.8, 0.12, 0.57), ramp(radius, 24.8, 26.0)),
            mul(band(radius, 24.1, 0.22, 1.0), sub(1.0, ramp(z, -58.0, -53.0)))
        )
        dirt = mul(groove, add(0.19, mul(uneven, 0.43)))
        salt = mul(
            maximum(groove, mul(outer_wear, 0.38)),
            mul(ramp(uneven, 0.56, 0.74), ramp(fine, 0.43, 0.62))
        )
        abrasion = mul(outer_wear, ramp(scratch, 0.60, 0.73))

        base = mix(mul(grain, 0.56), dark_silver, bright_silver)
        base = mix(mul(abrasion, 0.56), base, bright_silver)
        base = mix(dirt, base, (0.135, 0.151, 0.145, 1.0))
        base = mix(mul(salt, 0.62), base, (0.740, 0.763, 0.705, 1.0))

        metallic = sub(1.0, saturate(add(mul(dirt, 0.5), mul(salt, 0.52))))
        roughness = add(0.224, mul(grain, 0.124))
        roughness = add(roughness, mul(dirt, 0.31))
        roughness = add(roughness, mul(salt, 0.25))
        roughness = add(roughness, mul(abrasion, 0.08))

        micro_height = add(mul(grain, 0.56), mul(fine, 0.16))
        micro_height = add(micro_height, mul(salt, 0.43))
        micro_distance = 0.000013
        micro_strength = 0.31

    elif kind in {'LID', 'TAB', 'RIVET'}:
        # Fine directional brushing in the aluminium sheet.
        if kind == 'LID':
            grain_coord = vscale(p, (0.41, 18.0, 1.9))
        elif kind == 'TAB':
            grain_coord = vscale(p, (15.0, 0.57, 2.8))
        else:
            grain_coord = vscale(p, (3.8, 3.8, 17.0))

        grain = noise(grain_coord, 1.0, 2.8, 0.54, 0.10)
        scuff = noise(
            vscale(offset(p, (3.71, -7.32, 14.8)), (0.67, 7.4, 2.1)),
            1.0, 3.0, 0.61, 0.25
        )
        scuff = ramp(scuff, 0.65, 0.765)

        if kind == 'LID':
            gutter = band(radius, 24.46, 0.29, 1.16)
            panel_line = band(radius, 21.87, 0.055, 0.16)

            rivet_xy = offset(xy, (0.0, -0.35, 0.0))
            rivet_dist = vecop('LENGTH', rivet_xy)
            rivet_contact = band(rivet_dist, 2.07, 0.21, 0.79)

            recess = maximum(gutter, rivet_contact)
            dirt = mul(recess, add(0.23, mul(uneven, 0.50)))
            salt = mul(
                recess,
                mul(ramp(uneven, 0.53, 0.73), ramp(fine, 0.39, 0.68))
            )

            base = mix(add(0.30, mul(grain, 0.44)), dark_silver, bright_silver)
            base = mix(mul(scuff, 0.22), base, bright_silver)
            base = mix(dirt, base, (0.118, 0.136, 0.126, 1.0))
            base = mix(mul(salt, 0.54), base, (0.745, 0.762, 0.703, 1.0))
            base = mix(mul(panel_line, 0.13), base, dark_silver)

            metallic = sub(1.0, saturate(add(mul(dirt, 0.5), mul(salt, 0.55))))
            roughness = add(0.245, mul(grain, 0.092))
            roughness = add(roughness, mul(dirt, 0.29))
            roughness = add(roughness, mul(salt, 0.21))

            micro_height = add(mul(grain, 0.34), mul(fine, 0.12))
            micro_height = add(micro_height, mul(salt, 0.28))
            micro_height = sub(micro_height, mul(panel_line, 0.63))
            micro_distance = 0.000031
            micro_strength = 0.34

        elif kind == 'TAB':
            base = mix(add(0.37, mul(grain, 0.45)), dark_silver, bright_silver)
            base = mix(mul(scuff, 0.36), base, bright_silver)
            roughness = add(0.215, mul(grain, 0.115))
            roughness = add(roughness, mul(scuff, 0.095))
            roughness = add(roughness, mul(uneven, 0.027))
            metallic = 1.0
            micro_height = add(mul(grain, 0.44), mul(fine, 0.17))
            micro_height = sub(micro_height, mul(scuff, 0.30))
            micro_distance = 0.000016
            micro_strength = 0.30

        else:
            base = mix(add(0.48, mul(grain, 0.32)), silver, bright_silver)
            metallic = 1.0
            roughness = add(0.219, mul(grain, 0.091))
            micro_height = add(mul(grain, 0.26), mul(fine, 0.19))
            micro_distance = 0.000009
            micro_strength = 0.23

    elif kind == 'INSIDE':
        # A recessed, opaque interior with darkening below the torn edge.
        depth = sub(1.0, ramp(z, 46.0, 55.08))
        near_wall = (0.052, 0.057, 0.047, 1.0)
        deep_wall = (0.0038, 0.0055, 0.0048, 1.0)
        base = mix(depth, near_wall, deep_wall)
        base = mix(mul(uneven, 0.055), base, (0.023, 0.019, 0.011, 1.0))
        metallic = scalar_mix(depth, 0.68, 0.18)
        roughness = add(0.38, mul(depth, 0.31))
        micro_height = mul(fine, 0.24)
        micro_distance = 0.000009
        micro_strength = 0.18

    normal = bump(
        micro_height, micro_distance, micro_strength,
        label="Fine surface grain and local abrasion"
    )

    # Condensation is entirely encoded in the normal and roughness channels.
    if kind != 'INSIDE':
        def droplet_layer(position, scale, low_radius, high_radius, seed):
            v = node("ShaderNodeTexVoronoi", -700, -650)
            v.voronoi_dimensions = '3D'
            v.feature = 'F1'
            v.distance = 'EUCLIDEAN'
            put(v.inputs['Vector'], offset(position, seed))
            v.inputs['Scale'].default_value = scale
            v.inputs['Randomness'].default_value = 1.0

            random_color = node("ShaderNodeSeparateColor", -430, -650)
            random_color.mode = 'RGB'
            put(random_color.inputs[0], v.outputs['Color'])

            cell_size = add(
                low_radius,
                mul(random_color.outputs[0], high_radius - low_radius)
            )
            distance = mathop('DIVIDE', v.outputs['Distance'], cell_size)
            dome = saturate(sub(1.0, mul(distance, distance)))
            dome = mathop('POWER', dome, 0.68)
            mask = sub(1.0, ramp(distance, 0.75, 1.0))
            return dome, mask

        coverage = ramp(
            noise(offset(p, (6.8, 9.1, -12.8)), 0.125, 3.1, 0.69),
            0.31, 0.65
        )
        coverage = add(0.23, mul(coverage, 0.77))

        d1, m1 = droplet_layer(
            vscale(p, (1.0, 1.0, 0.91)),
            0.52, 0.095, 0.265, (12.7, -21.3, 4.9)
        )
        d2, m2 = droplet_layer(
            p, 1.19, 0.075, 0.196, (-5.8, 31.1, 18.7)
        )

        if kind == 'INK':
            wet_amount = 1.0
        elif kind == 'FORMED':
            wet_amount = 0.67
        else:
            wet_amount = 0.78

        wet = mul(coverage, wet_amount)
        beads = mul(maximum(d1, mul(d2, 0.40)), wet)
        wet_mask = mul(maximum(m1, mul(m2, 0.84)), wet)

        normal = bump(
            beads, 0.000175, 0.72, normal,
            "Fine irregular beads of water"
        )
        roughness = scalar_mix(wet_mask, roughness, 0.105)

    put(bsdf.inputs['Base Color'], base)
    put(bsdf.inputs['Metallic'], metallic)
    put(bsdf.inputs['Roughness'], saturate(roughness))
    put(bsdf.inputs['Normal'], normal)

    # Arrange the material graph by dependency depth.
    depths = {}

    def depth_of(n):
        if n in depths:
            return depths[n]
        parents = [
            link.from_node
            for socket in n.inputs
            for link in socket.links
        ]
        d = 0 if not parents else 1 + max(depth_of(parent) for parent in parents)
        depths[n] = d
        return d

    for n in nodes:
        depth_of(n)

    columns = {}
    for n in nodes:
        d = depths[n]
        row = columns.get(d, 0)
        n.location = (d * 225.0, -row * 235.0)
        columns[d] = row + 1

    return mat


materials = [
    make_material("BeerCan | Cream and teal lacquer", 'INK'),
    make_material("BeerCan | Drawn and rolled aluminium", 'FORMED'),
    make_material("BeerCan | Brushed lid", 'LID'),
    make_material("BeerCan | Formed pull tab", 'TAB'),
    make_material("BeerCan | Peened rivet", 'RIVET'),
    make_material("BeerCan | Recessed interior", 'INSIDE'),
]

INK, FORMED, LID, TAB, RIVET, INSIDE = range(6)

# ---------------------------------------------------------------------------
# Mesh construction
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_detail = []
corner_normals = []

UP = (0.0, 0.0, 1.0)
DOWN = (0.0, 0.0, -1.0)


def vertex(x, y, z):
    vertices.append((x * MM, y * MM, z * MM))
    return len(vertices) - 1


def unit(v):
    q = Vector(v)
    if q.length_squared < 1.0e-18:
        return UP
    q.normalize()
    return tuple(q)


def face(indices, material, detail=0.75, normals=None):
    indices = tuple(indices)
    assert len(indices) >= 3
    assert len(set(indices)) == len(indices)

    faces.append(indices)
    face_materials.append(material)
    face_detail.append(detail)

    if normals is None:
        a = Vector(vertices[indices[0]])
        b = Vector(vertices[indices[1]])
        c = Vector(vertices[indices[2]])
        normal = unit((b - a).cross(c - a))
        normals = [normal] * len(indices)

    assert len(normals) == len(indices)
    corner_normals.append([unit(n) for n in normals])


def ring(radius, height, count=N, start=-math.pi * 0.5, cx=0.0, cy=0.0):
    return [
        vertex(
            cx + radius * math.cos(start + TAU * i / count),
            cy + radius * math.sin(start + TAU * i / count),
            height
        )
        for i in range(count)
    ]


def radial_normal(index, angle, cx=0.0, cy=0.0):
    vx, vy, vz = vertices[index]
    theta = math.atan2(vy - cy * MM, vx - cx * MM)
    a = math.radians(angle)
    return (
        math.cos(theta) * math.cos(a),
        math.sin(theta) * math.cos(a),
        math.sin(a)
    )


def loft(a, b, material, normal_a, normal_b, detail=0.75,
         cx=0.0, cy=0.0):
    """Connect two CCW rings with a minimum-triangle annular strip."""
    na = len(a)
    nb = len(b)

    def normal(index, description):
        if callable(description):
            return description(index)
        if isinstance(description, (tuple, list, Vector)):
            return description
        return radial_normal(index, description, cx, cy)

    i = 0
    j = 0

    while i < na or j < nb:
        ai = a[i % na]
        bj = b[j % nb]

        next_a = (i + 0.5) / na if i < na else float('inf')
        next_b = (j + 0.5) / nb if j < nb else float('inf')

        if abs(next_a - next_b) < 1.0e-10:
            an = a[(i + 1) % na]
            bn = b[(j + 1) % nb]
            face(
                (ai, an, bn, bj), material, detail,
                (
                    normal(ai, normal_a), normal(an, normal_a),
                    normal(bn, normal_b), normal(bj, normal_b)
                )
            )
            i += 1
            j += 1

        elif next_a < next_b:
            an = a[(i + 1) % na]
            face(
                (ai, an, bj), material, detail,
                (
                    normal(ai, normal_a), normal(an, normal_a),
                    normal(bj, normal_b)
                )
            )
            i += 1

        else:
            bn = b[(j + 1) % nb]
            face(
                (ai, bn, bj), material, detail,
                (
                    normal(ai, normal_a), normal(bn, normal_b),
                    normal(bj, normal_b)
                )
            )
            j += 1


# ---------------------------------------------------------------------------
# Concave underside, standing foot and lower transition
# ---------------------------------------------------------------------------

dome = ring(9.65, -51.18, 9)
dome_edge = ring(23.15, -56.05, 20)
foot_inside = ring(24.45, -59.0, 20)
foot_outside = ring(26.28, -59.0, 20)
lower_draw = ring(32.25, -52.65)
wall_bottom = ring(33.0, -50.15)

face(
    list(reversed(dome)), FORMED, 0.32,
    [radial_normal(i, -100.5) for i in reversed(dome)]
)

loft(dome, dome_edge, FORMED, -100.5, -125.0, 0.34)
loft(dome_edge, foot_inside, FORMED, -125.0, -150.0, 0.42)
loft(foot_inside, foot_outside, FORMED, -113.0, -69.0, 0.48)
loft(foot_outside, lower_draw, FORMED, -57.0, -31.0, 0.65)
loft(lower_draw, wall_bottom, INK, -31.0, 0.0, 0.86)

# ---------------------------------------------------------------------------
# Cylindrical shell with a single local, shallow, asymmetric dent
# ---------------------------------------------------------------------------

wall_top = ring(33.0, 47.35)

columns = {
    i: [wall_bottom[i], wall_top[i]]
    for i in range(N)
}

wall_normals = {}
for r in (wall_bottom, wall_top):
    for idx in r:
        wall_normals[idx] = radial_normal(idx, 0.0)

# Each tuple holds z, radial indentation, angular offset, tangent and vertical
# components of the smoothly changing surface normal.
dent_samples = {
    2: [
        (-46.55, 0.025, -0.004, 0.012, 0.008),
        (-38.05, 0.240, -0.006, 0.188, 0.038),
        (-28.20, 0.055,  0.003, 0.036, -0.016),
    ],
    3: [
        (-45.40, 0.240, -0.009, 0.026, 0.158),
        (-36.60, 2.460,  0.012, 0.024, -0.024),
        (-24.55, 0.105,  0.006, -0.008, -0.112),
    ],
    4: [
        (-43.80, 0.045,  0.003, -0.027, 0.022),
        (-33.85, 0.285,  0.008, -0.177, -0.039),
        (-27.05, 0.030, -0.004, -0.022, -0.013),
    ],
}

for col, samples in dent_samples.items():
    inserted = []
    for height, indentation, angle_delta, tangent, vertical in samples:
        theta = -math.pi * 0.5 + TAU * col / N + angle_delta
        r = 33.0 - indentation
        idx = vertex(r * math.cos(theta), r * math.sin(theta), height)
        inserted.append(idx)

        wall_normals[idx] = unit((
            math.cos(theta) - tangent * math.sin(theta),
            math.sin(theta) + tangent * math.cos(theta),
            vertical
        ))
    columns[col] = [wall_bottom[col]] + inserted + [wall_top[col]]


def wall_face(indices, importance):
    face(
        indices, INK, importance,
        [wall_normals[i] for i in indices]
    )


for col in range(N):
    left = columns[col]
    right = columns[(col + 1) % N]

    if len(left) == 2 and len(right) == 2:
        wall_face((left[0], right[0], right[1], left[1]), 0.84)

    elif len(left) == len(right):
        for j in range(len(left) - 1):
            a, b = left[j], right[j]
            c, d = right[j + 1], left[j + 1]

            if (col + j) % 2:
                wall_face((a, b, c), 1.0)
                wall_face((a, c, d), 1.0)
            else:
                wall_face((a, b, d), 1.0)
                wall_face((b, c, d), 1.0)

    elif len(left) == 2:
        for j in range(3):
            wall_face((left[0], right[j], right[j + 1]), 0.96)
        wall_face((left[0], right[3], left[1]), 0.96)
        wall_face((left[1], right[3], right[4]), 0.96)

    else:
        for j in range(3):
            wall_face((left[j], right[0], left[j + 1]), 0.96)
        wall_face((left[3], right[0], right[1]), 0.96)
        wall_face((left[3], right[1], left[4]), 0.96)

# ---------------------------------------------------------------------------
# Upper shoulder, drawn neck and double-seamed rim
# ---------------------------------------------------------------------------

shoulder = ring(32.38, 49.32)
neck = ring(26.07, 55.82)
seam_under = ring(27.08, 57.18)
seam_outer = ring(26.96, 58.66)
seam_crown = ring(25.84, 59.0)
gutter = ring(24.63, 54.22)
panel = ring(22.67, 55.48)

loft(wall_top, shoulder, INK, 0.0, 29.0, 0.89)
loft(shoulder, neck, INK, 29.0, 43.0, 0.91)

loft(neck, seam_under, FORMED, -40.0, -16.0, 0.93)
loft(seam_under, seam_outer, FORMED, -16.0, 39.0, 0.96)
loft(seam_outer, seam_crown, FORMED, 39.0, 115.0, 0.98)
loft(seam_crown, gutter, FORMED, 145.0, 173.0, 0.90)

# The sloping inner bead rises into the recessed pressed lid panel.
loft(gutter, panel, LID, 55.0, 79.0, 0.98)

# ---------------------------------------------------------------------------
# Actual open mouth, with a shallow formed lip and deep opaque well
# ---------------------------------------------------------------------------

mouth_outline = [
    ( 0.00, -20.25),
    ( 5.15, -19.49),
    ( 8.54, -17.06),
    ( 9.34, -13.51),
    ( 7.77,  -9.40),
    ( 4.47,  -6.37),
    ( 0.00,  -5.60),
    (-4.39,  -6.31),
    (-7.69,  -9.36),
    (-9.23, -13.55),
    (-8.48, -17.13),
    (-5.09, -19.53),
]

mouth = [vertex(px, py, 55.48) for px, py in mouth_outline]

mouth_inner = []
mouth_lip_normals = {}

for i, (px, py) in enumerate(mouth_outline):
    previous = Vector(mouth_outline[(i - 1) % len(mouth_outline)])
    following = Vector(mouth_outline[(i + 1) % len(mouth_outline)])
    tangent = (following - previous).normalized()

    # The left side of a CCW mouth contour points into the opening.
    inward = Vector((-tangent.y, tangent.x))
    lip_width = 0.34 + 0.045 * math.sin(2.41 * i)
    q = Vector((px, py)) + inward * lip_width
    depth = 55.025 + 0.045 * math.sin(i * 1.72)
    idx = vertex(q.x, q.y, depth)

    mouth_inner.append(idx)
    mouth_lip_normals[mouth[i]] = unit((inward.x * 0.27, inward.y * 0.27, 1.0))
    mouth_lip_normals[idx] = unit((inward.x, inward.y, 0.19))

# Triangulate the planar lid directly around the off-centre opening.
# The inner contour advances at the appropriate polar angles.
advance_at = {1, 2, 3, 5, 7, 11, 17, 21, 23, 25, 26, 27}
j = 0

for i in range(N):
    a = panel[i]
    b = panel[(i + 1) % N]
    c = mouth[j % 12]

    face((a, b, c), LID, 1.0, (UP, UP, UP))

    if i + 1 in advance_at:
        d = mouth[(j + 1) % 12]
        face((b, d, c), LID, 1.0, (UP, UP, UP))
        j += 1

assert j == 12

for i in range(12):
    k = (i + 1) % 12
    inds = (mouth[i], mouth[k], mouth_inner[k], mouth_inner[i])
    face(
        inds, LID, 1.0,
        [mouth_lip_normals[v] for v in inds]
    )

# The well flares away beneath the lip so it reads as the inside of a can.
well_floor = [
    vertex( 10.65, -21.25, 42.85),
    vertex( 10.65,  -4.15, 42.85),
    vertex(-10.65,  -4.15, 42.85),
    vertex(-10.65, -21.25, 42.85),
]


def cavity_normal(index):
    vx, vy, vz = vertices[index]
    return unit((-vx, -0.01285 - vy, 0.0008))


def cavity_face(indices):
    face(indices, INSIDE, 0.38, [cavity_normal(i) for i in indices])


for k in range(4):
    i = 1 + k * 3
    a0 = mouth_inner[i % 12]
    a1 = mouth_inner[(i + 1) % 12]
    a2 = mouth_inner[(i + 2) % 12]
    a3 = mouth_inner[(i + 3) % 12]
    b0 = well_floor[k]
    b1 = well_floor[(k + 1) % 4]

    cavity_face((a0, a1, b0))
    cavity_face((a1, a2, b0))
    cavity_face((a2, b1, b0))
    cavity_face((a2, a3, b1))

face(well_floor, INSIDE, 0.30, [UP] * 4)

# ---------------------------------------------------------------------------
# Bent stay-on pull tab with an open finger loop and rolled upper perimeter
# ---------------------------------------------------------------------------

tab_outline = [
    ( 4.36, -7.65),
    ( 6.87, -5.49),
    ( 5.84,  2.45),
    ( 7.31, 11.95),
    ( 6.64, 15.29),
    ( 4.03, 17.12),
    (-4.03, 17.12),
    (-6.64, 15.29),
    (-7.31, 11.95),
    (-5.84,  2.45),
    (-6.87, -5.49),
    (-4.36, -7.65),
]

finger_outline = [
    ( 3.24,  5.16),
    ( 4.65,  6.91),
    ( 4.91, 12.55),
    ( 3.10, 14.56),
    (-3.10, 14.56),
    (-4.91, 12.55),
    (-4.65,  6.91),
    (-3.24,  5.16),
]


def tab_z(py):
    if py < -5.49:
        return 55.405 + (py + 5.49) * 0.208
    if py <= 2.45:
        return 55.405 + (py + 5.49) * 0.021
    return 55.57174 + (py - 2.45) * 0.151


def tab_slope(py):
    if py < -5.7:
        return 0.208
    if py < -5.1:
        return 0.104
    if py < 2.2:
        return 0.021
    if py < 2.7:
        return 0.083
    return 0.151


def contour_directions(points):
    directions = []
    for i, p in enumerate(points):
        previous = Vector(points[(i - 1) % len(points)])
        current = Vector(p)
        following = Vector(points[(i + 1) % len(points)])

        first = (current - previous).normalized()
        second = (following - current).normalized()

        outward_a = Vector((first.y, -first.x))
        outward_b = Vector((second.y, -second.x))
        directions.append((outward_a + outward_b).normalized())
    return directions


tab_outward = contour_directions(tab_outline)
finger_outward = contour_directions(finger_outline)

tab_bottom = []
tab_bevel = []
tab_top = []
finger_bottom = []
finger_top = []

tab_side_normals = {}
tab_bevel_normals = {}
tab_top_normals = {}
tab_lower_normals = {}
finger_side_normals = {}

for i, (px, py) in enumerate(tab_outline):
    outward = tab_outward[i]
    inset = Vector((px, py)) - outward * 0.44

    lo = vertex(px, py, tab_z(py))
    mid = vertex(px, py, tab_z(py) + 0.48)
    hi = vertex(inset.x, inset.y, tab_z(inset.y) + 0.82)

    tab_bottom.append(lo)
    tab_bevel.append(mid)
    tab_top.append(hi)

    side = Vector((outward.x, outward.y, 0.0))
    roof = Vector((0.0, -tab_slope(py), 1.0)).normalized()

    tab_side_normals[lo] = unit(side - roof * 0.29)
    tab_side_normals[mid] = unit(side + roof * 0.24)
    tab_bevel_normals[mid] = unit(side + roof * 0.24)
    tab_bevel_normals[hi] = unit(side * 0.18 + roof)

    tab_top_normals[hi] = unit((0.0, -tab_slope(inset.y), 1.0))
    tab_lower_normals[lo] = unit((0.0, tab_slope(py), -1.0))

for i, (px, py) in enumerate(finger_outline):
    outward = finger_outward[i]
    lo = vertex(px, py, tab_z(py))
    hi = vertex(px, py, tab_z(py) + 0.82)

    finger_bottom.append(lo)
    finger_top.append(hi)

    inward = Vector((-outward.x, -outward.y, 0.0))
    roof = Vector((0.0, -tab_slope(py), 1.0)).normalized()

    finger_side_normals[lo] = unit(inward - roof * 0.33)
    finger_side_normals[hi] = unit(inward + roof * 0.43)

    tab_top_normals[hi] = unit(roof + inward * 0.28)
    tab_lower_normals[lo] = unit(-roof + inward * 0.16)

# Outer vertical flange and its upper rolled bevel.
for i in range(12):
    j = (i + 1) % 12

    inds = (tab_bottom[i], tab_bottom[j], tab_bevel[j], tab_bevel[i])
    face(inds, TAB, 0.97, [tab_side_normals[v] for v in inds])

    inds = (tab_bevel[i], tab_bevel[j], tab_top[j], tab_top[i])
    face(inds, TAB, 1.0, [tab_bevel_normals[v] for v in inds])

# Inner wall of the genuine finger hole.
for i in range(8):
    j = (i + 1) % 8
    inds = (
        finger_bottom[j], finger_bottom[i],
        finger_top[i], finger_top[j]
    )
    face(inds, TAB, 0.94, [finger_side_normals[v] for v in inds])


def tab_sheet(outer, inner, upper):
    # Local topology follows the bend and leaves the finger aperture open.
    patches = [
        (outer[11], outer[0], outer[1], outer[10]),
        (outer[10], outer[1], outer[2], outer[9]),
        (outer[9], outer[2], inner[0], inner[7]),

        (outer[2], outer[3], inner[1], inner[0]),
        (outer[3], inner[2], inner[1]),
        (outer[3], outer[4], inner[2]),
        (outer[4], outer[5], inner[3], inner[2]),

        (outer[5], outer[6], inner[4], inner[3]),

        (outer[6], outer[7], inner[5], inner[4]),
        (outer[7], outer[8], inner[5]),
        (outer[8], inner[6], inner[5]),
        (outer[8], outer[9], inner[7], inner[6]),
    ]

    normals = tab_top_normals if upper else tab_lower_normals

    for patch in patches:
        indices = patch if upper else tuple(reversed(patch))
        face(
            indices, TAB, 1.0 if upper else 0.63,
            [normals[v] for v in indices]
        )


tab_sheet(tab_top, finger_top, True)
tab_sheet(tab_bottom, finger_bottom, False)

# ---------------------------------------------------------------------------
# Peened aluminium rivet, overlapping both the lid and the pull tab
# ---------------------------------------------------------------------------

rivet_base = ring(1.97, 55.27, 8, math.pi / 8.0, 0.0, 0.35)
rivet_cap = ring(1.77, 56.94, 8, math.pi / 8.0, 0.0, 0.35)

face(
    list(reversed(rivet_base)), RIVET, 0.42,
    [DOWN] * len(rivet_base)
)

loft(
    rivet_base, rivet_cap, RIVET,
    0.0, 46.0, 1.0, cx=0.0, cy=0.35
)

face(
    rivet_cap, RIVET, 1.0,
    [radial_normal(i, 67.0, 0.0, 0.35) for i in rivet_cap]
)

# ---------------------------------------------------------------------------
# Validate topology, dimensions and triangle budget before creating the object
# ---------------------------------------------------------------------------

edge_uses = {}
for poly in faces:
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        key = (min(a, b), max(a, b))
        edge_uses.setdefault(key, []).append((a, b))

for key, uses in edge_uses.items():
    assert len(uses) == 2, ("Non-manifold edge", key, uses)
    assert uses[0] == tuple(reversed(uses[1])), (
        "Inconsistent winding", key, uses
    )

triangle_count = sum(len(poly) - 2 for poly in faces)
assert triangle_count == 900, triangle_count

assert abs(min(v[2] for v in vertices) + 0.059) < 1.0e-8
assert abs(max(v[2] for v in vertices) - 0.059) < 1.0e-8
assert abs(max(math.hypot(v[0], v[1]) for v in vertices) - 0.033) < 1.0e-8

# ---------------------------------------------------------------------------
# One mesh, one object, no UV layers and no modifiers
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("BeerCan")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

importance = mesh.attributes.new(
    name="detail",
    type='FLOAT',
    domain='FACE'
)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = True
    importance.data[i].value = face_detail[i]

# Split shading where the intended sheet normals change abruptly.
# The explicit corner normals preserve cylindrical reflections across the
# sparse wall topology and keep the stamped lid and tab edges crisp.
edge_shading = {}

for poly, normals in zip(faces, corner_normals):
    for j, a in enumerate(poly):
        k = (j + 1) % len(poly)
        b = poly[k]
        key = (min(a, b), max(a, b))

        if a < b:
            pair = (Vector(normals[j]), Vector(normals[k]))
        else:
            pair = (Vector(normals[k]), Vector(normals[j]))

        edge_shading.setdefault(key, []).append(pair)

for edge in mesh.edges:
    a, b = edge.vertices
    key = (min(a, b), max(a, b))
    pairs = edge_shading[key]

    if len(pairs) == 2:
        left, right = pairs
        edge.use_edge_sharp = (
            left[0].dot(right[0]) < 0.9975 or
            left[1].dot(right[1]) < 0.9975
        )

mesh.update()

loop_normals = [UP] * len(mesh.loops)

for polygon, normals in zip(mesh.polygons, corner_normals):
    for loop_index, normal in zip(polygon.loop_indices, normals):
        loop_normals[loop_index] = normal

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == 900
assert len(mesh.uv_layers) == 0

obj = bpy.data.objects.new("BeerCan", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
