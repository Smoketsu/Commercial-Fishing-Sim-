import bpy
import bmesh
import mathutils
import math
import random

# BLUE HERON | port net-handling machinery
# Ship coordinates, metres. The existing landing box and hydraulic lever
# pedestal are deliberately excluded. The low bed dimensions locate the
# surrounding steelwork and the mating surfaces for the landing box.

random.seed(186069)
rng = random.Random(186069)

NAME = "HeronNetGear"
LIMIT = 12000
PI = math.pi
TAU = math.tau
Vector = mathutils.Vector

# ---------------------------------------------------------------------------
# Survey dimensions
# ---------------------------------------------------------------------------

survey = {
    "landing_clearance": (
        (1.85, 1.53, .38),
        [(2.08, -1.07, .19)]
    ),
    "feed_table": (
        (.72, .78, .84),
        [(1.44, -3.55, .43)]
    ),
    "guide_cheeks": (
        (.12, .40, 1.04),
        [(2.94, -1.07, .69), (1.22, -1.07, .69)]
    ),
    "stern_roller": (
        (1.85, .20, .20),
        [(2.08, 0., .96)]
    ),
    "warping_head": (
        (.27, .28, 1.26),
        [(3.02, -2.04, .63)]
    ),
    "table_skin": (
        (.68, .75, .01),
        [(1.44, -3.55, .85)]
    ),
    "head_flanges": (
        (.40, .41, .10),
        [(3.02, -2.04, 1.17), (3.02, -2.04, 1.29)]
    ),
    "vertical_guides": [
        ((.25, .26, .53), (3.18, -1.29, .99)),
        ((.22, .23, .48), (3.48, -.70, 1.04))
    ],
    "fixed_post": (
        (.06, .06, 1.98),
        [(.82, -4.32, 1.)]
    ),
    "table_returns": (
        (.04, .80, .17),
        [(1.80, -3.55, .92), (1.08, -3.55, .92)]
    ),
    "roller_pins": (
        (.07, .08, .59),
        [(2.98, 0., 1.08), (2.35, 0., 1.08),
         (1.81, 0., 1.08), (1.18, 0., 1.08)]
    ),
    "comb": (
        (.26, .02, .26),
        [(3.18, -.24, 1.02), (3.18, -.29, 1.02),
         (3.18, -.34, 1.02), (3.18, -.39, 1.02),
         (3.18, -.44, 1.02)]
    ),
    "post_head": (
        (.12, .08, .23),
        [(.82, -4.32, 1.94)]
    ),
    "post_clamp": (
        (.13, .08, .06),
        [(.82, -4.32, 1.94)]
    )
}

# ---------------------------------------------------------------------------
# Procedural materials
# All material coordinates are in the finished object's local metre space.
# Additional mesh attributes provide distances to fabricated edges, and
# longitudinal coordinates for circumferential machining and rope scoring.
# ---------------------------------------------------------------------------

materials = []
mat_index = {}

def material(name, base, metallic, roughness, kind,
             exposed=(.34, .36, .35), stains=()):
    m = bpy.data.materials.new("Heron_" + name)
    m.use_nodes = True
    m.diffuse_color = (*base, 1.)
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()

    def node(node_type, x=0, y=0):
        n = nodes.new(node_type)
        n.location = (x, y)
        return n

    def feed(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.)
            else:
                socket.default_value = value
        else:
            socket.default_value = value

    def op(operation, a, b=None, clamp=False):
        n = node('ShaderNodeMath')
        n.operation = operation
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(a, b):
        return op('ADD', a, b)

    def sub(a, b):
        return op('SUBTRACT', a, b)

    def mul(a, b):
        return op('MULTIPLY', a, b)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def sat(a):
        return op('MULTIPLY', a, 1., True)

    def ramp(a, low, high):
        return sat(mul(sub(a, low), 1. / (high - low)))

    def mix(a, b, fac):
        n = node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        feed(n.inputs[0], fac)
        feed(n.inputs[1], a)
        feed(n.inputs[2], b)
        return n.outputs[0]

    def vm(operation, a, b=None):
        n = node('ShaderNodeVectorMath')
        n.operation = operation
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
            return n.outputs['Value']
        return n.outputs['Vector']

    def combine(a, b, c):
        n = node('ShaderNodeCombineXYZ')
        for i, v in enumerate((a, b, c)):
            feed(n.inputs[i], v)
        return n.outputs[0]

    def attribute(name, output):
        n = node('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs[output]

    def noise(coord, scale, detail=3., rough=.63, distortion=0.):
        n = node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        feed(n.inputs['Vector'], coord)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    tc = node('ShaderNodeTexCoord', -1500, 0)
    p = tc.outputs['Object']
    split = node('ShaderNodeSeparateXYZ')
    feed(split.inputs[0], p)
    px, py, pz = split.outputs[0], split.outputs[1], split.outputs[2]

    broad = noise(p, 2.75, 4., .68, .17)
    medium = noise(p, 13.8, 4., .68, .12)
    grain = noise(p, 67., 3., .69)
    fine = noise(p, 345., 2., .62)
    streak_coord = vm('MULTIPLY', p, (43., 43., 3.1))
    runs = noise(streak_coord, 1., 4., .66, .32)
    salt_coord = vm('MULTIPLY', p, (16., 16., 8.))
    salt = noise(salt_coord, 1., 4., .72, .23)

    lc = attribute("fabrication_local", 'Vector')
    ext = attribute("fabrication_extent", 'Vector')
    dist = vm('SUBTRACT', ext, vm('ABSOLUTE', lc))
    ds = node('ShaderNodeSeparateXYZ')
    feed(ds.inputs[0], dist)
    a, b, c = ds.outputs[0], ds.outputs[1], ds.outputs[2]

    # Median of three face distances gives distance from a box edge.
    edge_dist = maximum(minimum(a, b), minimum(maximum(a, b), c))
    edge_dist = maximum(edge_dist, 0.)
    edge_w = add(.0022, mul(.018, mul(medium, grain)))
    edge = sub(1., ramp(op('DIVIDE', edge_dist, edge_w), .08, 1.48))
    edge = sat(edge)

    low_grime = sub(1., ramp(pz, .018, .30))
    dirt = sat(add(mul(low_grime, .52),
                   mul(ramp(add(mul(broad, .6), mul(medium, .4)),
                            .50, .80), .43)))

    # Narrow, gravity-directed oxide trails under selected fasteners.
    drip = 0.
    if stains:
        broken = add(mul(sub(runs, .5), .017),
                     mul(sub(grain, .5), .0035))
        for sx, sy, sz, length in stains:
            dz = sub(sz, pz)
            v = mul(ramp(dz, -.004, .012),
                    sub(1., ramp(dz, length * .34, length)))
            dx = add(sub(px, sx), broken)
            dy = add(sub(py, sy), mul(broken, .48))
            rr = add(mul(dx, dx), mul(dy, dy))
            mask = sub(1., ramp(rr, .000015, .00037))
            drip = maximum(drip, mul(mask, v))
        drip = mul(drip, add(.35, mul(runs, .65)))

    dark = tuple(v * .63 for v in base)
    light = tuple(min(1., v * 1.24 + .009) for v in base)
    coloration = sat(add(mul(broad, .63), mul(medium, .37)))
    color = mix(dark, light, coloration)
    metal = metallic
    rough = add(roughness, mul(sub(grain, .5), .16))
    height = add(mul(grain, .40), mul(fine, .60))
    bump_distance = .00035
    bump_strength = .34

    if kind == 'paint':
        patch = ramp(add(mul(broad, .74), mul(medium, .26)),
                     .535, .575)
        patch_color = tuple(min(1., v * 1.12 + .009) for v in base)
        color = mix(color, patch_color, mul(patch, .54))

        fracture = add(mul(grain, .50),
                       add(mul(medium, .31), mul(fine, .19)))
        chips = ramp(add(fracture, mul(edge, .34)), .679, .741)
        chips = maximum(chips, mul(edge, ramp(medium, .43, .66)))
        paint_loss = ramp(add(fracture, mul(edge, .30)), .625, .70)

        primer = (.145, .061, .035)
        color = mix(color, primer, mul(paint_loss, .72))
        color = mix(color, exposed, chips)

        corrosion = mul(chips, ramp(add(mul(runs, .35),
                                        mul(medium, .65)), .40, .63))
        corrosion = maximum(corrosion, mul(drip, .91))
        rust_col = mix((.054, .021, .011), (.285, .081, .022),
                       ramp(grain, .30, .72))
        color = mix(color, rust_col, corrosion)
        metal = mul(mul(chips, .87), sub(1., corrosion))
        rough = add(rough, mul(corrosion, .24))
        rough = sub(rough, mul(mul(chips, sub(1., corrosion)), .18))

        chalk = mul(ramp(add(mul(salt, .60), mul(grain, .40)),
                         .588, .72), .32)
        color = mix(color, (.48, .52, .48), chalk)
        color = mix(color, (.021, .029, .023), mul(dirt, .61))
        color = mix(color, (.041, .033, .025),
                    mul(ramp(runs, .59, .78), .15))
        height = add(height, mul(sub(1., paint_loss), .29))
        height = add(height, mul(corrosion, .53))
        bump_distance = .00063
        bump_strength = .39

    elif kind in {'roller', 'steel', 'bolt'}:
        if kind == 'roller':
            axial = attribute("turning_axis_m", 'Fac')
            # Score lines circle the turned part and wander slightly.
            scorevec = combine(
                add(mul(axial, 266.), mul(medium, .29)),
                add(mul(px, 3.), mul(pz, 2.3)),
                add(mul(py, 3.7), mul(pz, 1.7))
            )
            score = noise(scorevec, 1., 2., .56)
            hair = ramp(score, .559, .71)
            burnish = ramp(add(mul(broad, .48),
                               mul(medium, .52)), .34, .66)
            color = mix(color, (.55, .57, .55), mul(burnish, .39))
            color = mix(color, (.126, .139, .135), mul(hair, .39))
            rough = add(rough, mul(hair, .24))
            rough = sub(rough, mul(burnish, .063))
            rough = add(rough, mul(edge, .072))
            height = add(mul(height, .44), mul(score, .56))
            bump_distance = .000135
            bump_strength = .27
        else:
            brushed = noise(vm('MULTIPLY', p, (8., 133., 57.)),
                            1., 3., .58)
            color = mix(color, exposed, mul(edge, .39))
            rough = add(rough, mul(sub(brushed, .5), .13))
            height = add(mul(height, .57), mul(brushed, .43))
            bump_distance = .00018

        tea = mul(ramp(add(mul(grain, .41), mul(medium, .59)),
                       .592, .725), add(.13, mul(edge, .36)))
        if kind == 'bolt':
            tea = mul(tea, 1.65)
        color = mix(color, (.142, .056, .024), tea)
        color = mix(color, (.026, .031, .029), mul(dirt, .31))
        metal = mul(metallic, sub(1., mul(tea, .63)))
        rough = add(rough, mul(tea, .26))

    elif kind == 'rubber':
        scuffvec = vm('MULTIPLY', p, (62., 6., 39.))
        scuff = noise(scuffvec, 1., 3., .71, .18)
        rub = ramp(add(mul(scuff, .55), mul(medium, .45)), .49, .70)
        color = mix(color, (.092, .095, .081),
                    mul(add(mul(rub, .65), mul(edge, .35)), .72))
        color = mix(color, (.008, .012, .012), mul(dirt, .59))
        rough = sub(rough, mul(rub, .21))
        height = add(mul(height, .54), mul(scuff, .46))
        bump_distance = .00049
        bump_strength = .38

    elif kind == 'grease':
        oil = ramp(add(mul(grain, .37), mul(medium, .63)), .34, .68)
        color = mix((.006, .009, .008), (.041, .032, .018), oil)
        rough = add(.115, mul(oil, .18))
        height = add(mul(medium, .62), mul(fine, .38))
        bump_distance = .00024
        bump_strength = .26

    bump = node('ShaderNodeBump', 620, -260)
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    feed(bump.inputs['Height'], height)

    bsdf = node('ShaderNodeBsdfPrincipled', 890, 50)
    feed(bsdf.inputs['Base Color'], color)
    feed(bsdf.inputs['Metallic'], metal)
    feed(bsdf.inputs['Roughness'], sat(rough))
    feed(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node('ShaderNodeOutputMaterial', 1190, 50)
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    # Arrange generated nodes into readable dependency columns.
    depth_cache = {}

    def depth(n):
        key = n.as_pointer()
        if key not in depth_cache:
            dependencies = [l.from_node for s in n.inputs for l in s.links]
            depth_cache[key] = 1 + max(
                (depth(k) for k in dependencies), default=-1
            )
        return depth_cache[key]

    rows = {}
    for n in nodes:
        d = depth(n)
        row = rows.get(d, 0)
        n.location = (d * 205., -row * 245.)
        rows[d] = row + 1

    mat_index[name] = len(materials)
    materials.append(m)
    return len(materials) - 1


FRAME = material(
    "DeckGreen", (.064, .128, .119), .0, .47, 'paint',
    stains=[
        (1.18, -.031, .822, .22),
        (2.98, -.031, .822, .18),
        (1.22, -1.267, 1.105, .33),
        (2.94, -1.267, 1.105, .26),
        (1.22, -1.267, .543, .13),
        (2.94, -1.267, .543, .16),
        (3.02, -2.175, 1.074, .46),
        (.82, -4.35, 1.848, .29)
    ]
)
BLUE = material(
    "DeepMarineBlue", (.024, .057, .088), .0, .49, 'paint',
    stains=[
        (1.156, -3.938, .723, .32),
        (1.724, -3.938, .723, .41),
        (1.156, -3.938, .202, .14),
        (1.724, -3.938, .202, .14),
        (1.08, -3.944, .93, .21),
        (1.80, -3.944, .93, .17)
    ]
)
CAST = material(
    "BearingCastings", (.046, .081, .077), .0, .43, 'paint',
    exposed=(.225, .24, .225)
)
BUFF = material(
    "OldBuffEnamel", (.285, .182, .086), .0, .48, 'paint'
)
INOX = material(
    "BrushedStainless", (.30, .344, .342), .89, .305, 'steel',
    exposed=(.53, .55, .53)
)
BRIGHT = material(
    "ScoredRollerSteel", (.375, .414, .416), .94, .235, 'roller'
)
DARKSTEEL = material(
    "ManganeseSteel", (.107, .128, .126), .78, .36, 'steel',
    exposed=(.275, .30, .281)
)
RUBBER = material(
    "WetBlackRubber", (.019, .026, .025), .0, .525, 'rubber'
)
OIL = material(
    "BearingGrease", (.015, .017, .012), .12, .19, 'grease'
)
FASTENER = material(
    "GalvanizedFasteners", (.274, .284, .255), .79, .34, 'bolt'
)

# ---------------------------------------------------------------------------
# Closed-solid mesh builder
#
# Each cross-section is counterclockwise in a right-handed local basis.
# F extrudes toward the bow, along negative Y.
# Geometry is accumulated directly into one mesh without joining operators.
# ---------------------------------------------------------------------------

verts = []
faces = []
face_mats = []
face_detail = []
loop_normals = []
local_data = []
extent_data = []
axial_data = []

jobs = []
triangle_count = 0

def basis(axis, u, v, t):
    if axis == 'X':
        return (t, u, v)
    if axis == 'F':
        return (u, -t, v)
    if axis == 'Y':
        return (v, t, u)
    return (u, v, t)

def unbasis(axis, p):
    x, y, z = p
    if axis == 'X':
        return (y, z, x)
    if axis == 'F':
        return (x, z, -y)
    if axis == 'Y':
        return (z, x, y)
    return (x, y, z)

def add_vertex(p, local, extent, axial=0.):
    i = len(verts)
    verts.append(tuple(p))
    local_data.append(tuple(local))
    extent_data.append(tuple(extent))
    axial_data.append(float(axial))
    return i

def face(indices, mat, detail, normals=None):
    global triangle_count
    faces.append(tuple(indices))
    face_mats.append(mat)

    a = Vector(verts[indices[0]])
    b = Vector(verts[indices[1]])
    c = Vector(verts[indices[2]])
    n = (b - a).cross(c - a).normalized()
    d = detail
    if n.z < -.73:
        d = min(d, .25)
    elif n.y > .87:
        d = min(d, .50)
    face_detail.append(float(d))

    if normals is None:
        loop_normals.extend([tuple(n)] * len(indices))
    else:
        loop_normals.extend(normals)
    triangle_count += len(indices) - 2

def schedule(builder, options):
    # Options are (cost, priority for this refinement, parameters).
    # The base configuration always contains every requested solid.
    jobs.append({
        "builder": builder,
        "options": options,
        "level": 0
    })

def rounded_outline(w, h, radius, steps):
    a, b = w * .5, h * .5
    if steps == 0 or radius <= 1e-7:
        return [
            (-a, -b, 0., 0.),
            ( a, -b, 0., 0.),
            ( a,  b, 0., 0.),
            (-a,  b, 0., 0.)
        ]
    r = min(radius, a * .995, b * .995)
    corners = [
        (a-r, -b+r, -PI/2),
        (a-r, b-r, 0.),
        (-a+r, b-r, PI/2),
        (-a+r, -b+r, PI)
    ]
    result = []
    for cx, cy, start in corners:
        for j in range(steps + 1):
            angle = start + j * PI / (2. * steps)
            nx, ny = math.cos(angle), math.sin(angle)
            result.append((cx + r*nx, cy + r*ny, nx, ny))
    return result

def panel(center, size, mat, axis='Z', radius=.005,
          detail=1., importance=1., bevel=.0018):
    cu, cv, ct = unbasis(axis, center)
    du, dv, dt = (abs(x) for x in unbasis(axis, size))
    radius = min(radius, du * .475, dv * .475)
    bevel = min(bevel, dt * .24, radius * .64)

    def build(params):
        steps, beveled = params
        edge_bevel = bevel if beveled else 0.
        layers = [
            (-dt/2, edge_bevel),
            (-dt/2 + edge_bevel, 0.),
            (dt/2 - edge_bevel, 0.),
            (dt/2, edge_bevel)
        ] if beveled else [(-dt/2, 0.), (dt/2, 0.)]

        rings = []
        normals = []
        for t, inset in layers:
            outline = rounded_outline(
                du - inset*2, dv - inset*2,
                max(.000001, radius - inset), steps
            )
            ring = []
            rn = []
            for u, v, nx, ny in outline:
                ring.append(add_vertex(
                    basis(axis, cu+u, cv+v, ct+t),
                    (u, v, t), (du/2, dv/2, dt/2), ct+t
                ))
                rn.append(basis(axis, nx, ny, 0.))
            rings.append(ring)
            normals.append(rn)

        face(rings[0][::-1], mat, detail)
        face(rings[-1], mat, detail)
        count = len(rings[0])

        for k in range(len(rings)-1):
            for i in range(count):
                j = (i+1) % count
                ids = [rings[k][i], rings[k][j],
                       rings[k+1][j], rings[k+1][i]]
                ns = None
                if steps:
                    n0 = normals[k][i]
                    n1 = normals[k][j]
                    n2 = normals[k+1][j]
                    n3 = normals[k+1][i]
                    if beveled and k == 0:
                        n0 = n1 = basis(axis, 0., 0., -1.)
                    if beveled and k == len(rings)-2:
                        n2 = n3 = basis(axis, 0., 0., 1.)
                    ns = [n0, n1, n2, n3]
                face(ids, mat, detail, ns)

    options = [(12, 0., (0, False))]
    if radius > .00025 and importance > 0.:
        options.append((28, importance * 1.30, (1, False)))
        options.append((44, importance * .77, (2, False)))
        if bevel > .00018:
            options.append((92, importance * .47, (2, True)))
            options.append((124, importance * .23, (3, True)))
        else:
            options.append((60, importance * .34, (3, False)))
    schedule(build, options)

def plate(axis, coordinate, thickness, polygon, mat, detail=1.):
    # The polygon coordinates are absolute in the local cross-section.
    shape = list(polygon)
    area = sum(
        shape[i][0] * shape[(i+1) % len(shape)][1] -
        shape[(i+1) % len(shape)][0] * shape[i][1]
        for i in range(len(shape))
    )
    if area < 0.:
        shape.reverse()

    us = [p[0] for p in shape]
    vs = [p[1] for p in shape]
    cu = (min(us) + max(us)) / 2.
    cv = (min(vs) + max(vs)) / 2.
    hu = (max(us) - min(us)) / 2.
    hv = (max(vs) - min(vs)) / 2.

    def build(params):
        rings = []
        for t in (-thickness/2, thickness/2):
            ring = []
            for u, v in shape:
                ring.append(add_vertex(
                    basis(axis, u, v, coordinate+t),
                    (u-cu, v-cv, t), (hu, hv, thickness/2),
                    coordinate+t
                ))
            rings.append(ring)
        face(rings[0][::-1], mat, detail)
        face(rings[1], mat, detail)
        for i in range(len(shape)):
            j = (i+1) % len(shape)
            face([rings[0][i], rings[0][j],
                  rings[1][j], rings[1][i]], mat, detail)

    schedule(build, [(len(shape)*4-4, 0., None)])

def turned(center, axis, profile, detail=1., segments=18,
           importance=1., phase=0., smooth=True, cap_mats=None,
           max_segments=None):
    # Each triple is axial displacement, radius, outgoing band material.
    # Radial steps are genuine shoulders with flat axial normals.
    cu, cv, ct = unbasis(axis, center)
    profile = tuple(profile)
    span = profile[-1][0] - profile[0][0]
    middle = (profile[-1][0] + profile[0][0]) * .5
    largest = max(p[1] for p in profile)

    def build(n):
        directions = [
            (math.cos(phase + TAU*i/n), math.sin(phase + TAU*i/n))
            for i in range(n)
        ]
        rings = []
        for t, r, mat in profile:
            ring = []
            for nx, ny in directions:
                u, v = nx*r, ny*r
                ring.append(add_vertex(
                    basis(axis, cu+u, cv+v, ct+t),
                    (u, v, t-middle),
                    (largest+1., 0., span*.5),
                    ct+t
                ))
            rings.append(ring)

        c0, c1 = cap_mats if cap_mats else (
            profile[0][2], profile[-1][2]
        )
        face(rings[0][::-1], c0, detail)
        face(rings[-1], c1, detail)

        for k in range(len(profile)-1):
            t0, r0, mat = profile[k]
            t1, r1, unused = profile[k+1]
            dz, dr = t1-t0, r1-r0
            den = math.sqrt(dz*dz + dr*dr)
            if den < 1e-10:
                raise ValueError("Duplicate lathe section")
            for i in range(n):
                j = (i+1) % n
                ns = None
                if smooth and abs(dz) > 1e-9:
                    xi, yi = directions[i]
                    xj, yj = directions[j]
                    ni = basis(axis, xi*dz/den, yi*dz/den, -dr/den)
                    nj = basis(axis, xj*dz/den, yj*dz/den, -dr/den)
                    ns = [ni, nj, nj, ni]
                face([rings[k][i], rings[k][j],
                      rings[k+1][j], rings[k+1][i]], mat, detail, ns)

    def cost(n):
        return 2 * len(profile) * n - 4

    options = [(cost(segments), 0., segments)]
    maximum_n = max_segments if max_segments is not None else segments + 12
    if smooth and importance > 0.:
        n = segments + 2
        step = 0
        while n <= maximum_n:
            options.append((cost(n),
                            importance * (1.12 / (1. + step*.42)), n))
            n += 2
            step += 1
    schedule(build, options)

def cylinder(center, axis, radius, length, mat,
             detail=1., segments=12, importance=.55):
    turned(center, axis, [
        (-length/2, radius, mat),
        ( length/2, radius, mat)
    ], detail, segments, importance, max_segments=segments+8)

def bolt(center, axis='Z', r=.013, h=.012, mat=FASTENER, detail=1.):
    phase = rng.uniform(0., PI/3.)
    turned(center, axis, [
        (-h*.60, r, mat),
        ( h*.50, r, mat)
    ], detail, segments=6, importance=0., phase=phase, smooth=False)

def gusset_x(x, thickness, points, mat=FRAME, detail=.5):
    plate('X', x, thickness, points, mat, detail)

def gusset_front(y, thickness, points, mat=FRAME, detail=.5):
    plate('F', -y, thickness, points, mat, detail)

# ---------------------------------------------------------------------------
# Landing-box interface and removable guide steelwork.
# The central aperture is left open for the retained landing box.
# ---------------------------------------------------------------------------

bed_size, bed_positions = survey["landing_clearance"]
bx, by, bz = bed_positions[0]
bw, bl, bh = bed_size
xl, xr = bx-bw/2, bx+bw/2
yf, ya = by-bl/2, by+bl/2
bed_top = bz+bh/2

for s, x in [(-1., xl), (1., xr)]:
    # Outboard angle webs and stainless upper rub surfaces.
    panel((x+s*.008, by, .317), (.018, bl+.014, .137),
          FRAME, 'X', .009, .5, .8)
    panel((x-s*.024, by, bed_top+.006), (.083, bl+.018, .018),
          INOX, 'Z', .010, 1., 1.45)
    panel((x-s*.044, by, bed_top+.016), (.033, bl-.052, .012),
          RUBBER, 'Z', .010, 1., .65)

    for end, y in [(-1., yf), (1., ya)]:
        panel((x+s*.009, y-end*.042, .171),
              (.021, .083, .342), FRAME, 'X', .006, .5, .45)
        panel((x-s*.030, y+end*.008, .171),
              (.083, .018, .342), FRAME, 'F', .005, .5, .40)
        panel((x-s*.025, y-end*.029, .011),
              (.096, .095, .022), DARKSTEEL, 'Z', .008, .25, .45)
        bolt((x-s*.026, y-end*.064, .397), 'Z', .012, .010)

    for y in (yf+.215, ya-.215):
        bolt((x+s*.022, y, .326), 'X', .012, .012,
             FASTENER, .5)

for end, y in [(-1., yf), (1., ya)]:
    panel((bx, y+end*.008, .322),
          (bw-.005, .018, .125), FRAME, 'F', .008, .5, .92)
    panel((bx, y-end*.022, bed_top+.005),
          (bw-.096, .070, .016), INOX, 'Z', .008, 1., 1.20)
    for x in (xl+.105, bx-.254, bx+.254, xr-.105):
        bolt((x, y+end*.020, .324), 'F', .0125, .011,
             FASTENER, .5)

# ---------------------------------------------------------------------------
# Opposed cheek guides. Folded channel uprights, fitted rubber liners,
# stainless rolled crowns, and tapered load-transfer brackets.
# ---------------------------------------------------------------------------

cheek_size, cheek_positions = survey["guide_cheeks"]
cw, cl, ch = cheek_size

for x, y, z in cheek_positions:
    s = 1. if x > bx else -1.
    outside = x+s*cw/2
    inside = x-s*cw/2
    z0, z1 = z-ch/2, z+ch/2
    h0 = bed_top-.004

    panel((outside-s*.011, y, (z0+z1-.025)/2),
          (.025, cl-.012, z1-.025-z0), FRAME,
          'X', .020, 1., 1.75)

    panel((x+s*.001, y, (h0+z1-.027)/2),
          (.078, cl-.056, z1-.027-h0),
          CAST, 'X', .018, .5, 1.12)

    for end in (-1., 1.):
        ey = y+end*(cl/2-.014)
        panel((x, ey, (h0+z1-.014)/2),
              (cw-.005, .026, z1-.014-h0),
              FRAME, 'F', .008, 1., 1.12)
        panel((inside+s*.003, ey-end*.011, (h0+z1-.038)/2),
              (.023, .046, z1-.038-h0),
              INOX, 'X', .009, 1., 1.05)

    panel((inside+s*.007, y, (h0+z1-.045)/2),
          (.025, cl-.080, z1-.045-h0),
          RUBBER, 'X', .018, 1., 1.85)

    panel((x, y, z1-.016), (cw+.012, cl+.009, .032),
          INOX, 'Z', .024, 1., 2.35, .004)

    panel((x, y, h0+.022), (cw+.015, cl+.014, .055),
          FRAME, 'Z', .012, .5, .90)

    for end in (-1., 1.):
        yy = y+end*.142
        gusset_front(yy, .018, [
            (outside-s*.009, .401),
            (inside+s*.002, .401),
            (outside-s*.009, .570)
        ], FRAME, .5)

    for yy in (y-.137, y+.137):
        for zz in (.517, 1.088):
            bolt((outside+s*.006, yy, zz), 'X', .0155, .014)
    for zz in (.543, 1.105):
        bolt((x, y-cl/2-.004, zz), 'F', .014, .012)

# ---------------------------------------------------------------------------
# Stern roller. Continuous axle, three independently worn working barrels,
# four cast saddles, keeper pins and a triangulated cantilever carrier.
# ---------------------------------------------------------------------------

roller_size, roller_pos = survey["stern_roller"]
rx, ry, rz = roller_pos[0]
roller_length = roller_size[0]
roller_radius = roller_size[1]/2
pin_size, pin_positions = survey["roller_pins"]
pin_positions = sorted(pin_positions, key=lambda p: p[0])
pin_x = [p[0] for p in pin_positions]

panel((rx, -.007, .813), (roller_length-.004, .120, .069),
      FRAME, 'F', .012, .5, 1.42)
panel((rx, -.054, .784), (roller_length-.018, .034, .028),
      DARKSTEEL, 'F', .006, .3, .45)

for x in (pin_x[0], pin_x[-1]):
    # The welded knees terminate at the aft edge of the retained bed.
    gusset_x(x, .036, [
        (ya-.010, .279),
        (ya+.023, .279),
        (.039, .778),
        (.031, .826),
        (ya-.010, .826)
    ], FRAME, .5)
    panel((x, ya+.006, .550),
          (.079, .027, .540), FRAME, 'F', .009, .5, .85)
    panel((x, (ya+.044)/2, .804),
          (.082, .044-ya, .048), FRAME, 'Z', .009, .5, .92)
    for zz in (.442, .709):
        bolt((x, ya-.011, zz), 'F', .015, .014, FASTENER, .5)

for x in pin_x[1:-1]:
    gusset_x(x, .022, [
        (ya-.006, .345),
        (ya+.018, .345),
        (.018, .785),
        (-.045, .802),
        (ya-.006, .490)
    ], FRAME, .5)

cylinder((rx, ry, rz), 'X', .0455, roller_length+.010,
         DARKSTEEL, .5, 14, .55)

for i in range(len(pin_x)-1):
    left = pin_x[i]+.036
    right = pin_x[i+1]-.036
    length = right-left
    a = length/2
    center = ((left+right)/2, ry, rz)
    turned(center, 'X', [
        (-a,       .060, OIL),
        (-a+.006,  .076, DARKSTEEL),
        (-a+.012,  .092, INOX),
        (-a+.020,  .099, BRIGHT),
        ( a-.020,  .099, BRIGHT),
        ( a-.012,  .092, INOX),
        ( a-.006,  .076, DARKSTEEL),
        ( a,       .060, OIL)
    ], 1., 20, 2.80, max_segments=36)

for i, (x, y, z) in enumerate(pin_positions):
    p0 = z-pin_size[2]/2
    p1 = z+pin_size[2]/2

    # Octagonal bearing casting with a flat bolting foot.
    saddle_outline = [
        (-.078, .870), (-.078, .999),
        (-.049, 1.037), (.049, 1.037),
        (.078, .999), (.078, .870),
        (.062, .844), (-.062, .844)
    ]
    plate('X', x, .065, saddle_outline, CAST, 1.)
    panel((x, -.002, .850), (.079, .174, .032),
          CAST, 'Z', .009, .5, .82)

    # Captive vertical divider pin passing through the bearing casting.
    turned((x, y, 0.), 'Z', [
        (p0,       .028, DARKSTEEL),
        (.853,     .037, CAST),
        (1.022,    .037, OIL),
        (1.050,    .039, DARKSTEEL),
        (1.063,    .034, BRIGHT),
        (p1-.022,  .034, BRIGHT),
        (p1-.009,  .0375, INOX),
        (p1,       .029, INOX)
    ], 1., 12, 1.46, max_segments=22)

    for side in (-1., 1.):
        if (i == 0 and side < 0.) or (i == 3 and side > 0.):
            cylinder((x+side*.035, y, rz), 'X', .058, .013,
                     DARKSTEEL, .5, 12, .4)
            bolt((x+side*.045, y, rz), 'X', .025, .014)

    bolt((x, -.082, .932), 'F', .014, .012)
    bolt((x, -.052, .867), 'Z', .012, .011)

# ---------------------------------------------------------------------------
# Vertical fairleads. Overhanging folded channels are bracketed back to the
# cheek and the aft frame so the deck beneath the rollers remains clear.
# ---------------------------------------------------------------------------

for idx, (size, pos) in enumerate(survey["vertical_guides"]):
    x, y, z = pos
    w, d, h = size
    r = (w+d)*.25
    bottom, top = z-h/2, z+h/2
    support_x = 2.973
    length = x-support_x+.064
    mid_x = (support_x+x+.028)/2
    arm_z = bottom+.014

    if idx == 0:
        panel((2.975, y+.038, .563),
              (.078, .101, .369), FRAME, 'X', .011, .5, .85)
        gusset_x(2.986, .024, [
            (y-.044, bottom+.020),
            (y+.109, bottom+.020),
            (y+.109, .405),
            (y+.061, .405)
        ], FRAME, .5)
    else:
        panel((2.975, y, .608),
              (.072, .117, .448), FRAME, 'X', .011, .5, .95)
        gusset_front(y, .023, [
            (2.944, bottom+.022),
            (x+.001, bottom+.022),
            (x-.086, bottom-.036),
            (2.971, bottom-.217),
            (2.944, bottom-.217)
        ], FRAME, .5)

    panel((mid_x, y, arm_z),
          (length, .121, .043), FRAME, 'Z', .015, .5, 1.05)
    for side in (-1., 1.):
        panel((mid_x, y+side*.050, arm_z-.021),
              (length-.016, .017, .066),
              FRAME, 'F', .007, .5, .58)

    # Axial bearing, seal, gently relieved barrel and upper spindle nut.
    turned((x, y, 0.), 'Z', [
        (bottom-.008, r*.58, CAST),
        (bottom+.015, r*.72, CAST),
        (bottom+.036, r*.72, OIL),
        (bottom+.045, r*.84, DARKSTEEL),
        (bottom+.056, r*.98, INOX),
        (bottom+.073, r, BRIGHT),
        (bottom+.111, r*.976, BRIGHT),
        (top-.104, r*.976, BRIGHT),
        (top-.071, r, BRIGHT),
        (top-.049, r*.97, INOX),
        (top-.039, r*.83, OIL),
        (top-.032, r*.69, CAST),
        (top-.012, r*.69, INOX),
        (top-.004, r*.60, INOX)
    ], 1., 18, 2.15, max_segments=32)

    bolt((x, y, top+.004), 'Z', .033, .020, FASTENER)
    for yy in (y-.038, y+.038):
        bolt((support_x, yy, bottom+.043), 'Z',
             .0135, .012, FASTENER, .5)

# ---------------------------------------------------------------------------
# Five closely spaced line-separating sheaves, on a common transverse axle.
# ---------------------------------------------------------------------------

comb_size, comb_centers = survey["comb"]
cx, cy, cz = comb_centers[0]
comb_r = comb_size[0]/2
comb_t = comb_size[1]
front_y = min(p[1] for p in comb_centers)-.043
aft_y = max(p[1] for p in comb_centers)+.043

panel((2.980, -.276, .824), (.077, .513, .061),
      FRAME, 'Z', .012, .5, .91)

for yy in (front_y, aft_y):
    gusset_front(yy, .024, [
        (2.944, .798),
        (3.020, .798),
        (3.219, .974),
        (3.229, 1.035),
        (3.203, 1.069),
        (3.155, 1.069),
        (2.944, .907)
    ], CAST, .75)
    bolt((2.982, yy-.016, .860), 'F', .014, .012)
    cylinder((cx, yy, cz), 'F', .048, .035,
             DARKSTEEL, 1., 12, .62)

cylinder((cx, (front_y+aft_y)/2, cz), 'F',
         .037, aft_y-front_y+.068, DARKSTEEL, .5, 14, .67)

for j, (x, y, z) in enumerate(comb_centers):
    turned((x, y, z), 'F', [
        (-comb_t/2,      comb_r-.008, INOX),
        (-comb_t/2+.005, comb_r, BRIGHT),
        ( comb_t/2-.005, comb_r, INOX),
        ( comb_t/2,      comb_r-.008, INOX)
    ], 1., 20, 2.02, phase=.035*j, max_segments=32)
    cylinder((x, y, z), 'F', .057, .034,
             DARKSTEEL, .5, 12, .45)

for yy in (front_y-.028, aft_y+.028):
    bolt((cx, yy, cz), 'F', .027, .017)

# ---------------------------------------------------------------------------
# Fixed vertical warping head and its deck mounting.
# ---------------------------------------------------------------------------

head_size, head_positions = survey["warping_head"]
hx, hy, hz = head_positions[0]
head_radius = (head_size[0]+head_size[1])*.25
head_bottom = hz-head_size[2]/2
flange_size, flange_positions = survey["head_flanges"]
flange_radius = (flange_size[0]+flange_size[1])*.25
flange_h = flange_size[2]

turned((hx, hy, 0.), 'Z', [
    (head_bottom, .155, DARKSTEEL),
    (.022, .155, DARKSTEEL),
    (.035, .145, FRAME),
    (.067, .145, FRAME),
    (.081, .133, FRAME),
    (.115, .130, FRAME),
    (.987, .130, FRAME),
    (1.017, .136, FRAME),
    (1.038, .143, CAST),
    (1.078, .143, CAST),
    (1.092, .122, OIL),
    (1.107, .122, DARKSTEEL),
    (1.133, .127, DARKSTEEL),
    (1.245, .127, DARKSTEEL),
    (1.265, .119, DARKSTEEL)
], 1., 20, 1.68, max_segments=32)

for i in range(6):
    angle = TAU*i/6 + .21
    bolt((hx+.141*math.cos(angle), hy+.141*math.sin(angle), .040),
         'Z', .0125, .014, FASTENER, .5)

for j, (x, y, z) in enumerate(flange_positions):
    a = flange_h/2
    # Broad radiused, dish-shaped working lips.
    turned((x, y, z), 'Z', [
        (-a,       .136, DARKSTEEL),
        (-a+.008,  .168, INOX),
        (-a+.017,  flange_radius-.008, BRIGHT),
        (-a+.028,  flange_radius, BRIGHT),
        ( a-.026,  flange_radius, BRIGHT),
        ( a-.014,  flange_radius-.009, INOX),
        ( a-.006,  .163, INOX),
        ( a,       .136, DARKSTEEL)
    ], 1., 22, 2.08, max_segments=36)

# Central crown and retaining nut remain inside the measured crown envelope.
cylinder((hx, hy, 1.334), 'Z', .079, .022, DARKSTEEL,
         1., 16, .67)
bolt((hx, hy, 1.349), 'Z', .042, .018)

# ---------------------------------------------------------------------------
# Forward net feed table. Recessed sheet enclosure inside corner angles,
# service cover, rubber chute, stainless bed and rolled side returns.
# ---------------------------------------------------------------------------

table_size, table_positions = survey["feed_table"]
tx, ty, tz = table_positions[0]
tw, tl, th = table_size
tx0, tx1 = tx-tw/2, tx+tw/2
ty0, ty1 = ty-tl/2, ty+tl/2
table_bottom = tz-th/2
table_top = tz+th/2

# Inner welded cabinet keeps all sides and the underside closed.
panel((tx, ty, .432),
      (tw-.034, tl-.034, .795), BLUE,
      'Z', .018, .5, 1.48)

panel((tx, ty, .028), (tw-.018, tl-.015, .049),
      DARKSTEEL, 'Z', .014, .3, .82)

for sx in (-1., 1.):
    x = tx+sx*(tw/2-.012)
    for sy in (-1., 1.):
        y = ty+sy*(tl/2-.012)

        # Folded L-section corner posts.
        panel((x, y-sy*.022, .425), (.023, .068, .814),
              FRAME, 'X', .004, .5, .41)
        panel((x-sx*.022, y, .425), (.068, .023, .814),
              FRAME, 'F', .004, .5, .41)
        panel((x-sx*.012, y-sy*.012, .012),
              (.069, .069, .024), DARKSTEEL,
              'Z', .007, .25, .44)

    # Side stiffeners terminate underneath the upper working deck.
    for z in (.117, .779):
        panel((x, ty, z), (.024, tl-.087, .042),
              FRAME, 'X', .006, .5, .46)

# Flush maintenance door and dark compression gasket.
panel((tx, ty0+.006, .447), (.593, .019, .643),
      RUBBER, 'F', .020, .5, 1.08)
panel((tx, ty0-.003, .447), (.570, .018, .621),
      BLUE, 'F', .017, 1., 1.66)

# Return-formed top and bottom front rails.
for z in (.085, .797):
    panel((tx, ty0+.004, z),
          (tw-.030, .029, .052), FRAME, 'F', .007, .5, .78)

for sy in (-1., 1.):
    y = ty+sy*(tl/2-.012)
    for x in (tx0+.077, tx1-.077):
        for z in (.202, .723):
            bolt((x, y+sy*.018, z), 'F', .012, .012,
                 FASTENER, .5)

# Two short vertical hinge barrels on the service cover.
for z in (.279, .617):
    panel((tx-.266, ty0-.008, z),
          (.074, .016, .045), CAST, 'F', .006, 1., .61)
    cylinder((tx-.289, ty0-.014, z), 'Z', .014, .085,
             INOX, 1., 10, .52)
    bolt((tx-.248, ty0-.018, z), 'F', .009, .008)

# A pair of compact fixed clamping dogs at the opposite edge.
for z in (.288, .608):
    panel((tx+.260, ty0-.010, z), (.061, .018, .029),
          DARKSTEEL, 'F', .006, 1., .63)
    bolt((tx+.274, ty0-.021, z), 'F', .012, .010)

skin_size, skin_positions = survey["table_skin"]
skin_x, skin_y, skin_z = skin_positions[0]

panel((tx, ty, .830), (.718, .782, .043),
      FRAME, 'Z', .012, .5, 1.15)
panel((skin_x, skin_y, skin_z), skin_size,
      INOX, 'Z', .009, 1., 1.85)

# Replaceable rubber lining and polished landing strips.
panel((tx, ty, .859), (.586, .699, .013),
      RUBBER, 'Z', .012, 1., 1.64)

for side in (-1., 1.):
    panel((tx+side*.307, ty, .860),
          (.050, .740, .018), BRIGHT,
          'Z', .009, 1., 1.08)
    panel((tx, ty+side*.359, .861),
          (.575, .042, .017), INOX,
          'Z', .008, 1., 1.03)

return_size, return_positions = survey["table_returns"]
for x, y, z in return_positions:
    s = 1. if x > tx else -1.
    w, length, h = return_size

    panel((x+s*.005, y, z), (.029, length-.009, h),
          FRAME, 'X', .017, 1., 1.55)
    panel((x-s*.013, y, z+.002),
          (.015, length-.037, h-.026),
          RUBBER, 'X', .012, 1., 1.16)
    panel((x, y, z+h/2-.006),
          (.047, length+.002, .022),
          INOX, 'Z', .010, 1., 1.67)

    for end in (-1., 1.):
        panel((x, y+end*(length/2-.009), z),
              (.045, .023, h-.006),
              INOX, 'F', .007, 1., .76)
        bolt((x+s*.023, y+end*.312, z+.012),
             'X', .0115, .010)
        bolt((x, y+end*(length/2+.003), z+.004),
             'F', .0105, .009)

# ---------------------------------------------------------------------------
# Fixed post and protected blank junction head.
# No switches, lettering, faces or indicators are modeled.
# ---------------------------------------------------------------------------

post_size, post_positions = survey["fixed_post"]
px, py, pz = post_positions[0]
post_r = post_size[0]/2

turned((px, py, 0.), 'Z', [
    (.000, .054, DARKSTEEL),
    (.022, .054, FRAME),
    (.032, .044, FRAME),
    (.068, .041, FRAME),
    (.085, .033, FRAME),
    (.102, post_r, FRAME),
    (1.791, post_r, FRAME),
    (1.814, .035, CAST),
    (1.847, .035, CAST),
    (1.872, .029, DARKSTEEL),
    (1.987, .029, DARKSTEEL)
], .5, 12, 1.03, max_segments=20)

for i in range(4):
    a = PI*.25+i*PI*.5
    bolt((px+.042*math.cos(a), py+.042*math.sin(a), .027),
         'Z', .0085, .009, FASTENER, .3)

head_dims, head_pos = survey["post_head"]
clamp_dims, clamp_pos = survey["post_clamp"]

for x, y, z in head_pos:
    panel((x, y, z), head_dims, BUFF, 'F', .012, 1., 1.53)
    panel((x, y-.039, z+.005), (.111, .012, .212),
          RUBBER, 'F', .009, 1., .86)
    # Plain flat inset for the game's surface decal.
    panel((x, y-.046, z+.005), (.103, .013, .202),
          BUFF, 'F', .008, 1., 1.45)
    for sx in (-1., 1.):
        for sz in (-1., 1.):
            bolt((x+sx*.041, y-.054, z+.005+sz*.086),
                 'F', .0055, .006, FASTENER, 1.)

for x, y, z in clamp_pos:
    panel((x, y+.010, z), clamp_dims,
          CAST, 'F', .006, .5, .71)
    for sx in (-1., 1.):
        bolt((x+sx*.054, y+.054, z), 'F', .009, .009,
             FASTENER, .5)

# ---------------------------------------------------------------------------
# Allocate the triangle budget to curvature and accessible rolled edges.
# Costs equal the exact tessellation count of each closed solid.
# ---------------------------------------------------------------------------

base_cost = sum(j["options"][0][0] for j in jobs)

if base_cost > LIMIT:
    raise RuntimeError(
        "Base construction exceeds triangle budget: %d" % base_cost
    )

used = base_cost

while True:
    best = None
    best_score = -1.
    for index, job in enumerate(jobs):
        level = job["level"]
        opts = job["options"]
        if level+1 >= len(opts):
            continue
        extra = opts[level+1][0] - opts[level][0]
        if extra <= 0 or used+extra > LIMIT:
            continue
        priority = opts[level+1][1]
        score = priority / (extra ** .27)
        if score > best_score:
            best_score = score
            best = (index, extra)
    if best is None:
        break
    index, extra = best
    jobs[index]["level"] += 1
    used += extra

for job in jobs:
    option = job["options"][job["level"]]
    job["builder"](option[2])

if triangle_count != used or triangle_count > LIMIT:
    raise RuntimeError(
        "Unexpected tessellation count %d, allocated %d"
        % (triangle_count, used)
    )

# ---------------------------------------------------------------------------
# Single final mesh, outward winding, split normals and baking attributes.
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for m in materials:
    mesh.materials.append(m)

for i, p in enumerate(mesh.polygons):
    p.material_index = face_mats[i]
    p.use_smooth = True

detail_attr = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attr.data.foreach_set("value", face_detail)

local_attr = mesh.attributes.new(
    name="fabrication_local", type='FLOAT_VECTOR', domain='POINT'
)
local_attr.data.foreach_set(
    "vector", [v for xyz in local_data for v in xyz]
)

extent_attr = mesh.attributes.new(
    name="fabrication_extent", type='FLOAT_VECTOR', domain='POINT'
)
extent_attr.data.foreach_set(
    "vector", [v for xyz in extent_data for v in xyz]
)

turn_attr = mesh.attributes.new(
    name="turning_axis_m", type='FLOAT', domain='POINT'
)
turn_attr.data.foreach_set("value", axial_data)

# Each solid is closed and independently wound. Explicit loop normals keep
# planar sheet surfaces flat and turned surfaces continuously rounded.
if len(mesh.loops) != len(loop_normals):
    raise RuntimeError("Corner normal count mismatch")

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Triangle budget exceeded after mesh construction")

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0., 0., 0.)
obj.rotation_euler = (0., 0., 0.)
obj.scale = (1., 1., 1.)

# No UV layers, modifiers, auxiliary objects, lights or cameras.
