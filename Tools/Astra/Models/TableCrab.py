import bpy
import bmesh
import mathutils
import math
import random

random.seed(374921)

V = mathutils.Vector
PI = math.pi
TAU = math.tau
Z = V((0.0, 0.0, 1.0))
X = V((1.0, 0.0, 0.0))


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def unit(v):
    v = V(v)
    return v.normalized() if v.length_squared > 1.0e-12 else X.copy()


def mix(a, b, t):
    t = clamp(t)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def tint(c, f):
    return tuple(clamp(x * f) for x in c)


def bell(x, width):
    return math.exp(-((x / width) ** 2))


# Linear reflectance values.
WINE = (0.072, 0.025, 0.034)
PLUM = (0.111, 0.038, 0.050)
UMBER = (0.137, 0.055, 0.035)
RUSSET = (0.232, 0.089, 0.048)
COPPER = (0.313, 0.148, 0.073)
OCHRE = (0.407, 0.225, 0.113)
EDGE = (0.494, 0.316, 0.174)
CREAM = (0.674, 0.542, 0.366)
PALE = (0.783, 0.682, 0.508)
IVORY = (0.847, 0.775, 0.649)
BELLY = (0.618, 0.483, 0.312)
JOINT = (0.125, 0.061, 0.034)
HORN = (0.052, 0.023, 0.016)
HAIR = (0.105, 0.043, 0.015)
BLACK = (0.0028, 0.0033, 0.0041)
MUD = (0.102, 0.103, 0.085)
WEED = (0.035, 0.084, 0.018)


def skin(c, rough=0.23, recess=0.0, shell=0.0,
         fringe=(0.0, 0.0, 0.0)):
    return (
        tuple(clamp(v) for v in c),
        (clamp(shell), clamp(recess), clamp(rough)),
        tuple(clamp(v) for v in fringe)
    )


# --------------------------------------------------------------------------
# One procedural material shared by the body and all four articulated parts.
# --------------------------------------------------------------------------

def build_material():
    mat = bpy.data.materials.new("TableCrab_WetAtlanticChitin")
    mat.use_nodes = True
    mat.diffuse_color = (0.21, 0.098, 0.059, 1.0)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(kind, label, x, y):
        n = nodes.new(kind)
        n.name = label
        n.label = label
        n.location = (x, y)
        return n

    def plug(value, socket):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            links.new(value, socket)

    def m(op, a, b=None, label="", x=0, y=0, sat=False):
        n = node("ShaderNodeMath", label or op, x, y)
        n.operation = op
        n.use_clamp = sat
        plug(a, n.inputs[0])
        if b is not None:
            plug(b, n.inputs[1])
        return n.outputs[0]

    def vec(op, a, b=None, label="", x=0, y=0):
        n = node("ShaderNodeVectorMath", label or op, x, y)
        n.operation = op
        plug(a, n.inputs[0])
        if b is not None:
            if op == 'SCALE':
                plug(b, n.inputs['Scale'])
            else:
                plug(b, n.inputs[1])
        if op == 'DOT_PRODUCT':
            return n.outputs['Value']
        return n.outputs[0]

    def blend(a, b, fac, label, x, y):
        n = node("ShaderNodeMix", label, x, y)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        plug(fac, n.inputs[0])
        plug(a, n.inputs[6])
        plug(b, n.inputs[7])
        return n.outputs[2]

    def sep(value, label, x, y):
        n = node("ShaderNodeSeparateXYZ", label, x, y)
        plug(value, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def combine(a, b, c, label, x, y):
        n = node("ShaderNodeCombineXYZ", label, x, y)
        plug(a, n.inputs[0])
        plug(b, n.inputs[1])
        plug(c, n.inputs[2])
        return n.outputs[0]

    def noise(coord, scale, detail, rough, distortion, label, x, y):
        n = node("ShaderNodeTexNoise", label, x, y)
        n.noise_dimensions = '3D'
        plug(coord, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n

    def attr(name, x, y):
        n = node("ShaderNodeVertexColor", name, x, y)
        n.layer_name = name
        return n.outputs['Color']

    def ramp(value, stops, label, x, y):
        n = node("ShaderNodeValToRGB", label, x, y)
        r = n.color_ramp
        r.interpolation = 'EASE'
        r.elements.remove(r.elements[1])
        for i, (position, color) in enumerate(stops):
            e = r.elements[0] if i == 0 else r.elements.new(position)
            e.position = position
            e.color = (*color, 1.0)
        plug(value, n.inputs['Fac'])
        return n.outputs['Color']

    def mask(value, low, high, label, x, y):
        return ramp(value, [
            (low, (0.0, 0.0, 0.0)),
            (high, (1.0, 1.0, 1.0))
        ], label, x, y)

    tex = node("ShaderNodeTexCoord", "Local surface coordinates",
               -4100, 1500)
    mm = vec('SCALE', tex.outputs['Object'], 1000.0,
             "Millimetre surface coordinates", -3900, 1500)

    pigment = attr("Pigment", -4100, 2070)
    regions = attr("Skin", -4100, 1820)
    fringe = attr("Fringe", -4100, -1150)

    shell, recess, base_rough = sep(regions, "Anatomical masks",
                                    -3880, 1820)
    fu, fv, fm = sep(fringe, "Seta coordinates", -3880, -1150)

    cloud = noise(mm, 0.034, 4.6, 0.62, 0.45,
                  "Deep cloudy pigmentation", -3630, 2280)
    patches = noise(mm, 0.112, 4.3, 0.69, 0.58,
                    "Irregular cuticle mineralisation", -3630, 2000)
    grain = noise(mm, 0.82, 3.5, 0.69, 0.24,
                  "Fine chitin grain", -3630, 1720)
    pores = noise(mm, 2.03, 2.7, 0.62, 0.17,
                  "Scattered microscopic pits", -3630, 1440)
    wear = noise(mm, 0.069, 4.7, 0.73, 0.56,
                 "Rubbed patches", -3630, 1160)
    drift = noise(mm, 0.060, 3.0, 0.63, 0.29,
                  "Anatomical asymmetry", -3630, 880)
    flecks = noise(mm, 0.38, 3.1, 0.62, 0.31,
                   "Exposed calcified cuticle", -3630, 600)

    broad_color = ramp(cloud.outputs['Fac'], [
        (0.20, (0.41, 0.36, 0.45)),
        (0.37, (0.66, 0.57, 0.65)),
        (0.49, (0.91, 0.84, 0.86)),
        (0.60, (1.14, 1.06, 0.97)),
        (0.73, (1.35, 1.29, 1.14)),
        (0.87, (1.47, 1.41, 1.27))
    ], "Burgundy and warm tan clouds", -3330, 2290)

    mineral_color = ramp(patches.outputs['Fac'], [
        (0.21, (0.52, 0.46, 0.48)),
        (0.37, (0.79, 0.72, 0.69)),
        (0.49, (0.96, 0.93, 0.88)),
        (0.62, (1.10, 1.09, 1.01)),
        (0.77, (1.24, 1.20, 1.12))
    ], "Mottled mineral colour", -3330, 2010)

    col = vec('MULTIPLY', pigment, broad_color,
              "Deep cuticle pigment", -2980, 2280)
    col = vec('MULTIPLY', col, mineral_color,
              "Complex natural brown", -2770, 2280)

    polish_exclusion = m('SUBTRACT', base_rough, 0.106,
                         "Polished eye exclusion", -3260, 1680)
    polish_exclusion = m('MULTIPLY', polish_exclusion, 9.0,
                         "Cuticle coverage", -3060, 1680, True)

    fleck_mask = mask(flecks.outputs['Fac'], 0.616, 0.783,
                      "Broken mineral flecks", -3270, 590)
    fleck_cloud = mask(patches.outputs['Fac'], 0.43, 0.68,
                       "Clustered mineral patches", -3270, 360)
    fleck_mask = m('MULTIPLY', fleck_mask, fleck_cloud,
                   "Patchy calcification", -2980, 590)
    fleck_mask = m('MULTIPLY', fleck_mask, polish_exclusion,
                   "Cuticle only", -2780, 590)
    fleck_mask = m('MULTIPLY', fleck_mask, 0.33,
                   "Faint calcified flecks", -2580, 590)
    col = blend(col, (0.525, 0.361, 0.215), fleck_mask,
                "Irregular lighter shell flecks", -2310, 2280)

    # Broad, softly eroded depressions around the gastric,
    # cardiac and branchial lobes.
    warp_color = vec('SUBTRACT', drift.outputs['Color'],
                     (0.5, 0.5, 0.5), "Natural lobe drift", -3300, 920)
    warp_color = vec('SCALE', warp_color, 5.7,
                     "Wavering depression boundaries", -3110, 920)
    warped = vec('ADD', mm, warp_color,
                 "Organic shield coordinates", -2890, 920)
    px, py, pz = sep(warped, "Shield axes", -2670, 920)
    ax = m('ABSOLUTE', px, label="Paired organs", x=-2470, y=920)
    xy = combine(ax, py, 0.0, "Bilateral lobe coordinates",
                 -2260, 920)

    def depression(cx, cy, angle, length, width, strength, index):
        yy = 440 - index * 255
        offset = vec('SUBTRACT', xy, (cx, cy, 0.0),
                     "Recess centre %02d" % index, -2220, yy)
        c, s = math.cos(angle), math.sin(angle)
        a = vec('DOT_PRODUCT', offset,
                (c/length, s/length, 0.0),
                "Longitudinal lobe %02d" % index, -2000, yy+40)
        b = vec('DOT_PRODUCT', offset,
                (-s/width, c/width, 0.0),
                "Transverse lobe %02d" % index, -2000, yy-65)
        aa = m('MULTIPLY', a, a, "Lobe length", -1780, yy+40)
        bb = m('MULTIPLY', b, b, "Lobe width", -1780, yy-65)
        r = m('ADD', aa, bb, "Lobe radius", -1580, yy)
        r = m('SUBTRACT', 1.0, r, "Soft lobe boundary",
              -1390, yy, True)
        r = m('MULTIPLY', r, r, "Feathered depression",
              -1200, yy)
        return m('MULTIPLY', r, strength, "Recess depth",
                 -1010, yy)

    depressions = [
        depression(14.8, 5.2, -0.40, 15.7, 4.7, 0.77, 0),
        depression(29.0, -4.7, -0.77, 14.0, 4.1, 0.80, 1),
        depression(39.1, -18.0, -0.88, 13.6, 3.8, 0.52, 2),
        depression(25.5, 10.1, 1.04, 13.3, 4.0, 0.59, 3),
        depression(32.9, 26.0, 0.89, 12.1, 4.6, 0.43, 4),
        depression(13.4, 27.2, -0.48, 13.5, 4.4, 0.60, 5),
        depression(7.9, -26.5, 1.22, 12.3, 3.4, 0.37, 6)
    ]

    anatomical = depressions[0]
    for i, d in enumerate(depressions[1:]):
        anatomical = m('MAXIMUM', anatomical, d,
                       "Merging organic recesses", -760+i*176, 460-i*92)

    erosion = m('MULTIPLY', patches.outputs['Fac'], 0.70,
                "Patchy groove erosion", 170, -230)
    erosion = m('ADD', erosion, 0.49,
                "Continuous shallow relief", 370, -230)

    anatomical = m('MULTIPLY', anatomical, erosion,
                   "Worn lobe depressions", 520, 360)
    anatomical = m('MULTIPLY', anatomical, shell,
                   "Shield relief only", 710, 360)
    cavities = m('MAXIMUM', anatomical, recess,
                 "Anatomical and joint cavities", 920, 360)

    dirt = mask(wear.outputs['Fac'], 0.35, 0.71,
                "Irregular sediment deposits", 430, 820)
    dirt = m('MULTIPLY', dirt, cavities,
             "Sediment retained in sheltered areas", 700, 820)
    dirt = m('MULTIPLY', dirt, 0.39,
             "Thin grey marine mud", 920, 820)

    shade = m('MULTIPLY', cavities, 0.32,
              "Recess pigment depth", 930, 1140)
    shade = m('SUBTRACT', 1.0, shade,
              "Recess shadow", 1110, 1140)
    col = vec('SCALE', col, shade,
              "Deepened natural sutures", 1320, 2260)
    col = blend(col, MUD, dirt,
                "Grey mud retained in recesses", 1540, 2260)

    # Stiff brown setae along the edges of the walking-leg cuticle.
    lean = m('MULTIPLY', fv, 0.064, "Seta inclination",
             -3540, -1160)
    lean = m('ADD', fu, lean, "Slanting fibres", -3340, -1160)
    crooked = m('MULTIPLY', grain.outputs['Fac'], 0.0053,
                "Irregular hair curvature", -3330, -1340)
    lean = m('ADD', lean, crooked, "Bent fibres", -3130, -1160)
    hx = m('MULTIPLY', lean, 134.0,
           "Seta density", -2940, -1160)
    hy = m('MULTIPLY', fv, 3.2,
           "Seta length", -2940, -1340)
    hz = m('MULTIPLY', fm, 5.1,
           "Seta variation", -2940, -1520)
    hcoord = combine(hx, hy, hz,
                     "Local fibre coordinates", -2730, -1180)
    hairs = noise(hcoord, 1.0, 1.6, 0.57, 0.35,
                  "Individual brown fibres", -2520, -1220)
    hair_mask = mask(hairs.outputs['Fac'], 0.579, 0.738,
                     "Sparse soft-ended hairs", -2290, -1280)
    edge = m('SUBTRACT', fv, 0.5,
             "Leg margins", -2700, -1580)
    edge = m('ABSOLUTE', edge, label="Distance to leg edge",
             x=-2480, y=-1580)
    edge = m('MULTIPLY', edge, 3.72,
             "Hair growth region", -2270, -1580)
    edge = m('SUBTRACT', 1.0, edge,
             "Tapered hair ends", -2070, -1580, True)
    hair_mask = m('MULTIPLY', hair_mask, edge,
                  "Tapered marginal setae", -1880, -1450)
    hair_mask = m('MULTIPLY', hair_mask, fm,
                  "Walking-leg setae", -1680, -1450)
    col = blend(col, HAIR, hair_mask,
                "Fine brown edge hairs", 1770, 2260)

    pit = ramp(pores.outputs['Fac'], [
        (0.46, (0.0, 0.0, 0.0)),
        (0.615, (0.002, 0.002, 0.002)),
        (0.716, (0.29, 0.29, 0.29)),
        (0.827, (0.90, 0.90, 0.90))
    ], "Fine irregular cuticle pores", -2620, 1460)

    pit_cluster = m('MULTIPLY', grain.outputs['Fac'], 0.88,
                    "Patchy pore density", -2360, 1470)
    pit_cluster = m('ADD', pit_cluster, 0.36,
                    "Pitted high points", -2150, 1470)
    pit = m('MULTIPLY', pit, pit_cluster,
            "Clustered depressions", -1940, 1470)
    pit = m('MULTIPLY', pit, polish_exclusion,
            "Porous shell mask", -1740, 1470)
    pore_shade = m('MULTIPLY', pit, 0.28,
                   "Small pore shadows", 1540, 1710)
    pore_shade = m('SUBTRACT', 1.0, pore_shade,
                   "Pitted colour", 1750, 1710)
    col = vec('SCALE', col, pore_shade,
              "Finely grained chitin", 1990, 2260)

    worn = mask(wear.outputs['Fac'], 0.556, 0.732,
                "Isolated dull patches", -3050, 1160)
    worn = m('MULTIPLY', worn, shell,
             "Dorsal abrasion", -2770, 1160)
    wear_tint = m('MULTIPLY', worn, 0.12,
                  "Faint exposed tan undertone", 1970, 1810)
    col = blend(col, (0.394, 0.244, 0.141), wear_tint,
                "Rubbed pigment", 2220, 2260)

    micro_rough = m('SUBTRACT', grain.outputs['Fac'], 0.5,
                    "Fine moisture variation", -1490, 1700)
    micro_rough = m('MULTIPLY', micro_rough, 0.151,
                    "Broken sharp glints", -1290, 1700)
    broad_rough = m('SUBTRACT', patches.outputs['Fac'], 0.5,
                    "Water film distribution", -1490, 1500)
    broad_rough = m('MULTIPLY', broad_rough, 0.185,
                    "Uneven surface moisture", -1290, 1500)
    rough = m('ADD', micro_rough, broad_rough,
              "Variable wetness", -1070, 1660)
    rough = m('MULTIPLY', rough, polish_exclusion,
              "Polished black eyes", -850, 1660)
    rough = m('ADD', base_rough, rough,
              "Wet shell roughness", -650, 1660)
    worn_rough = m('MULTIPLY', worn, 0.245,
                   "Abraded high spots", -410, 1470)
    rough = m('ADD', rough, worn_rough,
              "Duller rubbed cuticle", -190, 1660)
    recess_rough = m('MULTIPLY', cavities, 0.245,
                     "Sheltered roughness", 1110, 1430)
    rough = m('ADD', rough, recess_rough,
              "Dull recesses", 1330, 1510)
    rough = m('MAXIMUM', rough, 0.085,
              "Minimum roughness", 1550, 1510)
    rough = m('MINIMUM', rough, 0.72,
              "Maximum roughness", 1760, 1510)

    grain_height = m('MULTIPLY', grain.outputs['Fac'], 0.64,
                     "Chitin micrograin", -830, -1740)
    pore_height = m('MULTIPLY', pit, 0.77,
                    "Pore depth", -830, -1910)
    micro_height = m('SUBTRACT', grain_height, pore_height,
                     "Pitted surface", -610, -1740)
    seta_height = m('MULTIPLY', hair_mask, 0.44,
                    "Raised setae", -610, -1930)
    micro_height = m('ADD', micro_height, seta_height,
                     "Grain and fibres", -400, -1740)

    micro = node("ShaderNodeBump", "Cuticle grain normal", -170, -1710)
    micro.inputs['Distance'].default_value = 0.00017
    plug(polish_exclusion, micro.inputs['Strength'])
    plug(micro_height, micro.inputs['Height'])

    waviness = m('MULTIPLY', patches.outputs['Fac'], polish_exclusion,
                 "Soft shell irregularities", 40, -1950)
    broad = node("ShaderNodeBump", "Mineral surface normal", 280, -1710)
    broad.inputs['Strength'].default_value = 0.33
    broad.inputs['Distance'].default_value = 0.00032
    plug(waviness, broad.inputs['Height'])
    plug(micro.outputs['Normal'], broad.inputs['Normal'])

    relief = m('MULTIPLY', anatomical, -1.0,
               "Shallow organic depressions", 520, -1930)
    lobe_normal = node("ShaderNodeBump", "Organ relief normal", 770, -1710)
    lobe_normal.inputs['Strength'].default_value = 0.46
    lobe_normal.inputs['Distance'].default_value = 0.00111
    plug(relief, lobe_normal.inputs['Height'])
    plug(broad.outputs['Normal'], lobe_normal.inputs['Normal'])

    bsdf = node("ShaderNodeBsdfPrincipled", "Wet living chitin",
                2640, 2050)
    plug(col, bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.0
    plug(rough, bsdf.inputs['Roughness'])
    plug(lobe_normal.outputs['Normal'], bsdf.inputs['Normal'])

    out = node("ShaderNodeOutputMaterial", "Material Output", 2980, 2050)
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


material = build_material()


# --------------------------------------------------------------------------
# Geometry construction. Authoring coordinates are in millimetres.
# --------------------------------------------------------------------------

class Part:
    def __init__(self, name, origin=(0, 0, 0)):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.faces = []
        self.attributes = []
        self.side = 1
        self.obj = None

    def vertex(self, position, data):
        p = V(position)
        p.x *= self.side
        self.vertices.append(p)
        self.attributes.append(data)
        return len(self.vertices)-1

    def face(self, indices):
        f = tuple(indices)
        if self.side < 0:
            f = tuple(reversed(f))
        self.faces.append(f)

    def bridge(self, a, b):
        for i in range(len(a)):
            j = (i+1) % len(a)
            self.face((a[i], a[j], b[j], b[i]))

    def triangles(self):
        return sum(len(f)-2 for f in self.faces)

    def create(self):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        coordinates = [
            tuple((v-self.origin)*0.001) for v in self.vertices
        ]
        mesh.from_pydata(coordinates, [], self.faces)
        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        for name, column in (
            ("Pigment", 0), ("Skin", 1), ("Fringe", 2)
        ):
            attr = mesh.color_attributes.new(
                name=name, type='FLOAT_COLOR', domain='POINT'
            )
            values = []
            for data in self.attributes:
                values.extend((*data[column], 1.0))
            attr.data.foreach_set('color', values)

        for poly in mesh.polygons:
            poly.use_smooth = True

        mesh.materials.append(material)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = self.origin*0.001
        self.obj = obj
        return obj


body = Part("TableCrab")
parts = [body]


def sweep(part, rows, sides, paint, guide=None, axis=None,
          shape=None, phase=0.0):
    centers = [V(row[:3]) for row in rows]
    rings = []
    frames = []
    old_u = None

    for i, row in enumerate(rows):
        if axis is not None:
            t = unit(axis)
        elif i == 0:
            t = unit(centers[1]-centers[0])
        elif i == len(rows)-1:
            t = unit(centers[-1]-centers[-2])
        else:
            t = unit(unit(centers[i]-centers[i-1]) +
                     unit(centers[i+1]-centers[i]))

        if guide is not None:
            g = V(guide)
            u = g-t*g.dot(t)
        elif old_u is not None:
            u = old_u-t*old_u.dot(t)
        else:
            u = Z.cross(t)

        if u.length_squared < 1.0e-8:
            u = X-t*X.dot(t)
        if u.length_squared < 1.0e-8:
            u = V((0, 1, 0))

        u = unit(u)
        v = unit(t.cross(u))
        if old_u is not None and u.dot(old_u) < 0:
            u = -u
            v = -v
        old_u = u
        frames.append((u, v, t))

        ring = []
        for j in range(sides):
            a = TAU*j/sides+phase
            c, s = math.cos(a), math.sin(a)
            w, h = row[3], row[4]
            if shape is not None:
                w, h = shape(i, j, c, s, w, h)
            p = centers[i] + u*(c*w) + v*(s*h)
            ring.append(part.vertex(p, paint(i, j, c, s)))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        part.bridge(a, b)

    part.face(reversed(rings[0]))
    part.face(rings[-1])
    return rings, frames


def ellipsoid(part, center, radii, sides, levels, paint,
              axis=Z, guide=X):
    center = V(center)
    axis = unit(axis)
    rows = []
    for i in range(levels):
        a = -PI*0.5 + PI*(i+0.34)/(levels-0.32)
        p = center + axis*(math.sin(a)*radii[2])
        rows.append((*p, radii[0]*math.cos(a), radii[1]*math.cos(a)))
    return sweep(part, rows, sides, paint, guide=guide, axis=axis)


def spur(part, base, tip, radius, c0, c1, bend=(0, 0, 0)):
    a, b = V(base), V(tip)
    mid = a.lerp(b, 0.48)+V(bend)
    rows = [
        (*a, radius, radius*0.81),
        (*mid, radius*0.71, radius*0.60),
        (*b, radius*0.12, radius*0.10)
    ]

    def paint(i, j, c, s):
        return skin(mix(c0, c1, (0.0, 0.44, 1.0)[i]),
                    0.24+0.025*i, 0.15 if i == 0 else 0.0)

    return sweep(part, rows, 5, paint, axis=unit(b-a))


# --------------------------------------------------------------------------
# Broad flared shield with swept teeth and sculpted organ lobes.
# --------------------------------------------------------------------------

half = []


def outline(x, y, z, keep=True, base=None):
    p = V((x, y, z))
    half.append((p, V(base) if base is not None else p.copy(), keep))


outline(0.0, -62.8, 44.0)
outline(3.8, -65.0, 45.2, False, (3.8, -62.0, 44.0))
outline(6.8, -61.1, 43.6)
outline(10.5, -63.9, 45.0, False, (10.5, -60.9, 43.8))
outline(14.2, -59.4, 42.2)
outline(17.7, -55.5, 40.9, False)
outline(21.8, -54.6, 40.0)
outline(25.4, -55.8, 41.6, False)
outline(29.2, -61.2, 45.6, True, (29.2, -56.8, 42.5))
outline(31.0, -54.9, 41.7)

valleys = [
    (31.0, -54.9, 41.7),
    (41.3, -50.9, 41.2),
    (51.7, -45.3, 40.8),
    (61.2, -38.9, 39.9),
    (69.8, -31.1, 38.9),
    (77.1, -22.1, 38.1),
    (82.5, -12.3, 37.6),
    (86.8, -2.2, 37.2),
    (88.9, 7.1, 36.9),
    (88.1, 17.8, 36.0)
]

lengths = [4.4, 4.9, 4.2, 5.7, 5.4, 6.2, 5.5, 7.8, 11.5]

for k, length in enumerate(lengths):
    a = V(valleys[k])
    b = V(valleys[k+1])
    d = unit((b.x-a.x, b.y-a.y, 0.0))
    outward = V((d.y, -d.x, 0))
    foot = a.lerp(b, 0.48+random.uniform(-0.036, 0.036))
    tooth = foot + outward*length - d*(1.4+0.09*length)
    tooth.z += random.uniform(1.2, 2.35)
    if k == 8:
        tooth.x = 100.0
        tooth.y = 8.7
        tooth.z += 1.25

    heel_base = a.lerp(b, 0.83)
    heel = heel_base + outward*random.uniform(0.55, 1.05)
    heel.z += 0.28
    outline(*tooth, keep=False, base=foot)
    outline(*heel, keep=False, base=heel_base)
    outline(*b)

for p in [
    (85.8, 27.5, 35.4),
    (81.0, 37.7, 34.9),
    (73.2, 46.5, 34.5),
    (63.3, 53.8, 34.1),
    (51.1, 59.3, 33.8),
    (38.2, 62.8, 33.6),
    (25.0, 64.9, 33.7),
    (12.0, 65.9, 33.8),
    (0.0, 66.2, 34.0)
]:
    outline(*p)

rim = list(half)

for p, b, keep in reversed(half[1:-1]):
    q, base = p.copy(), b.copy()
    q.x *= -1
    base.x *= -1
    if not keep:
        q.x += random.uniform(-0.60, 0.60)
        q.y += random.uniform(-0.65, 0.65)
        q.z += random.uniform(-0.52, 0.52)
    if abs(p.x-100.0) < 0.01:
        q.x = -99.7
        q.y += 0.9
    rim.append((q, base, keep))

N = len(rim)
fine_ids = list(range(N))
coarse_ids = [i for i, rec in enumerate(rim) if rec[2]]


def elliptical(x, y, cx, cy, angle, a, b):
    c, s = math.cos(angle), math.sin(angle)
    dx, dy = abs(x)-cx, y-cy
    u = (dx*c+dy*s)/a
    v = (-dx*s+dy*c)/b
    return math.exp(-(u*u+v*v))


def anatomy(x, y):
    a = abs(x)
    gastric = elliptical(x, y, 12, -13, -0.12, 14.0, 19.0)
    branchial = elliptical(x, y, 48, 4, 0.27, 22.0, 25.0)
    cardiac = elliptical(x, y, 0, 18, 0.0, 16.0, 12.0)
    orbit = elliptical(x, y, 15, -42, 1.05, 14.0, 6.0)
    hepatic = elliptical(x, y, 39, -30, -0.4, 14.0, 9.0)
    cervical = elliptical(x, y, 18, 3, -0.42, 20, 5.0)
    side_groove = elliptical(x, y, 30, -9, -0.83, 17, 4.6)
    rear_groove = elliptical(x, y, 26, 15, 1.02, 17, 5.0)
    central = bell(a, 3.6)*bell(y+26.0, 15.0)
    return (
        1.54*gastric + 1.92*branchial + 0.98*cardiac +
        1.20*orbit + 0.81*hepatic -
        1.78*cervical - 1.54*side_groove -
        1.22*rear_groove - 0.75*central
    )


def shell_color(x, y, r):
    a = abs(x)
    wine = 0.42 + 0.24*math.sin(y*0.050+x*0.019)
    wine += 0.19*bell(a-48.0, 21.0)
    c = mix(UMBER, WINE, wine)
    warmth = 0.16 + 0.28*bell(y+30.0, 23.0)
    warmth += 0.15*math.sin(x*0.116+y*0.042)
    c = mix(c, RUSSET, warmth)
    c = mix(c, COPPER, clamp((r-0.53)/0.43)**1.55*0.65)
    c = mix(c, EDGE, clamp((r-0.84)/0.16)**1.3*0.74)
    return c


def shield_ring(r, crown, detail, indices, lower=0.0):
    ring = []
    for k in indices:
        actual, base, keep = rim[k]
        p = base.lerp(actual, detail)
        x = p.x*r
        y = 4.0+(p.y-4.0)*r
        z = crown + (p.z-37.8)*(r**2.18) + lower
        recess = 0.0

        if lower == 0.0:
            z += anatomy(x, y)*clamp((1.0-r)*4.9)*clamp(r*6.0)
            z += r*(0.23*math.sin(0.12*x+0.042*y)
                    + 0.18*math.sin(0.092*y-0.035*x))
            z = min(69.94, z)
            color = shell_color(x, y, r)
            rough = 0.177+0.026*r
            dorsal = clamp((1.0-r)*5.5)
            if r > 0.94:
                rough += 0.014
                if (actual-base).length > 2.0:
                    color = mix(color, CREAM, 0.28)
                if not keep and detail > 0.8:
                    color = mix(color, EDGE, 0.15)
            if r > 0.88 and r < 0.94:
                recess = 0.048
                color = tint(color, 0.91)
        else:
            dorsal = 0.0
            color = mix(EDGE, CREAM, 0.26)
            rough = 0.265
            if lower < -5.0:
                color = mix(color, JOINT, 0.45)
                recess = 0.31
            else:
                recess = 0.07

        ring.append(body.vertex(
            (x, y, z), skin(color, rough, recess, dorsal)
        ))
    return ring


def shield_strip(a, ia, b, ib):
    i = j = 0
    na, nb = len(a), len(b)
    while i < na or j < nb:
        ai, bj = a[i % na], b[j % nb]
        next_a = ia[i+1] if i+1 < na else N
        next_b = ib[j+1] if j+1 < nb else N
        if i >= na:
            next_a = N+1
        if j >= nb:
            next_b = N+1
        if next_a == next_b:
            body.face((ai, bj, b[(j+1) % nb], a[(i+1) % na]))
            i += 1
            j += 1
        elif next_a < next_b:
            body.face((ai, bj, a[(i+1) % na]))
            i += 1
        else:
            body.face((ai, bj, b[(j+1) % nb]))
            j += 1


center = body.vertex((0.0, 4.0, 70.0),
                     skin(UMBER, 0.177, 0.0, 1.0))
last_ring = None
last_ids = None

for r, height, detail, ids in [
    (0.157, 69.06, 0.00, coarse_ids),
    (0.326, 67.65, 0.00, coarse_ids),
    (0.493, 64.97, 0.00, coarse_ids),
    (0.651, 61.34, 0.00, coarse_ids),
    (0.790, 55.09, 0.00, coarse_ids),
    (0.893, 47.14, 0.00, coarse_ids),
    (0.949, 41.87, 0.11, fine_ids),
    (1.000, 37.80, 1.00, fine_ids)
]:
    ring = shield_ring(r, height, detail, ids)
    if last_ring is None:
        for i in range(len(ring)):
            body.face((center, ring[i], ring[(i+1) % len(ring)]))
    else:
        shield_strip(last_ring, last_ids, ring, ids)
    last_ring, last_ids = ring, ids

top_faces = list(body.faces)

lip = shield_ring(0.982, 37.8, 0.75, fine_ids, -2.55)
shield_strip(last_ring, last_ids, lip, fine_ids)

inner = shield_ring(0.846, 37.8, 0.0, coarse_ids, -8.6)
shield_strip(lip, fine_ids, inner, coarse_ids)

bottom = body.vertex((0.0, 2.5, 22.3), skin(BELLY, 0.31, 0.28))
for i in range(len(inner)):
    body.face((bottom, inner[(i+1) % len(inner)], inner[i]))


def shield_surface(x, y):
    height = -1000.0
    normal = Z.copy()
    for face in top_faces:
        for i in range(1, len(face)-1):
            a = body.vertices[face[0]]
            b = body.vertices[face[i]]
            c = body.vertices[face[i+1]]
            den = ((b.y-c.y)*(a.x-c.x)+(c.x-b.x)*(a.y-c.y))
            if abs(den) < 1.0e-9:
                continue
            f = ((b.y-c.y)*(x-c.x)+(c.x-b.x)*(y-c.y))/den
            g = ((c.y-a.y)*(x-c.x)+(a.x-c.x)*(y-c.y))/den
            h = 1.0-f-g
            if min(f, g, h) >= -0.0001:
                z = a.z*f+b.z*g+c.z*h
                if z > height:
                    height = z
                    normal = unit((b-a).cross(c-a))
                    if normal.z < 0.0:
                        normal = -normal
    return height, normal


# --------------------------------------------------------------------------
# Segmented ventral body and narrow tucked abdominal flap.
# --------------------------------------------------------------------------

def belly_paint(i, j, c, s):
    stain = 0.095+0.13*math.sin(j*1.77+i*0.58)
    color = mix(BELLY, (0.645, 0.299, 0.101), stain)
    if i == 0:
        color = mix(color, PALE, 0.40)
    return skin(color, 0.278, 0.14 if i >= 3 else 0.03)


sweep(body, [
    (0.0, 0.3, 10.6, 25.2, 30.3),
    (0.0, 1.0, 13.1, 52.5, 46.9),
    (0.0, 1.6, 19.8, 69.4, 55.5),
    (0.0, 2.0, 28.4, 76.1, 58.4),
    (0.0, 2.9, 39.5, 66.4, 49.7)
], 20, belly_paint, guide=X, axis=Z)


def plate_paint(i, j, c, s):
    color = mix(CREAM, BELLY, 0.25)
    color = mix(color, (0.576, 0.258, 0.101),
                0.14*max(0.0, -c))
    color = tint(color, (0.80, 1.04, 0.82)[i])
    return skin(color, 0.286, (0.27, 0.025, 0.20)[i])


for side in (1, -1):
    body.side = side
    for y, spread, depth in [
        (-33.0, 28.5, 10.7),
        (-15.2, 35.3, 11.4),
        (3.8, 36.5, 11.1),
        (22.6, 31.4, 10.8)
    ]:
        y += 0.55 if side < 0 else 0.0
        sweep(body, [
            (10.2, y-1.5, 13.8, depth*0.64, 2.3),
            (spread+5.0, y, 14.2, depth*1.08, 5.3),
            (spread+24.0, y+3.0, 23.3, depth*0.71, 4.1)
        ], 6, plate_paint, guide=(0, 1, 0))

body.side = 1


def flap_paint(i, j, c, s):
    color = mix(CREAM, PALE, 0.29+0.18*max(0.0, s))
    if i != 1:
        color = tint(color, 0.81)
    return skin(color, 0.273, 0.25 if i != 1 else 0.04)


flap = [
    (49.0, 16.0, 18.3),
    (34.8, 14.0, 12.8),
    (19.0, 11.3, 10.6),
    (3.0, 8.8, 10.0),
    (-12.3, 6.5, 10.5),
    (-25.2, 3.0, 12.1)
]

for i in range(5):
    a, b = flap[i], flap[i+1]
    sweep(body, [
        (0, a[0]+0.7, a[2], a[1]*0.96, 1.91),
        (0, (a[0]+b[0])*0.5, (a[2]+b[2])*0.5-0.51,
         (a[1]+b[1])*0.52, 2.78),
        (0, b[0]-0.7, b[2], b[1]*0.97, 1.93)
    ], 6, flap_paint, guide=X)


# --------------------------------------------------------------------------
# Eight individually posed walking legs.
# --------------------------------------------------------------------------

poses = {
    1: [
        [(50,-27,27), (111,-43,50), (139,-64,40),
         (151,-94,23), (139,-132,0)],
        [(60,-10,28), (123,-13,56), (152,-24,44),
         (167,-45,25), (174.35,-76,0)],
        [(61,11,28), (121,26,52), (151,35,40),
         (165,47,23), (173.0,78,0)],
        [(48,29,26), (92,59,43), (115,78,33),
         (129,98,18), (128,121,0)]
    ],
    -1: [
        [(50,-28,27), (112,-41,48), (141,-62,38),
         (153,-91,21), (146,-127,0)],
        [(61,-9,28), (121,-7,54), (151,-16,42),
         (167,-36,23), (174.42,-67,0)],
        [(61,12,28), (119,30,54), (148,42,42),
         (163,57,23), (170,87,0)],
        [(48,29,26), (89,62,45), (111,83,32),
         (122,104,17), (116,124,0)]
    ]
}


def leg_paint(segment, leg, side, length, offset, count):
    def paint(i, j, c, s):
        t = i/(count-1)
        top = clamp(0.45+0.74*s)
        lower = mix(CREAM, EDGE, 0.18+0.06*leg)
        upper = mix(RUSSET, PLUM,
                    0.49+0.17*math.sin(leg*1.6+segment))
        color = mix(lower, upper, top**1.18)
        color = mix(color, OCHRE, 0.15*abs(c))
        recess = 0.0

        if segment < 3:
            if i == 0:
                color = mix(color, JOINT, 0.54)
                recess = 0.30
            elif i == count-1:
                color = mix(color, JOINT, 0.62)
                recess = 0.35
            elif i == count-2:
                color = mix(color, CREAM, 0.34)
            if s > 0.8:
                color = tint(color, 0.78)
            if abs(c) > 0.94:
                color = mix(color, EDGE, 0.26)
        else:
            color = mix(color, HORN, clamp((t-0.19)/0.66)**1.13)
            if i == 0:
                color = mix(color, JOINT, 0.44)
                recess = 0.25
            if i == count-1:
                color = (0.024, 0.011, 0.007)

        f = (clamp(offset+t*length*0.0043),
             clamp(0.5+0.5*s),
             0.96 if segment < 3 else 0.71)
        return skin(color, 0.218+0.039*(1.0-top)+segment*0.012,
                    recess, 0.0, f)
    return paint


def seta(part, start, end, radius):
    start, end = V(start), V(end)
    d = unit(end-start)
    u = unit(d.cross(Z))
    if abs(d.z) > 0.98:
        u = unit(d.cross(X))
    v = unit(d.cross(u))
    ring = []
    for i in range(3):
        a = TAU*i/3.0
        p = start + radius*(u*math.cos(a)+v*math.sin(a))
        ring.append(part.vertex(p, skin(HAIR, 0.39)))
    tip = part.vertex(end, skin((0.178, 0.077, 0.023), 0.42))
    part.face(reversed(ring))
    for i in range(3):
        part.face((ring[i], ring[(i+1) % 3], tip))


def walking_leg(side, leg, pose):
    body.side = side
    p = [V(q) for q in pose]
    flat = (1.0, 1.0, 0.94, 0.72)[leg]
    scale = (1.0, 1.02, 0.96, 0.87)[leg]
    widths = (9.95, 7.62, 5.25, 3.27)
    heights = (7.08, 5.98, 5.0, 3.52)
    offset = 0.04+leg*0.099+(0.047 if side < 0 else 0.0)

    for seg in range(4):
        a, b = p[seg], p[seg+1]
        delta = b-a
        length = delta.length
        d = unit(delta)
        u = unit(Z.cross(d))
        w = widths[seg]*scale
        h = heights[seg]*flat

        if seg < 3:
            fractions = [-0.035, 0.104, 0.49, 0.837, 1.025]
            wr = [0.54, 0.89, 1.0, 0.88, 0.48]
            hr = [0.62, 0.95, 1.0, 0.94, 0.52]
            if seg == 0:
                fractions[0] = -0.105
                wr[0] = 0.70

            arch = (1.41, 0.64, 0.43)[seg]
            bend = random.uniform(-1.45, 1.45)
            rows = []
            for t, rw, rh in zip(fractions, wr, hr):
                q = a.lerp(b, t)
                q += u*(bend*math.sin(PI*t))
                q.z += arch*math.sin(PI*t)
                rows.append((*q, w*rw, h*rh))

            def shape(i, j, c, s, rw, rh):
                if i in (1, 2, 3):
                    if s > 0.90:
                        rh *= 1.14
                    if abs(c) > 0.94:
                        rw *= 1.065
                    if s < -0.8:
                        rh *= 0.84
                return rw, rh

            rings, frames = sweep(
                body, rows, 8,
                leg_paint(seg, leg, side, length, offset, len(rows)),
                guide=u, shape=shape
            )

            hairs = (
                [(1,0,0.22), (1,4,0.67), (2,0,0.72)]
                if seg == 0 else
                [(1,4,0.28), (2,0,0.53)]
                if seg == 1 else
                [(1,4,0.35), (2,0,0.19), (2,4,0.77)]
            )

            for ri, j, f in hairs:
                f = clamp(f+random.uniform(-0.15, 0.15), 0.08, 0.93)
                q0 = body.vertices[rings[ri][j]].copy()
                q1 = body.vertices[rings[ri+1][j]].copy()
                q0.x *= side
                q1.x *= side
                outward = u*(1 if j == 0 else -1)
                root = q0.lerp(q1, f)-outward*0.25
                tip = root + unit(
                    outward*0.92+d*random.uniform(0.35, 0.95)
                    + Z*random.uniform(-0.36, 0.24)
                )*random.uniform(2.9, 5.7)*scale
                tip.x = min(tip.x, 174.85)
                seta(body, root, tip, random.uniform(0.145, 0.21))

        else:
            fractions = [-0.036, 0.121, 0.36, 0.64, 0.875, 1.0]
            wr = [0.70, 1.0, 0.83, 0.55, 0.27, 0.064]
            hr = [0.74, 1.0, 0.85, 0.56, 0.29, 0.058]
            rows = []
            for t, rw, rh in zip(fractions, wr, hr):
                q = a.lerp(b, t)
                q += u*((-1.6 if leg < 2 else 1.25)*math.sin(PI*t))
                q.z += 2.15*math.sin(PI*t)
                if t == 1.0:
                    q.z = 0.18
                rows.append((*q, w*rw, h*rh))

            rings, frames = sweep(
                body, rows, 7,
                leg_paint(seg, leg, side, length, offset, len(rows)),
                guide=u, phase=0.09
            )

            for idx in rings[-1]:
                q = body.vertices[idx]
                q.z = 0.0
                q.x = max(-174.96, min(174.96, q.x))

        offset += 0.087

    for k in (1, 2, 3):
        center = p[k]
        tangent = unit(unit(p[k]-p[k-1])+unit(p[k+1]-p[k]))
        u = unit(Z.cross(tangent))
        r = (0.0, 5.24, 4.20, 2.94)[k]*scale
        length = (0.0, 3.5, 3.0, 2.25)[k]

        def joint_paint(i, j, c, s):
            color = mix(JOINT, OCHRE, 0.21+0.25*max(0.0, -s))
            if i == 1:
                color = mix(color, CREAM, 0.33)
            return skin(color, 0.30, 0.37 if i != 1 else 0.14)

        sweep(body, [
            (*(center-tangent*length), r*0.79, r*0.78*flat),
            (*center, r, r*0.95*flat),
            (*(center+tangent*length), r*0.76, r*0.76*flat)
        ], 6, joint_paint, guide=u, axis=tangent)


for side in (1, -1):
    for leg, pose in enumerate(poses[side]):
        walking_leg(side, leg, pose)

body.side = 1


# --------------------------------------------------------------------------
# Chelipeds. The articulated roots overlap the sealed body and palms.
# --------------------------------------------------------------------------

def chela_paint(count, kind, variation=0.0):
    def paint(i, j, c, s):
        t = i/(count-1)
        top = clamp(0.48+0.68*s)
        upper = mix(RUSSET, PLUM,
                    0.40+variation+0.14*math.cos(3.6*t))
        lower = mix(CREAM, EDGE, 0.18)
        color = mix(lower, upper, top**1.13)
        color = mix(color, OCHRE, 0.12*abs(c))
        recess = 0.0

        if kind == 'hand':
            color = mix(color, EDGE, 0.13*abs(c))
            color = mix(color, CREAM, 0.17*t)
            if j in (2, 4, 6) and i in (2, 3, 4, 5, 6):
                color = mix(color, COPPER, 0.38)
            if j in (1, 3, 5) and s > 0.15:
                color = tint(color, 0.81)
            if i == 0:
                recess = 0.28
                color = tint(color, 0.74)
        elif kind == 'fixed':
            color = mix(color, CREAM, 0.40)
            color = mix(color, IVORY, clamp((t-0.24)/0.61))
        elif kind == 'upper':
            color = mix(color, PLUM, 0.13*top)
            color = mix(color, IVORY, clamp((t-0.35)/0.57))
            if i < 2:
                recess = 0.23
                color = tint(color, 0.78)
            if i in (2, 3) and abs(c) > 0.72:
                color = mix(color, EDGE, 0.29)
        elif kind == 'wrist':
            color = mix(color, COPPER, 0.12)

        if kind in ('arm', 'wrist') and i in (0, count-1):
            color = mix(color, JOINT, 0.52)
            recess = 0.36

        rough = 0.199+0.041*(1.0-top)
        if kind in ('upper', 'fixed'):
            rough += 0.031*t
        return skin(color, rough, recess)
    return paint


def claw(side):
    suffix = 'L' if side > 0 else 'R'
    shoulder = V((40.0, -32.1, 28.5))
    elbow = V((103.4, -72.1, 24.8))

    if side < 0:
        shoulder += V((-0.9, 0.85, -0.65))
        elbow += V((1.6, 2.3, -0.62))

    hinge = (V((54.2, -142.9, 34.2)) if side > 0
             else V((51.8, -139.7, 33.7)))
    d = unit((-0.827, -0.562, 0)) if side > 0 else unit(
        (-0.806, -0.592, 0))
    u = unit(Z.cross(d))
    variation = 0.035 if side > 0 else -0.024
    height_offset = 0.0 if side > 0 else -0.5

    def local(s, q, z):
        p = hinge+d*s+u*q
        p.z = z+height_offset
        return p

    def rows_local(stations):
        return [(*local(s, q, z), w, h)
                for s, q, z, w, h in stations]

    arm = Part("Move_Claw"+suffix,
               (shoulder.x*side, shoulder.y, shoulder.z))
    finger = Part("Move_Pincer"+suffix,
                  (hinge.x*side, hinge.y, hinge.z))

    arm.side = side
    finger.side = side
    parts.extend((arm, finger))

    root_d = unit(elbow-shoulder)
    root_u = unit(Z.cross(root_d))

    def root_paint(i, j, c, s):
        return skin(mix(BELLY, UMBER, clamp(0.43+0.52*s)),
                    0.28, 0.12 if i in (0, 3) else 0.04)

    ellipsoid(arm, shoulder, (14.4, 13.3, 17.6),
              8, 4, root_paint, axis=root_d, guide=root_u)

    def merus_row(t, w, h, shift=0.0, rise=0.0):
        p = shoulder.lerp(elbow, t)+root_u*shift+Z*rise
        return (*p, w, h)

    merus = [
        merus_row(-0.14, 9.5, 8.5),
        merus_row(0.025, 12.0, 10.9),
        merus_row(0.25, 14.2, 12.5, -0.8, 1.3),
        merus_row(0.49, 14.7, 13.1, -1.3, 1.9),
        merus_row(0.73, 13.6, 12.4, -0.7, 0.9),
        merus_row(0.91, 11.6, 11.0, 0.0, 0.17),
        merus_row(1.045, 8.4, 8.1)
    ]

    def merus_shape(i, j, c, s, w, h):
        if i in (2, 3, 4) and s > 0.70:
            h *= 1.10
        if s < -0.8:
            h *= 0.91
        return w, h

    sweep(arm, merus, 10, chela_paint(7, 'arm', variation),
          guide=root_u, shape=merus_shape, phase=0.07)

    for t, length, radius in [(0.48, 7.6, 3.2), (0.72, 5.9, 2.7)]:
        p = shoulder.lerp(elbow, t)-root_u*11.0+Z*4.45
        spur(arm, p, p-root_u*length+root_d*2.7+Z*2.7,
             radius, UMBER, EDGE)

    wrist_end = local(-42.0, -1.4, 23.3)
    wrist_d = unit(wrist_end-elbow)
    wrist_u = unit(Z.cross(wrist_d))

    def wrist_row(t, w, h, shift=0.0, rise=0.0):
        p = elbow.lerp(wrist_end, t)+wrist_u*shift+Z*rise
        return (*p, w, h)

    wrist = [
        wrist_row(-0.18, 7.6, 7.8),
        wrist_row(-0.025, 11.9, 10.6),
        wrist_row(0.15, 14.5, 13.3, 1.2, 0.64),
        wrist_row(0.41, 15.6, 14.2, 2.2, 1.62),
        wrist_row(0.66, 15.0, 13.0, 1.5, 0.83),
        wrist_row(0.91, 11.7, 11.2),
        wrist_row(1.15, 8.1, 8.1)
    ]

    sweep(arm, wrist, 10, chela_paint(7, 'wrist', variation),
          guide=wrist_u, phase=0.12)

    for t, length, radius in [(0.29, 9.3, 4.2), (0.64, 6.8, 3.2)]:
        p = elbow.lerp(wrist_end, t)-wrist_u*10.7+Z*5.45
        spur(arm, p, p-wrist_u*length+wrist_d*2.5+Z*3.6,
             radius, UMBER, CREAM)

    palm = rows_local([
        (-58.0, -1.1, 22.4, 7.1, 7.6),
        (-50.5, -0.7, 22.6, 14.3, 13.4),
        (-41.8, -0.3, 23.3, 20.0, 17.7),
        (-30.8,  0.1, 24.0, 23.3, 20.5),
        (-19.3,  0.4, 23.8, 23.9, 21.2),
        (-9.5,   0.6, 23.5, 21.5, 20.0),
        (-1.9,   0.7, 23.0, 18.0, 17.8),
        (4.7,    0.7, 21.5, 13.3, 14.1),
        (9.2,    0.8, 18.9, 8.2, 8.7)
    ])

    def palm_shape(i, j, c, s, w, h):
        strength = math.sin(PI*i/8.0)
        if s > 0.12:
            if j in (2, 4, 6):
                h *= 1.0+0.145*strength
            elif j in (1, 3, 5):
                h *= 1.0-0.030*strength
            if j in (1, 5):
                w *= 1.0+0.075*strength
        if s < -0.6:
            h *= 0.88
        return w, h

    sweep(arm, palm, 14, chela_paint(9, 'hand', variation),
          guide=u, axis=d, shape=palm_shape, phase=0.04)

    for s, q, z, length, radius in [
        (-37.7, -15.8, 31.2, 5.4, 3.1),
        (-24.9, -19.3, 31.5, 4.6, 2.8)
    ]:
        p = local(s, q, z)
        spur(arm, p, p-u*length+d*2.3+Z*3.0,
             radius, RUSSET, EDGE)

    fixed = rows_local([
        (-11.0, 0.6, 15.4, 11.8, 10.0),
        (-1.2,  1.1, 13.9, 12.6, 10.3),
        (9.2,   1.7, 12.6, 11.2, 9.0),
        (20.6,  2.6, 11.8, 9.3, 7.5),
        (32.2,  3.6, 11.8, 7.4, 6.0),
        (43.1,  4.6, 13.1, 5.5, 4.6),
        (51.7,  5.2, 15.9, 3.4, 3.0),
        (56.1,  5.0, 18.0, 1.15, 1.18)
    ])

    def fixed_shape(i, j, c, s, w, h):
        if s > 0.71 and i in (1, 2, 3, 4):
            h *= 0.95
        return w, h

    sweep(arm, fixed, 10, chela_paint(8, 'fixed', variation),
          guide=u, axis=d, shape=fixed_shape)

    upper = rows_local([
        (-11.8, -0.5, 34.0, 3.8, 3.5),
        (-8.5,  -0.3, 34.1, 8.9, 8.6),
        (-2.2,   0.0, 34.3, 11.5, 10.7),
        (4.8,    0.0, 34.9, 11.2, 10.7),
        (13.4,   0.3, 35.5, 10.1, 10.3),
        (24.1,   0.9, 34.8, 8.9, 9.4),
        (35.2,   1.9, 32.0, 7.1, 7.6),
        (44.8,   3.3, 28.2, 5.4, 5.7),
        (52.0,   4.5, 23.9, 3.3, 3.1),
        (55.7,   5.0, 21.1, 1.05, 1.15)
    ])

    def upper_shape(i, j, c, s, w, h):
        if s > 0.70 and i in (2, 3, 4, 5, 6):
            h *= 1.075
        if s < -0.63:
            h *= 0.95
        return w, h

    sweep(finger, upper, 10, chela_paint(10, 'upper', variation),
          guide=u, axis=d, shape=upper_shape)

    def crushing_tooth(part, station, start_z, end_z, w, length,
                       movable=False):
        q = 0.5+station*0.073
        a = local(station, q, start_z)
        b = local(station+(0.22 if movable else 0.51), q, end_z)
        mid = a.lerp(b, 0.56)
        tooth_rows = [
            (*a, w, length),
            (*mid, w*0.86, length*0.85),
            (*b, w*0.55, length*0.53)
        ]

        def paint(i, j, c, s):
            color = mix(CREAM, IVORY, 0.31+0.34*i)
            if i == 0:
                color = tint(color, 0.79)
            return skin(color, 0.269, 0.17 if i == 0 else 0.0)

        sweep(part, tooth_rows, 5, paint, guide=u,
              axis=unit(b-a), phase=0.15)

    for values in [
        (10.7, 18.1, 22.6, 5.4, 3.7),
        (20.6, 16.9, 21.6, 4.6, 3.6),
        (32.6, 15.4, 20.7, 3.9, 3.3),
        (44.3, 15.5, 20.2, 2.7, 2.8)
    ]:
        crushing_tooth(arm, *values)

    for values in [
        (15.6, 27.4, 22.9, 5.0, 3.9),
        (26.7, 26.5, 21.9, 4.3, 3.3),
        (37.8, 25.5, 21.2, 3.6, 3.0),
        (47.5, 23.7, 20.8, 2.6, 2.1)
    ]:
        crushing_tooth(finger, *values, movable=True)

    return arm, finger, u, side


claw_pairs = [claw(1), claw(-1)]


# --------------------------------------------------------------------------
# Eyestalks, recessed sockets, folded mouthparts and slender feelers.
# --------------------------------------------------------------------------

for side in (1, -1):
    body.side = side
    dy = 0.0 if side > 0 else 0.65
    dz = 0.0 if side > 0 else -0.48

    def socket_paint(i, j, c, s):
        color = mix(UMBER, EDGE, max(0.0, -s)*0.75)
        if i == 3:
            color = mix(color, HORN, 0.61)
        return skin(color, 0.245, 0.47 if i == 3 else 0.11)

    ellipsoid(body, (21.0, -56.2+dy, 41.8+dz),
              (8.8, 6.4, 6.8), 9, 4, socket_paint,
              axis=unit((0.15, -0.94, 0.30)),
              guide=(1, 0.17, 0))

    def stalk_paint(i, j, c, s):
        color = mix((0.266, 0.150, 0.079),
                    (0.067, 0.038, 0.023), i/3.0)
        color = mix(color, CREAM, max(0.0, -s)*0.28)
        return skin(color, 0.224, 0.23 if i == 0 else 0.04)

    sweep(body, [
        (20.1, -55.7+dy, 41.1+dz, 4.52, 4.41),
        (21.1, -60.5+dy, 43.4+dz, 4.42, 4.20),
        (23.0, -65.4+dy, 46.7+dz, 3.47, 3.64),
        (24.3, -68.4+dy, 48.9+dz, 3.16, 3.09)
    ], 7, stalk_paint, guide=(1, 0.15, 0))

    def eye_paint(i, j, c, s):
        color = tint(BLACK, 0.87+0.21*max(0.0, s))
        if i == 0:
            color = mix(color, (0.025, 0.015, 0.009), 0.22)
        return skin(color, 0.095)

    ellipsoid(body, (24.7, -69.1+dy, 49.8+dz),
              (4.67, 4.43, 4.64), 10, 5, eye_paint,
              axis=unit((0.18, -0.91, 0.37)),
              guide=(1, 0.20, 0))

    def mouth_paint(i, j, c, s):
        color = mix(OCHRE, CREAM, 0.51+0.32*max(0.0, -s))
        if i in (0, 3):
            color = tint(color, 0.71)
        return skin(color, 0.27, 0.27 if i in (0, 3) else 0.06)

    sweep(body, [
        (15.9, -48.4+dy, 20.4, 5.2, 4.0),
        (14.0, -56.7+dy, 25.1, 7.1, 5.2),
        (10.8, -61.0+dy, 32.2, 5.8, 4.6),
        (8.5, -60.4+dy, 38.5, 3.2, 3.1)
    ], 7, mouth_paint, guide=X)

    def inner_paint(i, j, c, s):
        color = mix(CREAM, EDGE, 0.31+0.15*s)
        return skin(tint(color, 0.73 if i == 0 else 0.97),
                    0.277, 0.24 if i in (0, 3) else 0.06)

    sweep(body, [
        (5.9, -53.1+dy, 19.6, 3.6, 3.0),
        (5.2, -61.2+dy, 23.6, 4.3, 3.9),
        (4.5, -64.7+dy, 30.1, 3.9, 3.4),
        (3.1, -62.6+dy, 35.8, 2.2, 2.2)
    ], 7, inner_paint, guide=X)

    def feeler_paint(i, j, c, s):
        color = mix((0.210, 0.107, 0.045),
                    (0.519, 0.341, 0.157), i/3.0)
        return skin(color, 0.257, 0.15 if i == 0 else 0.0)

    reach = 1.8 if side > 0 else -1.0

    sweep(body, [
        (8.0, -57.1+dy, 38.0+dz, 2.15, 1.99),
        (8.5, -65.9+dy, 40.1+dz, 1.56, 1.42),
        (11.2, -75.8+dy, 43.5+dz, 0.89, 0.79),
        (15.3+reach, -87.8+dy, 45.6+dz, 0.21, 0.18)
    ], 5, feeler_paint, guide=X)

    sweep(body, [
        (3.6, -59.3+dy, 39.1, 1.49, 1.36),
        (3.6, -66.4+dy, 41.0, 1.16, 1.01),
        (5.6, -72.1+dy, 42.3, 0.71, 0.62),
        (5.5+reach, -80.0+dy, 39.9+dz, 0.18, 0.15)
    ], 5, feeler_paint, guide=X)

body.side = 1


# --------------------------------------------------------------------------
# Two asymmetrical calcareous barnacles.
# --------------------------------------------------------------------------

def barnacle(x, y, radius, height, phase):
    z, normal = shield_surface(x, y)
    center = V((x, y, z))
    u = unit(X-normal*normal.dot(X))
    v = unit(normal.cross(u))

    contours = [
        (-1.24, 0.91),
        (0.04, 1.00),
        (height*0.54, 0.83),
        (height, 0.57),
        (height*0.91, 0.34),
        (height*0.35, 0.25)
    ]
    rings = []
    irregular = [random.uniform(0.87, 1.12) for _ in range(8)]

    for i, (lift, scale) in enumerate(contours):
        ring = []
        for j in range(8):
            a = phase+TAU*j/8.0
            r = radius*scale*irregular[j]
            h = lift
            if i in (2, 3, 4):
                h += 0.22 if j % 2 else -0.15
                h += random.uniform(-0.14, 0.14)

            p = center+normal*h
            p += u*(r*math.cos(a))+v*(r*0.87*math.sin(a))
            p += u*(0.14*lift)

            if i == 0:
                color = (0.155, 0.131, 0.090)
            elif i == 1:
                color = (0.358, 0.298, 0.202)
            elif i in (2, 3):
                color = mix((0.456, 0.417, 0.325),
                            (0.703, 0.664, 0.555),
                            0.65 if j % 2 else 0.16)
            elif i == 4:
                color = (0.287, 0.267, 0.210)
            else:
                color = (0.051, 0.045, 0.033)

            ring.append(body.vertex(
                p, skin(color, 0.364 if i < 4 else 0.42,
                        0.24 if i in (0, 5) else 0.05)
            ))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        body.bridge(a, b)

    base = body.vertex(center-normal*1.34,
                       skin((0.199, 0.171, 0.121), 0.41))
    lid = body.vertex(center+normal*(height*0.52),
                      skin((0.171, 0.142, 0.105), 0.39, 0.26))

    for j in range(8):
        k = (j+1) % 8
        body.face((base, rings[0][k], rings[0][j]))
        body.face((lid, rings[-1][j], rings[-1][k]))


barnacle(-53.5, 19.6, 4.54, 3.91, 0.19)
barnacle(-60.1, 23.3, 2.76, 2.62, 0.53)


# --------------------------------------------------------------------------
# A narrow, twisted strand of wet weed conforming to the shell.
# --------------------------------------------------------------------------

def weed_strand():
    path = [
        (66.0, 10.9, -0.12, 0.42),
        (66.5, 13.8, 0.30, 1.10),
        (65.5, 17.8, 0.48, 1.73),
        (62.3, 21.5, 0.54, 1.87),
        (60.0, 25.2, 0.83, 1.47),
        (59.6, 28.9, 1.22, 1.29),
        (61.1, 32.1, 1.35, 1.54),
        (63.4, 35.3, 1.03, 1.23),
        (64.5, 38.1, 0.57, 1.05),
        (63.3, 41.0, 0.38, 0.83),
        (61.1, 43.8, 0.21, 0.54),
        (58.6, 45.7, 0.10, 0.13)
    ]

    centers = []
    normals = []
    for x, y, lift, width in path:
        z, n = shield_surface(x, y)
        centers.append(V((x, y, z))+n*lift)
        normals.append(n)

    rings = []
    for i, (_, _, lift, width) in enumerate(path):
        if i == 0:
            d = unit(centers[1]-centers[0])
        elif i == len(path)-1:
            d = unit(centers[-1]-centers[-2])
        else:
            d = unit(centers[i+1]-centers[i-1])

        across = unit(normals[i].cross(d))
        up = unit(d.cross(across))
        twist = 0.32*math.sin(i*0.84)+0.13*math.sin(i*1.91)
        u = across*math.cos(twist)+up*math.sin(twist)
        v = unit(d.cross(u))
        t = min(0.19, width*0.39)
        points = [
            centers[i]+u*width+v*t,
            centers[i]-u*width+v*t,
            centers[i]-u*width-v*t,
            centers[i]+u*width-v*t
        ]

        ring = []
        for j, p in enumerate(points):
            color = mix(WEED, (0.124, 0.173, 0.042),
                        0.22+0.16*math.sin(0.74*i+0.87*j))
            if j >= 2:
                color = tint(color, 0.69)
            if i >= 9:
                color = mix(color, (0.158, 0.137, 0.037),
                            (i-9)*0.16)
            ring.append(body.vertex(p, skin(color, 0.192, 0.03)))
        rings.append(ring)

    for a, b in zip(rings, rings[1:]):
        body.bridge(a, b)
    body.face(reversed(rings[0]))
    body.face(rings[-1])


# weed_strand() left out by hand: it looked like a worm.


# --------------------------------------------------------------------------
# Final assembly and geometry checks.
# --------------------------------------------------------------------------

triangle_count = sum(part.triangles() for part in parts)
assert triangle_count <= 9000, (
    "TableCrab triangle budget exceeded: %d" % triangle_count
)

assert len(parts) == 5

for part in parts:
    part.create()

for arm, finger, hinge_axis, side in claw_pairs:
    arm.obj.parent = body.obj
    arm.obj.location = (arm.origin-body.origin)*0.001

    finger.obj.parent = arm.obj
    finger.obj.location = (finger.origin-arm.origin)*0.001

    # Positive rotations raise the whole arm and open the upper finger.
    arm.obj.rotation_mode = 'AXIS_ANGLE'
    arm.obj.rotation_axis_angle = (0.0, -1.0, 0.0, 0.0)

    finger.obj.rotation_mode = 'AXIS_ANGLE'
    finger.obj.rotation_axis_angle = (
        0.0,
        -hinge_axis.x,
        -hinge_axis.y*side,
        0.0
    )

body.obj.name = "TableCrab"
body.obj.location = (0.0, 0.0, 0.0)
bpy.context.view_layer.update()

final_triangles = 0
for part in parts:
    mesh = part.obj.data
    mesh.calc_loop_triangles()
    final_triangles += len(mesh.loop_triangles)

    assert len(mesh.materials) == 1
    assert mesh.materials[0] == material
    assert len(mesh.uv_layers) == 0

assert final_triangles <= 9000
assert min(v.z for part in parts for v in part.vertices) >= -0.00001
