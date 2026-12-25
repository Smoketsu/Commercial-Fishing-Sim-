import bpy
import bmesh
import mathutils
import math
import random

# BLUE HERON
# Port-side fixed net-handling machinery.
# All dimensions and positions are in the original ship coordinate system.
# The landing box, lever stand and upper marker assembly are supplied elsewhere.

random.seed(186069)
rng = random.Random(186069)

NAME = "HeronNetGear"
LIMIT = 12000
PI = math.pi
TAU = math.tau
Vector = mathutils.Vector

# ---------------------------------------------------------------------------
# Original installation survey
# ---------------------------------------------------------------------------

survey = {
    "bed": (
        (1.85, 1.53, .38),
        [(2.08, -1.07, .19)]
    ),
    "cheeks": (
        (.12, .40, 1.04),
        [(2.94, -1.07, .69), (1.22, -1.07, .69)]
    ),
    "roller": (
        (1.85, .20, .20),
        [(2.08, 0., .96)]
    ),
    "warping_head": (
        (.27, .28, 1.26),
        [(3.02, -2.04, .63)]
    ),
    "head_flanges": (
        (.40, .41, .10),
        [(3.02, -2.04, 1.17), (3.02, -2.04, 1.29)]
    ),
    "vertical_guides": [
        ((.25, .26, .53), (3.18, -1.29, .99)),
        ((.22, .23, .48), (3.48, -.70, 1.04))
    ],
    "marker": (
        (.06, .06, 1.98),
        [(.82, -4.32, 1.)]
    ),
    "pins": (
        (.07, .08, .59),
        [(2.98, 0., 1.08), (2.35, 0., 1.08),
         (1.81, 0., 1.08), (1.18, 0., 1.08)]
    ),
    "comb": (
        (.26, .02, .26),
        [(3.18, -.24, 1.02), (3.18, -.29, 1.02),
         (3.18, -.34, 1.02), (3.18, -.39, 1.02),
         (3.18, -.44, 1.02)]
    )
}

# ---------------------------------------------------------------------------
# Material construction
#
# All texture frequencies use object-space metres. The fabrication attributes
# describe the original plate boundaries, welded edges and turned stock.
# They remain meaningful after the disconnected solid components are joined.
# ---------------------------------------------------------------------------

materials = []

def material(name, base, metallic, roughness, kind,
             sources=(), patches=(), exposed=(.23, .245, .231)):

    mat = bpy.data.materials.new("Heron_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.)

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    depths = {}
    row_counts = {}

    def node(identifier):
        n = nodes.new(identifier)
        depths[n.as_pointer()] = 0
        return n

    def feed(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
            source = value.node.as_pointer()
            dest = socket.node.as_pointer()
            depths[dest] = max(
                depths.get(dest, 0),
                depths.get(source, 0) + 1
            )
        elif isinstance(value, (list, tuple)):
            if socket.type == 'RGBA' and len(value) == 3:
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

    def div(a, b):
        return op('DIVIDE', a, b)

    def absolute(a):
        return op('ABSOLUTE', a)

    def minimum(a, b):
        return op('MINIMUM', a, b)

    def maximum(a, b):
        return op('MAXIMUM', a, b)

    def sat(a):
        return op('MULTIPLY', a, 1., True)

    def ramp(a, low, high):
        return sat(mul(sub(a, low), 1. / (high-low)))

    def inv(a):
        return sub(1., a)

    def mix(a, b, factor):
        n = node('ShaderNodeMixRGB')
        n.blend_type = 'MIX'
        feed(n.inputs[0], factor)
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

    def combine(x, y, z):
        n = node('ShaderNodeCombineXYZ')
        feed(n.inputs[0], x)
        feed(n.inputs[1], y)
        feed(n.inputs[2], z)
        return n.outputs[0]

    def separate(value):
        n = node('ShaderNodeSeparateXYZ')
        feed(n.inputs[0], value)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def attr(name, output='Vector'):
        n = node('ShaderNodeAttribute')
        n.attribute_name = name
        return n.outputs[output]

    def noise(coord, scale, detail=3., rough=.62, distortion=0.):
        n = node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        feed(n.inputs['Vector'], coord)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    tc = node('ShaderNodeTexCoord')
    p = tc.outputs['Object']
    px, py, pz = separate(p)

    local = attr("fabrication_local")
    ext = attr("fabrication_extent")
    shop = attr("fabrication_joint")
    lu, lv, lt = separate(local)
    eu, ev, et = separate(ext)
    weld_u, weld_v, bow_amount = separate(shop)

    dist = vm('SUBTRACT', ext, vm('ABSOLUTE', local))
    du, dv, dt = separate(dist)

    # Distance from a real edge, including the sides of beveled plates.
    edge_distance = maximum(
        minimum(du, dv),
        minimum(maximum(du, dv), dt)
    )
    edge_distance = maximum(edge_distance, 0.)

    broad = noise(p, 1.72, 4., .64, .23)
    cloud = noise(p, 5.9, 4., .66, .17)
    medium = noise(p, 22.8, 4., .68, .12)
    grain = noise(p, 91., 3., .67, .09)
    fine = noise(p, 418., 2., .59)

    gravity_coord = vm('MULTIPLY', p, (62., 62., 3.8))
    gravity = noise(gravity_coord, 1., 4., .68, .24)

    salt_coord = vm('MULTIPLY', p, (19., 19., 7.3))
    salt_noise = noise(salt_coord, 1., 4., .72, .36)

    edge_width = add(.002, mul(.015, mul(medium, cloud)))
    edge = inv(ramp(div(edge_distance, edge_width), .06, 1.28))
    edge_halo = inv(ramp(edge_distance, .003, .034))

    # Welds are stored as offsets from the actual plate boundaries.
    # Negative offsets disable the corresponding pair of seams.
    seam_u = absolute(sub(du, weld_u))
    seam_v = absolute(sub(dv, weld_v))
    seam_distance = minimum(seam_u, seam_v)
    face_gate = inv(ramp(dt, .0005, .005))

    if kind == 'tower':
        seam_distance = minimum(
            absolute(sub(pz, .033)),
            absolute(sub(pz, 1.035))
        )
        face_gate = 1.
    elif kind == 'mast':
        seam_distance = absolute(sub(pz, .034))
        face_gate = 1.

    weld_wander = mul(sub(medium, .5), .0024)
    seam_distance = absolute(add(seam_distance, weld_wander))

    weld = mul(
        face_gate,
        inv(ramp(seam_distance, .0012, .0058))
    )
    weld_toe = mul(
        face_gate,
        inv(ramp(seam_distance, .003, .017))
    )
    weld_ripple = noise(
        vm('MULTIPLY', p, (1., 1., 1.15)),
        178., 2., .63, .08
    )

    # Plate spring and shallow hollows between welded margins.
    uf = sat(div(absolute(lu), maximum(eu, .0001)))
    vf = sat(div(absolute(lv), maximum(ev, .0001)))
    pillow = mul(inv(mul(uf, uf)), inv(mul(vf, vf)))
    pillow = mul(pillow, mul(face_gate, bow_amount))
    pillow = mul(pillow, add(.55, mul(cloud, .87)))

    low = inv(ramp(pz, .021, .315))
    heel = inv(ramp(pz, .008, .100))

    collection = maximum(
        mul(low, .86),
        maximum(mul(weld_toe, .73), mul(edge_halo, .30))
    )
    grime = sat(mul(
        collection,
        add(.32, mul(.96, cloud))
    ))

    # Directed oxide trails. Each location belongs to an actual mounting,
    # bolt, welded bracket or foot. Width contracts towards the lower end.
    trails = 0.
    roots = 0.

    if sources:
        xflow = add(
            px,
            add(mul(sub(gravity, .5), .012),
                mul(sub(grain, .5), .0026))
        )
        yflow = add(
            py,
            add(mul(sub(gravity, .5), .007),
                mul(sub(medium, .5), .0037))
        )
        flow_xy = combine(xflow, yflow, 0.)

        for sx, sy, sz, length, width, strength in sources:
            down = sub(sz, pz)
            t = div(down, length)

            vertical = mul(
                ramp(down, -.006, .007),
                inv(ramp(t, .49, 1.))
            )
            taper = sub(1., mul(sat(t), .77))
            radius = mul(width, taper)

            radial = vm('DISTANCE', flow_xy, (sx, sy, 0.))
            streak = inv(ramp(
                div(radial, maximum(radius, .001)),
                .14, 1.42
            ))
            streak = mul(streak, mul(vertical, strength))
            trails = maximum(trails, streak)

            root = inv(ramp(
                vm('DISTANCE', p, (sx, sy, sz)),
                width*.34, width*1.78
            ))
            roots = maximum(roots, mul(root, strength))

        trails = mul(trails, add(.31, mul(.88, gravity)))
        trails = sat(trails)

    dark = tuple(v*.80 for v in base)
    light = tuple(min(1., v*1.17+.005) for v in base)
    mottling = add(mul(broad, .69), mul(cloud, .31))

    color = mix(dark, light, mottling)
    metal = metallic
    rough = add(roughness, mul(sub(grain, .5), .105))
    height = add(mul(grain, .055), mul(fine, .048))
    bump_strength = .67

    if kind in {'paint', 'tower', 'mast', 'casting'}:
        # Most of the surface is intact, slightly bleached marine enamel.
        fading = ramp(add(mul(broad, .72), mul(cloud, .28)),
                      .32, .73)
        faded = tuple(min(1., v*1.22+.013) for v in base)
        color = mix(color, faded, mul(fading, .47))

        # Hand-rolled maintenance patches with broken, soft margins.
        for center, halfsize, tint in patches:
            q = vm('SUBTRACT', p, center)
            q = vm('ABSOLUTE', q)
            q = vm('MULTIPLY', q, tuple(1./v for v in halfsize))
            qx, qy, qz = separate(q)
            boundary = maximum(qx, maximum(qy, qz))
            boundary = add(
                boundary,
                add(mul(sub(cloud, .5), .27),
                    mul(sub(grain, .5), .065))
            )
            patch = inv(ramp(boundary, .79, 1.095))
            patch = mul(patch, .76)
            color = mix(color, tint, patch)
            rough = sub(rough, mul(patch, .056))
            height = add(height, mul(patch, .085))

        # Broken paint originates on the stressed margins. The field of
        # each plate is left calm, without uniformly scattered rust spots.
        pressure = maximum(
            mul(edge, .94),
            maximum(mul(weld_toe, .83), mul(roots, .95))
        )
        pressure = maximum(pressure, mul(heel, .76))

        damage_noise = add(
            mul(cloud, .32),
            add(mul(medium, .43), mul(grain, .25))
        )

        damage = mul(
            pressure,
            ramp(add(damage_noise, mul(pressure, .205)),
                 .572, .745)
        )
        undercoat = mul(
            pressure,
            ramp(add(damage_noise, mul(pressure, .19)),
                 .492, .688)
        )

        intermittent = ramp(
            add(mul(cloud, .57), mul(medium, .43)),
            .347, .624
        )
        damage = mul(damage, add(.22, mul(intermittent, .98)))
        damage = sat(damage)

        primer = mix(
            (.068, .042, .029),
            (.154, .073, .038),
            medium
        )
        color = mix(color, primer, mul(undercoat, .84))

        old_steel = mix(
            (.071, .079, .073),
            exposed,
            mul(grain, .71)
        )
        color = mix(color, old_steel, damage)

        oxidation = ramp(
            add(mul(gravity, .31),
                add(mul(cloud, .42), mul(medium, .27))),
            .34, .63
        )
        rust = mul(damage, add(.34, mul(oxidation, .66)))
        rust = maximum(rust, mul(roots, .73))
        rust = maximum(rust, mul(trails, .86))
        rust = sat(rust)

        rust_color = mix(
            (.038, .015, .007),
            (.221, .068, .018),
            ramp(add(mul(medium, .57), mul(grain, .43)),
                 .30, .69)
        )
        color = mix(color, rust_color, rust)

        # Thin brown water staining outside the thicker corrosion.
        oxidized_water = mul(trails, add(.41, mul(gravity, .47)))
        color = mix(color, (.126, .062, .027),
                    mul(oxidized_water, .45))

        metal = mul(mul(damage, .76), inv(rust))
        rough = add(rough, mul(rust, .235))
        rough = sub(rough, mul(mul(damage, inv(rust)), .105))

        salt = mul(
            ramp(add(mul(salt_noise, .69), mul(grain, .31)),
                 .51, .69),
            add(.065, mul(collection, .43))
        )
        color = mix(color, (.41, .433, .383), salt)
        color = mix(color, (.016, .023, .019), mul(grime, .55))

        runoff = mul(
            ramp(gravity, .46, .74),
            add(.029, mul(weld_toe, .095))
        )
        color = mix(color, (.043, .039, .029), runoff)

        height = sub(height, mul(pillow, .92))
        height = add(
            height,
            mul(weld, add(.84, mul(weld_ripple, .57)))
        )
        height = sub(height, mul(undercoat, .135))
        height = add(height, mul(rust, .214))
        height = add(height, mul(salt, .073))

        if kind == 'casting':
            foundry = noise(p, 167., 3., .68, .14)
            height = add(height, mul(foundry, .112))
            rough = add(rough, mul(foundry, .046))
            oil_flower = mul(
                ramp(medium, .40, .69),
                maximum(edge_halo, weld_toe)
            )
            color = mix(color, (.012, .017, .014),
                        mul(oil_flower, .58))
            rough = sub(rough, mul(oil_flower, .17))

    elif kind in {'roller', 'pin', 'sheave', 'rim'}:
        axial = attr("turning_axis_m", 'Fac')
        stock = attr("turning_work")
        work_position, work_half, work_gain = separate(stock)

        axial_fraction = div(
            absolute(work_position),
            maximum(work_half, .0001)
        )

        irregular = add(
            mul(sub(cloud, .5), .23),
            mul(sub(medium, .5), .10)
        )
        contact = inv(ramp(add(axial_fraction, irregular), .39, .91))
        contact = sat(mul(contact, work_gain))

        if kind == 'sheave':
            contact = mul(
                add(.46, mul(cloud, .51)),
                add(.55, mul(contact, .45))
            )
        elif kind == 'rim':
            contact = mul(
                add(.57, mul(contact, .43)),
                add(.71, mul(medium, .29))
            )

        # Circumferential machining, shallow wire grooves and net polishing.
        # Slow drift in the other coordinates avoids perfectly ruled bands.
        machining_coord = combine(
            add(mul(axial, 318.),
                add(mul(medium, .23), mul(cloud, .16))),
            add(mul(px, 2.9), mul(py, 1.7)),
            add(mul(pz, 2.8), mul(px, 1.2))
        )
        coarse_coord = combine(
            add(mul(axial, 83.), mul(cloud, .39)),
            mul(py, 1.62),
            add(mul(px, 1.8), mul(pz, 2.4))
        )

        machining = noise(machining_coord, 1., 2., .61)
        rope_score = noise(coarse_coord, 1., 3., .59)
        cuts = ramp(machining, .575, .718)
        grooves = ramp(rope_score, .592, .736)

        end_dirt = inv(contact)
        bearing_band = ramp(axial_fraction, .73, .98)

        dulled = mix(
            (.081, .096, .090),
            (.205, .226, .222),
            add(mul(cloud, .55), mul(medium, .45))
        )
        polished = mix(
            (.296, .334, .333),
            (.504, .535, .514),
            add(mul(broad, .48), mul(cloud, .52))
        )

        color = mix(dulled, polished, contact)
        color = mix(color, (.079, .092, .086), mul(cuts, .33))
        color = mix(color, (.107, .111, .095), mul(grooves, .36))

        oxide = mul(
            mul(end_dirt, ramp(add(mul(medium, .64),
                                   mul(grain, .36)), .47, .68)),
            .63
        )
        color = mix(color, (.107, .052, .024), oxide)

        oily = mul(
            bearing_band,
            add(.30, mul(cloud, .58))
        )
        color = mix(color, (.018, .023, .019), oily)

        salt = mul(
            end_dirt,
            mul(ramp(salt_noise, .56, .72), .19)
        )
        color = mix(color, (.38, .404, .357), salt)

        metal = sub(.94, add(mul(oxide, .55), mul(oily, .62)))
        rough = sub(.428, mul(contact, .241))
        rough = add(rough, mul(cuts, .136))
        rough = add(rough, mul(grooves, .112))
        rough = add(rough, mul(oxide, .16))
        rough = sub(rough, mul(oily, .14))
        rough = add(rough, mul(sub(grain, .5), .082))

        height = add(
            mul(fine, .023),
            add(mul(machining, .044), mul(rope_score, .031))
        )
        height = sub(height, mul(cuts, .036))
        height = sub(height, mul(grooves, .065))
        height = add(height, mul(oxide, .074))
        bump_strength = .55

    elif kind in {'steel', 'darksteel', 'bolt'}:
        brushing = noise(
            vm('MULTIPLY', p, (13., 157., 49.)),
            1., 3., .62, .12
        )
        scuff = noise(
            vm('MULTIPLY', p, (75., 9., 106.)),
            1., 3., .66, .19
        )
        traffic = ramp(
            add(mul(cloud, .57), mul(scuff, .43)),
            .38, .65
        )

        color = mix(color, exposed,
                    mul(traffic, .30 if kind == 'steel' else .14))
        color = mix(color, (.062, .072, .066),
                    mul(ramp(brushing, .60, .74), .17))

        trapped = maximum(
            mul(edge_halo, .68),
            maximum(mul(weld_toe, .87), mul(low, .71))
        )
        tea = mul(
            trapped,
            ramp(add(mul(medium, .58), mul(grain, .42)),
                 .42, .68)
        )
        if kind == 'bolt':
            tea = maximum(
                tea,
                mul(ramp(add(mul(cloud, .59), mul(grain, .41)),
                         .49, .69), .63)
            )

        color = mix(color, (.103, .046, .019), mul(tea, .73))
        color = mix(color, (.023, .031, .027), mul(grime, .42))

        salt = mul(
            mul(ramp(salt_noise, .53, .72), trapped),
            .24
        )
        color = mix(color, (.433, .457, .412), salt)

        metal = mul(metallic, inv(mul(tea, .68)))
        rough = add(rough, mul(tea, .20))
        rough = add(rough, mul(sub(brushing, .5), .106))
        rough = sub(rough, mul(traffic, .048))

        height = add(mul(fine, .037), mul(brushing, .049))
        height = add(height, mul(tea, .092))
        height = sub(height, mul(pillow, .62))
        height = add(
            height,
            mul(weld, add(.71, mul(weld_ripple, .43)))
        )

    elif kind == 'rubber':
        abrasion = noise(
            vm('MULTIPLY', p, (52., 6.3, 31.)),
            1., 4., .68, .31
        )
        scratches = noise(
            vm('MULTIPLY', p, (119., 9., 63.)),
            1., 3., .65, .15
        )
        contact = ramp(
            add(mul(abrasion, .64), mul(cloud, .36)),
            .41, .68
        )
        contact = mul(contact, inv(mul(edge_halo, .53)))

        color = mix(color, (.070, .074, .065), mul(contact, .76))
        color = mix(color, (.006, .010, .009),
                    mul(maximum(grime, edge_halo), .56))
        color = mix(color, (.164, .165, .135),
                    mul(ramp(scratches, .64, .77), .18))
        rough = sub(rough, mul(contact, .22))
        rough = add(rough, mul(edge_halo, .063))

        height = add(mul(abrasion, .142), mul(fine, .076))
        height = sub(height, mul(ramp(scratches, .60, .75), .138))
        height = sub(height, mul(pillow, .38))

    elif kind == 'grease':
        oil = ramp(
            add(mul(cloud, .42), mul(grain, .58)),
            .32, .68
        )
        color = mix((.005, .008, .006), (.036, .029, .014), oil)
        rough = add(.114, mul(oil, .17))
        height = add(mul(medium, .11), mul(fine, .046))
        bump_strength = .47

    bump = node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = .001
    feed(bump.inputs['Height'], height)

    bsdf = node('ShaderNodeBsdfPrincipled')
    feed(bsdf.inputs['Base Color'], color)
    feed(bsdf.inputs['Metallic'], sat(metal))
    feed(bsdf.inputs['Roughness'], sat(rough))
    feed(bsdf.inputs['Normal'], bump.outputs['Normal'])

    output = node('ShaderNodeOutputMaterial')
    feed(output.inputs['Surface'], bsdf.outputs['BSDF'])

    for n in nodes:
        column = depths.get(n.as_pointer(), 0)
        row = row_counts.get(column, 0)
        n.location = (column*215., -row*253.)
        row_counts[column] = row+1

    materials.append(mat)
    return len(materials)-1


FRAME = material(
    "WeatheredDeckGreen",
    (.070, .130, .117), 0., .483, 'paint',
    sources=[
        (1.180, -.318, .708, .221, .013, .81),
        (2.980, -.318, .709, .283, .018, .76),
        (1.180, -.318, .442, .112, .010, .58),
        (2.980, -.318, .442, .149, .012, .67),
        (1.260, -1.852, .324, .083, .013, .62),
        (1.826, -1.852, .324, .070, .010, .44),
        (2.334, -1.852, .324, .103, .016, .77),
        (2.900, -1.852, .324, .086, .011, .56),
        (1.138, -1.620, .326, .072, .012, .49),
        (3.022, -1.620, .326, .074, .015, .68),
        (2.979, -.482, .861, .182, .013, .66),
        (2.986, -.755, .810, .252, .014, .69),
        (2.977, -1.291, .744, .203, .012, .58),
        (1.180, -.067, .817, .066, .015, .54),
        (2.350, -.067, .817, .051, .009, .41),
        (2.980, -.067, .817, .070, .013, .72)
    ],
    patches=[
        ((1.658, -1.849, .338), (.186, .033, .082),
         (.054, .106, .098)),
        ((2.671, -.001, .809), (.164, .095, .049),
         (.090, .154, .131)),
        ((1.162, -.873, .325), (.043, .183, .077),
         (.082, .143, .124))
    ]
)

CHEEK = material(
    "GuideEnamel",
    (.065, .121, .111), 0., .465, 'paint',
    sources=[
        (1.159, -1.207, 1.088, .343, .017, .82),
        (1.159, -.933, 1.088, .215, .012, .65),
        (1.159, -1.207, .517, .128, .013, .58),
        (1.220, -1.269, 1.105, .325, .015, .74),
        (1.220, -1.269, .543, .117, .010, .54),
        (3.001, -1.207, 1.088, .267, .016, .81),
        (3.001, -.933, 1.088, .381, .019, .85),
        (3.001, -.933, .517, .129, .011, .56),
        (2.940, -1.269, 1.105, .238, .011, .67),
        (2.940, -1.269, .543, .131, .014, .63)
    ],
    patches=[
        ((1.160, -1.117, .720), (.023, .105, .127),
         (.083, .144, .127)),
        ((3.001, -.998, .876), (.028, .117, .135),
         (.053, .105, .096))
    ]
)

CAST = material(
    "GreasedCastIron",
    (.039, .067, .062), 0., .447, 'casting',
    sources=[
        (1.180, -.066, .936, .078, .013, .72),
        (1.810, -.066, .936, .061, .009, .54),
        (2.350, -.066, .936, .084, .012, .69),
        (2.980, -.066, .936, .070, .014, .65),
        (3.180, -.496, 1.020, .084, .016, .71)
    ],
    exposed=(.164, .173, .159)
)

TOWER = material(
    "WarpingHeadEnamel",
    (.059, .111, .102), 0., .458, 'tower',
    sources=[
        (3.043, -2.171, 1.040, .436, .019, .84),
        (3.136, -2.102, 1.036, .289, .012, .73),
        (2.905, -2.107, 1.038, .204, .010, .55),
        (3.149, -2.052, .082, .065, .023, .75),
        (3.012, -2.172, .082, .071, .018, .68)
    ],
    patches=[
        ((2.952, -2.151, .631), (.074, .055, .173),
         (.075, .135, .116))
    ]
)

MAST = material(
    "MarkerTubeEnamel",
    (.061, .112, .101), 0., .486, 'mast',
    sources=[
        (.818, -4.350, 1.802, .284, .009, .65),
        (.843, -4.339, .085, .071, .011, .80)
    ]
)

INOX = material(
    "StainlessWearPlates",
    (.269, .306, .301), .87, .342, 'steel',
    exposed=(.414, .448, .435)
)

BRIGHT = material(
    "ScoredWorkingBarrels",
    (.320, .349, .343), .93, .27, 'roller'
)

PIN = material(
    "WornGuidePins",
    (.292, .327, .319), .91, .29, 'pin'
)

SHEAVE = material(
    "WireSheaveRims",
    (.314, .338, .329), .91, .285, 'sheave'
)

RIM = material(
    "WarpingHeadWorkingLips",
    (.321, .350, .341), .92, .267, 'rim'
)

DARKSTEEL = material(
    "DarkMachinedSteel",
    (.075, .091, .086), .78, .388, 'darksteel',
    exposed=(.198, .218, .204)
)

RUBBER = material(
    "AbradedWetRubber",
    (.015, .022, .020), 0., .531, 'rubber'
)

OIL = material(
    "BlackBearingGrease",
    (.011, .015, .011), .095, .187, 'grease'
)

FASTENER = material(
    "WeatheredGalvanizedFasteners",
    (.228, .237, .212), .75, .367, 'bolt',
    exposed=(.314, .328, .301)
)

# ---------------------------------------------------------------------------
# Closed solid construction
#
# Every component has independent, consistently wound faces.
# Geometry is accumulated directly into one mesh.
# The front-facing basis uses negative Y as the extrusion axis.
# ---------------------------------------------------------------------------

verts = []
faces = []
face_mats = []
face_detail = []
loop_normals = []
local_data = []
extent_data = []
joint_data = []
axial_data = []
work_data = []

jobs = []
triangle_count = 0

NO_JOINT = (-1., -1., 0.)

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

def vertex(position, local, extent, joint=NO_JOINT,
           axial=0., work=(0., 1., 0.)):
    index = len(verts)
    verts.append(tuple(position))
    local_data.append(tuple(local))
    extent_data.append(tuple(extent))
    joint_data.append(tuple(joint))
    axial_data.append(float(axial))
    work_data.append(tuple(work))
    return index

def geometric_normal(indices):
    a = Vector(verts[indices[0]])
    for i in range(1, len(indices)-1):
        b = Vector(verts[indices[i]])
        c = Vector(verts[indices[i+1]])
        n = (b-a).cross(c-a)
        if n.length_squared > 1e-20:
            return n.normalized()
    raise RuntimeError("Degenerate manufactured face")

def face(indices, mat, detail, normals=None):
    global triangle_count

    indices = tuple(indices)
    n = geometric_normal(indices)
    faces.append(indices)
    face_mats.append(mat)

    weight = detail
    if n.z < -.76:
        weight = min(weight, .25)
    elif n.y > .88:
        weight = min(weight, .50)

    face_detail.append(float(weight))

    if normals is None:
        loop_normals.extend([tuple(n)]*len(indices))
    else:
        if len(normals) != len(indices):
            raise RuntimeError("Incorrect split-normal count")
        loop_normals.extend(tuple(v) for v in normals)

    triangle_count += len(indices)-2

def outward_face(indices, center, mat, detail, normals=None):
    indices = list(indices)
    n = geometric_normal(indices)
    average = Vector((0., 0., 0.))
    for i in indices:
        average += Vector(verts[i])
    average /= len(indices)

    if n.dot(average-Vector(center)) < 0.:
        indices.reverse()
        if normals is not None:
            normals = list(reversed(normals))

    face(indices, mat, detail, normals)

def schedule(builder, options):
    jobs.append({
        "builder": builder,
        "options": options,
        "level": 0
    })

def rounded_outline(w, h, radius, steps):
    a, b = w*.5, h*.5
    if steps == 0 or radius <= .000001:
        return [
            (-a, -b, 0., 0.),
            ( a, -b, 0., 0.),
            ( a,  b, 0., 0.),
            (-a,  b, 0., 0.)
        ]

    r = min(radius, a*.995, b*.995)
    corners = [
        (a-r, -b+r, -PI/2),
        (a-r, b-r, 0.),
        (-a+r, b-r, PI/2),
        (-a+r, -b+r, PI)
    ]
    result = []

    for cx, cy, start in corners:
        for j in range(steps+1):
            angle = start+j*PI/(2.*steps)
            nx, ny = math.cos(angle), math.sin(angle)
            result.append((cx+r*nx, cy+r*ny, nx, ny))

    return result

def panel(center, size, mat, axis='Z', radius=.005,
          detail=1., importance=1., bevel=.0018,
          weld=(-1., -1.), bow=.35):

    cu, cv, ct = unbasis(axis, center)
    du, dv, dt = tuple(abs(v) for v in unbasis(axis, size))
    half = (du*.5, dv*.5, dt*.5)
    radius = min(radius, du*.47, dv*.47)
    bevel = min(bevel, min(half)*.47, radius*.76)
    joint = (weld[0], weld[1], bow)

    def point(q):
        u, v, t = q
        return vertex(
            basis(axis, cu+u, cv+v, ct+t),
            q, half, joint, ct+t
        )

    def build(params):
        mode, steps = params

        if mode == 'box':
            corners = {}
            for a in (-1, 1):
                for b in (-1, 1):
                    for c in (-1, 1):
                        key = (a, b, c)
                        corners[key] = point((
                            a*half[0], b*half[1], c*half[2]
                        ))

            for fixed in range(3):
                others = [k for k in range(3) if k != fixed]
                for sign in (-1, 1):
                    ids = []
                    for a, b in ((-1, -1), (1, -1),
                                 (1, 1), (-1, 1)):
                        key = [0, 0, 0]
                        key[fixed] = sign
                        key[others[0]] = a
                        key[others[1]] = b
                        ids.append(corners[tuple(key)])
                    outward_face(ids, center, mat, detail)
            return

        if mode == 'chamfer':
            corners = {}
            normal_map = {}

            for a in (-1, 1):
                for b in (-1, 1):
                    for c in (-1, 1):
                        signs = (a, b, c)
                        for fixed in range(3):
                            q = tuple(
                                signs[k]*(half[k] -
                                (0. if k == fixed else bevel))
                                for k in range(3)
                            )
                            idx = point(q)
                            corners[(signs, fixed)] = idx
                            n = [0., 0., 0.]
                            n[fixed] = float(signs[fixed])
                            normal_map[idx] = basis(axis, *n)

            # Six planar lands.
            for fixed in range(3):
                others = [k for k in range(3) if k != fixed]
                for sign in (-1, 1):
                    ids = []
                    for a, b in ((-1, -1), (1, -1),
                                 (1, 1), (-1, 1)):
                        signs = [0, 0, 0]
                        signs[fixed] = sign
                        signs[others[0]] = a
                        signs[others[1]] = b
                        ids.append(corners[(tuple(signs), fixed)])
                    outward_face(ids, center, mat, detail)

            # Twelve actual rolled edge strips.
            for running in range(3):
                i, j = [k for k in range(3) if k != running]
                for a in (-1, 1):
                    for b in (-1, 1):
                        lo = [0, 0, 0]
                        lo[i], lo[j], lo[running] = a, b, -1
                        hi = lo.copy()
                        hi[running] = 1
                        lo, hi = tuple(lo), tuple(hi)
                        ids = [
                            corners[(lo, i)], corners[(hi, i)],
                            corners[(hi, j)], corners[(lo, j)]
                        ]
                        outward_face(
                            ids, center, mat, detail,
                            [normal_map[k] for k in ids]
                        )

            # Eight closed corner triangles.
            for a in (-1, 1):
                for b in (-1, 1):
                    for c in (-1, 1):
                        key = (a, b, c)
                        ids = [corners[(key, k)] for k in range(3)]
                        outward_face(
                            ids, center, mat, detail,
                            [normal_map[k] for k in ids]
                        )
            return

        # Rolled rectangular section with rounded corners and end bevels.
        layers = [
            (-dt/2, bevel),
            (-dt/2+bevel, 0.),
            (dt/2-bevel, 0.),
            (dt/2, bevel)
        ]

        rings = []
        ring_normals = []

        for t, inset in layers:
            outline = rounded_outline(
                du-2*inset, dv-2*inset,
                max(.00001, radius-inset), steps
            )
            ring = []
            normals = []
            for u, v, nx, ny in outline:
                ring.append(point((u, v, t)))
                normals.append(basis(axis, nx, ny, 0.))
            rings.append(ring)
            ring_normals.append(normals)

        face(rings[0][::-1], mat, detail)
        face(rings[-1], mat, detail)
        count = len(rings[0])

        for k in range(3):
            for i in range(count):
                j = (i+1) % count
                ids = [
                    rings[k][i], rings[k][j],
                    rings[k+1][j], rings[k+1][i]
                ]
                ns = [
                    ring_normals[k][i], ring_normals[k][j],
                    ring_normals[k+1][j], ring_normals[k+1][i]
                ]
                if k == 0:
                    ns[0] = ns[1] = basis(axis, 0., 0., -1.)
                elif k == 2:
                    ns[2] = ns[3] = basis(axis, 0., 0., 1.)

                face(ids, mat, detail, ns)

    options = [(12, 0., ('box', 0))]

    if bevel > .0001 and importance > 0.:
        options.append((44, importance*1.43, ('chamfer', 0)))
        if radius > bevel*1.12:
            options.append((60, importance*.74, ('rolled', 1)))
            options.append((92, importance*.46, ('rolled', 2)))
            options.append((124, importance*.24, ('rolled', 3)))

    schedule(build, options)

def plate(axis, coordinate, thickness, polygon, mat,
          detail=.5, importance=.65, bevel=.0015,
          weld=(-1., -1.), bow=.30):

    shape = list(polygon)
    area = sum(
        shape[i][0]*shape[(i+1) % len(shape)][1] -
        shape[(i+1) % len(shape)][0]*shape[i][1]
        for i in range(len(shape))
    )
    if area < 0.:
        shape.reverse()

    us = [p[0] for p in shape]
    vs = [p[1] for p in shape]
    cu = (min(us)+max(us))*.5
    cv = (min(vs)+max(vs))*.5
    hu = (max(us)-min(us))*.5
    hv = (max(vs)-min(vs))*.5

    joint = (weld[0], weld[1], bow)
    bevel = min(bevel, thickness*.20)
    count = len(shape)

    # Inset intersections for the bevels on convex fabricated plates.
    inset_shape = []
    for i, point in enumerate(shape):
        prev = Vector(shape[(i-1) % count])
        curr = Vector(point)
        nxt = Vector(shape[(i+1) % count])
        e1 = (curr-prev).normalized()
        e2 = (nxt-curr).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        denominator = max(.16, 1.+n1.dot(n2))
        shift = (n1+n2)*(bevel/denominator)
        if shift.length > bevel*3.:
            shift = shift.normalized()*bevel*3.
        inset_shape.append(tuple(curr+shift))

    def build(use_bevel):
        h = thickness*.5

        if use_bevel:
            layers = [
                (-h, inset_shape),
                (-h+bevel, shape),
                (h-bevel, shape),
                (h, inset_shape)
            ]
        else:
            layers = [(-h, shape), (h, shape)]

        rings = []
        for t, outline in layers:
            ring = []
            for u, v in outline:
                ring.append(vertex(
                    basis(axis, u, v, coordinate+t),
                    (u-cu, v-cv, t),
                    (hu, hv, h),
                    joint, coordinate+t
                ))
            rings.append(ring)

        face(rings[0][::-1], mat, detail)
        face(rings[-1], mat, detail)

        for k in range(len(rings)-1):
            for i in range(count):
                j = (i+1) % count
                face([
                    rings[k][i], rings[k][j],
                    rings[k+1][j], rings[k+1][i]
                ], mat, detail)

    options = [(count*4-4, 0., False)]
    if bevel > .0001 and importance > 0.:
        options.append((count*8-4, importance, True))
    schedule(build, options)

def gusset_x(x, thickness, polygon, mat=FRAME,
             detail=.5, importance=.65):
    plate('X', x, thickness, polygon, mat,
          detail, importance, .0016, (-1., .010), .23)

def gusset_front(y, thickness, polygon, mat=FRAME,
                 detail=.5, importance=.65):
    plate('F', -y, thickness, polygon, mat,
          detail, importance, .0016, (-1., .010), .23)

def lathe_geometry(center, axis, profile, detail, n,
                   phase=0., smooth=True, cap_mats=None,
                   work=None):

    cu, cv, ct = unbasis(axis, center)
    first = profile[0][0]
    last = profile[-1][0]
    mid = (first+last)*.5
    half = (last-first)*.5

    if work is None:
        work_mid, work_half, gain = mid, max(.0001, half), 1.
    else:
        work_mid, work_half, gain = work

    directions = [
        (math.cos(phase+TAU*i/n), math.sin(phase+TAU*i/n))
        for i in range(n)
    ]

    rings = []

    for t, radius, mat in profile:
        if radius <= 0.:
            raise ValueError("Lathe radius must be positive")

        ring = []
        for nx, ny in directions:
            u, v = nx*radius, ny*radius
            ring.append(vertex(
                basis(axis, cu+u, cv+v, ct+t),
                (0., t-mid, 0.),
                (1., half, 0.),
                NO_JOINT,
                ct+t,
                (t-work_mid, work_half, gain)
            ))
        rings.append(ring)

    if cap_mats:
        cap0, cap1 = cap_mats
    else:
        cap0, cap1 = profile[0][2], profile[-1][2]

    face(rings[0][::-1], cap0, detail)
    face(rings[-1], cap1, detail)

    for k in range(len(profile)-1):
        t0, r0, mat = profile[k]
        t1, r1, unused = profile[k+1]

        dz, dr = t1-t0, r1-r0
        denominator = math.sqrt(dz*dz+dr*dr)

        if denominator < 1e-10 or dz < -1e-10:
            raise ValueError("Invalid turned profile")

        for i in range(n):
            j = (i+1) % n
            normals = None

            if smooth and abs(dz) > 1e-9:
                xi, yi = directions[i]
                xj, yj = directions[j]
                ni = basis(axis, xi*dz/denominator,
                           yi*dz/denominator, -dr/denominator)
                nj = basis(axis, xj*dz/denominator,
                           yj*dz/denominator, -dr/denominator)
                normals = [ni, nj, nj, ni]

            face([
                rings[k][i], rings[k][j],
                rings[k+1][j], rings[k+1][i]
            ], mat, detail, normals)

def turned(center, axis, profile, detail=1., segments=16,
           importance=1., phase=0., smooth=True, cap_mats=None,
           max_segments=None, work=None):

    profile = tuple(profile)

    def build(n):
        lathe_geometry(
            center, axis, profile, detail, n,
            phase, smooth, cap_mats, work
        )

    def cost(n):
        return 2*len(profile)*n-4

    options = [(cost(segments), 0., segments)]
    maximum_n = max_segments if max_segments is not None else segments+12

    if smooth and importance > 0.:
        n = segments+2
        step = 0
        while n <= maximum_n:
            options.append((
                cost(n),
                importance*1.28/(1.+step*.40),
                n
            ))
            n += 2
            step += 1

    schedule(build, options)

def cylinder(center, axis, radius, length, mat,
             detail=1., segments=12, importance=.52):

    turned(center, axis, [
        (-length*.5, radius, mat),
        ( length*.5, radius, mat)
    ], detail, segments, importance,
        max_segments=segments+8)

def bolt(surface, axis='Z', sign=1., r=.013, h=.012,
         mat=FASTENER, detail=1., importance=.52, washer=True):

    # Surface is the exact mounting plane. Each captive head penetrates its
    # seating face and carries an optional independent steel washer.
    phase = rng.uniform(0., PI/3.)
    cu, cv, ct = unbasis(axis, surface)
    seat = .0020
    washer_h = min(.0032, h*.28)

    def at(t):
        return basis(axis, cu, cv, ct+sign*t)

    def build(mode):
        if mode >= 1:
            lathe_geometry(
                at((washer_h-.0012)*.5),
                axis,
                [
                    (-(washer_h+.0012)*.5, r*1.30, DARKSTEEL),
                    ( (washer_h+.0012)*.5, r*1.30, FASTENER)
                ],
                detail, 10, phase*.47, True,
                (DARKSTEEL, FASTENER)
            )

        if mode < 2:
            center = at((h-seat)*.5)
            profile = [
                (-(h+seat)*.5, r, mat),
                ( (h+seat)*.5, r, mat)
            ]
        else:
            center = at(0.)
            chamfer = min(.0023, h*.23)
            if sign > 0.:
                profile = [
                    (-seat, r, mat),
                    (h-chamfer, r, mat),
                    (h, r*.82, mat)
                ]
            else:
                profile = [
                    (-h, r*.82, mat),
                    (-h+chamfer, r, mat),
                    (seat, r, mat)
                ]

        lathe_geometry(
            center, axis, profile, detail, 6,
            phase, False, (mat, mat)
        )

    options = [(20, 0., 0)]
    if washer:
        options.append((56, importance*1.17, 1))
        options.append((68, importance*.77, 2))
    schedule(build, options)

# ---------------------------------------------------------------------------
# Net-handling bed
#
# Fabricated angle sections overlap their mating flanges and mounting feet.
# ---------------------------------------------------------------------------

bed_size, bed_positions = survey["bed"]
bx, by, bz = bed_positions[0]
bw, bl, bh = bed_size

xl, xr = bx-bw*.5, bx+bw*.5
yf, ya = by-bl*.5, by+bl*.5
bed_top = bz+bh*.5

for side, x in [(-1., xl), (1., xr)]:

    panel(
        (x+side*.008, by, .317),
        (.018, bl+.014, .137),
        FRAME, 'X', .008, .5, .86, .0019,
        (.046, .012), .70
    )

    panel(
        (x-side*.024, by, bed_top+.006),
        (.083, bl+.018, .018),
        INOX, 'Z', .009, 1., 1.32, .0023,
        (.012, -1.), .19
    )

    panel(
        (x-side*.044, by, bed_top+.016),
        (.033, bl-.052, .012),
        RUBBER, 'Z', .008, 1., .62, .0016,
        (-1., -1.), .12
    )

    for end, y in [(-1., yf), (1., ya)]:
        panel(
            (x+side*.009, y-end*.042, .171),
            (.021, .083, .342),
            FRAME, 'X', .005, .5, .56, .0017,
            (.012, .026), .26
        )
        panel(
            (x-side*.030, y+end*.008, .171),
            (.083, .018, .342),
            FRAME, 'F', .005, .5, .59, .0017,
            (.011, .026), .26
        )
        panel(
            (x-side*.025, y-end*.029, .011),
            (.096, .095, .022),
            DARKSTEEL, 'Z', .008, .25, .47, .0017,
            (.012, .012), .06
        )

        bolt(
            (x-side*.026, y-end*.064, .395),
            'Z', 1., .0115, .010,
            FASTENER, 1., .56
        )

    for y in (yf+.215, ya-.215):
        bolt(
            (x+side*.017, y, .326),
            'X', side, .012, .011,
            FASTENER, .5, .43
        )

for end, y in [(-1., yf), (1., ya)]:

    panel(
        (bx, y+end*.008, .322),
        (bw-.005, .018, .125),
        FRAME, 'F', .008, .5, .98, .0019,
        (.041, .013), .80
    )

    panel(
        (bx, y-end*.022, bed_top+.005),
        (bw-.096, .070, .016),
        INOX, 'Z', .008, 1., 1.13, .0019,
        (-1., .011), .22
    )

    for x in (xl+.105, bx-.254, bx+.254, xr-.105):
        bolt(
            (x, y+end*.017, .324),
            'F', -end, .0125, .011,
            FASTENER, .5, .48
        )

# Closed top and sides. The net lands on three stainless sheets, set a little
# below the edging, and set-back skirts reach the deck between the feet.
for i in (-1., 0., 1.):
    panel(
        (bx+i*(bw-.052)/3., by, bed_top-.011),
        ((bw-.052)/3.-.006, bl-.040, .010),
        INOX, 'Z', .004, .5, .60, .0015, (-1., -1.), .60
    )
panel((bx, by, bed_top-.024), (bw-.040, bl-.030, .010), DARKSTEEL, 'Z',
      .004, .25, .20, .0015, (-1., -1.), .0)
for side, x in [(-1., xl), (1., xr)]:
    panel((x-side*.010, by, .130), (.010, bl-.10, .258), FRAME, 'X',
          .004, .5, .30, .0015, (.010, .010), .60)
for end, y in [(-1., yf), (1., ya)]:
    panel((bx, y-end*.010, .130), (bw-.10, .010, .258), FRAME, 'F',
          .004, .5, .30, .0015, (.010, .010), .60)

# ---------------------------------------------------------------------------
# Opposed rubber-faced cheek guides
# ---------------------------------------------------------------------------

cheek_size, cheek_positions = survey["cheeks"]
cw, cl, ch = cheek_size

for x, y, z in cheek_positions:
    side = 1. if x > bx else -1.
    outside = x+side*cw*.5
    inside = x-side*cw*.5

    z0, z1 = z-ch*.5, z+ch*.5
    h0 = bed_top-.004

    # Heavy outer channel web.
    panel(
        (outside-side*.011, y, (z0+z1-.025)*.5),
        (.025, cl-.012, z1-.025-z0),
        CHEEK, 'X', .015, 1., 1.63, .0027,
        (.021, .020), .92
    )

    # Enclosed support behind the replaceable rubber.
    panel(
        (x+side*.001, y, (h0+z1-.027)*.5),
        (.078, cl-.056, z1-.027-h0),
        CAST, 'X', .014, .5, .66, .0021,
        (.017, .019), .39
    )

    for end in (-1., 1.):
        ey = y+end*(cl*.5-.014)

        panel(
            (x, ey, (h0+z1-.014)*.5),
            (cw-.005, .026, z1-.014-h0),
            CHEEK, 'F', .008, 1., 1.16, .0021,
            (.012, .020), .44
        )

        panel(
            (inside+side*.003, ey-end*.011,
             (h0+z1-.038)*.5),
            (.023, .046, z1-.038-h0),
            INOX, 'X', .008, 1., 1.03, .0022,
            (-1., .015), .18
        )

    panel(
        (inside+side*.007, y, (h0+z1-.045)*.5),
        (.025, cl-.080, z1-.045-h0),
        RUBBER, 'X', .015, 1., 1.65, .0030,
        (-1., -1.), .62
    )

    # Folded stainless crown with a substantial rolled working edge.
    panel(
        (x, y, z1-.016),
        (cw+.012, cl+.009, .032),
        INOX, 'Z', .022, 1., 2.38, .0046,
        (-1., -1.), .18
    )

    panel(
        (x, y, h0+.022),
        (cw+.015, cl+.014, .055),
        CHEEK, 'Z', .011, .5, 1.01, .0023,
        (.012, .015), .18
    )

    for end in (-1., 1.):
        yy = y+end*.142
        gusset_front(
            yy, .018,
            [
                (outside-side*.008, .398),
                (inside+side*.002, .398),
                (outside-side*.008, .576)
            ],
            CHEEK, .5, .67
        )

    for yy in (y-.137, y+.137):
        for zz in (.517, 1.088):
            bolt(
                (outside+side*.0015, yy, zz),
                'X', side, .015, .013,
                FASTENER, 1., .85
            )

    for zz in (.543, 1.105):
        bolt(
            (x, y-cl*.5+.001, zz),
            'F', 1., .0135, .0115,
            FASTENER, 1., .80
        )

# ---------------------------------------------------------------------------
# Stern carrier and three net-working barrels
# ---------------------------------------------------------------------------

roller_size, roller_positions = survey["roller"]
rx, ry, rz = roller_positions[0]
roller_length = roller_size[0]
roller_radius = roller_size[1]*.5

pin_size, pin_positions = survey["pins"]
pin_positions = sorted(pin_positions, key=lambda p: p[0])
pin_x = [p[0] for p in pin_positions]

panel(
    (rx, -.007, .810),
    (roller_length-.004, .120, .067),
    FRAME, 'F', .011, .5, 1.33, .0023,
    (.038, .012), .45
)

panel(
    (rx, -.054, .783),
    (roller_length-.018, .034, .028),
    DARKSTEEL, 'F', .005, .3, .43, .0015,
    (-1., -1.), .12
)

for x in (pin_x[0], pin_x[-1]):
    gusset_x(
        x, .036,
        [
            (ya-.012, .279),
            (ya+.024, .279),
            (.040, .776),
            (.032, .825),
            (ya-.012, .825)
        ],
        FRAME, .5, .96
    )

    panel(
        (x, ya+.006, .550),
        (.079, .027, .540),
        FRAME, 'F', .008, .5, .84, .0018,
        (.012, .022), .41
    )

    panel(
        (x, (ya+.044)*.5, .803),
        (.082, .044-ya, .048),
        FRAME, 'Z', .008, .5, .86, .0020,
        (.012, .014), .22
    )

    for zz in (.442, .709):
        bolt(
            (x, ya-.0075, zz),
            'F', 1., .0145, .013,
            FASTENER, .5, .68
        )

for x in pin_x[1:-1]:
    gusset_x(
        x, .022,
        [
            (ya-.008, .344),
            (ya+.018, .344),
            (.021, .785),
            (-.045, .804),
            (ya-.008, .489)
        ],
        FRAME, .5, .80
    )

# Continuous spindle captured inside all four pedestal blocks.
cylinder(
    (rx, ry, rz), 'X',
    .0445, roller_length+.020,
    DARKSTEEL, .3, 12, .25
)

for i in range(len(pin_x)-1):
    left = pin_x[i]+.031
    right = pin_x[i+1]-.031
    length = right-left
    a = length*.5
    center = ((left+right)*.5, ry, rz)

    barrel = [
        (-a,       .0570, OIL),
        (-a+.006,  .0710, DARKSTEEL),
        (-a+.011,  .0870, INOX),
        (-a+.018,  .0965, BRIGHT),
        (-a+.025,  .0990, BRIGHT),
        ( a-.025,  .0990, BRIGHT),
        ( a-.018,  .0965, INOX),
        ( a-.011,  .0870, DARKSTEEL),
        ( a-.006,  .0710, OIL),
        ( a,       .0570, OIL)
    ]

    turned(
        center, 'X', barrel,
        1., 20, 3.04,
        phase=.019*i,
        cap_mats=(OIL, OIL),
        max_segments=36,
        work=(rng.uniform(-.009, .009), a-.012, 1.)
    )

for i, (x, y, z) in enumerate(pin_positions):

    p1 = z+pin_size[2]*.5

    saddle = [
        (-.065, .861),
        (-.065, .997),
        (-.047, 1.025),
        (-.026, 1.038),
        (.026, 1.038),
        (.047, 1.025),
        (.065, .997),
        (.065, .861),
        (.052, .843),
        (-.052, .843)
    ]

    plate(
        'X', x, .065, saddle,
        CAST, 1., 1.37, .0028,
        (-1., .019), .17
    )

    panel(
        (x, -.001, .848),
        (.083, .188, .032),
        CAST, 'Z', .011, .5, 1.05, .0021,
        (.011, .012), .12
    )

    # The exposed part of each pin is one continuous rounded shaft.
    # Its base enters the casting and its head is gently peened over.
    pin_profile = [
        (1.012,    .0335, CAST),
        (1.032,    .0410, OIL),
        (1.043,    .0410, DARKSTEEL),
        (1.053,    .0355, PIN),
        (1.063,    .0345, PIN),
        (p1-.020,  .0345, PIN),
        (p1-.011,  .0370, INOX),
        (p1-.004,  .0350, INOX),
        (p1,       .0290, DARKSTEEL)
    ]

    turned(
        (x, y, 0.), 'Z', pin_profile,
        1., 12, 1.64,
        phase=.083*i,
        cap_mats=(CAST, DARKSTEEL),
        max_segments=22,
        work=((1.053+p1)*.5, (p1-1.053)*.5, .98)
    )

    for side in (-1., 1.):
        if (i == 0 and side < 0.) or (
                i == len(pin_positions)-1 and side > 0.):

            cylinder(
                (x+side*.036, y, rz), 'X',
                .054, .012,
                DARKSTEEL, .5, 14, .61
            )
            bolt(
                (x+side*.042, y, rz),
                'X', side, .0235, .009,
                FASTENER, 1., .94
            )

    bolt(
        (x, -.065, .936),
        'F', 1., .0135, .011,
        FASTENER, 1., .76
    )

    for side in (-1., 1.):
        bolt(
            (x, side*.079-.001, .864),
            'Z', 1., .0100, .010,
            FASTENER, .5, .54
        )

# ---------------------------------------------------------------------------
# Vertical side fairleads
#
# Each roller is seated on a folded, gusseted cantilever.
# The lower seal meets the mounting plate and the spindle rises through it.
# ---------------------------------------------------------------------------

for idx, (size, position) in enumerate(survey["vertical_guides"]):

    x, y, z = position
    w, d, h = size
    radius = (w+d)*.25
    bottom, top = z-h*.5, z+h*.5
    support_x = 2.973

    arm_start = support_x-.035
    arm_end = x+.043
    arm_length = arm_end-arm_start
    arm_mid = (arm_start+arm_end)*.5
    arm_z = bottom+.006

    if idx == 0:
        panel(
            (2.975, y+.038, .564),
            (.078, .101, .375),
            FRAME, 'X', .010, .5, .82, .0021,
            (.012, .016), .31
        )

        gusset_x(
            2.986, .024,
            [
                (y-.044, bottom+.017),
                (y+.109, bottom+.017),
                (y+.109, .403),
                (y+.061, .403)
            ],
            FRAME, .5, .76
        )

        gusset_front(
            y, .021,
            [
                (2.947, .570),
                (2.990, .570),
                (x+.009, bottom-.009),
                (x+.009, bottom+.012),
                (2.947, bottom+.012)
            ],
            FRAME, .5, .75
        )

    else:
        panel(
            (2.975, y, .608),
            (.072, .117, .448),
            FRAME, 'X', .010, .5, .93, .0021,
            (.013, .019), .39
        )

        gusset_front(
            y, .023,
            [
                (2.944, bottom+.019),
                (x+.001, bottom+.019),
                (x-.086, bottom-.036),
                (2.971, bottom-.217),
                (2.944, bottom-.217)
            ],
            FRAME, .5, 1.02
        )

    panel(
        (arm_mid, y, arm_z),
        (arm_length, .121, .040),
        FRAME, 'Z', .014, .5, 1.14, .0024,
        (.017, .013), .22
    )

    for side in (-1., 1.):
        panel(
            (arm_mid, y+side*.050, bottom-.003),
            (arm_length-.014, .017, .045),
            FRAME, 'F', .006, .5, .62, .0015,
            (.012, .009), .22
        )

    vertical_profile = [
        (bottom-.010, radius*.55, CAST),
        (bottom+.019, radius*.71, CAST),
        (bottom+.030, radius*.73, OIL),
        (bottom+.038, radius*.74, DARKSTEEL),
        (bottom+.045, radius*.86, INOX),
        (bottom+.057, radius*.970, BRIGHT),
        (bottom+.071, radius, BRIGHT),
        (bottom+.105, radius*.987, BRIGHT),
        (top-.106, radius*.987, BRIGHT),
        (top-.074, radius, BRIGHT),
        (top-.057, radius*.979, INOX),
        (top-.045, radius*.886, DARKSTEEL),
        (top-.038, radius*.735, OIL),
        (top-.030, radius*.687, CAST),
        (top-.012, radius*.687, INOX),
        (top-.005, radius*.594, DARKSTEEL)
    ]

    turned(
        (x, y, 0.), 'Z',
        vertical_profile,
        1., 18, 2.63,
        phase=.067*idx,
        cap_mats=(CAST, DARKSTEEL),
        max_segments=32,
        work=(
            (bottom+top)*.5+rng.uniform(-.009, .009),
            h*.5-.039, 1.
        )
    )

    bolt(
        (x, y, top-.005),
        'Z', 1., .032, .019,
        FASTENER, 1., 1.10
    )

    for yy in (y-.038, y+.038):
        bolt(
            (support_x, yy, bottom+.026),
            'Z', 1., .0125, .011,
            FASTENER, .5, .54
        )

# ---------------------------------------------------------------------------
# Five line-separating sheaves with a common captive spindle
# ---------------------------------------------------------------------------

comb_size, comb_centers = survey["comb"]
cx, cy, cz = comb_centers[0]
comb_r = comb_size[0]*.5
comb_t = comb_size[1]

front_y = min(p[1] for p in comb_centers)-.043
aft_y = max(p[1] for p in comb_centers)+.043

panel(
    (2.980, -.276, .824),
    (.077, .513, .061),
    FRAME, 'Z', .011, .5, 1.02, .0024,
    (.012, .018), .27
)

for yy in (front_y, aft_y):
    gusset_front(
        yy, .026,
        [
            (2.944, .798),
            (3.020, .798),
            (3.219, .974),
            (3.229, 1.035),
            (3.203, 1.069),
            (3.155, 1.069),
            (2.944, .907)
        ],
        CAST, 1., 1.16
    )

    bolt(
        (2.982, yy-.013, .860),
        'F', 1., .0135, .011,
        FASTENER, .5, .56
    )

    cylinder(
        (cx, yy, cz), 'F',
        .048, .036,
        DARKSTEEL, 1., 14, .76
    )

cylinder(
    (cx, (front_y+aft_y)*.5, cz), 'F',
    .0375, aft_y-front_y+.046,
    DARKSTEEL, .5, 14, .63
)

for j, (x, y, z) in enumerate(comb_centers):

    turned(
        (x, y, z), 'F',
        [
            (-comb_t*.5,      comb_r-.0080, INOX),
            (-comb_t*.5+.004, comb_r-.0015, SHEAVE),
            ( comb_t*.5-.004, comb_r-.0015, INOX),
            ( comb_t*.5,      comb_r-.0080, INOX)
        ],
        1., 22, 2.33,
        phase=.017*j,
        cap_mats=(DARKSTEEL, DARKSTEEL),
        max_segments=34,
        work=(0., comb_t*.5, .93)
    )

    cylinder(
        (x, y, z), 'F',
        .057, .036,
        DARKSTEEL, .5, 12, .44
    )

for yy, sign in ((front_y, 1.), (aft_y, -1.)):
    bolt(
        (cx, yy-sign*.023, cz),
        'F', sign, .0255, .014,
        FASTENER, 1., .94
    )

# ---------------------------------------------------------------------------
# Fixed warping head
#
# One continuous turned casting prevents gaps beneath the working lips.
# The lower flange has an exposed bolt circle with room for the washers.
# ---------------------------------------------------------------------------

head_size, head_positions = survey["warping_head"]
hx, hy, hz = head_positions[0]

head_radius = (head_size[0]+head_size[1])*.25
head_bottom = hz-head_size[2]*.5

flange_size, flange_positions = survey["head_flanges"]
flange_radius = (flange_size[0]+flange_size[1])*.25
flange_h = flange_size[2]

head_profile = [
    (head_bottom, .159, DARKSTEEL),
    (.005, .161, DARKSTEEL),
    (.022, .161, DARKSTEEL),
    (.025, .157, DARKSTEEL),
    (.025, .134, TOWER),
    (.034, .134, TOWER),
    (.059, .136, TOWER),
    (.077, .134, TOWER),
    (.098, .130, TOWER),
    (.987, .130, TOWER),
    (1.015, .135, TOWER),
    (1.035, .142, CAST),
    (1.068, .142, CAST),
    (1.083, .134, OIL),
    (1.096, .123, DARKSTEEL),
    (1.113, .123, DARKSTEEL)
]

for j, (x, y, z) in enumerate(flange_positions):
    a = flange_h*.5

    head_profile.extend([
        (z-a,       .136, DARKSTEEL),
        (z-a+.008,  .168, INOX),
        (z-a+.017,  flange_radius-.008, RIM),
        (z-a+.028,  flange_radius, RIM),
        (z+a-.026,  flange_radius, RIM),
        (z+a-.014,  flange_radius-.009, INOX),
        (z+a-.006,  .163, INOX),
        (z+a,       .136, DARKSTEEL)
    ])

    if j == 0:
        head_profile.extend([
            (z+a+.004, .127, DARKSTEEL),
            (z+a+.016, .127, DARKSTEEL)
        ])

turned(
    (hx, hy, 0.), 'Z',
    head_profile,
    1., 20, 2.35,
    phase=.026,
    cap_mats=(DARKSTEEL, DARKSTEEL),
    max_segments=34,
    work=(1.230, .112, 1.)
)

for i in range(6):
    angle = TAU*i/6.+.21
    bolt(
        (hx+.147*math.cos(angle),
         hy+.147*math.sin(angle), .025),
        'Z', 1., .0098, .012,
        FASTENER, .5, .66
    )

cylinder(
    (hx, hy, 1.338), 'Z',
    .077, .017,
    DARKSTEEL, 1., 16, .73
)

bolt(
    (hx, hy, 1.3465),
    'Z', 1., .040, .016,
    FASTENER, 1., 1.06
)

# ---------------------------------------------------------------------------
# Lower fixed marker post only
#
# The upper accessory starts at the exact mating plane z = 1.820 m.
# ---------------------------------------------------------------------------

marker_size, marker_positions = survey["marker"]
mx, my, mz = marker_positions[0]
marker_r = marker_size[0]*.5
marker_cut = 1.820

turned(
    (mx, my, 0.), 'Z',
    [
        (.000, .0560, DARKSTEEL),
        (.017, .0560, DARKSTEEL),
        (.021, .0530, DARKSTEEL),
        (.021, .0350, MAST),
        (.036, .0350, MAST),
        (.067, .0340, MAST),
        (.086, marker_r, MAST),
        (1.778, marker_r, MAST),
        (1.795, .0330, CAST),
        (1.813, .0330, CAST),
        (marker_cut, .0300, DARKSTEEL)
    ],
    .5, 12, 1.04,
    phase=.137,
    cap_mats=(DARKSTEEL, DARKSTEEL),
    max_segments=20
)

for i in range(4):
    angle = PI*.25+i*PI*.5
    bolt(
        (mx+.045*math.cos(angle),
         my+.045*math.sin(angle), .021),
        'Z', 1., .0067, .009,
        FASTENER, .3, .36
    )

# ---------------------------------------------------------------------------
# Exact triangle allocation
#
# All required solids are included before refinement. Remaining triangles
# purchase additional curvature, rolled plate edges and fastener detail.
# ---------------------------------------------------------------------------

base_cost = sum(job["options"][0][0] for job in jobs)

if base_cost > LIMIT:
    raise RuntimeError(
        "Minimum construction requires %d triangles" % base_cost
    )

used = base_cost

while True:
    best_index = None
    best_extra = 0
    best_score = -1.

    for index, job in enumerate(jobs):
        level = job["level"]
        options = job["options"]

        if level+1 >= len(options):
            continue

        extra = options[level+1][0]-options[level][0]

        if extra <= 0 or used+extra > LIMIT:
            continue

        priority = options[level+1][1]
        score = priority/(extra**.25)

        if score > best_score:
            best_score = score
            best_index = index
            best_extra = extra

    if best_index is None:
        break

    jobs[best_index]["level"] += 1
    used += best_extra

for job in jobs:
    choice = job["options"][job["level"]]
    job["builder"](choice[2])

if triangle_count != used:
    raise RuntimeError(
        "Triangle allocation mismatch: built %d, expected %d"
        % (triangle_count, used)
    )

if triangle_count > LIMIT:
    raise RuntimeError("Triangle budget exceeded")

# ---------------------------------------------------------------------------
# Final single object and baking attributes
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_mats[i]
    polygon.use_smooth = True

def vector_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT_VECTOR',
        domain='POINT'
    )
    attribute.data.foreach_set(
        "vector",
        [component for v in values for component in v]
    )

def float_attribute(name, domain, values):
    attribute = mesh.attributes.new(
        name=name,
        type='FLOAT',
        domain=domain
    )
    attribute.data.foreach_set("value", values)

float_attribute("detail", 'FACE', face_detail)
vector_attribute("fabrication_local", local_data)
vector_attribute("fabrication_extent", extent_data)
vector_attribute("fabrication_joint", joint_data)
vector_attribute("turning_work", work_data)
float_attribute("turning_axis_m", 'POINT', axial_data)

if len(mesh.loops) != len(loop_normals):
    raise RuntimeError("Corner normal count mismatch")

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) != triangle_count:
    raise RuntimeError("Unexpected final tessellation")

if len(mesh.loop_triangles) > LIMIT:
    raise RuntimeError("Final mesh exceeds 12000 triangles")

# Check closed topology without modifying mesh attributes or custom normals.
check = bmesh.new()
check.from_mesh(mesh)

if any(not edge.is_manifold for edge in check.edges):
    check.free()
    raise RuntimeError("Non-manifold fabrication edge")

if any(not edge.is_contiguous for edge in check.edges):
    check.free()
    raise RuntimeError("Inconsistent face winding")

check.free()

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0., 0., 0.)
obj.rotation_euler = (0., 0., 0.)
obj.scale = (1., 1., 1.)

# One static mesh in ship coordinates.
# No landing box, lever stand, upper marker, UVs or auxiliary objects.
