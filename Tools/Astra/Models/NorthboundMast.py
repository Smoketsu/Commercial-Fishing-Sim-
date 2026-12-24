import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(340927)

# NorthboundMast
# Ship-space coordinates in metres. Bow is -Y, starboard is -X.
# All geometry is accumulated directly into one mesh.
# Circular subdivisions are allocated against the final triangle budget.

PI = math.pi
TAU = 2.0 * PI
X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))
BUDGET = 11996

materials = []
parts = []


# ---------------------------------------------------------------------------
# Baked material inputs
# ---------------------------------------------------------------------------

def make_material(name, base, metallic, roughness, finish='paint', age=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    def feed(socket, value):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = tuple(value)
        else:
            links.new(value, socket)

    def operation(op, a, b, x, y, clamp=False):
        n = node('ShaderNodeMath', x, y)
        n.operation = op
        n.use_clamp = clamp
        feed(n.inputs[0], a)
        feed(n.inputs[1], b)
        return n.outputs[0]

    def multiply(a, b, x, y):
        return operation('MULTIPLY', a, b, x, y)

    def add(a, b, x, y):
        return operation('ADD', a, b, x, y)

    def subtract(a, b, x, y):
        return operation('SUBTRACT', a, b, x, y)

    def mix(a, b, factor, x, y):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = 'MIX'
        feed(n.inputs[0], factor)
        feed(n.inputs[1], a)
        feed(n.inputs[2], b)
        return n.outputs[0]

    def noise(co, scale, detail, rough, x, y, distortion=0.0):
        n = node('ShaderNodeTexNoise', x, y)
        n.noise_dimensions = '3D'
        feed(n.inputs['Vector'], co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def ramp(value, p0, p1, x, y, low=0.0, high=1.0):
        n = node('ShaderNodeValToRGB', x, y)
        n.color_ramp.interpolation = 'EASE'
        a, b = n.color_ramp.elements
        a.position = p0
        b.position = p1
        a.color = (low, low, low, 1.0)
        b.color = (high, high, high, 1.0)
        feed(n.inputs[0], value)
        return n.outputs['Color']

    def rgb(c, multiplier=1.0):
        return tuple(min(1.0, max(0.0, v * multiplier)) for v in c) + (1.0,)

    out = node('ShaderNodeOutputMaterial', 1740, 200)
    shader = node('ShaderNodeBsdfPrincipled', 1460, 200)
    links.new(shader.outputs['BSDF'], out.inputs['Surface'])

    tex = node('ShaderNodeTexCoord', -2100, 650)
    co = tex.outputs['Object']

    large = noise(co, 1.65, 4.0, 0.66, -1850, 850, 0.22)
    medium = noise(co, 13.0, 5.0, 0.72, -1850, 610, 0.17)
    small = noise(co, 94.0, 3.5, 0.69, -1850, 370, 0.12)
    grain = noise(co, 365.0, 2.0, 0.58, -1850, 130)

    stretch = node('ShaderNodeVectorMath', -1870, -140)
    stretch.operation = 'MULTIPLY'
    feed(stretch.inputs[0], co)
    stretch.inputs[1].default_value = (20.0, 20.0, 1.35)
    runoff = noise(stretch.outputs[0], 1.0, 3.7, 0.66, -1630, -140, 0.14)

    # Interpolated distances to physical boundaries of each fabricated part.
    # These attributes avoid artificial wear along triangulation diagonals.
    uv = node('ShaderNodeAttribute', -2080, -500)
    uv.attribute_name = 'FabricationLocal'
    extent = node('ShaderNodeAttribute', -2080, -750)
    extent.attribute_name = 'FabricationExtent'

    ab = node('ShaderNodeVectorMath', -1840, -520)
    ab.operation = 'ABSOLUTE'
    links.new(uv.outputs['Vector'], ab.inputs[0])

    distance = node('ShaderNodeVectorMath', -1610, -520)
    distance.operation = 'SUBTRACT'
    links.new(extent.outputs['Vector'], distance.inputs[0])
    links.new(ab.outputs[0], distance.inputs[1])

    split = node('ShaderNodeSeparateXYZ', -1410, -520)
    links.new(distance.outputs[0], split.inputs[0])

    edge_dist = operation('MINIMUM', split.outputs[0], split.outputs[1],
                          -1210, -510)
    edge_dist = operation('MINIMUM', edge_dist, split.outputs[2],
                          -1020, -510)

    edge_scale = multiply(edge_dist, 44.0, -830, -510)
    edge = operation('SUBTRACT', 1.0, edge_scale, -640, -510, True)
    edge = multiply(edge, edge, -450, -510)

    patch = ramp(large, 0.455, 0.565, -1370, 880)
    mottled = mix(rgb(base, 0.78), rgb(base, 1.10), patch, -1090, 850)
    faded = mix(mottled, rgb(base, 1.19), multiply(medium, 0.25, -1130, 650),
                -850, 790)

    if finish in ('paint', 'steel', 'exhaust'):
        rust_noise = add(multiply(medium, 0.57, -1370, 390),
                         multiply(small, 0.43, -1370, 240), -1160, 330)
        rust_noise = add(rust_noise, multiply(edge, 0.26, -270, -480),
                         -20, 350)
        chipped = ramp(rust_noise, 0.655, 0.745, 160, 365)
        exposed = ramp(rust_noise, 0.735, 0.835, 160, 145)

        stream = ramp(runoff, 0.60, 0.735, -1190, -100)
        wet_patch = ramp(large, 0.455, 0.70, -1180, 80)
        stream = multiply(stream, wet_patch, -950, -100)

        if finish == 'paint':
            primer = (0.178, 0.063, 0.025, 1.0)
            rust_dark = (0.057, 0.018, 0.007, 1.0)
            rust_light = (0.295, 0.088, 0.020, 1.0)
            chipped = multiply(chipped, age, 375, 395)
            exposed = multiply(exposed, age, 375, 155)
            washed = mix(faded, (0.235, 0.095, 0.037, 1.0),
                         multiply(stream, 0.29 * age, -680, -80), -370, 750)
            undercoat = mix(washed, primer, chipped, 580, 730)
            oxide = mix(rust_dark, rust_light, small, 370, 600)
            colored = mix(undercoat, oxide, exposed, 790, 690)
            shiny = multiply(edge, ramp(small, 0.54, 0.69, -220, -230),
                             65, -250)
            shiny = multiply(shiny, 0.66 * age, 270, -250)
            colored = mix(colored, (0.265, 0.287, 0.287, 1.0),
                          shiny, 990, 610)
            metal = add(metallic, multiply(shiny, 0.76, 510, -230),
                        760, -220)

        elif finish == 'steel':
            oxide = mix((0.080, 0.037, 0.015, 1.0),
                        (0.245, 0.106, 0.039, 1.0), medium, 340, 625)
            oxidized = multiply(chipped, 0.53 * age, 390, 420)
            colored = mix(faded, oxide, oxidized, 610, 670)
            polished = multiply(edge, 0.36, 390, -240)
            colored = mix(colored, (0.39, 0.43, 0.44, 1.0),
                          polished, 830, 650)
            metal = subtract(metallic, multiply(oxidized, 0.49, 590, 225),
                             810, 230)

        else:
            soot = ramp(large, 0.30, 0.70, -850, 35)
            colored = mix(faded, (0.017, 0.016, 0.014, 1.0),
                          multiply(soot, 0.44, -560, 60), 60, 720)
            colored = mix(colored, (0.123, 0.047, 0.016, 1.0),
                          multiply(chipped, 0.53, 370, 390), 640, 640)
            metal = metallic

        salt = ramp(add(multiply(small, 0.62, -690, 270),
                        multiply(large, 0.38, -690, 140), -470, 235),
                    0.63, 0.755, -250, 230)
        salt = multiply(salt, 0.23 * age, 820, 415)
        colored = mix(colored, (0.63, 0.66, 0.62, 1.0),
                      salt, 1190, 560)

        rough = add(roughness, multiply(subtract(medium, 0.5, 10, -50),
                                       0.31, 240, -45), 475, -45)
        rough = add(rough, multiply(chipped, 0.16, 535, 75), 970, 30)
        rough = subtract(rough, multiply(edge, 0.125, 800, -390), 1190, 10)

        relief = add(multiply(grain, 0.34, 300, -660),
                     multiply(small, 0.36, 300, -780), 545, -690)
        relief = add(relief, multiply(chipped, -0.24, 630, -840),
                     850, -700)
        strength = 0.27 if finish == 'paint' else 0.21
        depth = 0.0018

    elif finish == 'glass':
        colored = mix(rgb(base, 0.73), rgb(base, 1.12), medium, 400, 680)
        grime = ramp(runoff, 0.51, 0.73, -850, -40)
        colored = mix(colored, (0.125, 0.111, 0.078, 1.0),
                      multiply(grime, 0.24, 20, 65), 840, 600)
        metal = metallic
        rough = add(roughness, multiply(small, 0.115, 420, -100),
                    850, -70)
        relief = grain
        strength = 0.11
        depth = 0.00045

    else:
        colored = mix(faded, rgb(base, 1.34),
                      multiply(small, 0.18, 300, 440), 800, 660)
        metal = metallic
        rough = add(roughness, multiply(subtract(medium, 0.5, 350, 30),
                                       0.19, 600, 30), 880, 30)
        relief = grain
        strength = 0.16
        depth = 0.0007

    bump = node('ShaderNodeBump', 1170, -360)
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = depth
    feed(bump.inputs['Height'], relief)
    feed(shader.inputs['Base Color'], colored)
    feed(shader.inputs['Metallic'], metal)
    feed(shader.inputs['Roughness'], rough)
    links.new(bump.outputs['Normal'], shader.inputs['Normal'])

    materials.append(mat)
    return len(materials) - 1


BUFF = make_material('Mast | faded orange buff',
                     (0.575, 0.246, 0.061), 0.08, 0.48, 'paint', 1.0)
WHITE = make_material('Mast | chalked marine ivory',
                      (0.695, 0.706, 0.654), 0.05, 0.47, 'paint', 0.83)
GREY = make_material('Mast | weathered deck grey',
                     (0.174, 0.207, 0.213), 0.14, 0.49, 'paint', 1.0)
DARK = make_material('Mast | machinery charcoal',
                     (0.041, 0.052, 0.056), 0.22, 0.47, 'paint', 0.86)
GALV = make_material('Mast | galvanized fittings',
                     (0.283, 0.312, 0.309), 0.79, 0.385, 'steel', 0.74)
POLISH = make_material('Mast | worn handholds',
                       (0.344, 0.371, 0.369), 0.88, 0.29, 'steel', 0.36)
WIRE = make_material('Mast | tensioned steel wire',
                     (0.151, 0.170, 0.170), 0.81, 0.39, 'steel', 0.67)
STACK = make_material('Mast | heat stained exhaust',
                      (0.136, 0.132, 0.116), 0.61, 0.51, 'exhaust', 1.0)
RUBBER = make_material('Mast | cable and EPDM',
                       (0.013, 0.017, 0.019), 0.02, 0.57, 'rubber')
SOOT = make_material('Mast | soot inside pipes',
                     (0.006, 0.0065, 0.006), 0.11, 0.79, 'rubber')
DOME = make_material('Mast | aged radome composite',
                     (0.735, 0.737, 0.677), 0.01, 0.42, 'composite')
AMBER = make_material('Mast | dull sodium glazing',
                      (0.445, 0.287, 0.106), 0.16, 0.31, 'glass')
RED = make_material('Mast | port lens',
                    (0.302, 0.016, 0.009), 0.14, 0.29, 'glass')
GREEN = make_material('Mast | starboard lens',
                      (0.012, 0.180, 0.093), 0.15, 0.30, 'glass')
CLEAR = make_material('Mast | clouded masthead lens',
                      (0.527, 0.519, 0.410), 0.12, 0.32, 'glass')


# ---------------------------------------------------------------------------
# Mesh construction. Each loft is a closed solid with consistently oriented
# sections. A section is a centre, two transverse axes and an outline.
# ---------------------------------------------------------------------------

def basis(axis, preferred=None):
    w = Vector(axis).normalized()
    if preferred is None:
        preferred = X if abs(w.x) < 0.89 else Y
    u = Vector(preferred) - w * w.dot(Vector(preferred))
    if u.length_squared < 1.0e-12:
        v0 = Z if abs(w.z) < 0.89 else Y
        u = v0 - w * w.dot(v0)
    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def submit(sections, mat, detail, low, high, circular=True,
           side_materials=None, end_materials=None, priority=1.0,
           smooth=True):
    if side_materials is None:
        side_materials = [mat] * (len(sections) - 1)
    if end_materials is None:
        end_materials = (mat, mat)
    assert len(side_materials) == len(sections) - 1
    parts.append({
        'sections': sections,
        'mat': mat,
        'detail': float(detail),
        'n': int(low),
        'high': int(high),
        'circular': circular,
        'sides': list(side_materials),
        'ends': end_materials,
        'priority': priority,
        'smooth': smooth,
    })


def circular_section(center, u, v, radius):
    return (Vector(center), Vector(u), Vector(v), float(radius))


def polygon_section(center, u, v, outline):
    return (Vector(center), Vector(u), Vector(v), list(outline))


def turned(origin, axis, profile, mat, detail=0.5, low=8, high=18,
           side_materials=None, end_materials=None, priority=1.0,
           preferred=None, smooth=True):
    origin = Vector(origin)
    u, v, w = basis(axis, preferred)
    sections = [
        circular_section(origin + w * d, u, v, radius)
        for d, radius in profile
    ]
    submit(sections, mat, detail, low, high, True, side_materials,
           end_materials, priority, smooth)


def rod(a, b, radius, mat, detail=0.5, low=6, high=12,
        priority=1.0, smooth=True):
    a, b = Vector(a), Vector(b)
    axis = b - a
    if axis.length < 1.0e-6:
        return
    turned(a, axis, [(0.0, radius), (axis.length, radius)],
           mat, detail, low, high, priority=priority, smooth=smooth)


def cyl(center, radius, length, mat, axis=Z, detail=0.5,
        low=8, high=16, priority=1.0, smooth=True):
    center = Vector(center)
    w = Vector(axis).normalized()
    rod(center - w * (length * 0.5), center + w * (length * 0.5),
        radius, mat, detail, low, high, priority, smooth)


def hex_head(center, radius, length, axis=Z, mat=GALV, detail=1.0):
    cyl(center, radius, length, mat, axis, detail, 6, 6, 1.0, False)


def outline_rect(width, height, cut=0.0):
    a = width * 0.5
    b = height * 0.5
    if cut <= 0.0:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    c = min(cut, a * 0.84, b * 0.84)
    return [
        (-a + c, -b), (a - c, -b),
        (a, -b + c), (a, b - c),
        (a - c, b), (-a + c, b),
        (-a, b - c), (-a, -b + c),
    ]


def beam(a, b, width, height, mat, detail=0.5, cut=0.0,
         preferred=None):
    a, b = Vector(a), Vector(b)
    if (b - a).length < 1.0e-6:
        return
    u, v, w = basis(b - a, preferred)
    outline = outline_rect(width, height, cut)
    sections = [
        polygon_section(a, u, v, outline),
        polygon_section(b, u, v, outline),
    ]
    n = len(outline)
    submit(sections, mat, detail, n, n, False, smooth=False)


def box(center, size, mat, detail=0.5, cut=0.0):
    c = Vector(center)
    sx, sy, sz = size
    beam(c - Z * (sz * 0.5), c + Z * (sz * 0.5),
         sx, sy, mat, detail, cut, X)


def face_box(center, width, depth, height, mat, detail=0.5,
             cut=0.0, direction=-Y):
    c = Vector(center)
    w = Vector(direction).normalized()
    beam(c - w * (depth * 0.5), c + w * (depth * 0.5),
         width, height, mat, detail, cut, X)


def tapered_box(a, b, width_a, height_a, width_b, height_b,
                mat, detail=0.5, cut=0.0, preferred=None):
    a, b = Vector(a), Vector(b)
    u, v, w = basis(b - a, preferred)
    oa = outline_rect(width_a, height_a, cut)
    ob = outline_rect(width_b, height_b, cut)
    n = len(oa)
    submit([polygon_section(a, u, v, oa),
            polygon_section(b, u, v, ob)],
           mat, detail, n, n, False, smooth=False)


def gusset(origin, along, up, length, height, thickness, mat, detail=0.5):
    origin = Vector(origin)
    u = Vector(along).normalized()
    v = Vector(up).normalized()
    w = u.cross(v).normalized()
    poly = [(0.0, 0.0), (length, 0.0), (0.0, height)]
    sections = [
        polygon_section(origin - w * thickness * 0.5, u, v, poly),
        polygon_section(origin + w * thickness * 0.5, u, v, poly),
    ]
    submit(sections, mat, detail, 3, 3, False, smooth=False)


def cable(points, radius, mat=RUBBER, detail=0.5, low=5, high=8,
          priority=0.72):
    pts = [Vector(p) for p in points]
    sections = []
    previous = None
    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()
        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()
        else:
            tangent = ((p - pts[i - 1]).normalized() +
                       (pts[i + 1] - p).normalized()).normalized()
        u, v, w = basis(tangent, previous)
        previous = u
        sections.append(circular_section(p, u, v, radius))
    submit(sections, mat, detail, low, high, True, priority=priority)


def foot_plate(x, y, z, sx, sy, mat=GREY, detail=1.0,
               bolts=True, bolt_radius=0.018):
    box((x, y, z + 0.019), (sx, sy, 0.038), mat, detail, 0.022)
    if bolts:
        for ix in (-1, 1):
            for iy in (-1, 1):
                hex_head((x + ix * (sx * 0.5 - 0.038),
                          y + iy * (sy * 0.5 - 0.038), z + 0.046),
                         bolt_radius, 0.021, Z, GALV, detail)


# ---------------------------------------------------------------------------
# Forward welded mast, spreaders and climbing ladder
# ---------------------------------------------------------------------------

mast_y = -5.2
spine_y = -5.247

foot_plate(0.0, spine_y, 5.976, 0.365, 0.308, BUFF)
tapered_box((0.0, spine_y, 5.995), (0.0, spine_y, 8.852),
            0.195, 0.153, 0.141, 0.131,
            BUFF, 1.0, 0.017, X)

for sign in (-1, 1):
    gusset((sign * 0.076, spine_y, 6.005), X * sign, Z,
           0.085, 0.218, 0.054, BUFF, 1.0)

turned((0.0, mast_y, 8.65), Z,
       [(0.0, 0.079), (0.112, 0.079), (0.16, 0.065),
        (0.825, 0.051), (0.866, 0.051)],
       BUFF, 0.3, 9, 19, priority=1.2)

cyl((0.0, mast_y, 8.826), 0.087, 0.066, GALV, Z, 0.5, 9, 18)
cyl((0.0, mast_y, 9.376), 0.102, 0.066, BUFF, Z, 0.25, 9, 18)

spreader_levels = (6.43, 7.37, 8.37)

for index, level in enumerate(spreader_levels):
    top = level + 0.224
    beam((-1.40, mast_y, top), (1.40, mast_y, top),
         0.070, 0.090, BUFF, 0.5 if index < 2 else 0.3,
         0.010, Y)

    for sign in (-1, 1):
        beam((sign * 0.062, mast_y, level - 0.245),
             (sign * 1.188, mast_y, top - 0.022),
             0.049, 0.057, BUFF, 0.5, 0.0, Y)

        box((sign * 1.104, mast_y, top + 0.043),
            (0.171, 0.087, 0.022), GALV, 0.5)

    box((0.0, mast_y - 0.025, top - 0.028),
        (0.235, 0.102, 0.173), BUFF, 0.5, 0.012)

ladder_x = (-0.21, 0.21)
rung_heights = (6.12, 6.44, 6.76, 7.08, 7.40, 7.71, 8.03, 8.35, 8.67)

for x in ladder_x:
    cyl((x, -5.09, 7.39), 0.021, 2.90, GALV, Z, 1.0, 9, 17, 1.55)
    cyl((x, -5.09, 5.998), 0.037, 0.094, GALV, Z, 1.0, 8, 13)
    cyl((x, -5.09, 8.818), 0.024, 0.042, POLISH, Z, 0.5, 7, 13)

    for level in spreader_levels:
        z = level + 0.217
        beam((x, -5.199, z), (x, -5.084, z),
             0.039, 0.051, GALV, 1.0, 0.0, X)

for i, z in enumerate(rung_heights):
    rod((-0.230, -5.09, z), (0.230, -5.09, z),
        0.020, POLISH, 1.0, 8, 15, 1.65)
    for x in ladder_x:
        cyl((x, -5.09, z), 0.0255, 0.035,
            GALV, X, 1.0, 6, 9, 0.85)


# ---------------------------------------------------------------------------
# Radar platforms and two enclosed open-array scanner assemblies
# ---------------------------------------------------------------------------

def scanner(cx, cy, blade_z, length, depth, blade_height,
            deck_z, upper=False):
    d = 0.28 if upper else 0.5
    deck_w = 0.705 if upper else 0.844
    deck_l = 0.544 if upper else 0.676
    plate_mat = GREY if not upper else BUFF

    box((cx, cy, deck_z), (deck_w, deck_l, 0.054),
        plate_mat, d, 0.045)

    for sign in (-1, 1):
        x = cx + sign * (deck_w * 0.5 - 0.047)
        box((x, cy, deck_z - 0.048),
            (0.045, deck_l - 0.024, 0.071), plate_mat, d)

    start_z = deck_z + 0.019
    gear_top = blade_z - blade_height * 0.5 - 0.065
    gear_h = gear_top - start_z
    gear_w = 0.376 if upper else 0.444
    gear_d = 0.312 if upper else 0.360

    box((cx, cy, start_z + gear_h * 0.5),
        (gear_w, gear_d, gear_h), WHITE, d, 0.042)
    box((cx, cy, start_z + 0.013),
        (gear_w + 0.072, gear_d + 0.067, 0.037), GALV, d, 0.032)

    for ix in (-1, 1):
        for iy in (-1, 1):
            hex_head((cx + ix * (gear_w * 0.5 + 0.009),
                      cy + iy * (gear_d * 0.5 + 0.007),
                      start_z + 0.039),
                     0.014, 0.018, Z, GALV, d)

    turned((cx, cy, gear_top - 0.018), Z,
           [(0.0, 0.159), (0.034, 0.159),
            (0.040, 0.126), (0.086, 0.126),
            (0.095, 0.151), (0.116, 0.151)],
           WHITE, d, 10, 20,
           side_materials=[GALV, GALV, DARK, WHITE, WHITE],
           priority=1.23)

    half = length * 0.5
    segment_length = half - 0.002

    for sign in (-1, 1):
        center_x = cx + sign * half * 0.5
        face_box((center_x, cy, blade_z),
                 segment_length, depth, blade_height, WHITE, d,
                 0.031 if not upper else 0.024)

        strip_w = segment_length - (0.111 if not upper else 0.087)
        face_box((center_x + 0.010, cy - depth * 0.5 - 0.013, blade_z),
                 strip_w, 0.030, 0.050 if not upper else 0.039,
                 DOME, d, 0.009)

    face_box((cx, cy + 0.006, blade_z - 0.013),
             0.116, depth + 0.008, blade_height - 0.009,
             WHITE, d, 0.018)

    box((cx, cy + gear_d * 0.5 + 0.012, start_z + gear_h * 0.46),
        (0.156, 0.055, max(0.070, gear_h * 0.62)), GREY, d, 0.012)

    cable([(cx + 0.055, cy + gear_d * 0.5 + 0.020,
            start_z + gear_h * 0.33),
           (cx + 0.055, cy + gear_d * 0.5 + 0.057,
            start_z + gear_h * 0.24),
           (cx + 0.055, cy + gear_d * 0.5 + 0.075, deck_z + 0.020),
           (cx + 0.055, cy + gear_d * 0.5 + 0.086, deck_z - 0.024)],
          0.013, RUBBER, d)


# The lower scanner retains the two original 1.17 m blade housings.
radar_specs = [
    (-0.45, -6.97, 7.37, 2.35, 0.25, 0.24, 6.875, False),
    (0.0, -6.205, 9.045, 1.78, 0.217, 0.202, 8.614, True),
]

for spec in radar_specs:
    scanner(*spec)

for sign in (-1, 1):
    beam((sign * 0.063, -5.288, 6.824),
         (-0.45 + sign * 0.315, -7.225, 6.824),
         0.065, 0.091, BUFF, 0.5, 0.0, X)

    beam((sign * 0.059, -5.284, 6.185),
         (-0.45 + sign * 0.308, -6.917, 6.812),
         0.054, 0.067, BUFF, 0.5, 0.0, X)

    beam((sign * 0.058, -5.273, 8.559),
         (sign * 0.257, -6.408, 8.562),
         0.052, 0.076, BUFF, 0.3, 0.0, X)

    beam((sign * 0.060, -5.272, 8.160),
         (sign * 0.249, -6.210, 8.554),
         0.047, 0.058, BUFF, 0.3, 0.0, X)


# ---------------------------------------------------------------------------
# Antennas, navigation lights and compressed-air horn
# ---------------------------------------------------------------------------

def whip(x, y, bottom, top, roof_mount=False):
    if roof_mount:
        cyl((x, y, bottom + 0.024), 0.068, 0.048,
            GREY, Z, 1.0, 9, 16)
        turned((x, y, bottom + 0.025), Z,
               [(0.0, 0.045), (0.105, 0.045),
                (0.131, 0.036), (1.304, 0.036),
                (1.325, 0.043), (1.35, 0.043)],
               WHITE, 1.0, 8, 15,
               side_materials=[GALV, GALV, WHITE, WHITE, GALV],
               priority=1.25)
        root = bottom + 1.323
        radius = 0.015
    else:
        root = bottom
        radius = 0.018

    cyl((x, y, root + 0.045), 0.031, 0.113,
        DARK, Z, 0.5, 7, 12)
    turned((x, y, root + 0.067), Z,
           [(0.0, radius * 1.20),
            (0.106, radius),
            (top - root - 0.067, radius * 0.48)],
           DOME, 0.3, 6, 11, priority=0.87)
    cyl((x, y, root + 0.103), 0.023, 0.046,
        GALV, Z, 0.5, 6, 10)


for x in (-2.23, 2.23):
    whip(x, -8.31, 5.945, 8.80, True)

for x in (-1.09, 1.09):
    whip(x, mast_y, 8.61, 10.05, False)


def nav_light(x, y, z, radius, height, lens, detail):
    o = Vector((x, y, z))
    profile = [
        (0.0, radius * 0.94),
        (height * 0.17, radius * 0.94),
        (height * 0.22, radius * 0.81),
        (height * 0.72, radius * 0.81),
        (height * 0.77, radius),
        (height * 0.89, radius),
        (height, radius * 0.69),
    ]
    turned(o, Z, profile, DARK, detail, 10, 22,
           side_materials=[DARK, GALV, lens, GALV, DARK, DARK],
           priority=1.30)
    for angle in (0.25 * PI, 0.92 * PI, 1.59 * PI):
        offset = Vector((math.cos(angle), math.sin(angle), 0.0))
        offset *= radius * 0.835
        rod(o + offset + Z * (height * 0.15),
            o + offset + Z * (height * 0.83),
            0.008, GALV, detail, 4, 6, 0.48)


nav_light(0.0, mast_y, 9.495, 0.100, 0.190, CLEAR, 0.25)

for sign in (-1, 1):
    x = sign * 1.304
    box((x, mast_y, 7.646), (0.177, 0.152, 0.027), BUFF, 0.5)
    nav_light(x, mast_y, 7.653, 0.077, 0.173,
              GREEN if sign < 0 else RED, 0.5)

    # Inboard light shield.
    box((x - sign * 0.082, mast_y + 0.010, 7.742),
        (0.018, 0.166, 0.198), DARK, 0.5)


def horn():
    origin = Vector((0.660, -5.192, 6.835))
    axis = -Y
    profile = [
        (0.000, 0.071), (0.081, 0.071),
        (0.108, 0.044), (0.210, 0.046),
        (0.338, 0.070), (0.460, 0.126),
        (0.476, 0.137), (0.499, 0.137),
        (0.499, 0.117), (0.464, 0.108),
        (0.348, 0.057), (0.224, 0.033),
    ]
    turned(origin, axis, profile, WHITE, 0.5, 10, 22,
           side_materials=[GREY, GALV, WHITE, WHITE, WHITE, WHITE,
                           GALV, GALV, DARK, DARK, SOOT],
           end_materials=(GREY, SOOT), priority=1.35)
    box((0.660, -5.235, 6.734),
        (0.110, 0.112, 0.168), GALV, 0.5, 0.012)


horn()


# ---------------------------------------------------------------------------
# Satellite terminal with rolled housing edges and mounting pedestal
# ---------------------------------------------------------------------------

sat_x, sat_y = -0.55, -3.12

cyl((sat_x, sat_y, 5.936), 0.172, 0.052,
    GREY, Z, 1.0, 12, 22, 1.3)

turned((sat_x, sat_y, 5.925), Z,
       [(0.0, 0.115), (0.062, 0.115),
        (0.108, 0.092), (0.566, 0.092),
        (0.609, 0.115), (0.657, 0.115)],
       WHITE, 1.0, 10, 20,
       side_materials=[GALV, WHITE, WHITE, WHITE, GALV],
       priority=1.3)

for angle in (0.0, PI * 0.5, PI, PI * 1.5):
    hex_head((sat_x + 0.143 * math.cos(angle),
              sat_y + 0.143 * math.sin(angle), 5.971),
             0.016, 0.021)

radome_profile = [
    (0.000, 0.408),
    (0.012, 0.466),
    (0.037, 0.475),
    (0.058, 0.457),
    (0.302, 0.457),
    (0.321, 0.475),
    (0.349, 0.475),
    (0.367, 0.460),
    (0.462, 0.450),
    (0.558, 0.418),
    (0.648, 0.361),
    (0.719, 0.285),
    (0.767, 0.197),
    (0.791, 0.107),
    (0.800, 0.039),
]

turned((sat_x, sat_y, 6.540), Z, radome_profile, DOME, 1.0,
       16, 34,
       side_materials=[WHITE, WHITE, WHITE, DOME, WHITE, WHITE,
                       DOME, DOME, DOME, DOME, DOME, DOME, DOME, DOME],
       end_materials=(GREY, DOME), priority=2.25)

# The segmented hardware follows the circumference of the two old rims.
for i in range(8):
    angle = TAU * (i + 0.5) / 8.0
    x = sat_x + 0.447 * math.cos(angle)
    y = sat_y + 0.447 * math.sin(angle)
    hex_head((x, y, 6.896), 0.013, 0.018, Z, GALV, 1.0)


# ---------------------------------------------------------------------------
# Horizontal roof canisters and retaining saddles
# ---------------------------------------------------------------------------

canisters = [
    (1.78, -8.32, 6.40, (-7.90, -8.74)),
    (-2.22, -3.54, 6.40, (-3.12, -3.96)),
]

for cx, cy, cz, strap_y in canisters:
    turned((cx, cy - 0.65, cz), Y,
           [(0.000, 0.245), (0.018, 0.278),
            (0.060, 0.308), (0.105, 0.315),
            (1.195, 0.315), (1.240, 0.308),
            (1.282, 0.278), (1.300, 0.245)],
           WHITE, 1.0, 14, 28, priority=1.85)

    for sy in strap_y:
        turned((cx, sy - 0.030, cz), Y,
               [(0.000, 0.323), (0.012, 0.340),
                (0.048, 0.340), (0.060, 0.323)],
               GALV, 1.0, 12, 24,
               side_materials=[GALV, GREY, GALV], priority=1.5)

        box((cx, sy, 6.070), (0.780, 0.150, 0.150),
            GREY, 1.0, 0.019)

        for sign in (-1, 1):
            x = cx + sign * 0.292
            beam((x, sy, 6.092),
                 (cx + sign * 0.320, sy, 6.315),
                 0.046, 0.061, GALV, 1.0, 0.0, Y)
            hex_head((cx + sign * 0.353, sy, 6.155),
                     0.017, 0.023, Z, GALV, 1.0)

    for sign in (-1, 1):
        box((cx + sign * 0.311, cy, cz + 0.005),
            (0.025, 1.135, 0.032), WHITE, 1.0)

    for sy in strap_y:
        for sign in (-1, 1):
            box((cx + sign * 0.334, sy, cz - 0.025),
                (0.030, 0.081, 0.095), GALV, 1.0, 0.009)


# ---------------------------------------------------------------------------
# Twin exhaust uptakes, flange collars and hollow swept outlets
# ---------------------------------------------------------------------------

def exhaust(x, y):
    # Sweep the centreline through a ninety-degree elbow. The last rings
    # return inside the outlet to form a substantial metal wall and throat.
    r = 0.215
    bend = 0.300
    z_start = 7.755
    sections = []

    def section(cy, cz, angle, radius):
        v = Vector((0.0, math.cos(angle), -math.sin(angle)))
        sections.append(circular_section((x, cy, cz), X, v, radius))

    section(y, 5.977, 0.0, 0.207)
    section(y, 6.048, 0.0, r)
    section(y, 7.530, 0.0, r)
    section(y, z_start, 0.0, r)

    for i in range(1, 5):
        a = (PI * 0.5) * (i / 4.0)
        section(y + bend * (1.0 - math.cos(a)),
                z_start + bend * math.sin(a), a, r)

    outlet_z = z_start + bend
    section(y + 0.461, outlet_z, PI * 0.5, r)
    section(y + 0.488, outlet_z, PI * 0.5, 0.218)
    section(y + 0.488, outlet_z, PI * 0.5, 0.190)
    section(y + 0.445, outlet_z, PI * 0.5, 0.187)
    section(y + 0.303, outlet_z, PI * 0.5, 0.187)

    submit(sections, STACK, 0.5, 12, 25, True,
           side_materials=[STACK, STACK, STACK, STACK, STACK, STACK,
                           STACK, STACK, GALV, STACK, SOOT, SOOT],
           end_materials=(STACK, SOOT), priority=1.65)

    for z in (6.19, 6.76, 7.36):
        cyl((x, y, z), 0.225, 0.080,
            GALV, Z, 1.0 if z < 7.0 else 0.5, 12, 24, 1.38)

        # Split clamp ears and horizontal fastener.
        box((x - 0.215, y, z), (0.050, 0.105, 0.067),
            STACK, 1.0)
        hex_head((x - 0.237, y, z), 0.022, 0.039,
                 X, GALV, 1.0)


for y in (-2.20, -2.94):
    exhaust(1.80, y)


# ---------------------------------------------------------------------------
# Aft light mast, box-section uprights and sodium deck floodlights
# ---------------------------------------------------------------------------

aft_x = 0.72
aft_y = -28.0

for z, h in ((6.35, 0.10), (7.98, 0.11)):
    box((aft_x, aft_y, z), (1.38, 0.19, h),
        BUFF, 0.3, 0.015)

for x in (0.078, 1.362):
    beam((x, aft_y, 6.307), (x, aft_y, 7.993),
         0.095, 0.124, BUFF, 0.3, 0.013, X)

    for z in (6.363, 7.935):
        direction = X if x < aft_x else -X
        up = Z if z < 7.0 else -Z
        gusset((x, aft_y, z), direction, up,
               0.167, 0.174, 0.065, BUFF, 0.3)

    # Lower mounting shoes remain inside the original crosshead envelope.
    box((x, aft_y, 6.315), (0.135, 0.188, 0.046), GREY, 0.3)

    for z in (6.21, 7.41):
        outer = -0.14 if x < aft_x else 1.58
        box(((outer + x) * 0.5, -28.005, z),
            (abs(outer - x) + 0.100, 0.084, 0.068), BUFF, 0.3)

        if z < 7.0:
            beam((x, aft_y, 6.354),
                 (outer, aft_y, 6.228),
                 0.047, 0.060, BUFF, 0.3, 0.0, Y)


def floodlight(x, y, z):
    # The lens faces toward the working deck, in the +Y direction.
    detail = 0.3
    tapered_box((x, y - 0.130, z), (x, y + 0.068, z),
                0.328, 0.146, 0.444, 0.188,
                GREY, detail, 0.022, X)

    face_box((x, y + 0.090, z),
             0.450, 0.063, 0.190, BUFF, detail, 0.021, Y)
    face_box((x, y + 0.122, z),
             0.391, 0.021, 0.141, RUBBER, detail, 0.016, Y)
    face_box((x, y + 0.140, z),
             0.360, 0.050, 0.110, AMBER, detail, 0.015, Y)

    box((x, y + 0.125, z + 0.092),
        (0.443, 0.104, 0.019), GREY, detail)

    for sign in (-1, 1):
        tx = x + sign * 0.205
        box((tx, y - 0.057, z - 0.008),
            (0.035, 0.154, 0.107), GALV, detail)
        hex_head((x + sign * 0.226, y - 0.032, z),
                 0.025, 0.029, X, GALV, detail)

    box((x, y - 0.112, z - 0.029),
        (0.222, 0.062, 0.082), DARK, detail, 0.009)


lamp_positions = [
    (1.58, -27.89, 6.21),
    (1.58, -27.89, 7.41),
    (-0.14, -27.89, 6.21),
    (-0.14, -27.89, 7.41),
]

for p in lamp_positions:
    floodlight(*p)


# ---------------------------------------------------------------------------
# Standing rigging with terminal sockets, open turnbuckles and welded lugs
# ---------------------------------------------------------------------------

def tension_gear(anchor, target, start_distance, length, scale=1.0,
                 detail=0.5):
    a, b = Vector(anchor), Vector(target)
    u, v, w = basis(b - a, X)
    p = a + w * start_distance
    q = p + w * length
    r = scale

    rod(a, p + w * 0.044, 0.0125 * r, GALV, detail, 6, 10, 1.05)
    rod(q - w * 0.043, q + w * 0.093, 0.0125 * r,
        GALV, detail, 6, 10, 1.05)

    for end, sign in ((p, 1.0), (q, -1.0)):
        cyl(end, 0.032 * r, 0.050 * r,
            GALV, w, detail, 7, 12, 1.05)
        hex_head(end - w * sign * (0.038 * r),
                 0.023 * r, 0.024 * r, w, GALV, detail)

    for sign in (-1, 1):
        offset = u * (sign * 0.024 * r)
        beam(p + offset, q + offset,
             0.015 * r, 0.021 * r,
             GALV, detail, 0.0, u)

    turned(q + w * 0.068, w,
           [(0.0, 0.018 * r), (0.065 * r, 0.018 * r),
            (0.091 * r, 0.010 * r)],
           GALV, detail, 6, 11, priority=0.95)

    return q + w * (0.139 * r)


short_stays = [
    ((-2.800, -7.940, 5.990), (-0.036, -5.225, 9.392)),
    ((-2.760, -3.300, 5.990), (-0.040, -5.178, 9.392)),
    ((2.220, -6.750, 5.990), (0.043, -5.213, 9.392)),
]

for i, (bottom, top) in enumerate(short_stays):
    a, b = Vector(bottom), Vector(top)
    direction = (b - a).normalized()

    # The welded lug starts at the original roof contact plane.
    box((a.x, a.y, 5.995), (0.103, 0.121, 0.030),
        GREY, 1.0, 0.014)
    lug_top = a + direction * 0.112
    beam(a + Z * 0.009, lug_top, 0.044, 0.052,
         GALV, 1.0, 0.0, X)

    pin_axis = direction.cross(Z).normalized()
    cyl(lug_top, 0.024, 0.085, GALV, pin_axis, 1.0, 7, 12)
    hex_head(lug_top + pin_axis * 0.041,
             0.020, 0.021, pin_axis, GALV, 1.0)

    tail = tension_gear(lug_top, b, 0.092 + i * 0.018,
                        0.246, 1.0, 1.0)
    rod(tail, b, 0.0095, WIRE, 0.5, 5, 9, 0.91)
    rod(b - direction * 0.106, b + direction * 0.025,
        0.0155, GALV, 0.3, 6, 10)


# These two long stays reproduce the two measured diagonal envelopes.
long_stays = [
    ((-0.230, -28.0, 7.41), (-1.170, -5.20, 8.68)),
    ((1.710, -28.0, 7.41), (1.150, -5.20, 8.68)),
]

for i, (aft, forward) in enumerate(long_stays):
    a, b = Vector(aft), Vector(forward)
    sign = -1 if i == 0 else 1

    # The terminal is carried behind the floodlight by its bracket.
    box((a.x - sign * 0.054, -28.009, 7.411),
        (0.162, 0.084, 0.087), GALV, 0.3, 0.011)
    cyl((a.x, -28.0, 7.411), 0.028, 0.092,
        GALV, X, 0.3, 7, 12)

    box((b.x, b.y, 8.634),
        (0.069, 0.068, 0.119), GALV, 0.3, 0.010)
    cyl(b, 0.024, 0.077, GALV, X, 0.3, 7, 12)

    tail = tension_gear(a, b, 0.145, 0.335, 1.11, 0.3)
    direction = (b - tail).normalized()
    end = b - direction * 0.095

    points = []
    for j in range(9):
        t = j / 8.0
        p = tail.lerp(end, t)
        p.z -= (0.079 + i * 0.018) * 4.0 * t * (1.0 - t)
        p.x += (0.012 if i == 0 else -0.009) * math.sin(PI * t)
        points.append(p)
    cable(points, 0.010, WIRE, 0.2, 5, 8, 0.88)
    rod(end - direction * 0.020, b + direction * 0.015,
        0.017, GALV, 0.3, 6, 10)


# ---------------------------------------------------------------------------
# Cable harnesses, gland boxes and retaining clips
# ---------------------------------------------------------------------------

# A paired run on the forward face of the mast leaves the climbing side clear.
for i, x in enumerate((-0.056, -0.020)):
    cable([
        (x, -5.303, 5.991),
        (x, -5.329, 6.090),
        (x, -5.333, 6.460),
        (x, -5.326, 7.185),
        (x, -5.324, 7.880),
        (x, -5.320, 8.455),
        (x, -5.299, 8.635),
        (x, -5.255, 8.748),
    ], 0.013 if i == 0 else 0.010, RUBBER, 1.0, 5, 9, 1.1)

for z in (6.185, 6.570, 6.985, 7.440, 7.865, 8.291, 8.536):
    box((-0.039, -5.326, z),
        (0.104, 0.051, 0.024), GALV, 1.0)
    hex_head((0.002, -5.352, z), 0.0105, 0.013,
             -Y, GALV, 1.0)

box((0.086, -5.325, 6.292),
    (0.157, 0.113, 0.226), GREY, 1.0, 0.017)
face_box((0.086, -5.386, 6.292),
         0.145, 0.026, 0.204, GREY, 1.0, 0.016)

for ix in (-1, 1):
    for iz in (-1, 1):
        hex_head((0.086 + ix * 0.051, -5.402, 6.292 + iz * 0.078),
                 0.0105, 0.015, -Y, GALV, 1.0)

for x in (0.050, 0.111):
    cyl((x, -5.328, 6.168), 0.021, 0.052,
        DARK, Z, 1.0, 6, 10)

# Lower scanner supply follows its structural cantilever.
cable([
    (-0.058, -5.320, 6.740),
    (-0.086, -5.401, 6.778),
    (-0.174, -5.747, 6.789),
    (-0.285, -6.181, 6.788),
    (-0.390, -6.642, 6.789),
    (-0.395, -6.805, 6.819),
    (-0.395, -6.805, 6.882),
], 0.016, RUBBER, 0.5, 5, 9, 0.92)

for t in (0.22, 0.48, 0.72):
    p = Vector((-0.063, -5.288, 6.824)).lerp(
        Vector((-0.765, -7.225, 6.824)), t)
    # A transverse strap bridges the runner and the harness.
    center_x = -0.060 - 0.436 * t
    box(((p.x + center_x) * 0.5, p.y, 6.792),
        (abs(center_x - p.x) + 0.068, 0.036, 0.035), GALV, 0.5)

cable([
    (-0.040, -5.319, 8.425),
    (-0.052, -5.395, 8.497),
    (-0.080, -5.655, 8.519),
    (-0.111, -5.910, 8.521),
    (-0.111, -6.036, 8.551),
    (-0.094, -6.073, 8.615),
], 0.0125, RUBBER, 0.3, 5, 8)

# Radome feed and support clips.
cable([
    (-0.465, -3.120, 5.917),
    (-0.438, -3.120, 6.015),
    (-0.438, -3.120, 6.423),
    (-0.423, -3.120, 6.493),
    (-0.388, -3.120, 6.563),
], 0.015, RUBBER, 1.0, 6, 10)

for z in (6.109, 6.397):
    box((-0.446, -3.120, z),
        (0.057, 0.050, 0.025), GALV, 1.0)

# Floodlight wiring is retained on the aft face of the gantry.
for x, lamp_x in ((0.078, -0.14), (1.362, 1.58)):
    cable([
        (x, -28.044, 6.307),
        (x, -28.073, 6.436),
        (x, -28.073, 6.895),
        (x, -28.073, 7.307),
        (x, -28.064, 7.420),
        ((x + lamp_x) * 0.5, -28.049, 7.452),
        (lamp_x, -28.014, 7.406),
    ], 0.0145, RUBBER, 0.3, 5, 8)

    for z in (6.514, 6.933, 7.289):
        box((x, -28.069, z),
            (0.052, 0.040, 0.029), GALV, 0.3)

    cable([
        (x, -28.069, 6.457),
        (x, -28.068, 6.320),
        ((x + lamp_x) * 0.5, -28.060, 6.230),
        (lamp_x, -28.007, 6.205),
    ], 0.014, RUBBER, 0.3, 5, 8)


# ---------------------------------------------------------------------------
# Allocate circular tessellation. Every part has two closed end caps and
# an equal vertex count in all its sections, so the exact triangle count
# is 2 * section_count * subdivision_count - 4.
# ---------------------------------------------------------------------------

def triangle_cost(part):
    return 2 * len(part['sections']) * part['n'] - 4


total = sum(triangle_cost(p) for p in parts)

# Preserve the fixed polygonal profiles and prioritize the large cylinders,
# climbing hardware, curved outlets and radome when allocating subdivisions.
if total > BUDGET:
    while total > BUDGET:
        candidates = []
        for index, p in enumerate(parts):
            if not p['circular'] or p['high'] == 6 and not p['smooth']:
                continue
            floor = 4 if p['high'] <= 10 else 6
            if p['high'] >= 22:
                floor = 9
            if p['n'] > floor:
                cost = 2 * len(p['sections'])
                score = p['priority'] * p['high'] / p['n']
                candidates.append((score, -cost, index))
        if not candidates:
            raise RuntimeError('Fixed fabrication geometry exceeds budget')
        _, _, index = min(candidates)
        p = parts[index]
        p['n'] -= 1
        total -= 2 * len(p['sections'])

while True:
    best_index = None
    best_score = -1.0

    for index, p in enumerate(parts):
        if p['n'] >= p['high']:
            continue
        cost = 2 * len(p['sections'])
        if total + cost > BUDGET:
            continue
        ratio = p['high'] / (p['n'] + 0.5)
        score = p['priority'] * ratio * ratio
        if score > best_score:
            best_score = score
            best_index = index

    if best_index is None:
        break

    p = parts[best_index]
    p['n'] += 1
    total += 2 * len(p['sections'])

assert total <= 12000


# ---------------------------------------------------------------------------
# Generate geometry and fabrication-coordinate attributes.
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_mats = []
face_details = []
face_smooth = []
corner_local = []
corner_extent = []


def emit_face(indices, mat, detail, smooth, local, extent):
    faces.append(tuple(indices))
    face_mats.append(mat)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))
    corner_local.extend(local)
    corner_extent.extend(extent)


def emit_part(part):
    n = part['n']
    sections = part['sections']
    is_round = part['circular']
    rings = []
    coordinates = []

    for center, u, v, shape in sections:
        if is_round:
            outline = [
                (shape * math.cos(TAU * j / n),
                 shape * math.sin(TAU * j / n))
                for j in range(n)
            ]
        else:
            outline = shape

        ring = []
        for a, b in outline:
            ring.append(len(vertices))
            vertices.append(tuple(center + u * a + v * b))
        rings.append(ring)
        coordinates.append(outline)

    # Determine the length of each section interval. Smooth cylindrical
    # runs use their full physical length for the edge-weathering mask.
    lengths = []
    for i in range(len(rings) - 1):
        distances = [
            (Vector(vertices[rings[i + 1][j]]) -
             Vector(vertices[rings[i][j]])).length
            for j in range(n)
        ]
        lengths.append(sum(distances) / n)

    # Internal support rings along a curved or tapered shell do not
    # generate fictitious weathering seams.
    boundaries = {0, len(rings) - 1}
    if is_round:
        for i in range(1, len(rings) - 1):
            if part['sides'][i - 1] != part['sides'][i]:
                boundaries.add(i)
                continue
            a = Vector(vertices[rings[i - 1][0]])
            b = Vector(vertices[rings[i][0]])
            c = Vector(vertices[rings[i + 1][0]])
            e1, e2 = b - a, c - b
            if e1.length > 1.0e-7 and e2.length > 1.0e-7:
                if e1.normalized().dot(e2.normalized()) < 0.72:
                    boundaries.add(i)
    else:
        boundaries.update(range(len(rings)))

    offsets = [0.0]
    for length in lengths:
        offsets.append(offsets[-1] + length)

    sorted_bounds = sorted(boundaries)

    for i in range(len(rings) - 1):
        lo = max(k for k in sorted_bounds if k <= i)
        hi = min(k for k in sorted_bounds if k >= i + 1)
        mid = 0.5 * (offsets[lo] + offsets[hi])
        half_length = max(0.00001, 0.5 * (offsets[hi] - offsets[lo]))
        s0 = offsets[i] - mid
        s1 = offsets[i + 1] - mid

        for j in range(n):
            k = (j + 1) % n
            indices = (rings[i][j], rings[i][k],
                       rings[i + 1][k], rings[i + 1][j])

            if is_round:
                half_width = 100.0
                a = b = 0.0
            else:
                p0 = Vector(vertices[indices[0]])
                p1 = Vector(vertices[indices[1]])
                p2 = Vector(vertices[indices[2]])
                p3 = Vector(vertices[indices[3]])
                half_width = max(0.00001,
                                 ((p1 - p0).length +
                                  (p2 - p3).length) * 0.25)
                a = -half_width
                b = half_width

            loc = [(a, s0, 0.0), (b, s0, 0.0),
                   (b, s1, 0.0), (a, s1, 0.0)]
            ext = [(half_width, half_length, 100.0)] * 4

            smooth = is_round and part['smooth'] and n >= 7
            emit_face(indices, part['sides'][i], part['detail'],
                      smooth, loc, ext)

    for end_index, reverse, mat in (
            (0, True, part['ends'][0]),
            (len(rings) - 1, False, part['ends'][1])):

        ring = rings[end_index]
        coords = coordinates[end_index]
        order = list(range(n))
        if reverse:
            order.reverse()

        indices = [ring[j] for j in order]
        max_x = max(abs(p[0]) for p in coords)
        max_y = max(abs(p[1]) for p in coords)

        # Circular caps use the bounding axes for subtle rim wear.
        # The outline itself remains a flat, closed polygon.
        loc = [(coords[j][0], coords[j][1], 0.0) for j in order]
        ext = [(max_x, max_y, 100.0)] * n

        detail = part['detail']
        center, u, v, shape = sections[end_index]
        normal = u.cross(v)
        if reverse:
            normal.negate()
        if normal.z < -0.88 and detail > 0.3:
            detail = 0.3

        emit_face(indices, mat, detail, False, loc, ext)


for part in parts:
    emit_part(part)

mesh = bpy.data.meshes.new('NorthboundMast')
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for mat in materials:
    mesh.materials.append(mat)

for poly, mat, smooth in zip(mesh.polygons, face_mats, face_smooth):
    poly.material_index = mat
    poly.use_smooth = smooth

# Split abrupt profile transitions while retaining round cylinder normals.
# The topology has an independent welded-solid shell for each fabricated part.
edge_faces = {}
for poly in mesh.polygons:
    for key in poly.edge_keys:
        edge_faces.setdefault(tuple(sorted(key)), []).append(poly.index)

sharp_cos = math.cos(math.radians(47.0))
for edge in mesh.edges:
    key = tuple(sorted(edge.vertices))
    adjacent = edge_faces.get(key, [])
    if len(adjacent) != 2:
        edge.use_edge_sharp = True
        continue

    f0 = mesh.polygons[adjacent[0]]
    f1 = mesh.polygons[adjacent[1]]
    if (not f0.use_smooth or not f1.use_smooth or
            f0.normal.dot(f1.normal) < sharp_cos):
        edge.use_edge_sharp = True

detail_attribute = mesh.attributes.new(
    name='detail', type='FLOAT', domain='FACE')
detail_attribute.data.foreach_set('value', face_details)

local_attribute = mesh.attributes.new(
    name='FabricationLocal', type='FLOAT_VECTOR', domain='CORNER')
local_attribute.data.foreach_set(
    'vector', [component for xyz in corner_local for component in xyz])

extent_attribute = mesh.attributes.new(
    name='FabricationExtent', type='FLOAT_VECTOR', domain='CORNER')
extent_attribute.data.foreach_set(
    'vector', [component for xyz in corner_extent for component in xyz])

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) == total
assert len(mesh.loop_triangles) <= 12000
assert len(mesh.loops) == len(corner_local)
assert len(mesh.polygons) == len(face_details)

# Validate closed manifold shells without changing the finished attributes.
check = bmesh.new()
check.from_mesh(mesh)
assert all(edge.is_manifold for edge in check.edges)
assert all(face.calc_area() > 1.0e-12 for face in check.faces)
check.free()

obj = bpy.data.objects.new('NorthboundMast', mesh)
bpy.context.scene.collection.objects.link(obj)

# Keep the ship's datum. No centring, transform baking, UV generation,
# modifiers, auxiliary objects or moving assemblies are required.
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj['triangle_count'] = len(mesh.loop_triangles)
obj['texture_resolution'] = 2048
obj['texture_set'] = 'NorthboundMast'
obj['coordinate_space'] = 'Ship datum, metres, Z up, bow -Y'

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
