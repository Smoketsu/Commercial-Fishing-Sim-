import bpy
import bmesh
import math
import mathutils
import random

# NORTHBOUND / crew accommodation
# Coordinates are in the vessel's frame, in metres.
# All components are closed solids in one mesh. No modifiers or UV layers.

random.seed(341976)
rng = random.Random(341976)
Vector = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

NAME = "NorthboundCabins"
LIMIT = 30000

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []


def linear_colour(rgb):
    def convert(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(convert(c) for c in rgb) + (1.0,)


def tint(rgb, factor):
    return tuple(max(0, min(255, round(v * factor))) for v in rgb)


def material(name, colour, metal, rough, kind="paint",
             grain=(1.0, 1.0, 1.0), chip=0.65):
    mat = bpy.data.materials.new("NB_" + name)
    mat.use_nodes = True
    mat.diffuse_color = linear_colour(colour)
    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links

    def node(typ, x, y):
        n = nodes.new(typ)
        n.location = (x, y)
        return n

    def put(inp, value):
        if isinstance(value, (float, int, tuple, list)):
            inp.default_value = value
        else:
            links.new(value, inp)

    def op(operation, a, b=None, x=0, y=0, clamp=False):
        n = node("ShaderNodeMath", x, y)
        n.operation = operation
        n.use_clamp = clamp
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def add(a, b, x=0, y=0):
        return op('ADD', a, b, x, y)

    def mul(a, b, x=0, y=0):
        return op('MULTIPLY', a, b, x, y)

    def sub(a, b, x=0, y=0):
        return op('SUBTRACT', a, b, x, y)

    def sat(a, x=0, y=0):
        return op('MULTIPLY', a, 1.0, x, y, True)

    def threshold(a, center, gain, x=0, y=0):
        return sat(mul(sub(a, center, x - 260, y), gain,
                       x - 130, y), x, y)

    def scaled(v, scale, x, y):
        n = node("ShaderNodeVectorMath", x, y)
        n.operation = 'MULTIPLY'
        put(n.inputs[0], v)
        put(n.inputs[1], scale)
        return n.outputs[0]

    def noise(v, scale, detail, roughness, x, y, distortion=0.0):
        n = node("ShaderNodeTexNoise", x, y)
        n.noise_dimensions = '3D'
        put(n.inputs["Vector"], v)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        if "Distortion" in n.inputs:
            n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def mix(a, b, f, x, y):
        n = node("ShaderNodeMixRGB", x, y)
        n.blend_type = 'MIX'
        put(n.inputs[0], f)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    tex = node("ShaderNodeTexCoord", -2450, 300)
    coord = tex.outputs["Object"]
    xyz = node("ShaderNodeSeparateXYZ", -2230, -650)
    put(xyz.inputs[0], coord)
    X, Y, Z = xyz.outputs[0], xyz.outputs[1], xyz.outputs[2]
    absx = op('ABSOLUTE', X, x=-2030, y=-680)

    attr = node("ShaderNodeAttribute", -2240, 980)
    attr.attribute_name = "rub"
    rub = attr.outputs["Fac"]

    broad = noise(coord, 1.75, 5.5, 0.63, -2100, 610, 0.12)
    medium = noise(coord, 12.7, 5.0, 0.69, -2100, 340, 0.16)
    fine = noise(coord, 115.0, 3.0, 0.61, -2100, 80)
    pore = noise(coord, 485.0, 2.0, 0.65, -2100, -200)

    # Irregular low-level condensation and staining near the bulkheads.
    low = sat(mul(sub(0.37, Z, -1830, -760), 3.6,
                  -1680, -760), -1520, -760)
    outside = threshold(absx, 1.76, 6.5, -1460, -920)
    enddist = op('ABSOLUTE', add(Y, 5.60, -1920, -1100),
                 x=-1750, y=-1100)
    end = sat(mul(sub(0.20, enddist, -1600, -1100), 5.0,
                  -1450, -1100), -1300, -1100)
    corner = op('MAXIMUM', low, mul(outside, 0.57, -1260, -850),
                -1080, -780)
    corner = op('MAXIMUM', corner, mul(end, 0.50, -1080, -1000),
                -900, -820)
    dirt = mul(corner, threshold(broad, 0.23, 2.4, -950, -590),
               -720, -660)

    base = mix(linear_colour(tint(colour, 0.82)),
               linear_colour(tint(colour, 1.11)), broad, -1160, 640)
    base = mix(base, linear_colour(tint(colour, 0.91)),
               mul(medium, 0.10 if kind in {"wood", "laminate"} else 0.39, -1120, 410), -930, 570)
    metallic = metal
    roughness = add(rough - 0.085, mul(fine, 0.16, -970, 70),
                    -750, 100)
    height = add(mul(fine, 0.62, -1020, -130),
                 mul(pore, 0.38, -1020, -260), -810, -160)
    bump_strength = 0.25
    bump_distance = 0.0014

    if kind in {"paint", "steel", "enamel", "brass"}:
        # Long gravity runs and the much finer, predominantly horizontal
        # abrasion caused by clothing, bedding and gloved hands.
        dripvec = scaled(coord, (7.0, 7.0, 0.73), -2050, 1220)
        drip = noise(dripvec, 7.1, 4.0, 0.72, -1820, 1200, 0.20)
        scratchvec = scaled(coord, (2.3, 0.35, 15.0), -2080, 1520)
        scratch = noise(scratchvec, 35.0, 2.8, 0.64,
                        -1840, 1500, 0.09)
        abrasion = threshold(scratch, 0.678, 22.0, -1360, 1520)

        if kind in {"paint", "enamel"}:
            patch = threshold(broad, 0.57, 16.0, -1320, 1050)
            patch = mul(patch, 0.30, -1130, 1040)
            base = mix(base, linear_colour(tint(colour, 1.08)),
                       patch, -720, 710)

            edge = mul(rub, 0.235, -1350, 870)
            chipped = add(mul(medium, 0.58, -1550, 790),
                          mul(fine, 0.42, -1550, 660), -1370, 690)
            chipped = add(chipped, edge, -1160, 830)
            chipped = threshold(chipped, 0.716, 16.0, -740, 950)
            chipped = mul(chipped, chip, -540, 930)
            scuff = mul(abrasion, add(0.04, mul(rub, 0.30, -1110, 1350),
                                      -940, 1340), -740, 1390)
            chipped = op('MAXIMUM', chipped, scuff, -350, 1000)
            primer = mix(linear_colour((105, 76, 53)),
                         linear_colour((137, 130, 109)),
                         fine, -320, 1240)
            base = mix(base, primer, chipped, -110, 800)

            steelspot = mul(chipped, threshold(fine, 0.47, 5.5,
                                               -340, 1500), -90, 1430)
            base = mix(base, linear_colour((116, 123, 116)),
                       steelspot, 120, 790)
            metallic = add(metal, mul(steelspot, 0.71, 130, 1250),
                           320, 1200)

            runoff = threshold(drip, 0.607, 9.0, -1220, 1190)
            runoff = mul(runoff, threshold(broad, 0.43, 3.0,
                                           -780, 1170), -530, 1180)
            runoff = mul(runoff, 0.20 * chip, -300, 1110)
            base = mix(base, linear_colour((100, 65, 40)),
                       runoff, 350, 740)
            height = sub(height, mul(chipped, 0.59, 190, -180),
                         400, -120)
            bump_distance = 0.0018
        else:
            polish = mul(rub, 0.12, -620, 350)
            roughness = sub(roughness, polish, -390, 290)
            oxid = threshold(add(mul(medium, 0.61, -1350, 990),
                                 mul(drip, 0.39, -1350, 1150),
                                 -1130, 1100), 0.595, 9.0, -700, 1150)
            oxid = mul(oxid, chip, -470, 1100)
            oxide_colour = (82, 88, 76) if kind == "brass" else (110, 76, 48)
            base = mix(base, linear_colour(oxide_colour), oxid,
                       -150, 700)
            metallic = sub(metal, mul(oxid, 0.48, -240, 920),
                           10, 980)
            base = mix(base, linear_colour(tint(colour, 1.18)),
                       mul(abrasion, 0.17, -510, 1370), 180, 670)
            height = sub(height, mul(abrasion, 0.32, -330, -220),
                         100, -200)
            bump_distance = 0.00085

        salt = threshold(add(mul(fine, 0.55, -620, -390),
                             mul(medium, 0.45, -620, -490),
                             -420, -420), 0.625, 12.0, 10, -460)
        salt = mul(salt, add(0.065, mul(corner, 0.19, -100, -650),
                             90, -650), 280, -480)
        base = mix(base, linear_colour((202, 201, 180)), salt,
                   590, 620)

    elif kind in {"wood", "laminate"}:
        grainvec = scaled(coord, grain, -2000, 1030)
        grainnoise = noise(grainvec, 8.0, 5.0, 0.67,
                           -1730, 1030, 1.4)
        vessel = noise(grainvec, 34.0, 3.0, 0.63,
                       -1740, 1330, 0.43)
        grainmask = threshold(grainnoise, 0.42, 4.8, -1290, 1080)
        amount = 0.40 if kind == "wood" else 0.20
        base = mix(base, linear_colour(tint(colour, 0.61)),
                   mul(grainmask, amount, -1000, 1080), -620, 770)
        base = mix(base, linear_colour(tint(colour, 1.24)),
                   mul(vessel, 0.34, -810, 1210), -370, 720)
        worn = mul(rub, threshold(medium, 0.42, 4.0,
                                 -720, 940), -470, 970)
        base = mix(base, linear_colour((183, 154, 112)),
                   mul(worn, 0.16, -220, 940), 40, 710)
        height = add(mul(height, 0.50, -440, -200),
                     mul(vessel, 0.50, -440, -330), -210, -180)
        bump_distance = 0.00092
        bump_strength = 0.28

    elif kind == "cloth":
        # Two crossing yarn directions, modulated by irregular wool fibres.
        warp = noise(scaled(coord, (1.1, 13.0, 7.0), -1900, 1080),
                     91.0, 2.1, 0.59, -1650, 1080)
        weft = noise(scaled(coord, (12.0, 1.1, 9.0), -1900, 1360),
                     87.0, 2.1, 0.58, -1650, 1360)
        yarn = add(mul(warp, 0.50, -1390, 1160),
                   mul(weft, 0.50, -1390, 1330), -1160, 1200)
        base = mix(base, linear_colour(tint(colour, 1.22)),
                   mul(yarn, 0.27, -940, 1130), -550, 720)
        height = add(mul(yarn, 0.58, -650, -150),
                     mul(fine, 0.42, -650, -290), -410, -180)
        bump_distance = 0.00165
        bump_strength = 0.42

    elif kind == "rubber":
        # The moulded transverse tread and worn edge inlays are baked.
        phase = mul(add(Y, 1.55, -1750, 1140),
                    1.0 / 0.0575, -1510, 1140)
        wave = op('COSINE', mul(phase, 2.0 * pi, -1290, 1120),
                  x=-1090, y=1120)
        tread = threshold(wave, 0.73, 5.0, -630, 1120)
        treadmask = op('LESS_THAN', absx, 0.514, -1090, 1370)
        tread = mul(tread, treadmask, -420, 1170)
        edge_dist = op('ABSOLUTE', sub(absx, 0.56, -1230, 1570),
                       x=-1050, y=1570)
        stripe = op('LESS_THAN', edge_dist, 0.015, -850, 1570)
        stripe = mul(stripe, threshold(medium, 0.30, 4.5,
                                       -460, 1530), -260, 1520)
        base = mix(base, linear_colour((145, 127, 80)), stripe,
                   -20, 770)
        base = mix(base, linear_colour(tint(colour, 1.34)),
                   mul(tread, 0.34, -220, 1100), 230, 710)
        height = add(mul(height, 0.23, -200, -130),
                     mul(tread, 0.74, -200, -300), 20, -180)
        roughness = sub(roughness, mul(tread, 0.105, 20, 300),
                        220, 260)
        bump_distance = 0.0038
        bump_strength = 0.56

    # Final salt-darkened corner dirt and wet patches.
    dirt_amount = 0.24 if kind == "cloth" else 0.47
    base = mix(base, linear_colour((45, 46, 38)),
               mul(dirt, dirt_amount, 420, -710), 830, 490)
    roughness = sub(roughness, mul(dirt, 0.135, 450, -490),
                    770, 160)
    roughness = sat(roughness, 950, 160)
    if not isinstance(metallic, (float, int)):
        metallic = sat(metallic, 940, 960)

    bump = node("ShaderNodeBump", 1040, -150)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_distance
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 1330, 450)
    put(bsdf.inputs["Base Color"], base)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], roughness)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])
    out = node("ShaderNodeOutputMaterial", 1630, 450)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    materials.append(mat)
    return len(materials) - 1


IVORY = material("Aged_off_white_lining", (187, 187, 169), 0.035, 0.52)
CREAM = material("Warm_cream_enamel", (204, 199, 172), 0.035, 0.45,
                 "enamel", chip=0.54)
FRAME = material("Grey_green_ship_paint", (111, 132, 125), 0.055, 0.47,
                 chip=0.87)
DARK = material("Dark_green_steel", (49, 69, 67), 0.12, 0.48,
                chip=0.82)
LOCKER = material("Sea_green_lockers", (101, 137, 129), 0.045, 0.43,
                  "enamel", chip=0.76)
LOCKER_ALT = material("Repainted_locker", (113, 143, 134), 0.045, 0.46,
                      "enamel", chip=0.61)
STEEL = material("Brushed_stainless", (157, 163, 157), 0.88, 0.36,
                 "steel", chip=0.22)
GALV = material("Dull_galvanised_steel", (130, 139, 134), 0.76, 0.48,
                "steel", chip=0.48)
BRASS = material("Tarnished_bronze", (166, 126, 72), 0.76, 0.39,
                 "brass", chip=0.46)
BUFF = material("Aged_buff_safety_enamel", (185, 113, 46), 0.045, 0.43,
                "enamel", chip=0.89)
GASKET = material("Black_neoprene", (31, 37, 36), 0.0, 0.68,
                  "plain")
SHADOW = material("Recesses", (24, 32, 32), 0.08, 0.62, "plain")
FLOOR = material("Ribbed_marine_rubber", (56, 66, 66), 0.0, 0.67,
                 "rubber")
WOOD = material("Worn_sapele_longitudinal", (104, 76, 54), 0.0, 0.47,
                "wood", (12.0, 0.65, 15.0))
WOOD_Z = material("Worn_sapele_uprights", (102, 75, 53), 0.0, 0.47,
                  "wood", (12.0, 14.0, 0.72))
LAM = material("Birch_laminate", (181, 154, 113), 0.0, 0.47,
               "laminate", (7.0, 0.75, 9.0))
MATTRESS = material("Ticking", (174, 177, 157), 0.0, 0.82, "cloth")
PILLOW = material("Washed_pillow_cotton", (205, 199, 173), 0.0, 0.86,
                  "cloth")
PILLOW_B = material("Grey_pillow_cotton", (171, 178, 166), 0.0, 0.86,
                    "cloth")
WOOL = [
    material("Wool_navy", (54, 76, 92), 0.0, 0.89, "cloth"),
    material("Wool_lichen", (99, 111, 89), 0.0, 0.90, "cloth"),
    material("Wool_russet", (124, 75, 57), 0.0, 0.88, "cloth"),
    material("Wool_grey", (110, 120, 120), 0.0, 0.89, "cloth"),
]
CURTAIN = material("Faded_blue_green_privacy_canvas", (67, 99, 99),
                   0.0, 0.85, "cloth")
TIE = material("Canvas_retainers", (100, 114, 99), 0.0, 0.82, "cloth")
OPAL = material("Opaque_lamp_diffusers", (224, 218, 189), 0.0, 0.32,
                "plain")
PIPE = material("Old_cream_pipe_lagging", (171, 174, 153), 0.04, 0.57,
                chip=0.50)

# ---------------------------------------------------------------------------
# Indexed mesh construction
# ---------------------------------------------------------------------------

verts = []
faces = []
face_mats = []
face_detail = []
face_rub = []
face_smooth = []
tris = 0
fasteners = []


def solid(points, polygons, mat, detail=1.0, rub=0.0, smooth=False):
    """Append one consistently wound, closed shell, correcting its volume."""
    global tris
    points = [Vector(p) for p in points]
    ref = points[0]
    volume6 = 0.0
    for face in polygons:
        p = points[face[0]] - ref
        for j in range(1, len(face) - 1):
            q = points[face[j]] - ref
            r = points[face[j + 1]] - ref
            volume6 += p.dot(q.cross(r))
    if abs(volume6) < 1.0e-13:
        raise ValueError("Degenerate solid")
    rev = volume6 < 0.0
    start = len(verts)
    verts.extend(tuple(p) for p in points)
    for i, face in enumerate(polygons):
        ordered = reversed(face) if rev else face
        faces.append(tuple(start + k for k in ordered))
        face_mats.append(mat[i] if isinstance(mat, list) else mat)
        face_detail.append(detail[i] if isinstance(detail, list) else detail)
        face_rub.append(rub[i] if isinstance(rub, list) else rub)
        face_smooth.append(smooth[i] if isinstance(smooth, list) else smooth)
        tris += len(face) - 2


def loft(rings, mat, detail=1.0, rub=0.0, smooth=False,
         bands=None, band_rub=None, cap_mats=None,
         cap_detail=None, cap_rub=None, band_smooth=None):
    n = len(rings[0])
    count = len(rings)
    assert count >= 2 and all(len(r) == n for r in rings)
    pp = [p for ring in rings for p in ring]
    ff, mm, dd, rr, ss = [], [], [], [], []

    for k in range(count - 1):
        for i in range(n):
            j = (i + 1) % n
            a = k * n
            ff.append((a + i, a + j, a + n + j, a + n + i))
            mm.append(bands[k] if bands is not None else mat)
            dd.append(detail)
            rr.append(band_rub[k] if band_rub is not None else rub)
            ss.append(band_smooth[k] if band_smooth is not None else smooth)
    ff.append(tuple(reversed(range(n))))
    ff.append(tuple((count - 1) * n + i for i in range(n)))
    mm.extend(cap_mats if cap_mats is not None else (mat, mat))
    dd.extend(cap_detail if cap_detail is not None else (detail, detail))
    rr.extend(cap_rub if cap_rub is not None else (rub, rub))
    ss.extend((False, False))
    solid(pp, ff, mm, dd, rr, ss)


def box(c, size, mat, detail=1.0, rub=0.06, angle=0.0, axis='Z'):
    x, y, z = c
    a, b, h = (v * 0.5 for v in size)
    points = []
    for k in (-h, h):
        for u, v in ((-a, -b), (a, -b), (a, b), (-a, b)):
            p = Vector((u, v, k))
            if angle:
                p = mathutils.Matrix.Rotation(angle, 3, axis) @ p
            points.append((x + p.x, y + p.y, z + p.z))
    ff = [(3, 2, 1, 0), (4, 5, 6, 7),
          (0, 1, 5, 4), (1, 2, 6, 5),
          (2, 3, 7, 6), (3, 0, 4, 7)]
    solid(points, ff, mat, detail, rub)


def rect_outline(w, h, radius, steps=1):
    a, b = w * 0.5, h * 0.5
    radius = min(radius, a * 0.98, b * 0.98)
    if radius <= 0:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    result = []
    for cx, cy, start in ((a - radius, b - radius, 0.0),
                          (-a + radius, b - radius, pi / 2.0),
                          (-a + radius, -b + radius, pi),
                          (a - radius, -b + radius, 1.5 * pi)):
        for i in range(steps + 1):
            t = start + i * pi / (2.0 * steps)
            result.append((cx + radius * cos(t), cy + radius * sin(t)))
    return result


def axial(c, axis, u, v, depth):
    x, y, z = c
    if axis == 'X':
        return (x + depth, y + u, z + v)
    if axis == 'Y':
        return (x + u, y + depth, z + v)
    return (x + u, y + v, z + depth)


def section_dims(size, axis):
    if axis == 'X':
        return size[1], size[2], size[0]
    if axis == 'Y':
        return size[0], size[2], size[1]
    return size[0], size[1], size[2]


def rounded(c, size, mat, radius=0.012, axis='Z', steps=1,
            detail=1.0, rub=0.18, bevel=0.0, smooth=False):
    w, h, dep = section_dims(size, axis)
    bevel = min(bevel, dep * 0.42, w * 0.15, h * 0.15)
    if bevel > 0:
        profiles = [(-dep / 2, bevel), (-dep / 2 + bevel, 0),
                    (dep / 2 - bevel, 0), (dep / 2, bevel)]
    else:
        profiles = [(-dep / 2, 0), (dep / 2, 0)]
    rings = []
    for d, inset in profiles:
        outline = rect_outline(w - inset * 2, h - inset * 2,
                               max(0.0002, radius - inset), steps)
        rings.append([axial(c, axis, u, v, d) for u, v in outline])
    loft(rings, mat, detail, rub, smooth,
         band_rub=[0.91, rub, 0.91] if bevel else None,
         cap_rub=(rub * 0.4, rub * 0.4))


def extrusion(c, outline, depth, axis, mat, detail=1.0, rub=0.1):
    rings = [[axial(c, axis, u, v, d) for u, v in outline]
             for d in (-depth * 0.5, depth * 0.5)]
    loft(rings, mat, detail, rub)


def tube(a, b, r, mat, n=10, detail=1.0, rub=0.20,
         r2=None, smooth=True):
    a, b = Vector(a), Vector(b)
    direction = (b - a).normalized()
    basis = Vector((0, 0, 1)) if abs(direction.z) < 0.90 else Vector((0, 1, 0))
    u = direction.cross(basis).normalized()
    v = direction.cross(u).normalized()
    if r2 is None:
        r2 = r
    rings = []
    for p, radius in ((a, r), (b, r2)):
        rings.append([p + radius * (u * cos(2.0 * pi * i / n) +
                                    v * sin(2.0 * pi * i / n))
                      for i in range(n)])
    loft(rings, mat, detail, rub, smooth,
         cap_rub=(0.65, 0.65))


def lathe_z(x, y, profile, mat, n=12, detail=1.0,
            bands=None, caps=None, rub=0.25, band_rub=None):
    rings = [[(x + r * cos(2.0 * pi * i / n),
               y + r * sin(2.0 * pi * i / n), z)
              for i in range(n)] for z, r in profile]
    loft(rings, mat, detail, rub, True, bands=bands,
         cap_mats=caps, band_rub=band_rub)


def sweep(path, radius, mat, n=8, detail=1.0, rub=0.35):
    path = [Vector(p) for p in path]
    rings = []
    old_u = None
    for i, p in enumerate(path):
        if i == 0:
            direction = (path[1] - p).normalized()
        elif i == len(path) - 1:
            direction = (p - path[i - 1]).normalized()
        else:
            direction = ((p - path[i - 1]).normalized() +
                         (path[i + 1] - p).normalized()).normalized()
        if old_u is None:
            basis = Vector((0, 0, 1)) if abs(direction.z) < 0.9 else Vector((0, 1, 0))
            u = direction.cross(basis).normalized()
        else:
            u = (old_u - direction * old_u.dot(direction)).normalized()
        v = direction.cross(u).normalized()
        old_u = u
        rings.append([p + radius * (u * cos(2 * pi * k / n) +
                                    v * sin(2 * pi * k / n))
                      for k in range(n)])
    loft(rings, mat, detail, rub, True)


def sheet_grid(front, back, mat, detail=1.0, rub=0.04,
               side_mat=None, back_mat=None):
    """Thick gridded sheet with a closed, connected perimeter."""
    rows, cols = len(front), len(front[0])
    count = rows * cols
    pp = [p for row in front for p in row] + [p for row in back for p in row]
    ff, mm, dd, rr, ss = [], [], [], [], []

    def face(indices, m, d, r, sm):
        ff.append(indices)
        mm.append(m)
        dd.append(d)
        rr.append(r)
        ss.append(sm)

    for j in range(rows - 1):
        for i in range(cols - 1):
            a = j * cols + i
            b, c, d = a + 1, a + cols + 1, a + cols
            face((a, b, c, d), mat, detail, rub, True)
            face((a + count, d + count, c + count, b + count),
                 mat if back_mat is None else back_mat,
                 max(0.20, detail * 0.57), rub, True)

    boundary = list(range(cols))
    boundary.extend(j * cols + cols - 1 for j in range(1, rows))
    boundary.extend((rows - 1) * cols + i for i in range(cols - 2, -1, -1))
    boundary.extend(j * cols for j in range(rows - 2, 0, -1))
    for i, a in enumerate(boundary):
        b = boundary[(i + 1) % len(boundary)]
        face((a, a + count, b + count, b), mat if side_mat is None else side_mat,
             detail, 0.24, True)
    solid(pp, ff, mm, dd, rr, ss)


def bolt_request(p, normal, radius=0.010, depth=0.007,
                 mat=STEEL, detail=1.0, priority=1):
    fasteners.append((priority, rng.random(), Vector(p),
                      Vector(normal).normalized(), radius, depth, mat, detail))


# ---------------------------------------------------------------------------
# Bulkhead lining, passage and open-ended portal
# ---------------------------------------------------------------------------

for s in (-1, 1):
    box((s * 1.99, -3.48, 1.45), (0.12, 4.35, 2.90), IVORY, 0.50)
    box((s * 1.922, -3.48, 0.088), (0.025, 4.344, 0.169), DARK, 0.50, 0.38)
    box((s * 1.924, -3.48, 2.838), (0.028, 4.344, 0.105), FRAME, 0.25)
    for y in (-1.348, -3.496, -5.586):
        box((s * 1.914, y, 1.45), (0.032, 0.042, 2.882), FRAME, 0.50, 0.39)

# The walking surface has a nominal 32 mm finished height.
box((0.0, -3.47, 0.016), (1.26, 3.91, 0.032), FLOOR, 1.0, 0.15)

# Port and starboard portions of the forward transverse bulkhead.
for x, w in ((-2.01, 2.78), (1.64, 2.03)):
    box((x, -5.6405, 1.48), (w, 0.091, 2.96), IVORY, 0.50, 0.08)
    box((x, -5.692, 0.100), (w - 0.018, 0.015, 0.194), FRAME, 0.75, 0.41)
    box((x, -5.693, 2.882), (w - 0.022, 0.018, 0.096), FRAME, 0.30, 0.32)

# Header and jambs preserve the uninterrupted 1.24 m passage width.
box((0, -5.65, 2.66), (1.268, 0.150, 0.70), IVORY, 0.30)
box((0, -5.65, 2.280), (1.378, 0.180, 0.110), FRAME, 0.50, 0.36)
for s in (-1, 1):
    box((s * 0.6695, -5.65, 1.145), (0.089, 0.170, 2.29),
        FRAME, 1.0, 0.60)
    box((s * 0.632, -5.65, 1.10), (0.024, 0.198, 0.86),
        STEEL, 1.0, 0.82)
    for z in (0.726, 1.47):
        bolt_request((s * 0.634, -5.749, z), (0, -1, 0),
                     0.009, 0.005, STEEL, 1.0, 4)

# A rounded, folded steel architrave seated against each face of the frame.
# Its corner radii roll into the header above the clear headroom.
def portal_trim(y):
    inner = [(-0.620, 0.055), (-0.620, 2.225)]
    for i in range(1, 6):
        t = pi - i * pi / 10
        inner.append((-0.575 + 0.045 * cos(t), 2.225 + 0.045 * sin(t)))
    inner.append((0.575, 2.270))
    for i in range(1, 6):
        t = pi / 2 - i * pi / 10
        inner.append((0.575 + 0.045 * cos(t), 2.225 + 0.045 * sin(t)))
    inner.append((0.620, 0.055))

    outer = [(-0.697, 0.055), (-0.697, 2.225)]
    for i in range(1, 6):
        t = pi - i * pi / 10
        outer.append((-0.575 + 0.122 * cos(t), 2.225 + 0.122 * sin(t)))
    outer.append((0.575, 2.347))
    for i in range(1, 6):
        t = pi / 2 - i * pi / 10
        outer.append((0.575 + 0.122 * cos(t), 2.225 + 0.122 * sin(t)))
    outer.append((0.697, 0.055))
    extrusion((0, y, 0), inner + list(reversed(outer)), 0.014,
              'Y', STEEL, 1.0, 0.67)


portal_trim(-5.739)
portal_trim(-5.561)

# Shallow bevels on the steel sill, with no obstruction above 60 mm.
extrusion((0, -5.65, 0),
          [(-0.10, 0.0), (0.10, 0.0), (0.10, 0.043),
           (0.081, 0.060), (-0.081, 0.060), (-0.10, 0.043)],
          1.18, 'X', STEEL, 1.0, 0.83)

# Flush, dogged access leaves in the solid flanking portions of the bulkhead.
# The stepped profile forms the coaming, seal, rolled leaf and recessed panel.
def marine_door(cx, width, hinge_side, paint):
    cz = 1.155
    height = 2.185
    profiles = [
        (-5.682, width, height, 0.133),
        (-5.697, width, height, 0.133),
        (-5.705, width - 0.022, height - 0.022, 0.122),
        (-5.705, width - 0.074, height - 0.074, 0.102),
        (-5.699, width - 0.093, height - 0.093, 0.093),
        (-5.700, width - 0.117, height - 0.117, 0.081),
        (-5.712, width - 0.136, height - 0.136, 0.074),
        (-5.712, width - 0.209, height - 0.209, 0.059),
        (-5.706, width - 0.226, height - 0.226, 0.051),
    ]
    rings = []
    for y, w, h, r in profiles:
        rings.append([(cx + u, y, cz + v)
                      for u, v in rect_outline(w, h, r, 4)])
    loft(rings, paint, 1.0, 0.12, False,
         bands=[FRAME, STEEL, FRAME, GALV, GASKET, paint, paint, paint],
         band_rub=[0.12, 0.83, 0.25, 0.61, 0.05, 0.76, 0.20, 0.44],
         cap_mats=(FRAME, paint), cap_detail=(0.15, 1.0))

    hx = cx + hinge_side * (width * 0.5 - 0.052)
    lx = cx - hinge_side * (width * 0.5 - 0.126)
    for z in (0.475, 1.815):
        rounded((hx - hinge_side * 0.032, -5.713, z),
                (0.157, 0.016, 0.090), GALV, 0.014, 'Y', 1,
                1.0, 0.47)
        tube((hx, -5.718, z - 0.073), (hx, -5.718, z + 0.073),
             0.015, STEEL, 10, 1.0, 0.71)
        for dz in (-0.041, 0.041):
            tube((hx, -5.718, z + dz - 0.008),
                 (hx, -5.718, z + dz + 0.008), 0.016,
                 GALV, 8, 1.0, 0.67)
        for dx in (-0.048, 0.048):
            bolt_request((hx - hinge_side * 0.032 + dx, -5.721, z),
                         (0, -1, 0), 0.009, 0.005, STEEL, 1.0, 5)

    rounded((lx, -5.712, 1.075), (0.102, 0.016, 0.185),
            DARK, 0.027, 'Y', 2, 1.0, 0.47)
    tube((lx, -5.717, 1.095), (lx, -5.728, 1.095),
         0.035, STEEL, 12, 1.0, 0.75)
    rounded((lx + hinge_side * 0.066, -5.725, 1.095),
            (0.160, 0.016, 0.031), STEEL, 0.013, 'Y', 2,
            1.0, 0.94)

    for z in (0.385, 1.904):
        tube((lx, -5.705, z), (lx, -5.722, z),
             0.027, GALV, 10, 1.0, 0.69)
        rounded((lx - hinge_side * 0.040, -5.723, z),
                (0.119, 0.015, 0.030), STEEL, 0.009, 'Y', 1,
                1.0, 0.86)

    rounded((cx, -5.709, 0.277), (width - 0.255, 0.009, 0.169),
            GALV, 0.021, 'Y', 2, 1.0, 0.69)
    for dx in (-1, 1):
        for z in (0.221, 0.335):
            bolt_request((cx + dx * (width * 0.5 - 0.158), -5.7135, z),
                         (0, -1, 0), 0.007, 0.005, STEEL, 1.0, 3)


marine_door(-1.961, 1.015, -1, CREAM)
marine_door(1.665, 0.982, 1, IVORY)

for x in (-3.323, -2.773, -1.144, 1.024, 2.507):
    box((x, -5.692, 1.493), (0.037, 0.015, 2.752), IVORY, 0.50, 0.38)
    for z in (0.305, 1.49, 2.679):
        bolt_request((x, -5.6995, z), (0, -1, 0), 0.008, 0.005,
                     GALV, 0.50, 1)

# ---------------------------------------------------------------------------
# Deckhead services. The aft extension is part of the same vessel-space piece.
# ---------------------------------------------------------------------------

pipe_x = (-0.83, -0.64, 0.64, 0.83)
for i, x in enumerate(pipe_x):
    tube((x, -9.90, 2.72), (x, -1.40, 2.72), 0.065,
         PIPE if i in (0, 2) else GALV, 16, 0.25, 0.22)
    for y in (-4.037 - i * 0.025, -8.187 + i * 0.031):
        tube((x, y - 0.046, 2.72), (x, y + 0.046, 2.72),
             0.073, GALV, 12, 0.25, 0.52)

for index, y in enumerate((-2.10, -3.53, -5.10, -7.50, -9.10)):
    # Transverse channel carries the battens and pairs of pipe saddles.
    box((0.0, y, 2.799), (1.810, 0.054, 0.032), FRAME, 0.25, 0.31)
    for x in pipe_x:
        tube((x, y - 0.022, 2.72), (x, y + 0.022, 2.72),
             0.074, STEEL, 12, 0.25, 0.40)
        bolt_request((x, y, 2.815), (0, 0, 1), 0.012, 0.009,
                     GALV, 0.20, 1)
    for x in (-0.071, 0.071):
        box((x, y, 2.757), (0.025, 0.049, 0.063), GALV, 0.25, 0.35)

    rounded((-0.01, y, 2.691), (0.18, 0.71, 0.080),
            FRAME, 0.029, 'Z', 2, 0.30, 0.36)
    rounded((-0.01, y, 2.649), (0.135, 0.642, 0.031),
            OPAL, 0.024, 'Z', 2, 0.35, 0.08)
    for dy in (-0.257, 0.257):
        box((-0.01, y + dy, 2.643), (0.159, 0.016, 0.026),
            STEEL, 0.35, 0.57)

# ---------------------------------------------------------------------------
# Berth joinery and wall panels
# ---------------------------------------------------------------------------

berths = [
    (1, -2.46, -1.44, -3.49),
    (1, -4.54, -3.51, -5.56),
    (-1, -2.46, -1.44, -3.49),
]

# Consolidate the two adjacent end partitions into a single double-thickness
# partition at the centre of the port-side run.
for s, y, thickness in ((1, -1.44, 0.06), (1, -3.50, 0.080),
                        (1, -5.56, 0.06), (-1, -1.44, 0.06),
                        (-1, -3.49, 0.06)):
    box((s * 1.47, y, 1.28), (1.01, thickness, 2.56), LAM, 0.65, 0.11)
    rounded((s * 0.973, y, 1.282), (0.055, thickness + 0.012, 2.554),
            WOOD_Z, 0.013, 'Z', 2, 1.0, 0.66)
    for z in (0.335, 1.431, 2.485):
        bolt_request((s * 0.9455, y, z), (-s, 0, 0),
                     0.009, 0.006, BRASS, 1.0, 4)

# Narrow joint strips on the inner lining, limited to the berth interiors.
panel_y = [
    (-1.66, -1.83, -2.01, -2.19, -2.37, -2.54, -2.72, -2.90, -3.07, -3.25),
    (-3.73, -3.90, -4.08, -4.26, -4.45, -4.62, -4.79, -4.97, -5.14, -5.32),
]

for s, cy, head, foot in berths:
    aft = cy < -3.5
    for z in (0.95, 2.05):
        for y in panel_y[int(aft)]:
            box((s * 1.922, y, z), (0.018, 0.012, 0.830),
                CREAM, 0.50, 0.19)
        rail_y = -4.56 if aft else -2.49
        box((s * 1.908, rail_y, z - 0.23),
            (0.022, 1.962, 0.042), WOOD, 0.65, 0.52)

    # Recessed plinth, with three individually fitted under-bunk drawers.
    box((s * 1.468, cy, 0.135), (0.954, 2.009, 0.269),
        DARK, 0.50, 0.30)

    drawer_ys = (-3.85, -4.51, -5.16) if aft else (-1.785, -2.44, -3.09)
    for y in drawer_ys:
        box((s * 1.46, y, 0.137), (0.954, 0.632, 0.248),
            LAM, 0.35, 0.09)
        rounded((s * 0.980, y, 0.14), (0.043, 0.593, 0.201),
                LAM, 0.016, 'X', 1, 1.0, 0.36)
        box((s * 0.954, y, 0.170), (0.016, 0.197, 0.055),
            SHADOW, 1.0, 0.08)
        rounded((s * 0.942, y, 0.181), (0.024, 0.159, 0.022),
                STEEL, 0.008, 'X', 1, 1.0, 0.88)
        for dy in (-0.083, 0.083):
            bolt_request((s * 0.946, y + dy, 0.166), (-s, 0, 0),
                         0.006, 0.004, GALV, 1.0, 2)

    for level, (deck_z, board_z) in enumerate(((0.31, 0.37),
                                               (1.42, 1.48),
                                               (2.52, 2.58))):
        box((s * 1.47, cy, deck_z), (1.03, 2.058, 0.090),
            LAM, 0.50 if level < 2 else 0.25, 0.13)
        # Rolled upper lip and hardwood facing on the lee board.
        rounded((s * 0.970, cy, board_z), (0.080, 2.048, 0.180),
                WOOD, 0.013, 'Y', 2, 1.0 if level < 2 else 0.50, 0.56)
        rounded((s * 0.953, cy, board_z + 0.077),
                (0.079, 2.035, 0.031), WOOD, 0.012, 'Y', 2,
                1.0 if level < 2 else 0.50, 0.86)
        box((s * 0.927, cy, board_z + 0.048),
            (0.018, 2.021, 0.014), BRASS,
            1.0 if level < 2 else 0.50, 0.73)
        for dy in (-0.936, 0.936):
            for dz in (-0.044, 0.025):
                bolt_request((s * 0.930, cy + dy, board_z + dz),
                             (-s, 0, 0), 0.008, 0.005,
                             BRASS, 1.0, 4)

    # Curtain rods and their end sockets.
    for z in (1.34, 2.45):
        tube((s * 0.980, cy - 0.991, z),
             (s * 0.980, cy + 0.991, z), 0.015,
             STEEL, 10, 0.75, 0.76)
        for end in (-1, 1):
            y = cy + end * 0.987
            tube((s * 0.980, y - 0.025, z),
                 (s * 0.980, y + 0.025, z), 0.025,
                 BRASS, 8, 0.65, 0.57)

# ---------------------------------------------------------------------------
# Fixed ladders, usable grab stiles and anti-slip rungs
# ---------------------------------------------------------------------------

for s, ys in ((1, (-3.15, -3.47)), (1, (-5.21, -5.54)),
              (-1, (-3.15, -3.47))):
    for y in ys:
        x = s * 0.86
        lathe_z(x, y,
                [(0.085, 0.028), (0.094, 0.035),
                 (1.943, 0.035), (1.955, 0.026)],
                STEEL, 12, 1.0, bands=[GALV, STEEL, STEEL],
                rub=0.86)
        for z in (0.363, 1.474):
            tube((s * 0.882, y, z), (s * 0.955, y, z),
                 0.021, STEEL, 8, 1.0, 0.63)
            tube((s * 0.919, y, z), (s * 0.941, y, z),
                 0.043, GALV, 10, 1.0, 0.72)
            bolt_request((s * 0.919, y, z + 0.027),
                         (-s, 0, 0), 0.007, 0.005, STEEL, 1.0, 3)
    for i, z in enumerate((0.23, 0.52, 0.81, 1.10, 1.39, 1.68)):
        tube((s * 0.86, ys[1], z), (s * 0.86, ys[0], z),
             0.030, GALV, 10, 1.0, 0.87)
        # Dark replaceable non-slip sleeves stop short of the welded ends.
        tube((s * 0.86, ys[1] + 0.047, z),
             (s * 0.86, ys[0] - 0.047, z),
             0.0318, GASKET, 10, 1.0, 0.60)

# ---------------------------------------------------------------------------
# Six enamel lockers with real folded louvres, inset catches and hinges
# ---------------------------------------------------------------------------

locker_ys = (-3.85, -4.43, -5.02)

box((-1.515, -4.435, 1.115), (0.907, 1.750, 2.010),
    DARK, 0.50, 0.18)

# Stainless dividers, counter lips and integral shallow serving tray.
for z in (0.122, 1.115, 2.116):
    rounded((-1.505, -4.435, z), (0.919, 1.761, 0.029),
            STEEL, 0.020, 'Z', 1, 0.75, 0.70)
for y in (-3.570, -4.140, -4.725, -5.299):
    box((-1.046, y, 1.112), (0.044, 0.037, 1.984), FRAME, 0.75, 0.44)

# Rolled rim and the short retaining lips of the stainless top.
box((-1.501, -4.435, 2.130), (0.889, 1.732, 0.017),
    STEEL, 0.50, 0.63)
for y in (-3.586, -5.284):
    box((-1.501, y, 2.140), (0.884, 0.019, 0.023),
        STEEL, 0.50, 0.78)
tube((-1.058, -5.285, 2.139), (-1.058, -3.585, 2.139),
     0.012, STEEL, 10, 0.50, 0.85)

for row, z in enumerate((0.61, 1.62)):
    for column, y in enumerate(locker_ys):
        paint = LOCKER_ALT if (row, column) in ((1, 0), (0, 2)) else LOCKER

        # A continuous recessed reveal behind the door.
        rounded((-1.055, y, z), (0.034, 0.534, 0.967),
                GASKET, 0.025, 'X', 1, 0.75, 0.09)
        rounded((-1.037, y, z), (0.049, 0.510, 0.940),
                paint, 0.029, 'X', 2, 1.0, 0.21, bevel=0.006)

        # Pressed vents with a dark throat and an inclined weather hood.
        for dz in (0.270, 0.310, 0.350, 0.390):
            vz = z + dz
            box((-1.009, y, vz - 0.005), (0.010, 0.222, 0.021),
                SHADOW, 1.0, 0.07)
            extrusion((0.0, y, vz),
                      [(-1.014, 0.004), (-0.991, -0.006),
                       (-0.989, 0.002), (-1.009, 0.013),
                       (-1.014, 0.013)],
                      0.222, 'Y', paint, 1.0, 0.71)

        # Stainless barrel hinges on one folded edge.
        for dz in (-0.295, 0.281):
            hy = y + 0.245
            box((-1.009, hy - 0.012, z + dz), (0.017, 0.065, 0.084),
                GALV, 1.0, 0.38)
            tube((-1.000, hy, z + dz - 0.056),
                 (-1.000, hy, z + dz + 0.056),
                 0.013, STEEL, 8, 1.0, 0.78)
            bolt_request((-1.0005, hy - 0.033, z + dz),
                         (1, 0, 0), 0.007, 0.005, STEEL, 1.0, 4)

        # Recessed quarter-turn catch with a captive rounded paddle.
        latch_y = y - 0.160
        rounded((-1.008, latch_y, z), (0.019, 0.075, 0.169),
                DARK, 0.018, 'X', 2, 1.0, 0.44)
        tube((-1.006, latch_y, z + 0.037),
             (-0.985, latch_y, z + 0.037),
             0.026, STEEL, 10, 1.0, 0.88)
        rounded((-0.986, latch_y, z - 0.012), (0.023, 0.032, 0.118),
                BRASS, 0.012, 'X', 2, 1.0, 0.86)
        bolt_request((-0.9745, latch_y, z + 0.037), (1, 0, 0),
                     0.009, 0.005, STEEL, 1.0, 5)

# ---------------------------------------------------------------------------
# Reading lights, captive lamp guards and berth electrical fittings
# ---------------------------------------------------------------------------

for s, cy, head, foot in berths:
    aft = cy < -3.5
    lamp_y = -3.84 if aft else -1.77
    switch_ys = (-4.12, -4.29, -4.45) if aft else (-2.05, -2.21, -2.38)

    for level, lamp_z in enumerate((1.26, 2.37)):
        x = s * 1.47
        # Spun-metal housing, opaque diffuser, rolled retaining ring.
        lathe_z(x, lamp_y,
                [(lamp_z - 0.052, 0.070),
                 (lamp_z - 0.045, 0.096),
                 (lamp_z - 0.032, 0.100),
                 (lamp_z - 0.025, 0.086),
                 (lamp_z + 0.035, 0.086),
                 (lamp_z + 0.043, 0.100),
                 (lamp_z + 0.054, 0.100)],
                FRAME, 14, 0.75,
                bands=[OPAL, STEEL, GASKET, CREAM, GALV, STEEL],
                caps=(OPAL, FRAME),
                band_rub=[0.10, 0.84, 0.14, 0.30, 0.58, 0.70])

        ceiling_z = 1.375 if level == 0 else 2.475
        tube((x, lamp_y, lamp_z + 0.043),
             (x, lamp_y, ceiling_z + 0.005),
             0.043, FRAME, 10, 0.50, 0.32)

        # Two bent retaining straps protect the lens from bedding.
        for dy in (-0.037, 0.037):
            sweep([(x - 0.091, lamp_y + dy, lamp_z - 0.027),
                   (x - 0.083, lamp_y + dy, lamp_z - 0.055),
                   (x - 0.067, lamp_y + dy, lamp_z - 0.061),
                   (x + 0.067, lamp_y + dy, lamp_z - 0.061),
                   (x + 0.083, lamp_y + dy, lamp_z - 0.055),
                   (x + 0.091, lamp_y + dy, lamp_z - 0.027)],
                  0.0046, STEEL, 6, 0.65, 0.61)

        sz = 0.94 if level == 0 else 2.05
        for i, sy in enumerate(switch_ys):
            box((s * 1.899, sy, sz), (0.034, 0.142, 0.178),
                FRAME, 0.65, 0.32)
            rounded((s * 1.879, sy, sz), (0.021, 0.113, 0.143),
                    CREAM, 0.012, 'X', 1, 0.75, 0.25)
            if i < 2:
                box((s * 1.862, sy, sz), (0.016, 0.082, 0.092),
                    DARK, 0.75, 0.28)
                box((s * 1.851, sy, sz), (0.017, 0.055, 0.068),
                    CREAM if i == 0 else FRAME, 0.75, 0.49,
                    angle=s * (0.10 if i == 0 else -0.10), axis='Y')
            else:
                tube((s * 1.870, sy, sz), (s * 1.854, sy, sz),
                     0.047, GASKET, 10, 0.75, 0.21)
                tube((s * 1.855, sy, sz), (s * 1.843, sy, sz),
                     0.037, DARK, 10, 0.75, 0.49)
            for dz in (-0.058, 0.058):
                bolt_request((s * 1.8685, sy, sz + dz),
                             (-s, 0, 0), 0.0055, 0.0035,
                             STEEL, 0.75, 2)

# ---------------------------------------------------------------------------
# Upholstery
# ---------------------------------------------------------------------------

def mattress(s, cy, z):
    # Four perimeter rings give the ticking its compressed rolled edge.
    outlines = [
        (z - 0.060, 0.851, 1.910, 0.072),
        (z - 0.038, 0.905, 1.964, 0.088),
        (z + 0.036, 0.910, 1.970, 0.094),
        (z + 0.060, 0.855, 1.913, 0.083),
    ]
    rings = []
    for zz, w, h, radius in outlines:
        rings.append([(s * (1.466 + u), cy + v, zz)
                      for u, v in rect_outline(w, h, radius, 3)])
    loft(rings, MATTRESS, 0.80, 0.12, True,
         bands=[MATTRESS, MATTRESS, MATTRESS],
         band_rub=[0.24, 0.08, 0.29],
         cap_detail=(0.20, 1.0))


def signed_power(v, power):
    return math.copysign(abs(v) ** power, v)


def pillow(s, cy, z, index):
    # Compressed superelliptical cross-sections, with small asymmetric ears.
    a = 0.365 * rng.uniform(0.97, 1.025)
    b = 0.205 * rng.uniform(0.95, 1.035)
    theta = rng.uniform(-0.055, 0.055)
    phase = rng.uniform(0, pi * 2.0)
    cx = 1.460 + rng.uniform(-0.012, 0.012)
    py = cy + rng.uniform(-0.012, 0.012)
    profiles = [(-0.052, 0.55), (-0.034, 0.89),
                (-0.004, 1.00), (0.030, 0.87), (0.052, 0.51)]
    rings = []
    for k, (dz, factor) in enumerate(profiles):
        ring = []
        for i in range(16):
            t = 2 * pi * i / 16
            wrinkle = 1.0 + 0.026 * sin(5 * t + phase) + 0.013 * sin(7 * t)
            u = a * factor * signed_power(cos(t), 0.58) * wrinkle
            v = b * factor * signed_power(sin(t), 0.59) * wrinkle
            xx = cx + u * cos(theta) - v * sin(theta)
            yy = py + u * sin(theta) + v * cos(theta)
            zz = z + dz
            if 0 < k < len(profiles) - 1:
                zz += 0.006 * sin(4 * t + phase) + 0.003 * cos(7 * t)
            ring.append((s * xx, yy, zz))
        rings.append(ring)
    mat = PILLOW_B if index in (2, 5, 8, 11) else PILLOW
    loft(rings, mat, 1.0, 0.06, True,
         band_rub=[0.08, 0.21, 0.19, 0.06],
         cap_detail=(0.30, 1.0))


pillow_index = 0
bedding = []
for bindex, (s, cy, head, foot) in enumerate(berths):
    for level in range(2):
        mz = 0.45 + 1.10 * level
        mattress(s, cy, mz)
        py = -3.77 if cy < -3.5 else -1.70
        for pz in ((0.54, 0.65) if level == 0 else (1.64, 1.75)):
            pillow(s, py, pz, pillow_index)
            pillow_index += 1
        bedding.append((s, cy, mz, bindex * 2 + level))

# ---------------------------------------------------------------------------
# Gathered curtains with working thickness and tied-back hourglass folds
# ---------------------------------------------------------------------------

# Each pair uses the extents of its own stowed curtain.
curtain_data = [
    (1, -1.66, 0.35, 0.92, -1.62, 0.26),
    (1, -3.29, 0.29, 0.92, -3.32, 0.22),
    (1, -1.61, 0.24, 2.02, -1.58, 0.18),
    (1, -3.33, 0.20, 2.02, -3.35, 0.15),
    (1, -3.77, 0.43, 0.92, -3.72, 0.32),
    (1, -5.32, 0.36, 0.92, -5.36, 0.27),
    (1, -3.68, 0.23, 2.02, -3.65, 0.18),
    (1, -5.40, 0.19, 2.02, -5.42, 0.15),
    (-1, -1.63, 0.29, 0.92, -1.60, 0.22),
    (-1, -3.31, 0.24, 0.92, -3.34, 0.18),
    (-1, -1.75, 0.53, 2.02, -1.69, 0.40),
    (-1, -3.21, 0.44, 2.02, -3.26, 0.33),
]


def gathered_curtain(s, cy, width, cz, tie_y, tie_width):
    folds = max(3, round(width / 0.076))
    cols = folds * 3 + 1
    levels = (0.0, 0.13, 0.36, 0.49, 0.63, 0.86, 1.0)
    phase = rng.uniform(-0.5, 0.5)
    front, back = [], []
    rod_z = 1.34 if cz < 1.0 else 2.45
    lower_z = cz - 0.438

    for f in levels:
        row, inner = [], []
        gather = math.exp(-((f - 0.49) / 0.18) ** 2)
        local_width = width * (1.0 - gather) + tie_width * gather
        center = cy + (tie_y - cy) * gather
        for i in range(cols):
            q = i / (cols - 1)
            t = q * folds * 2 * pi
            local_phase = phase + 0.45 * sin(5.5 * f + q * 2.8)
            wave = sin(t + local_phase)
            depth = (0.031 - 0.012 * gather) * wave
            depth += 0.006 * sin(1.7 * t + 2.3 * f + phase)
            xx = 0.996 + depth + 0.004 * sin(6.1 * f + phase)
            if f == 1.0:
                xx = 0.980 + depth * 0.40
            yy = center + (q - 0.5) * local_width
            yy += 0.006 * sin(pi * q) * sin(5.7 * f + phase)
            zz = lower_z * (1.0 - f) + (rod_z + 0.007) * f
            zz += (1.0 - f) ** 3 * (0.010 * sin(t + phase) +
                                     0.005 * sin(4.8 * q + phase))
            xx -= 0.045 * (1.0 - f)            # the hem hangs clear of mattress and blanket
            zz -= 0.030 * (1.0 - f) ** 4       # and ends behind the bed rail
            row.append((s * (xx - 0.0045), yy, zz))
            inner.append((s * (xx + 0.0045), yy, zz))
        front.append(row)
        back.append(inner)

    sheet_grid(front, back, CURTAIN, 1.0, 0.08)
    rounded((s * 0.950, tie_y, cz - 0.010),
            (0.023, tie_width, 0.059), TIE,
            0.016, 'X', 1, 1.0, 0.43)

    # Short wrap ends visibly turn into the gathered fabric.
    for sign in (-1, 1):
        yy = tie_y + sign * (tie_width * 0.5 - 0.010)
        box((s * 0.977, yy, cz - 0.010),
            (0.060, 0.019, 0.054), TIE, 0.86, 0.33)

    for q in (0.15, 0.85):
        yy = cy + (q - 0.5) * width
        tube((s * 0.980, yy - 0.010, rod_z),
             (s * 0.980, yy + 0.010, rod_z),
             0.021, BRASS, 8, 0.75, 0.58)


for item in curtain_data:
    gathered_curtain(*item)

# ---------------------------------------------------------------------------
# Individually rumpled wool blankets
# ---------------------------------------------------------------------------

def blanket(s, cy, mattress_z, index, cols, rows):
    phase = rng.uniform(0, 2 * pi)
    phase2 = rng.uniform(0, 2 * pi)
    skew = rng.uniform(-0.031, 0.031)
    offset = rng.uniform(-0.010, 0.010)
    bunch = rng.uniform(0.69, 0.86)
    front, underside = [], []

    # Three broad irregular ridges run into a folded, slightly diagonal
    # head end. The lower skin follows the mattress with compressed edges.
    for j in range(rows):
        v = j / (rows - 1)
        top_row, bottom_row = [], []
        for i in range(cols):
            u = i / (cols - 1)
            a = u * 2.0 - 1.0
            edge = abs(a)
            xx = 1.458 + offset + a * 0.459
            xx += 0.007 * sin(11 * v + phase) * (0.45 + edge * 0.55)
            xx += 0.004 * sin(23 * v + phase2) * edge
            yy = cy - 0.974 + 1.555 * v
            yy += skew * a * (0.35 + 0.65 * v)
            yy += 0.019 * sin(6.0 * u + phase) * v ** 5
            yy += 0.008 * sin(12.0 * u + phase2) * (1.0 - v) ** 4

            cross = 0.5 + 0.5 * sin(11.2 * u + 3.1 * v +
                                      0.85 * sin(7.1 * v + phase) + phase2)
            cross2 = 0.5 + 0.5 * cos(20.0 * u - 5.4 * v +
                                      1.2 * sin(4.3 * v + phase2))
            roll = math.exp(-((v - bunch - 0.050 * sin(4 * u + phase))
                              / 0.075) ** 2)
            crease = math.exp(-((v - 0.92 + 0.027 * cos(5 * u + phase2))
                                / 0.039) ** 2)
            ridge = math.exp(-((u - 0.33 - 0.095 * sin(5 * v + phase))
                               / 0.105) ** 2)
            wrinkle = 0.009 * sin(28.0 * u + 8.6 * v + phase)
            wrinkle += 0.006 * sin(14.0 * v - 7.1 * u + phase2)
            swelling = (0.053 + 0.046 * cross + 0.021 * cross2 +
                        0.038 * roll + 0.024 * ridge + 0.014 * crease +
                        wrinkle)
            taper = (1.0 - 0.52 * edge ** 5) * (
                1.0 - 0.39 * (1.0 - v) ** 7 - 0.19 * v ** 9)
            upper = mattress_z + 0.056 + swelling * taper
            upper -= 0.031 * edge ** 7
            lower = mattress_z + 0.049 - edge ** 7 * 0.032
            lower += 0.0035 * sin(9 * u + 6 * v + phase2)

            top_row.append((s * xx, yy, upper))
            bottom_row.append((s * (xx - a * 0.014),
                               yy + 0.008 * (1.0 - 2.0 * v), lower))
        front.append(top_row)
        underside.append(bottom_row)

    choices = (0, 1, 3, 0, 2, 1)
    wool = WOOL[choices[index]]
    sheet_grid(front, underside, wool, 1.0, 0.10)


# Reserve triangles for the most visible fasteners. The remaining budget
# determines the cloth resolution, without simplifying rigid contact geometry.
reserve = min(2000, max(850, int((LIMIT - tris) * 0.17)))
cloth_budget = LIMIT - tris - reserve

grid_choices = []
for nx in range(8, 23):
    for ny in range(12, 35):
        cost = 6 * (4 * nx * ny - 4)
        if cost <= cloth_budget:
            ratio = ny / nx
            if 1.29 <= ratio <= 1.91:
                score = cost - abs(ratio - 1.62) * 320
                grid_choices.append((score, nx, ny))

if not grid_choices:
    # Low-resolution fallback for Blender builds with unusual mesh settings.
    for nx in range(5, 19):
        for ny in range(7, 27):
            cost = 6 * (4 * nx * ny - 4)
            if cost <= LIMIT - tris:
                grid_choices.append((cost - abs(ny / nx - 1.6) * 100,
                                     nx, ny))

if not grid_choices:
    raise RuntimeError("Insufficient budget for the bedding")

_, blanket_cols, blanket_rows = max(grid_choices)
for item in bedding:
    blanket(*item, blanket_cols, blanket_rows)

# ---------------------------------------------------------------------------
# Captive hardware, distributed by visibility and remaining triangle budget
# ---------------------------------------------------------------------------

fasteners.sort(key=lambda record: (-record[0], record[1]))
for priority, _, p, normal, radius, depth, mat, detail in fasteners:
    n = 6
    cost = 4 * n - 4
    if tris + cost > LIMIT:
        break
    tube(p - normal * 0.0025, p + normal * depth,
         radius, mat, n, detail, 0.91, smooth=False)

# ---------------------------------------------------------------------------
# Assemble one static mesh and expose the required per-face bake attribute.
# ---------------------------------------------------------------------------

if tris > LIMIT:
    raise RuntimeError("NorthboundCabins exceeds triangle budget: %d" % tris)

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
rub_attr = mesh.attributes.new(name="rub", type='FLOAT', domain='FACE')

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_mats[i]
    poly.use_smooth = face_smooth[i]
    d = face_detail[i]

    # Hidden undersides, external wall backs and ceiling-facing surfaces
    # receive a smaller share of the common texture set.
    c = poly.center
    n = poly.normal
    if c.z < 0.009 and n.z < -0.70:
        d = min(d, 0.15)
    if abs(c.x) > 2.035 and n.x * c.x > 0.0:
        d = min(d, 0.20)
    if c.z > 2.70:
        d = min(d, 0.30)
    if c.z > 2.48 and n.z > 0.70:
        d = min(d, 0.20)
    if abs(c.x) > 1.926 and abs(c.y + 3.48) < 2.13:
        d = min(d, 0.30)
    if face_mats[i] == FLOOR and n.z > 0.60:
        d = 1.0

    detail_attr.data[i].value = float(d)
    rub_attr.data[i].value = float(face_rub[i])

mesh.update()

# Every shell is independently closed. Preserve intentional overlaps at
# welded joints and fitted boundaries, without welding neighbouring shells.
bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()
nonmanifold = sum(1 for edge in bm.edges if not edge.is_manifold)
bad_winding = sum(1 for edge in bm.edges
                  if edge.is_manifold and not edge.is_contiguous)
bm.free()

if nonmanifold or bad_winding:
    raise RuntimeError("Closed-shell validation failed: %d boundary edges, "
                       "%d winding errors" % (nonmanifold, bad_winding))

mesh.calc_loop_triangles()
actual_tris = len(mesh.loop_triangles)
if actual_tris > LIMIT:
    raise RuntimeError("Final mesh exceeds 30000 triangles")

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
obj["triangle_count"] = actual_tris
obj["texture_resolution"] = 2048
obj["passage_clear_width_m"] = 1.24
obj["static_vessel_part"] = True
