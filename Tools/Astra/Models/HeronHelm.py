import bpy
import bmesh
import math
import random
from mathutils import Vector

# HeronHelm
# Ship coordinates, metres. The operator looks towards -Y.
# All construction is accumulated into one closed-component mesh.
# No transforms, UV maps, external resources or modifiers are required.

random.seed(18669)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))

verts = []
faces = []
face_mats = []
face_detail = []
face_rub = []
face_smooth = []
materials = []
triangle_count = 0
LIMIT = 12000


# ---------------------------------------------------------------------------
# Materials. All colour calculations are in linear RGB.
# The face attribute rub increases the probability of exposed material
# on rolled edges, steel lips, corners and contact surfaces.
# ---------------------------------------------------------------------------

def colour(h):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else
                 ((v + 0.055) / 1.055) ** 2.4 for v in rgb) + (1.0,)


def make_material(name, dark, light, metallic, roughness,
                  kind="paint", scale=1.0, grain=(1, 1, 1)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = colour(light)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    def node(t, x, y):
        a = nodes.new(t)
        a.location = (x, y)
        return a

    def wire(a, b):
        links.new(a, b)

    def put(sock, value):
        if isinstance(value, (float, int, tuple, list)):
            sock.default_value = value
        else:
            wire(value, sock)

    def arithmetic(op, a, b, x=0, y=0, clamp=False):
        n = node("ShaderNodeMath", x, y)
        n.operation = op
        n.use_clamp = clamp
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def mix(f, a, b, x, y):
        n = node("ShaderNodeMixRGB", x, y)
        n.blend_type = 'MIX'
        put(n.inputs[0], f)
        put(n.inputs[1], colour(a) if isinstance(a, str) else a)
        put(n.inputs[2], colour(b) if isinstance(b, str) else b)
        return n.outputs[0]

    def ramp(f, lo, hi, x, y):
        n = node("ShaderNodeValToRGB", x, y)
        n.color_ramp.interpolation = 'EASE'
        n.color_ramp.elements[0].position = lo
        n.color_ramp.elements[0].color = (0, 0, 0, 1)
        n.color_ramp.elements[1].position = hi
        n.color_ramp.elements[1].color = (1, 1, 1, 1)
        put(n.inputs[0], f)
        return n.outputs["Color"]

    tc = node("ShaderNodeTexCoord", -1700, 340)
    obj = tc.outputs["Object"]

    def stretched(vec, factors, x, y):
        n = node("ShaderNodeVectorMath", x, y)
        n.operation = 'MULTIPLY'
        put(n.inputs[0], vec)
        n.inputs[1].default_value = factors
        return n.outputs[0]

    def noise(vec, freq, detail, rough, distortion, x, y):
        n = node("ShaderNodeTexNoise", x, y)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = freq
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    coord = stretched(obj, grain, -1500, 350)
    broad = noise(coord, 2.65 * scale, 4.0, .64, .18, -1280, 680)
    middle = noise(coord, 23.0 * scale, 4.0, .71, .35, -1280, 360)
    fine = noise(obj, 214.0 * scale, 2.5, .66, .12, -1280, 60)

    broad_weight = arithmetic('MULTIPLY', broad, .65, -1000, 700)
    mid_weight = arithmetic('MULTIPLY', middle, .35, -1000, 540)
    tone = arithmetic('ADD', broad_weight, mid_weight, -800, 620)
    tone = ramp(tone, .26, .73, -610, 620)
    base = mix(tone, dark, light, -350, 650)

    attr = node("ShaderNodeAttribute", -1260, -240)
    attr.attribute_name = "rub"
    rub = attr.outputs["Fac"]

    variable_rough = arithmetic('MULTIPLY', middle, .16, -700, -560)
    variable_rough = arithmetic('ADD', variable_rough,
                                max(.02, roughness - .08), -480, -560)
    metal = metallic
    bump_height = fine
    bump_strength = .23
    bump_distance = .00042

    if kind in ("paint", "enamel", "steel", "brass"):
        # Stretched local noise gives vertical oxidised and saline streaks.
        dripvec = stretched(obj, (8.7, 8.7, .57), -1510, -500)
        drips = noise(dripvec, 5.8, 3.5, .63, .68, -1270, -560)
        drips = ramp(drips, .62, .79, -1020, -560)

        edge = arithmetic('MULTIPLY', rub, .255, -1000, -180)
        broken = arithmetic('MULTIPLY', fine, .23, -1000, 100)
        islands = arithmetic('MULTIPLY', middle, .77, -1000, 260)
        broken = arithmetic('ADD', broken, islands, -790, 200)
        broken = arithmetic('ADD', broken, edge, -600, 180)
        chips = ramp(broken, .692, .765, -380, 190)

        stain = arithmetic('MULTIPLY', drips, .25, -780, -370)
        stain = arithmetic('MULTIPLY', stain, broad, -570, -350)

        if kind in ("paint", "enamel"):
            oxide = mix(middle, "#492b20", "#98603a", -200, 45)
            bare = mix(fine, "#62635b", "#a7aaa0", -200, -105)
            exposed = mix(ramp(fine, .43, .65, 0, -80),
                          oxide, bare, 220, 55)
            if kind == "enamel":
                chips = arithmetic('MULTIPLY', chips, .59, 0, 215)
            base = mix(stain, base, "#654530", 0, 530)
            base = mix(chips, base, exposed, 425, 440)
            metal = arithmetic('MULTIPLY', chips, .62, 420, 140)
            variable_rough = arithmetic(
                'ADD', variable_rough,
                arithmetic('MULTIPLY', chips, .13, 170, -390),
                420, -350, True)
        else:
            corrosion = arithmetic('MULTIPLY', chips, .52, 0, 220)
            tarnish = "#685035" if kind == "brass" else "#694a35"
            base = mix(corrosion, base, tarnish, 215, 420)
            base = mix(stain, base, "#846144", 420, 400)
            polish = arithmetic('MULTIPLY', rub, .105, 0, -450)
            variable_rough = arithmetic('SUBTRACT', variable_rough,
                                        polish, 280, -450, True)

        salt = ramp(fine, .681, .79, -350, -700)
        salt = arithmetic('MULTIPLY', salt, .105, -100, -700)
        base = mix(salt, base, "#d4d1b8", 660, 445)
        bump_height = arithmetic(
            'ADD', fine,
            arithmetic('MULTIPLY', middle, .42, 140, -630),
            430, -620)

    elif kind == "wood":
        # Long grain, broken varnish, dark pores and rubbed blond edges.
        grainvec = stretched(obj, grain, -1500, -450)
        fibres = noise(grainvec, 64.0, 3.0, .59, 1.65, -1270, -440)
        pores = ramp(fibres, .33, .65, -1010, -440)
        grain_amount = arithmetic('MULTIPLY', pores, .39, -790, -300)
        base = mix(grain_amount, base, "#342318", -100, 430)
        worn = arithmetic('MULTIPLY', rub, .34, -800, -100)
        worn = arithmetic('ADD', worn, middle, -580, -90)
        worn = ramp(worn, .65, .92, -360, -90)
        worn = arithmetic('MULTIPLY', worn, .62, -100, -90)
        base = mix(worn, base, "#ba9061", 220, 420)
        bump_height = arithmetic(
            'ADD', fibres,
            arithmetic('MULTIPLY', fine, .52, -300, -370),
            150, -400)
        bump_strength = .26
        bump_distance = .00055

    elif kind == "leather":
        pores = noise(obj, 385, 2.2, .71, .35, -1010, -350)
        contact = ramp(broad, .38, .68, -770, -230)
        contact = arithmetic('MULTIPLY', contact, .46, -550, -230)
        base = mix(contact, base, "#785542", 60, 470)
        variable_rough = arithmetic(
            'SUBTRACT', variable_rough,
            arithmetic('MULTIPLY', contact, .24, 0, -410),
            260, -450, True)
        bump_height = arithmetic('ADD', pores, fine, 120, -260)
        bump_distance = .00025
        bump_strength = .29

    elif kind == "rubber":
        bump_distance = .00027
        bump_strength = .19

    elif kind == "blank":
        # Deliberately uninterrupted face, ready for the game's decal.
        bump_strength = 0.0
        variable_rough = arithmetic(
            'ADD', roughness - .012,
            arithmetic('MULTIPLY', fine, .024, -200, -490),
            170, -490)

    bs = node("ShaderNodeBsdfPrincipled", 1100, 280)
    out = node("ShaderNodeOutputMaterial", 1400, 280)
    put(bs.inputs["Base Color"], base)
    put(bs.inputs["Metallic"], metal)
    put(bs.inputs["Roughness"], variable_rough)

    if bump_strength > 0:
        bump = node("ShaderNodeBump", 850, -150)
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = bump_distance
        put(bump.inputs["Height"], bump_height)
        wire(bump.outputs["Normal"], bs.inputs["Normal"])

    wire(bs.outputs["BSDF"], out.inputs["Surface"])
    materials.append(mat)
    return len(materials) - 1


cream = make_material("Wheelhouse | old ivory enamel",
                      "#928e77", "#d3cbb1", 0, .47, "paint")
green = make_material("Bilge green | baked steel",
                      "#384c48", "#76847a", 0, .49, "paint")
navy = make_material("Heron blue | machinery enamel",
                     "#182935", "#354c59", 0, .43, "enamel")
case = make_material("Electronics | graphite casting",
                     "#202727", "#424843", 0, .49, "enamel")
black = make_material("Bakelite | dark charcoal",
                      "#111515", "#303532", 0, .43, "rubber")
rubber = make_material("Cable jackets | vulcanised rubber",
                       "#0d1111", "#242a28", 0, .62, "rubber")
steel = make_material("Stainless | brushed and handled",
                      "#666f70", "#b9bdb5", .84, .31, "steel")
iron = make_material("Steel | phosphate and old grease",
                     "#333a39", "#646860", .73, .47, "steel")
brass = make_material("Binnacle | aged naval brass",
                      "#78572e", "#bda16a", .77, .35, "brass")
wood = make_material("Teak | worn longitudinal varnish",
                     "#51311d", "#99683d", 0, .39, "wood",
                     1.0, (.35, 5.2, 5.8))
wood_v = make_material("Teak | upright grain",
                       "#492e20", "#845637", 0, .44, "wood",
                       1.0, (5.6, 5.1, .34))
wood_top = make_material("Chart bench | bleached hardwood",
                         "#805b37", "#bd9461", 0, .46, "wood",
                         .95, (.39, 5.4, 6.2))
leather = make_material("Helm | hand-polished brown hide",
                        "#231915", "#503528", 0, .48, "leather")
red = make_material("Control | worn oxblood resin",
                    "#54251d", "#9a4b35", 0, .35, "rubber")
screen = make_material("Blank | dark marine display",
                       "#101d20", "#132327", .08, .24, "blank")
sounder = make_material("Blank | echo sounder",
                        "#152023", "#19292a", .06, .26, "blank")
dial = make_material("Blank | aged ivory instrument bed",
                     "#c2bda3", "#c9c4aa", 0, .45, "blank")
radio_screen = make_material("Blank | radio LCD",
                             "#26342d", "#2e3e35", .04, .29, "blank")
chart = make_material("Blank | chart insert",
                      "#aa9e7e", "#b6aa8b", 0, .64, "blank")
panel_blank = make_material("Blank | lower instrument insert",
                            "#28322f", "#303b37", .05, .42, "blank")


# ---------------------------------------------------------------------------
# Mesh construction. Every section is ordered anticlockwise as seen from
# the positive end of its extrusion axis. Caps and sidewalls share vertices.
# ---------------------------------------------------------------------------

def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, material, detail=1.0, rub=0.0, smooth=False):
    global triangle_count
    indices = tuple(indices)
    if len(indices) < 3:
        return
    faces.append(indices)
    face_mats.append(material)
    face_detail.append(float(detail))
    face_rub.append(float(rub))
    face_smooth.append(bool(smooth))
    triangle_count += len(indices) - 2


def basis(axis):
    if axis == 'Y':
        return X, -Z, Y
    if axis == '-Y':
        return X, Z, -Y
    if axis == 'X':
        return Y, Z, X
    if axis == '-X':
        return Y, -Z, -X
    if axis == '-Z':
        return X, -Y, -Z
    return X, Y, Z


def choose(seq, i):
    if isinstance(seq, (tuple, list)):
        return seq[min(i, len(seq) - 1)]
    return seq


def loft(rings, material, detail=1.0, rub=.05, smooth=False,
         back=None, front=None, back_detail=.22, front_detail=None,
         closed=False):
    ids = [[vertex(p) for p in ring] for ring in rings]
    count = len(ids[0])
    if not closed:
        face(reversed(ids[0]),
             choose(material, 0) if back is None else back,
             back_detail, .015)
    steps = len(ids) if closed else len(ids) - 1
    for j in range(steps):
        a = ids[j]
        b = ids[(j + 1) % len(ids)]
        for i in range(count):
            k = (i + 1) % count
            face((a[i], a[k], b[k], b[i]),
                 choose(material, j), choose(detail, j),
                 choose(rub, j), choose(smooth, j))
    if not closed:
        face(ids[-1],
             choose(material, len(ids) - 2) if front is None else front,
             choose(detail, len(ids) - 2) if front_detail is None
             else front_detail, .035)


def rectangle(w, h, cut=0.0):
    a, b = w * .5, h * .5
    if cut <= 0:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    c = min(cut, a * .81, b * .81)
    return [(-a + c, -b), (a - c, -b),
            (a, -b + c), (a, b - c),
            (a - c, b), (-a + c, b),
            (-a, b - c), (-a, -b + c)]


def rect_ring(origin, axis, w, h, depth, cut=0):
    u, v, a = basis(axis)
    c = Vector(origin) + a * depth
    return [c + u * p + v * q for p, q in rectangle(w, h, cut)]


def box(c, size, mat, cut=0.0, bevel=0.0, axis='Y',
        detail=1.0, rub=.12, back_detail=.22):
    sx, sy, sz = size
    if axis in ('Y', '-Y'):
        w, h, d = sx, sz, sy
    elif axis in ('X', '-X'):
        w, h, d = sy, sz, sx
    else:
        w, h, d = sx, sy, sz
    b = min(bevel, d * .38, w * .18, h * .18)
    if b > .00001:
        cut_inner = max(.0002, cut - b * .45) if cut else 0
        sections = [
            (w - 2*b, h - 2*b, -d/2, cut_inner),
            (w, h, -d/2 + b, cut),
            (w, h, d/2 - b, cut),
            (w - 2*b, h - 2*b, d/2, cut_inner)
        ]
        abrasion = [rub * .66, rub, min(1, rub + .55)]
    else:
        sections = [(w, h, -d/2, cut), (w, h, d/2, cut)]
        abrasion = rub
    rings = [rect_ring(c, axis, *s) for s in sections]
    loft(rings, mat, detail, abrasion, back_detail=back_detail)


def round_ring(origin, axis, depth, radius, n, phase=0):
    u, v, a = basis(axis)
    c = Vector(origin) + a * depth
    return [c + radius * (u * cos(phase + TAU*i/n) +
                          v * sin(phase + TAU*i/n)) for i in range(n)]


def turned(origin, axis, profile, n, mat, detail=1.0,
           rub=.2, top=None, phase=0, back_detail=.22):
    rings = [round_ring(origin, axis, d, r, n, phase) for d, r in profile]
    smooth = []
    for i in range(len(profile)-1):
        d1, r1 = profile[i]
        d2, r2 = profile[i+1]
        smooth.append(abs(d2-d1) > abs(r2-r1) * .32)
    loft(rings, mat, detail, rub, smooth,
         front=top, back_detail=back_detail)


def cylinder(c, diameter, length, axis, mat, n=12,
             detail=1.0, rub=.3, phase=0):
    turned(c, axis, [(-length/2, diameter/2),
                     (length/2, diameter/2)],
           n, mat, detail, rub, phase=phase)


def rod(a, b, radius, mat, n=8, detail=.8, rub=.3):
    a, b = Vector(a), Vector(b)
    t = (b-a).normalized()
    u = t.orthogonal().normalized()
    v = t.cross(u).normalized()
    rings = [[p + radius * (u*cos(TAU*i/n) + v*sin(TAU*i/n))
              for i in range(n)] for p in (a, b)]
    loft(rings, mat, detail, rub, True)


def tube(points, radius, mat, n=7, detail=1.0, rub=.3,
         closed=False, reference=None):
    p = [Vector(q) for q in points]
    rings = []
    u = None
    for j, q in enumerate(p):
        if closed:
            tangent = (p[(j+1) % len(p)] - p[j-1]).normalized()
        elif j == 0:
            tangent = (p[1]-q).normalized()
        elif j == len(p)-1:
            tangent = (q-p[j-1]).normalized()
        else:
            tangent = ((q-p[j-1]).normalized() +
                       (p[j+1]-q).normalized()).normalized()
        if u is None:
            u = Vector(reference) if reference is not None else tangent.orthogonal()
        u = u - tangent * u.dot(tangent)
        if u.length < .00001:
            u = tangent.orthogonal()
        u.normalize()
        v = tangent.cross(u).normalized()
        r = choose(radius, j)
        rings.append([q + r*(u*cos(TAU*i/n) + v*sin(TAU*i/n))
                      for i in range(n)])
    loft(rings, mat, detail, rub, True, closed=closed)


def rectangular_instrument(x, z, w, h, y_face, y_back,
                           rim, lip, housing, insert, trim,
                           detail=1.0):
    # The last cap is the entire specified, perfectly planar blank.
    origin = (x, 0, z)
    sections = [
        (w + 2*rim, h + 2*rim, y_back),
        (w + 2*rim, h + 2*rim, y_face + lip*.30),
        (w + 2*rim - .006, h + 2*rim - .006, y_face + lip),
        (w + .005, h + .005, y_face + lip),
        (w, h, y_face)
    ]
    rings = [rect_ring(origin, 'Y', a, b, y) for a, b, y in sections]
    loft(rings, [housing, housing, trim, black],
         detail, [.13, .82, .55, .18],
         front=insert, front_detail=detail)


def round_instrument(x, z, diameter, outside, n):
    r, R = diameter/2, outside/2
    p = [(-15.012, R-.003),
         (-14.966, R),
         (-14.949, R-.003),
         (-14.949, r+.002),
         (-14.955, r)]
    turned((x, 0, z), 'Y', p, n,
           [black, iron, steel, black], 1.0,
           [.10, .50, .83, .12], top=dial)


def handle(x, y, z, span, vertical=False, mat=steel, radius=.009):
    # Bent bar entering the cabinet at both ends.
    coords = [(-span/2, -.019), (-span/2, -.005),
              (-span/2+.012, .009), (span/2-.012, .009),
              (span/2, -.005), (span/2, -.019)]
    if vertical:
        pts = [(x, y+d, z+s) for s, d in coords]
        ref = X
    else:
        pts = [(x+s, y+d, z) for s, d in coords]
        ref = Z
    tube(pts, radius, mat, 6, 1.0, .88, reference=ref)


# Fasteners are queued so their tessellation can use the remaining budget.
fasteners = []


def screw(x, y, z, axis='Y', radius=.007, material=steel, detail=1.0):
    fasteners.append(((x, y, z), axis, radius, material, detail,
                      random.uniform(0, TAU)))


def corners(x, y, z, w, h, radius=.006, material=steel, detail=1.0):
    for i in (-1, 1):
        for k in (-1, 1):
            screw(x+i*w/2, y, z+k*h/2, 'Y', radius, material, detail)


# ---------------------------------------------------------------------------
# Twin cabinets, inset pedestal shoes, counter slabs and the raised dashboard.
# ---------------------------------------------------------------------------

cabinets = [
    (-.91, 1.59, 1.60, 1.52),
    (.86, 1.56, 1.57, 1.49)
]

for j, (x, width, topwidth, upperwidth) in enumerate(cabinets):
    box((x, -15.34, 1.130), (width-.028, .730, .090),
        iron, .014, axis='Z', detail=.60, rub=.57)
    box((x, -15.350, 1.573), (width, .730, .836),
        green, .013, axis='Z', detail=.72, rub=.35)
    box((x, -15.34, 2.010), (topwidth, .770, .060),
        wood_top, .018, .006, 'Z', 1.0, .52)
    box((x, -14.978, 1.969), (width-.025, .037, .044),
        wood, axis='Y', detail=1.0, rub=.63)

    # Front jambs and the lower sill are solid, individually fitted timber.
    for sign in (-1, 1):
        sx = x + sign*(width/2-.035)
        box((sx, -14.977, 1.568), (.049, .044, .810),
            wood_v, axis='Y', detail=1.0, rub=.50)
        for az in (1.217, 1.916):
            screw(sx, -14.9545, az, radius=.0075, material=brass)
    box((x, -14.978, 1.177), (width-.068, .038, .043),
        wood, axis='Y', detail=.82, rub=.64)

    # Protective steel rubbing strip on the plinth.
    box((x, -14.987, 1.128), (width-.065, .020, .043),
        iron, axis='Y', detail=.68, rub=.74)

    if j == 0:
        box((x, -15.19, 2.150), (upperwidth, .370, .240),
            wood, .014, axis='Z', detail=.84, rub=.36)
    else:
        # The real binnacle sits in an open semicircular cut-out at the
        # end of the dashboard, instead of being buried inside a box.
        x0, x1 = x-upperwidth/2, x+upperwidth/2
        outline = [(x0+.012, -15.375), (x1-.010, -15.375),
                   (x1, -15.365), (x1, -15.337)]
        for k in range(9):
            a = -PI/2 - PI*k/8
            outline.append((1.55 + .097*cos(a),
                            -15.24 + .097*sin(a)))
        outline.extend([(x1, -15.143), (x1, -15.017),
                        (x1-.012, -15.005), (x0+.012, -15.005),
                        (x0, -15.017), (x0, -15.363)])
        rings = [[Vector((a, b, h)) for a, b in outline]
                 for h in (2.030, 2.270)]
        loft(rings, wood, .96, .44, front=wood_top)

        box((.86, -15.008, 2.152), (1.463, .024, .216),
            navy, .010, axis='Y', detail=1.0, rub=.44)
        corners(.86, -14.9955, 2.152, 1.422, .179,
                .0065, brass)

# Raised chart-table fiddle rails, with the operator's edge kept clear.
for sx in (-1.688, -.132):
    box((sx, -15.362, 2.060), (.032, .702, .054),
        wood_v, .005, axis='Z', detail=1.0, rub=.83)
box((-.91, -15.700, 2.062), (1.564, .031, .058),
    wood, .006, axis='Z', detail=.88, rub=.80)
box((-.91, -15.528, 2.041), (1.496, .276, .005),
    wood_top, axis='Z', detail=1.0, rub=.11)

for xx in (-1.687, -.133):
    for yy in (-15.632, -15.100):
        screw(xx, yy, 2.087, 'Z', .0058, brass)

# The engine lever mounting bridge engages the inner cabinet wall.
box((.034, -15.081, 1.997), (.111, .135, .049),
    iron, .007, axis='Z', detail=.9, rub=.53)


# ---------------------------------------------------------------------------
# Chart storage, instrument drawers and access doors.
# ---------------------------------------------------------------------------

drawer_data = [
    (-1.285, 1.324, .718, .237, .215),
    (-.535, 1.324, .718, .237, .215),
    (.506, 1.431, .671, .480, .205),
    (1.214, 1.431, .671, .480, .205)
]

for i, (x, z, w, h, pull_width) in enumerate(drawer_data):
    box((x, -14.974, z), (w, .038, h),
        wood if i < 2 else wood_v,
        .009, axis='Y', detail=1.0, rub=.43)
    pull_z = z+.018 if i < 2 else z+.137
    handle(x, -14.956, pull_z, pull_width,
           mat=brass if i < 2 else steel, radius=.0087)
    corners(x, -14.9548, z, w-.044, h-.043,
            .0055, brass if i < 2 else iron)

# Surface-mounted door hinges, including rolled knuckles.
for x in (.189, 1.531):
    for z in (1.285, 1.565):
        box((x, -14.952, z), (.050, .012, .066),
            iron, axis='Y', detail=1.0, rub=.65)
        cylinder((x, -14.942, z), .015, .071, 'Z',
                 steel, 6, 1.0, .81)
        for dz in (-.019, .019):
            screw(x + (.014 if x < .5 else -.014),
                  -14.9457, z+dz, radius=.0044, material=steel)

# The large vertical chart insert retains the original flat decal field.
box((-.84, -14.966, 1.690), (1.220, .033, .430),
    wood, .014, axis='Y', detail=1.0, rub=.52)
rectangular_instrument(-.84, 1.69, .870, .300,
                       -14.940, -14.964, .022, .008,
                       wood, chart, brass)
for x in (-1.366, -.314):
    handle(x, -14.949, 1.690, .217, True, brass, .009)
    for z in (1.540, 1.840):
        screw(x, -14.949, z, radius=.007, material=brass)

# Three existing lower instrument faces.
for x in (.41, .78, 1.13):
    rectangular_instrument(x, 1.790, .310, .160,
                           -14.950, -14.990, .011, .006,
                           iron, panel_blank, steel)
    for dx in (-.159, .159):
        screw(x+dx, -14.944, 1.790, radius=.0044, material=iron)

# Breaker banks at the ends of both cabinets.
# The toggles and their boots are physical controls without markings.
for i, (x, z) in enumerate(((-1.548, 1.698), (1.469, 1.790))):
    box((x, -14.974, z), (.125 if i == 0 else .174,
                           .040, .317 if i == 0 else .171),
        navy, .009, axis='Y', detail=1.0, rub=.51)
    if i == 0:
        controls = [(x, z+d) for d in (-.105, -.035, .035, .105)]
        corners(x, -14.9538, z, .100, .282, .0052, brass)
    else:
        controls = [(x+u, z+v) for u in (-.038, .038)
                    for v in (-.036, .036)]
        corners(x, -14.9538, z, .147, .145, .0052, steel)
    for k, (cx, cz) in enumerate(controls):
        box((cx, -14.950, cz), (.034, .014, .039),
            black, axis='Y', detail=1.0, rub=.35)
        direction = -1 if (k+i) % 3 == 0 else 1
        rod((cx, -14.945, cz),
            (cx, -14.932, cz + direction*.0125),
            .0067, red if k == 0 else steel, 6, 1.0, .77)


# ---------------------------------------------------------------------------
# Radar and sounder in heavy cast housings with side pivot brackets.
# ---------------------------------------------------------------------------

display_data = [
    (-.58, -.57, sounder, [-.40, -.47, -.53, -.60, -.66, -.73]),
    (-1.26, -1.25, screen, [-1.08, -1.15, -1.21, -1.27, -1.34, -1.41])
]

for housing_x, fx, face_mat, key_xs in display_data:
    # The sloped-looking edge comes from the case chamfers.
    # The display itself stays exactly vertical.
    box((housing_x, -15.020, 2.210), (.600, .110, .410),
        case, .019, .007, 'Y', 1.0, .57)

    box((fx, -14.953, 2.210), (.604, .044, .405),
        black, .014, axis='Y', detail=1.0, rub=.32)

    rectangular_instrument(fx, 2.210, .570, .370,
                           -14.915, -14.962, .018, .008,
                           case, face_mat, black)

    # The key shelf sits below the decal field.
    box((fx, -14.936, 2.005), (.550, .058, .032),
        case, axis='Y', detail=1.0, rub=.51)
    for k, key_x in enumerate(key_xs):
        box((key_x, -14.905, 2.005), (.040, .012, .013),
            green if k == 0 else black,
            axis='Y', detail=1.0, rub=.64)

    for s in (-1, 1):
        px = housing_x+s*.309
        box((px, -15.056, 2.150), (.021, .128, .232),
            iron, .009, axis='X', detail=.94, rub=.55)
        cylinder((px+s*.002, -15.024, 2.224),
                 .055, .031, 'X', steel, 10, 1.0, .72)
        screw(px+s*.018, -15.024, 2.224,
              'X' if s == 1 else '-X', .011, iron)

    # Fasteners sit in the outer cast border.
    corners(fx, -14.9068, 2.210, .588, .387, .0045, iron)


# ---------------------------------------------------------------------------
# Five analog instrument bezels. The original pointers, graduations and
# printed dial information are intentionally omitted.
# ---------------------------------------------------------------------------

for x, outer, inner, segments in [
    (.83, .240, .210, 32),
    (.51, .150, .130, 24),
    (1.16, .150, .130, 24),
    (.29, .130, .110, 20),
    (1.40, .130, .110, 20)
]:
    round_instrument(x, 2.160, inner, outer, segments)

# Small knurled instrument adjustments on the dashboard top.
for x in (1.33, 1.07, .51, .29):
    turned((x, -15.09, 0), 'Z',
           [(2.264, .015), (2.280, .0195), (2.316, .0185)],
           8, [iron, black], 1.0, [.63, .55], top=black)


# ---------------------------------------------------------------------------
# Leather-wrapped wheel, five cast spokes and a steel steering boss.
# ---------------------------------------------------------------------------

wheel_x, wheel_y, wheel_z = .82, -14.910, 2.150

# A continuous closed sweep gives a round, properly shaded leather rim.
rim_points = []
rim_radii = []
for i in range(48):
    a = TAU*i/48
    rim_points.append((wheel_x+.240*cos(a), wheel_y,
                       wheel_z+.240*sin(a)))
    rim_radii.append(.01965 + .00035*cos(5*a+.35))
tube(rim_points, rim_radii, leather, 10, 1.0, .92,
     closed=True, reference=Y)

# The shaft passes through the original central instrument location.
cylinder((.82, -14.951, 2.150), .056, .103,
         'Y', iron, 14, .78, .42)

for k in range(5):
    a = PI/2 + TAU*k/5
    radial = Vector((cos(a), 0, sin(a)))
    transverse = Vector((sin(a), 0, -cos(a)))
    centre = Vector((wheel_x, wheel_y, wheel_z))
    shape = [(.025, -.019), (.064, -.021),
             (.195, -.0105), (.232, -.016),
             (.232, .016), (.195, .0105),
             (.064, .021), (.025, .019)]
    spoke_rings = []
    for dy, shrink in [(-.010, 1.0), (.005, 1.0), (.008, .79)]:
        spoke_rings.append([
            centre + radial*r + transverse*(s*shrink)
            + Y*(dy + .013*(1-r/.232))
            for r, s in shape
        ])
    loft(spoke_rings, [iron, steel], 1.0, [.40, .92],
         front=steel, back_detail=.65)

turned((wheel_x, 0, wheel_z), 'Y',
       [(-14.953, .039), (-14.915, .055),
        (-14.883, .053), (-14.877, .047)],
       20, [iron, steel, steel], 1.0, [.38, .73, .97], top=iron)

turned((wheel_x, 0, wheel_z), 'Y',
       [(-14.880, .035), (-14.869, .034), (-14.865, .030)],
       16, [brass, brass], 1.0, [.64, .93], top=black)

for k in range(5):
    a = PI/2 + TAU*k/5
    screw(wheel_x+.041*cos(a), -14.8765,
          wheel_z+.041*sin(a), 'Y', .0047, steel)


# ---------------------------------------------------------------------------
# Engine control, recessed compass and auxiliary heading instrument.
# ---------------------------------------------------------------------------

# A compact quadrant fixed in the inter-console gap.
q_outline = [(-.051, 1.963), (.051, 1.963), (.054, 2.052)]
for k in range(1, 8):
    a = k*PI/8
    q_outline.append((.054*cos(a), 2.052+.054*sin(a)))
q_outline.append((-.054, 2.052))

q_rings = [[Vector((xx, -15.075+u, h)) for u, h in q_outline]
           for xx in (-.041, .001)]
loft(q_rings, navy, 1.0, .66, front=iron)

cylinder((-.020, -15.075, 2.055), .044, .060,
         'X', steel, 10, 1.0, .77)
rod((-.020, -15.075, 2.056), (-.020, -15.041, 2.283),
    .011, steel, 10, 1.0, .85)

turned((-.020, -15.040, 0), 'Z',
       [(2.254, .021), (2.262, .041), (2.281, .049),
        (2.308, .047), (2.324, .032)],
       12, [iron, red, red, red], 1.0,
       [.62, .74, .88, .74], top=red)

# The compass is short and broad, with a rolled brass retaining ring.
compass_x, compass_y = 1.55, -15.24
turned((compass_x, compass_y, 0), 'Z',
       [(2.035, .077), (2.047, .085), (2.076, .085),
        (2.097, .077), (2.154, .079)],
       20, [iron, brass, brass, navy], 1.0,
       [.52, .75, .81, .37], top=navy)
turned((compass_x, compass_y, 0), 'Z',
       [(2.147, .079), (2.172, .080),
        (2.185, .074), (2.185, .067), (2.178, .065)],
       24, [brass, brass, brass, black], 1.0,
       [.72, .86, .92, .20], top=dial)

for a in (0, PI/2, PI, 3*PI/2):
    screw(compass_x+.071*cos(a), compass_y+.071*sin(a),
          2.185, 'Z', .0041, brass)

# Existing small circular instrument at the inboard end of the console.
turned((.12, -15.26, 0), 'Z',
       [(2.266, .050), (2.281, .055), (2.341, .055),
        (2.350, .049), (2.350, .044), (2.345, .042)],
       16, [iron, case, steel, steel, black],
       .92, [.38, .31, .65, .80, .16], top=dial)


# ---------------------------------------------------------------------------
# Overhead communications console and mounting flanges.
# ---------------------------------------------------------------------------

box((.77, -15.24, 3.080), (1.480, .430, .290),
    cream, .019, .007, 'Y', .51, .44)

for x in (.105, 1.435):
    box((x, -15.246, 3.227), (.105, .323, .033),
        green, .009, axis='Z', detail=.27, rub=.46)

box((.77, -15.028, 3.071), (1.419, .021, .247),
    navy, .009, axis='Y', detail=.77, rub=.52)

radio_banks = [
    (1.22, (1.38, 1.06), (1.29, 1.25, 1.20, 1.16)),
    (.78, (.94, .62), (.85, .80, .76, .72)),
    (.34, (.49, .18), (.41, .36, .32, .28))
]

for cx, knobs, buttons in radio_banks:
    box((cx, -15.010, 3.060), (.410, .040, .190),
        case, .009, axis='Y', detail=.84, rub=.51)

    rectangular_instrument(cx, 3.090, .220, .080,
                           -14.980, -15.001, .008, .005,
                           black, radio_screen, iron, .90)

    for k, x in enumerate(knobs):
        turned((x, 0, 3.070), 'Y',
               [(-15.000, .031), (-14.981, .035),
                (-14.941, .032)],
               10, [iron, black], .93, [.68, .67], top=black)

    for k, x in enumerate(buttons):
        cylinder((x, -14.985, 3.020), .027, .020,
                 'Y', red if k == 0 and cx == 1.22 else black,
                 8, .94, .67)

    corners(cx, -14.9897, 3.060, .380, .161, .0053, steel, .86)


# ---------------------------------------------------------------------------
# VHF microphone with a continuous spring-coiled handset lead.
# ---------------------------------------------------------------------------

box((1.470, -15.030, 2.680), (.080, .060, .180),
    black, .015, .005, 'Y', 1.0, .53)

# Grip switch on the side and the physical grille ribs.
box((1.428, -15.027, 2.669), (.012, .035, .069),
    rubber, .004, axis='X', detail=1.0, rub=.74)

for z in (2.710, 2.720, 2.730, 2.740, 2.750):
    box((1.470, -14.998, z), (.059, .009, .004),
        case, axis='Y', detail=1.0, rub=.32)

# The cord enters both the handset strain relief and the radio housing.
cylinder((1.470, -15.030, 2.766), .026, .027,
         'Z', rubber, 8, .90, .25)
cylinder((1.470, -15.030, 2.954), .032, .037,
         'Z', iron, 8, .82, .37)

coil = [(1.470, -15.030, 2.758),
        (1.483, -15.030, 2.765)]
for k in range(71):
    t = k / 70.0
    a = TAU*7*t
    coil.append((1.470+.021*cos(a),
                 -15.030+.021*sin(a),
                 2.772+.176*t))
coil.extend([(1.481, -15.030, 2.955),
             (1.470, -15.030, 2.961)])
tube(coil, .0044, rubber, 5, .88, .28, reference=X)


# ---------------------------------------------------------------------------
# Twin overhead handrails. Their centre lines, ends and ceiling connections
# are retained in the original ship coordinates.
# ---------------------------------------------------------------------------

rail_stations = (-12.85, -14.14, -15.84)

for x in (-1.92, 1.92):
    cylinder((x, -14.340, 3.060), .050, 3.010,
             'Y', steel, 12, .51, .84)
    for y in rail_stations:
        cylinder((x, y, 3.160), .049, .190,
                 'Z', steel, 8, .38, .57)
        cylinder((x, y, 3.079), .061, .029,
                 'Z', iron, 8, .45, .43)
        cylinder((x, y, 3.246), .081, .018,
                 'Z', green, 10, .28, .46)
        for dx in (-.029, .029):
            screw(x+dx, y, 3.2368, '-Z', .0053, steel, .28)


# ---------------------------------------------------------------------------
# Flush deck access cover and its recessed lifting bar.
# ---------------------------------------------------------------------------

box((1.480, -13.400, 1.070), (.880, .960, .040),
    iron, .028, .004, 'Z', 1.0, .77)
box((1.480, -13.400, 1.080), (.790, .870, .040),
    green, .021, .004, 'Z', 1.0, .79)

box((1.480, -13.400, 1.1006), (.080, .220, .003),
    rubber, .010, axis='Z', detail=1.0, rub=.24)
box((1.480, -13.400, 1.108), (.040, .180, .013),
    steel, .005, axis='Z', detail=1.0, rub=.95)
for y in (-13.474, -13.326):
    box((1.480, y, 1.104), (.051, .027, .011),
        iron, axis='Z', detail=1.0, rub=.69)

for dx, dy in [(-.355, -.393), (.355, -.393),
               (-.355, .393), (.355, .393),
               (-.355, 0), (.355, 0), (0, -.393), (0, .393)]:
    screw(1.480+dx, -13.400+dy, 1.100,
          'Z', .009, steel, 1.0)


# ---------------------------------------------------------------------------
# Cable glands and dressed equipment cables. Ends penetrate the fittings.
# ---------------------------------------------------------------------------

cable_runs = [
    [(-1.403, -15.070, 2.309),
     (-1.403, -15.121, 2.310),
     (-1.426, -15.172, 2.301),
     (-1.459, -15.227, 2.289),
     (-1.474, -15.296, 2.287),
     (-1.474, -15.341, 2.274),
     (-1.474, -15.341, 2.257)],
    [(-.458, -15.071, 2.319),
     (-.458, -15.121, 2.321),
     (-.434, -15.177, 2.315),
     (-.397, -15.217, 2.303),
     (-.377, -15.273, 2.293),
     (-.377, -15.325, 2.280),
     (-.377, -15.325, 2.258)],
    [(-1.093, -15.070, 2.304),
     (-1.093, -15.123, 2.305),
     (-1.064, -15.180, 2.297),
     (-1.037, -15.256, 2.287),
     (-1.037, -15.314, 2.280),
     (-1.037, -15.329, 2.259)]
]

for i, pts in enumerate(cable_runs):
    radius = (.0085, .0075, .0065)[i]
    tube(pts, radius, rubber, 7, .68, .17, reference=X)
    x0, y0, z0 = pts[0]
    x1, y1, z1 = pts[-1]
    cylinder((x0, -15.082, z0), .029, .027,
             'Y', iron, 8, .67, .34)
    cylinder((x1, y1, 2.274), .028, .019,
             'Z', iron, 8, .67, .38)


# ---------------------------------------------------------------------------
# Budgeted finishing details. Major silhouette and decal geometry above
# always takes precedence over hidden fittings or fastener tessellation.
# ---------------------------------------------------------------------------

# Add the pull escutcheons where they will be seen close to the operator.
for i, (x, z, w, h, span) in enumerate(drawer_data):
    pull_z = z+.018 if i < 2 else z+.137
    for dx in (-span/2, span/2):
        if triangle_count + 28 + len(fasteners)*20 <= LIMIT:
            cylinder((x+dx, -14.955, pull_z), .027, .009,
                     'Y', brass if i < 2 else steel, 8, 1.0, .83)

# Drawer locks and two pairs of hinge plates.
for x, z in [(-1.285, 1.249), (-.535, 1.249),
             (.506, 1.303), (1.214, 1.303)]:
    if triangle_count + 44 + len(fasteners)*20 <= LIMIT:
        turned((x, 0, z), 'Y',
               [(-14.961, .016), (-14.950, .016),
                (-14.946, .012)],
               8, [brass, brass], 1.0, [.69, .88], top=iron)

# Contact collars at the upright handrail welds.
for x in (-1.92, 1.92):
    for y in rail_stations:
        if triangle_count + 28 + len(fasteners)*20 <= LIMIT:
            cylinder((x, y, 3.218), .056, .021,
                     'Z', steel, 8, .30, .54)

# Use the remaining allowance first on high-priority visible fasteners.
# Every fastener is a capped metal solid, seated into its mounting surface.
fasteners.sort(key=lambda item: -item[4])

for j, (p, axis, radius, mat, detail, phase) in enumerate(fasteners):
    remaining = LIMIT - triangle_count
    left = len(fasteners)-j

    if remaining < 16:
        break

    # A two-ring N-sided fastener uses 4*N-4 triangles.
    # A rolled three-ring fastener uses 6*N-4 triangles.
    allowance = remaining // left

    if allowance >= 44 and detail >= .7:
        n = min(10, (allowance+4)//6)
        profile = [(-.0038, radius*.91),
                   (.0016, radius),
                   (.0037, radius*.75)]
    else:
        n = min(10, max(5, (allowance+4)//4))
        profile = [(-.0032, radius),
                   (.0028, radius*.84)]

    cost = 2*n*len(profile)-4
    if cost > remaining:
        continue
    turned(p, axis, profile, n, mat, detail,
           [.60, .89], top=mat, phase=phase,
           back_detail=.18)


# ---------------------------------------------------------------------------
# Construct one static asset with face-domain baking priorities.
# ---------------------------------------------------------------------------

assert triangle_count <= LIMIT, (
    "HeronHelm exceeds the triangle budget: %d" % triangle_count
)

mesh = bpy.data.meshes.new("HeronHelm")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
rub_attr = mesh.attributes.new(name="rub", type='FLOAT', domain='FACE')

# Reacquire both attributes after creating the second custom-data layer.
detail_attr = mesh.attributes["detail"]
rub_attr = mesh.attributes["rub"]

detail_attr.data.foreach_set("value", face_detail)
rub_attr.data.foreach_set("value", face_rub)
mesh.polygons.foreach_set("material_index", face_mats)
mesh.polygons.foreach_set("use_smooth", face_smooth)

# Recalculate each disconnected closed shell consistently. This also
# protects concave dashboard and throttle-quadrant cap orientation.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= LIMIT
assert len(mesh.uv_layers) == 0
assert mesh.attributes.get("detail") is not None

obj = bpy.data.objects.new("HeronHelm", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj["triangles"] = len(mesh.loop_triangles)
obj["coordinate_system"] = "Ship-local metres, Z up, bow -Y"
obj["texture_set"] = "HeronHelm_2048"


# ---------------------------------------------------------------------------
# BLANK FACE REGISTER
#
# Coordinates are the centres of the actual exposed planar surfaces in
# ship-local metres. Rectangular dimensions are width X height. Circular
# dimensions are diameters. Vertical faces have normal +Y and zero tilt.
# Horizontal faces have normal +Z.
#
# Radar display
#   (-1.250, -14.915, 2.210)   0.570 x 0.370   +Y
# Sounder display
#   (-0.570, -14.915, 2.210)   0.570 x 0.370   +Y
#
# Chart insert
#   (-0.840, -14.940, 1.690)   0.870 x 0.300   +Y
#
# Main helm instrument, behind the steering boss
#   ( 0.830, -14.955, 2.160)   diameter 0.210  +Y
# Intermediate helm instruments
#   ( 0.510, -14.955, 2.160)   diameter 0.130  +Y
#   ( 1.160, -14.955, 2.160)   diameter 0.130  +Y
# Outer helm instruments
#   ( 0.290, -14.955, 2.160)   diameter 0.110  +Y
#   ( 1.400, -14.955, 2.160)   diameter 0.110  +Y
#
# Lower instrument inserts
#   ( 0.410, -14.950, 1.790)   0.310 x 0.160   +Y
#   ( 0.780, -14.950, 1.790)   0.310 x 0.160   +Y
#   ( 1.130, -14.950, 1.790)   0.310 x 0.160   +Y
#
# Radio displays
#   ( 0.340, -14.980, 3.090)   0.220 x 0.080   +Y
#   ( 0.780, -14.980, 3.090)   0.220 x 0.080   +Y
#   ( 1.220, -14.980, 3.090)   0.220 x 0.080   +Y
#
# Compass card inside the brass binnacle
#   ( 1.550, -15.240, 2.178)   diameter 0.130  +Z
# Auxiliary heading instrument
#   ( 0.120, -15.260, 2.345)   diameter 0.084  +Z
# ---------------------------------------------------------------------------

# BY HAND: the game draws the lit dials and screens on the old shapes. These blank faces step back behind them.
# Each entry: centre, half width and half height in metres, axis the face looks along (1 = +Y, 2 = +Z). BACK: how far, metres.
BACK = 0.005
BLANKS = [((-1.250, -14.915, 2.210), .285, .185, 1), ((-0.570, -14.915, 2.210), .285, .185, 1), ((-0.840, -14.940, 1.690), .435, .150, 1),
          ((0.830, -14.955, 2.160), .105, .105, 1), ((0.510, -14.955, 2.160), .065, .065, 1), ((1.160, -14.955, 2.160), .065, .065, 1),
          ((0.290, -14.955, 2.160), .055, .055, 1), ((1.400, -14.955, 2.160), .055, .055, 1),
          ((0.410, -14.950, 1.790), .155, .080, 1), ((0.780, -14.950, 1.790), .155, .080, 1), ((1.130, -14.950, 1.790), .155, .080, 1),
          ((0.340, -14.980, 3.090), .110, .040, 1), ((0.780, -14.980, 3.090), .110, .040, 1), ((1.220, -14.980, 3.090), .110, .040, 1),
          ((1.550, -15.240, 2.178), .065, .065, 2)]
bpy.context.view_layer.update()
for centre, wide, high, axis in BLANKS:
    moved = 0                                                # points set back for this face
    for thing in bpy.context.scene.objects:
        if thing.type != "MESH":
            continue
        turn = thing.matrix_world
        found = set()
        for p in thing.data.polygons:
            c, n = turn @ p.center, turn.to_3x3() @ p.normal
            other = 3 - axis                                 # the face's second direction: Z for +Y, Y for +Z
            if (n[axis] > .99 and abs(c[axis] - centre[axis]) < .0015 and abs(c.x - centre[0]) <= wide + .002
                    and abs(c[other] - centre[other]) <= high + .002):
                found.update(p.vertices)
        for i in found:
            place = turn @ thing.data.vertices[i].co
            place[axis] -= BACK * (2 if centre[2] > 3 else 1)     # the radios' old faces lie 5 mm deeper
            thing.data.vertices[i].co = turn.inverted() @ place
        moved += len(found)
    print("Blank:", centre, moved, "points set back")
