import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(58613)
rng = random.Random(58613)

V = Vector
pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt

materials = []


# ---------------------------------------------------------------------------
# Procedural surfaces
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.columns = {}

        output = self.node('ShaderNodeOutputMaterial', 1600)
        self.bsdf = self.node('ShaderNodeBsdfPrincipled', 1300)
        self.links.new(self.bsdf.outputs['BSDF'], output.inputs['Surface'])

        self.coord = self.node(
            'ShaderNodeTexCoord', -2400).outputs['Object']
        xyz = self.sep(self.coord)
        self.x, self.y, self.z = xyz.outputs[:3]

        self.index = len(materials)
        materials.append(self.mat)

    def node(self, kind, x=-700):
        n = self.nodes.new(kind)
        row = self.columns.get(x, 0)
        n.location = (x, 900 - row * 230)
        self.columns[x] = row + 1
        return n

    def put(self, socket, value):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def attr(self, name):
        n = self.node('ShaderNodeAttribute', -2300)
        n.attribute_name = name
        return n.outputs['Fac']

    def sep(self, vector):
        n = self.node('ShaderNodeSeparateXYZ', -1900)
        self.put(n.inputs[0], vector)
        return n

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ', -350)
        for i, a in enumerate((x, y, z)):
            self.put(n.inputs[i], a)
        return n.outputs[0]

    def op(self, operation, a, b=0.0, clamp=False):
        n = self.node('ShaderNodeMath', -700)
        n.operation = operation
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        n.use_clamp = clamp
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def invert(self, a):
        return self.sub(1.0, a)

    def clamp(self, a):
        return self.op('MULTIPLY', a, 1.0, True)

    def square(self, a):
        return self.mul(a, a)

    def lerp(self, a, b, f):
        return self.add(a, self.mul(self.sub(b, a), f))

    def weighted(self, *terms):
        result = None
        for value, weight in terms:
            term = self.mul(value, weight)
            result = term if result is None else self.add(result, term)
        return result

    def vec(self, operation, a, b=None):
        n = self.node('ShaderNodeVectorMath', -1500)
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            if operation == 'SCALE':
                self.put(n.inputs['Scale'], b)
            else:
                self.put(n.inputs[1], b)
        if operation in ('DOT_PRODUCT', 'DISTANCE', 'LENGTH'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def scale(self, xyz, vector=None):
        return self.vec(
            'MULTIPLY', self.coord if vector is None else vector, xyz)

    def vscale(self, a, amount):
        return self.vec('SCALE', a, amount)

    def vadd(self, a, b):
        return self.vec('ADD', a, b)

    def vsub(self, a, b):
        return self.vec('SUBTRACT', a, b)

    def vlerp(self, a, b, amount):
        return self.vadd(a, self.vscale(self.vsub(b, a), amount))

    def shifted(self):
        p = self.attr('phase')
        return self.vadd(
            self.coord,
            self.combine(p, self.mul(p, 0.739), self.mul(p, 1.317)))

    def noise(self, scale, detail=3.0, rough=0.65,
              vector=None, distortion=0.0, color=False):
        n = self.node('ShaderNodeTexNoise', -1250)
        n.noise_dimensions = '3D'
        self.put(n.inputs['Vector'],
                 self.coord if vector is None else vector)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Color' if color else 'Fac']

    def voronoi(self, scale, feature, vector=None):
        n = self.node('ShaderNodeTexVoronoi', -1120)
        n.voronoi_dimensions = '3D'
        n.feature = feature
        if feature in ('F1', 'F2'):
            n.distance = 'EUCLIDEAN'
        self.put(n.inputs['Vector'],
                 self.coord if vector is None else vector)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = 1.0
        return n

    def ramp(self, value, stops, interpolation='LINEAR'):
        n = self.node('ShaderNodeValToRGB', -280)
        ramp = n.color_ramp
        ramp.interpolation = interpolation
        while len(ramp.elements) > 1:
            ramp.elements.remove(ramp.elements[-1])
        for i, (pos, color) in enumerate(stops):
            e = ramp.elements[0] if i == 0 else ramp.elements.new(pos)
            e.position = pos
            if isinstance(color, (float, int)):
                e.color = (color, color, color, 1.0)
            else:
                e.color = (*color[:3], 1.0)
        self.put(n.inputs[0], value)
        return n.outputs['Color']

    def remap(self, value, lo, hi, out_lo=0.0, out_hi=1.0):
        n = self.node('ShaderNodeMapRange', -780)
        n.clamp = True
        self.put(n.inputs['Value'], value)
        n.inputs['From Min'].default_value = lo
        n.inputs['From Max'].default_value = hi
        n.inputs['To Min'].default_value = out_lo
        n.inputs['To Max'].default_value = out_hi
        return n.outputs[0]

    def mix(self, a, b, factor):
        n = self.node('ShaderNodeMixRGB', 250)
        n.blend_type = 'MIX'
        self.put(n.inputs[0], factor)
        for i, value in ((1, a), (2, b)):
            if isinstance(value, tuple) and len(value) == 3:
                value = (*value, 1.0)
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def bump(self, height, strength, distance, normal=None):
        n = self.node('ShaderNodeBump', 850)
        self.put(n.inputs['Height'], height)
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = distance
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs['Normal']

    def ellipse(self, a, b, ca, cb, ra, rb):
        da = self.mul(self.sub(a, ca), 1.0 / ra)
        db = self.mul(self.sub(b, cb), 1.0 / rb)
        return self.add(self.square(da), self.square(db))

    def finish(self, color, metallic, roughness, normal=None):
        self.put(self.bsdf.inputs['Base Color'], color)
        self.put(self.bsdf.inputs['Metallic'], metallic)
        self.put(self.bsdf.inputs['Roughness'], roughness)
        if normal is not None:
            self.put(self.bsdf.inputs['Normal'], normal)
        return self.index


# ---------------------------------------------------------------------------
# Weathered petrol-green enamel
# ---------------------------------------------------------------------------

def enamel(name, chassis=False):
    s = Surface(name)
    x, y, z = s.x, s.y, s.z
    ax, ay = s.absolute(x), s.absolute(y)
    wear = s.attr('wear')

    broad = s.noise(2.15, 4.7, 0.70, distortion=0.31)
    coats = s.noise(5.6, 3.5, 0.64, distortion=0.41)
    broken = s.noise(21.0, 4.6, 0.72, distortion=0.23)
    flakes = s.noise(61.0, 3.8, 0.72, distortion=0.17)
    pits = s.noise(143.0, 3.0, 0.69)
    tooth = s.noise(370.0, 2.0, 0.67)

    runs = s.noise(
        1.0, 3.4, 0.69, s.scale((47, 51, 3.0)), 0.21)
    threads = s.noise(
        1.0, 2.7, 0.67, s.scale((154, 163, 5.2)))
    abrasion = s.noise(
        1.0, 2.1, 0.61, s.scale((10, 14, 435)))

    if chassis:
        colors = [
            (0.18, (0.006, 0.023, 0.023)),
            (0.42, (0.012, 0.051, 0.048)),
            (0.61, (0.022, 0.084, 0.073)),
            (0.86, (0.041, 0.124, 0.104))
        ]
        repaint_color = (0.015, 0.071, 0.065)
        bottom = s.remap(z, 1.285, 0.88)
    else:
        colors = [
            (0.14, (0.008, 0.047, 0.047)),
            (0.36, (0.014, 0.087, 0.082)),
            (0.57, (0.027, 0.149, 0.132)),
            (0.81, (0.061, 0.211, 0.177))
        ]
        repaint_color = (0.017, 0.109, 0.105)
        bottom = s.remap(z, 1.46, 1.155)

    paint = s.ramp(broad, colors)
    repaint = s.ramp(coats, [
        (0.47, 0.0), (0.53, 0.10),
        (0.565, 0.65), (0.69, 0.78)
    ])
    paint = s.mix(paint, repaint_color, repaint)

    drift = s.mul(s.sub(runs, 0.5), 0.026)
    dx = s.absolute(s.add(x, drift))
    dy = s.absolute(s.add(y, drift))

    d = s.minimum(s.absolute(s.sub(dx, 0.17)),
                  s.absolute(s.sub(dx, 0.53)))
    d = s.minimum(d, s.absolute(s.sub(dx, 0.88)))
    end_d = s.minimum(s.absolute(s.sub(dy, 0.20)),
                      s.absolute(s.sub(dy, 0.55)))
    d = s.lerp(end_d, d, s.remap(ay, 0.57, 0.68))

    tracks = s.remap(d, 0.037, 0.001)
    tracks = s.mul(tracks, s.remap(z, 1.905, 1.865))
    tracks = s.mul(tracks, s.remap(z, 1.285, 1.81))
    tracks = s.mul(tracks,
                   s.remap(threads, 0.28, 0.69, 0.04, 0.92))
    tracks = s.mul(tracks,
                   s.remap(coats, 0.29, 0.63, 0.13, 0.81))

    water = s.ramp(runs, [
        (0.44, 0.0), (0.58, 0.13), (0.73, 0.47)
    ])
    water = s.mul(water,
                  s.remap(broad, 0.19, 0.67, 0.55, 0.88))

    paint = s.mix(paint, (0.008, 0.031, 0.028), water)
    paint = s.mix(paint, (0.055, 0.041, 0.021),
                  s.mul(tracks, 0.63))

    corner = s.mul(s.remap(ax, 0.855, 0.960),
                   s.remap(ay, 0.587, 0.704))
    corner = s.mul(corner, s.remap(z, 1.15, 1.27))
    corner = s.mul(corner, s.remap(z, 1.978, 1.921))

    longitudinal = s.add(x, s.mul(y, 0.72))
    diagonal = s.add(z, s.mul(longitudinal, 0.37))
    scratch_coords = s.combine(
        s.mul(longitudinal, 16.0),
        s.mul(s.sub(y, s.mul(x, 0.18)), 19.0),
        s.mul(diagonal, 368.0))

    oblique = s.noise(1.0, 2.0, 0.59, scratch_coords)
    scuff = s.maximum(s.remap(abrasion, 0.658, 0.706),
                      s.remap(oblique, 0.676, 0.719))
    scuff = s.mul(scuff, s.remap(broken, 0.36, 0.56))
    scuff = s.mul(scuff, s.remap(coats, 0.23, 0.58, 0.25, 1.0))

    if chassis:
        chip_cells = s.voronoi(55.0, 'F1')
        chip_random = s.sep(chip_cells.outputs['Color']).outputs['X']
        fracture = s.remap(chip_random, 0.62, 0.73)
        fracture = s.mul(fracture, s.remap(flakes, 0.36, 0.56))

        damage = s.weighted(
            (coats, 0.18), (broken, 0.32),
            (flakes, 0.25), (pits, 0.15),
            (tooth, 0.075), (wear, 0.245),
            (bottom, 0.105), (tracks, 0.038),
            (scuff, 0.125), (fracture, 0.043))

        chip = s.remap(damage, 0.727, 0.733)
        primer = s.mul(s.remap(damage, 0.705, 0.711),
                       s.remap(damage, 0.734, 0.727))
    else:
        damage = s.weighted(
            (coats, 0.18), (broken, 0.31),
            (flakes, 0.19), (pits, 0.095),
            (tooth, 0.065), (wear, 0.355),
            (bottom, 0.145), (tracks, 0.052),
            (corner, 0.155), (scuff, 0.128))

        chip = s.remap(damage, 0.670, 0.688)
        primer = s.mul(s.remap(damage, 0.641, 0.656),
                       s.remap(damage, 0.691, 0.672))

    paint = s.mix(paint, (0.103, 0.126, 0.105),
                  s.mul(primer, 0.76))

    steel = s.ramp(pits, [
        (0.16, (0.094, 0.112, 0.112)),
        (0.49, (0.218, 0.248, 0.244)),
        (0.82, (0.421, 0.454, 0.442))
    ])

    oxidation = s.weighted(
        (coats, 0.26), (broken, 0.28),
        (broad, 0.17), (flakes, 0.15),
        (bottom, 0.24), (runs, 0.10),
        (pits, 0.07), (wear, -0.075),
        (corner, -0.143))

    rustmask = (
        s.remap(oxidation, 0.565, 0.576) if chassis
        else s.remap(oxidation, 0.492, 0.584))

    rustfield = s.weighted(
        (broken, 0.43), (flakes, 0.35), (pits, 0.22))

    rust = s.ramp(rustfield, [
        (0.16, (0.018, 0.009, 0.005)),
        (0.37, (0.043, 0.017, 0.008)),
        (0.46, (0.085, 0.026, 0.010)),
        (0.53, (0.142, 0.044, 0.014)),
        (0.61, (0.215, 0.073, 0.021)),
        (0.76, (0.286, 0.113, 0.033))
    ])

    oxide_skin = s.remap(
        s.weighted((flakes, 0.68), (pits, 0.32)), 0.562, 0.581)
    rust = s.mix(rust, (0.046, 0.017, 0.007),
                 s.mul(oxide_skin, 0.66))

    pitmask = s.mul(s.remap(pits, 0.633, 0.662),
                    s.remap(broken, 0.426, 0.555))
    rust = s.mix(rust, (0.024, 0.011, 0.006),
                 s.mul(pitmask, 0.68))

    exposed = s.mix(steel, rust, rustmask)
    color = s.mix(paint, exposed, chip)

    thin_run = s.remap(threads, 0.620, 0.652)
    thin_run = s.mul(thin_run, s.remap(runs, 0.39, 0.65))
    thin_run = s.mul(thin_run, s.remap(coats, 0.31, 0.62))
    thin_run = s.mul(thin_run,
                     s.add(0.18, s.mul(bottom, 0.82)))

    color = s.mix(color, (0.128, 0.046, 0.015),
                  s.mul(thin_run, 0.73 if chassis else 0.44))

    grime = s.mul(bottom, s.ramp(broad, [
        (0.24, 0.57), (0.45, 0.28), (0.65, 0.04)
    ]))
    color = s.mix(color, (0.015, 0.025, 0.016), grime)

    crystals = s.weighted(
        (pits, 0.36), (broken, 0.36), (threads, 0.28))
    salt = s.ramp(crystals, [
        (0.59, 0.0), (0.66, 0.17), (0.75, 0.50)
    ])
    salt = s.mul(salt,
                 s.add(0.42, s.mul(s.remap(z, 1.76, 1.99), 0.58)))

    dents = 0.0
    pin_grime = 0.0
    drips = 0.0

    if not chassis:
        stagger = s.mul(s.sub(runs, 0.5), 0.009)
        streak_vec = s.combine(
            s.mul(s.add(x, stagger), 105.0),
            s.mul(s.sub(y, stagger), 113.0),
            s.mul(z, 1.48))

        streak = s.noise(1.0, 2.3, 0.61, streak_vec)
        source = s.noise(
            1.0, 2.0, 0.62, s.scale((17.3, 19.1, 0.83)))

        length = s.remap(source, 0.28, 0.72, 0.055, 0.485)
        distance = s.sub(1.945, z)
        endmask = s.remap(s.sub(length, distance), -0.017, 0.013)
        startmask = s.remap(z, 1.951, 1.927)

        drips = s.mul(s.remap(streak, 0.584, 0.641), endmask)
        drips = s.mul(drips, startmask)
        drips = s.mul(drips, s.remap(source, 0.33, 0.62))
        drips = s.mul(drips,
                      s.remap(pits, 0.21, 0.64, 0.54, 1.0))
        drips = s.mul(drips, s.remap(ax, 1.012, 0.973))
        salt = s.maximum(salt, s.mul(drips, 0.63))

        pin_a = s.ellipse(y, z, 0.622, 1.802, 0.118, 0.165)
        pin_b = s.ellipse(y, z, -0.622, 1.796, 0.130, 0.174)
        pin_dist = s.minimum(pin_a, pin_b)
        pin_grime = s.remap(
            s.add(pin_dist, s.mul(s.sub(broken, 0.5), 0.46)),
            1.27, 0.065)
        pin_grime = s.mul(pin_grime, s.remap(x, -0.932, -0.983))
        pin_grime = s.mul(
            pin_grime, s.remap(flakes, 0.24, 0.72, 0.59, 1.0))

        for cx, cz, rx, rz, sy in (
            (-0.697, 1.711, 0.102, 0.059, -1),
            (0.302, 1.827, 0.084, 0.041, -1),
            (0.702, 1.468, 0.077, 0.064, -1),
            (-0.059, 1.379, 0.106, 0.047, -1),
            (-0.394, 1.739, 0.083, 0.056, 1),
            (0.684, 1.669, 0.112, 0.064, 1)
        ):
            skew = s.add(z, s.mul(s.sub(x, cx), 0.205 * sy))
            dd = s.ellipse(x, skew, cx, cz, rx, rz)
            dd = s.add(dd, s.mul(s.sub(broken, 0.5), 0.114))
            dent = s.ramp(dd, [
                (0.00, 1.0), (0.31, 0.77),
                (0.68, 0.22), (0.84, 0.0),
                (0.94, 0.08), (1.00, 0.0)
            ], 'EASE')
            dent = s.mul(dent,
                         s.remap(s.mul(y, sy), 0.635, 0.687))
            dents = s.maximum(dents, dent)

        bright_marks = s.mul(
            scuff, s.remap(wear, 0.03, 0.47, 0.19, 0.79))
        color = s.mix(color, (0.288, 0.325, 0.306), bright_marks)

    color = s.mix(color, (0.535, 0.584, 0.552), salt)
    color = s.mix(color, (0.010, 0.015, 0.012),
                  s.mul(pin_grime, 0.84))

    metal = s.mul(chip, s.sub(0.92, s.mul(rustmask, 0.88)))
    metal = s.mul(metal, s.invert(s.mul(salt, 0.86)))
    metal = s.mul(metal, s.invert(s.mul(pin_grime, 0.83)))

    rough = s.remap(coats, 0.16, 0.81, 0.26, 0.45)
    rough = s.lerp(rough, 0.18, water)
    rough = s.lerp(rough, 0.235,
                   s.mul(chip, s.invert(rustmask)))
    rough = s.lerp(rough, 0.695, s.mul(chip, rustmask))
    rough = s.lerp(rough, 0.56, salt)
    rough = s.lerp(rough, 0.29, pin_grime)

    relief = s.weighted((tooth, 0.55), (pits, 0.45))
    normal = s.bump(relief, 0.23, 0.00054)
    normal = s.bump(s.invert(chip), 0.51, 0.00107, normal)
    normal = s.bump(s.mul(flakes, s.mul(chip, rustmask)),
                    0.39, 0.0011, normal)
    normal = s.bump(s.invert(scuff), 0.30, 0.00040, normal)
    normal = s.bump(broad, 0.13, 0.0037, normal)

    if not chassis:
        normal = s.bump(s.invert(dents), 0.69, 0.0084, normal)
        normal = s.bump(drips, 0.12, 0.00032, normal)

    return s.finish(color, metal, rough, normal)


# ---------------------------------------------------------------------------
# Rubbed rolled steel
# ---------------------------------------------------------------------------

def rolled_steel():
    s = Surface('Steel | worn galvanized return and deck')
    x, y, z = s.x, s.y, s.z
    ax, ay = s.absolute(x), s.absolute(y)
    exposure = s.attr('wear')

    geo = s.node('ShaderNodeNewGeometry', -1950)
    nz = s.sep(geo.outputs['Normal']).outputs['Z']
    up = s.remap(nz, 0.035, 0.91)
    side = s.remap(s.sub(ay, s.mul(ax, 0.695)), -0.055, 0.055)
    corner = s.mul(s.remap(ax, 0.79, 0.975),
                   s.remap(ay, 0.50, 0.71))

    broad = s.noise(4.5, 4.0, 0.69, distortion=0.18)
    zinc = s.noise(34.0, 4.2, 0.70)
    fine = s.noise(209.0, 3.4, 0.67)
    grain = s.noise(535.0, 2.0, 0.64)

    along_x = s.noise(
        1.0, 2.2, 0.64, s.scale((6.5, 278, 355)), 0.035)
    along_y = s.noise(
        1.0, 2.2, 0.64, s.scale((278, 6.5, 355)), 0.035)
    gouge_x = s.noise(
        1.0, 2.0, 0.59, s.scale((11.4, 118, 177)))
    gouge_y = s.noise(
        1.0, 2.0, 0.59, s.scale((118, 11.4, 177)))

    striae = s.lerp(along_y, along_x, side)
    long_marks = s.lerp(gouge_y, gouge_x, side)
    scratch = s.maximum(s.remap(striae, 0.604, 0.657),
                        s.remap(long_marks, 0.676, 0.703))
    scratch = s.mul(scratch,
                    s.remap(broad, 0.20, 0.60, 0.26, 1.0))

    polished = s.add(s.mul(up, 0.76), s.mul(exposure, 0.24))
    polished = s.mul(polished,
                     s.remap(broad, 0.15, 0.85, 0.76, 1.0))

    field = s.weighted((zinc, 0.45), (fine, 0.27), (broad, 0.28))
    dull = s.ramp(field, [
        (0.18, (0.036, 0.049, 0.049)),
        (0.44, (0.076, 0.096, 0.096)),
        (0.62, (0.129, 0.151, 0.147)),
        (0.85, (0.209, 0.228, 0.216))
    ])
    bright = s.ramp(field, [
        (0.17, (0.197, 0.217, 0.210)),
        (0.46, (0.342, 0.366, 0.354)),
        (0.72, (0.488, 0.507, 0.483)),
        (0.88, (0.555, 0.571, 0.539))
    ])

    color = s.mix(dull, bright, polished)
    color = s.mix(color, (0.490, 0.510, 0.486),
                  s.mul(scratch, 0.77))

    old_paint = s.weighted((broad, 0.48), (zinc, 0.32), (fine, 0.20))
    old_paint = s.remap(old_paint, 0.568, 0.593)
    old_paint = s.mul(old_paint, s.invert(s.mul(polished, 0.94)))
    color = s.mix(color, (0.022, 0.092, 0.083),
                  s.mul(old_paint, 0.68))

    corrosion = s.weighted(
        (zinc, 0.38), (fine, 0.32), (broad, 0.19),
        (corner, 0.185), (s.invert(up), 0.064),
        (s.remap(z, 1.75, 1.13), 0.047))
    rust = s.remap(corrosion, 0.661, 0.674)
    oxide = s.ramp(zinc, [
        (0.15, (0.028, 0.014, 0.008)),
        (0.45, (0.082, 0.029, 0.011)),
        (0.62, (0.155, 0.053, 0.019)),
        (0.83, (0.250, 0.104, 0.038))
    ])
    color = s.mix(color, oxide, rust)

    salt = s.mul(s.remap(fine, 0.65, 0.76),
                 s.remap(broad, 0.38, 0.68))
    color = s.mix(color, (0.465, 0.512, 0.491),
                  s.mul(salt, 0.52))

    dents = 0.0
    for cx, cy, rx, ry in (
        (-0.616, -0.717, 0.067, 0.030),
        (-0.123, -0.710, 0.041, 0.037),
        (0.360, -0.724, 0.104, 0.027),
        (0.774, -0.707, 0.060, 0.044),
        (-0.752, 0.720, 0.076, 0.022),
        (0.147, 0.706, 0.093, 0.031),
        (-0.962, 0.281, 0.025, 0.075),
        (0.961, -0.420, 0.031, 0.081)
    ):
        dd = s.ellipse(x, y, cx, cy, rx, ry)
        dent = s.ramp(dd, [
            (0.00, 1.00), (0.25, 0.81),
            (0.68, 0.18), (0.89, 0.0),
            (0.95, 0.06), (1.00, 0.0)
        ], 'EASE')
        dents = s.maximum(dents, dent)

    dents = s.mul(dents, s.remap(z, 1.938, 1.969))
    color = s.mix(color, (0.172, 0.187, 0.175),
                  s.mul(dents, 0.31))

    metal = s.lerp(0.81, 0.94, polished)
    metal = s.lerp(metal, 0.08, old_paint)
    metal = s.lerp(metal, 0.035, rust)

    rough = s.lerp(0.49, 0.159, polished)
    rough = s.add(rough, s.mul(s.sub(fine, 0.5), 0.12))
    rough = s.lerp(rough, 0.135, scratch)
    rough = s.lerp(rough, 0.66, rust)
    rough = s.lerp(rough, 0.52, salt)

    normal = s.bump(grain, 0.15, 0.00029)
    normal = s.bump(striae, 0.26, 0.00047, normal)
    normal = s.bump(s.invert(scratch), 0.41, 0.00082, normal)
    normal = s.bump(s.invert(rust), 0.45, 0.0013, normal)
    normal = s.bump(broad, 0.12, 0.0033, normal)
    normal = s.bump(s.invert(dents), 0.74, 0.0068, normal)

    return s.finish(color, metal, rough, normal)


def alloy(name, colors, metallic, roughness, rust_amount,
          casting=False):
    s = Surface(name)
    vector = s.shifted()

    broad = s.noise(7.2, 4.5, 0.71, vector)
    patches = s.noise(34.0, 4.0, 0.70, vector)
    flakes = s.noise(98.0, 3.3, 0.69, vector)
    texture = s.noise(267.0, 2.5, 0.66, vector)

    field = s.weighted(
        (broad, 0.48), (patches, 0.35), (flakes, 0.17))
    color = s.ramp(field, [
        (0.17, colors[0]), (0.49, colors[1]), (0.84, colors[2])
    ])

    broken = s.add(field, s.mul(s.sub(texture, 0.5), 0.16))
    mask = s.mul(s.remap(broken, 0.59, 0.623), rust_amount)
    dirt = 0.0

    if casting:
        radius = s.op('SQRT', s.add(s.square(s.x), s.square(s.z)))
        root = s.remap(s.absolute(s.sub(radius, 0.059)), 0.026, 0.003)
        shoulder = s.remap(
            s.absolute(s.sub(radius, 0.124)), 0.024, 0.003)
        pockets = s.maximum(root, shoulder)
        wheel = s.remap(s.attr('phase'), 0.01, 0.3)

        pockets = s.mul(pockets, wheel)
        pockets = s.mul(
            pockets, s.remap(s.absolute(s.y), 0.088, 0.031))

        spoke_zone = s.mul(
            s.remap(radius, 0.045, 0.070),
            s.remap(radius, 0.145, 0.117))
        spoke_zone = s.mul(spoke_zone, wheel)
        spoke_zone = s.mul(
            spoke_zone, s.remap(s.absolute(s.y), 0.066, 0.029))

        corrosion = s.weighted(
            (patches, 0.39), (flakes, 0.29),
            (broad, 0.20), (texture, 0.12),
            (pockets, 0.225), (spoke_zone, 0.075))
        mask = s.maximum(mask, s.remap(corrosion, 0.613, 0.648))

        dirt = s.mul(pockets, s.remap(broad, 0.19, 0.68, 0.27, 0.91))
        oil = s.mul(wheel, s.remap(radius, 0.079, 0.023))
        color = s.mix(color, (0.012, 0.016, 0.015),
                      s.mul(oil, 0.54))

        rubbed = s.mul(
            wheel, s.remap(s.absolute(s.y), 0.043, 0.077))
        rubbed = s.mul(rubbed, s.remap(texture, 0.40, 0.68))
        color = s.mix(color, (0.177, 0.184, 0.167),
                      s.mul(rubbed, 0.38))

    oxide = s.ramp(patches, [
        (0.23, (0.029, 0.015, 0.008)),
        (0.46, (0.092, 0.033, 0.013)),
        (0.59, (0.155, 0.056, 0.020)),
        (0.78, (0.226, 0.087, 0.027))
    ])
    color = s.mix(color, oxide, mask)
    color = s.mix(color, (0.024, 0.021, 0.014),
                  s.mul(dirt, 0.61))

    metal = s.sub(metallic, s.mul(mask, metallic * 0.88))
    metal = s.mul(metal, s.invert(s.mul(dirt, 0.71)))
    rough = s.add(roughness - 0.10, s.mul(texture, 0.21))
    rough = s.add(rough, s.mul(mask, 0.23))
    rough = s.lerp(rough, 0.68, dirt)

    normal = s.bump(
        s.weighted((texture, 0.61), (patches, 0.39)),
        0.33, 0.00086)
    normal = s.bump(s.invert(mask), 0.35, 0.00085, normal)
    return s.finish(color, metal, rough, normal)


# ---------------------------------------------------------------------------
# Dark green-brown brass with a rubbed operating lever
# ---------------------------------------------------------------------------

def tarnished_brass():
    s = Surface('Brass | marine tarnish and rubbed lever')
    broad = s.noise(10.3, 4.1, 0.67, distortion=0.31)
    oxides = s.noise(47.0, 4.1, 0.72)
    pits = s.noise(153.0, 3.4, 0.71)
    fine = s.noise(401.0, 2.5, 0.62)

    field = s.weighted(
        (broad, 0.47), (oxides, 0.33), (pits, 0.20))
    color = s.ramp(field, [
        (0.12, (0.018, 0.014, 0.008)),
        (0.36, (0.039, 0.030, 0.014)),
        (0.54, (0.078, 0.054, 0.021)),
        (0.72, (0.137, 0.092, 0.033)),
        (0.88, (0.201, 0.139, 0.052))
    ])

    verdigris = s.remap(
        s.weighted(
            (broad, 0.38), (oxides, 0.39), (pits, 0.23)),
        0.438, 0.589)
    verdigris = s.mul(
        verdigris, s.remap(fine, 0.19, 0.72, 0.53, 1.0))

    patina = s.ramp(oxides, [
        (0.19, (0.011, 0.023, 0.017)),
        (0.46, (0.025, 0.054, 0.036)),
        (0.75, (0.050, 0.094, 0.066))
    ])
    color = s.mix(color, patina, verdigris)

    grime = s.mul(
        s.remap(pits, 0.56, 0.68),
        s.remap(oxides, 0.38, 0.60))
    color = s.mix(color, (0.015, 0.015, 0.008),
                  s.mul(grime, 0.68))

    lever = s.remap(s.z, 1.316, 1.321)
    rubbed = s.mul(lever, s.remap(broad, 0.1, 0.8, 0.66, 0.96))
    rubbed = s.mul(rubbed, s.remap(fine, 0.2, 0.8, 0.81, 1.0))

    bright = s.ramp(pits, [
        (0.15, (0.171, 0.114, 0.044)),
        (0.49, (0.332, 0.233, 0.095)),
        (0.85, (0.465, 0.348, 0.162))
    ])
    color = s.mix(color, bright, rubbed)
    metal = s.lerp(0.51, 0.12, verdigris)
    metal = s.lerp(metal, 0.83, rubbed)
    rough = s.remap(pits, 0.18, 0.81, 0.46, 0.63)
    rough = s.lerp(rough, 0.72, verdigris)
    rough = s.lerp(rough, 0.31, rubbed)

    normal = s.bump(fine, 0.22, 0.00032)
    normal = s.bump(pits, 0.29, 0.00064, normal)
    normal = s.bump(verdigris, 0.33, 0.00072, normal)
    return s.finish(color, metal, rough, normal)


# ---------------------------------------------------------------------------
# Rubber
# ---------------------------------------------------------------------------

def rubber(name, grip=False):
    s = Surface(name)
    vector = s.shifted()

    broad = s.noise(10.4, 4.0, 0.71, vector)
    fine = s.noise(143.0, 3.1, 0.69, vector)
    grain = s.noise(480.0, 2.0, 0.65, vector)
    wear = s.attr('wear')

    scuff = s.noise(
        1.0, 2.7, 0.67, s.scale((102, 8, 99), vector))
    field = s.weighted((broad, 0.64), (fine, 0.36))

    if grip:
        color = s.ramp(field, [
            (0.15, (0.004, 0.005, 0.005)),
            (0.45, (0.012, 0.014, 0.014)),
            (0.65, (0.023, 0.027, 0.027)),
            (0.85, (0.042, 0.046, 0.044))
        ])
        center = s.remap(s.absolute(s.y), 0.231, 0.052)
        center = s.mul(center,
                       s.remap(broad, 0.2, 0.8, 0.69, 1.0))
        center = s.mul(center,
                       s.remap(scuff, 0.17, 0.78, 0.64, 1.0))

        worn = s.ramp(fine, [
            (0.16, (0.028, 0.030, 0.029)),
            (0.50, (0.052, 0.055, 0.052)),
            (0.84, (0.086, 0.088, 0.081))
        ])
        color = s.mix(color, worn, center)

        warp = s.noise(24.0, 2.1, 0.67, color=True)
        warp = s.vscale(s.vsub(warp, (0.5, 0.5, 0.5)), 0.007)
        cracked_coords = s.vadd(s.coord, warp)
        edge = s.voronoi(
            40.0, 'DISTANCE_TO_EDGE',
            s.scale((1.0, 1.85, 1.04), cracked_coords))
        cracks = s.remap(edge.outputs['Distance'], 0.041, 0.008)
        cracks = s.mul(cracks, s.remap(scuff, 0.48, 0.65))
        cracks = s.mul(cracks, s.remap(broad, 0.29, 0.61))

        tear_z = s.add(
            s.sub(s.z, 1.705),
            s.mul(s.sub(s.y, -0.245), 0.28))
        tear_z = s.add(tear_z, s.mul(s.sub(fine, 0.5), 0.004))

        tear = s.mul(
            s.remap(s.absolute(tear_z), 0.0042, 0.0006),
            s.remap(s.y, -0.222, -0.239))
        tear = s.mul(tear, s.remap(s.x, 1.296, 1.317))
        tear = s.mul(tear, s.remap(s.y, -0.267, -0.259))
        cracks = s.maximum(cracks, tear)

        color = s.mix(color, (0.0025, 0.0030, 0.0028),
                      s.mul(cracks, 0.91))
        rough = s.remap(broad, 0.20, 0.84, 0.67, 0.84)
        rough = s.lerp(rough, 0.63, center)
        rough = s.lerp(rough, 0.91, cracks)

        normal = s.bump(
            s.weighted((grain, 0.57), (fine, 0.43)),
            0.34, 0.00069)
        normal = s.bump(s.invert(cracks), 0.58, 0.00105, normal)
        normal = s.bump(s.invert(tear), 0.76, 0.0031, normal)
        return s.finish(color, 0.0, rough, normal)

    radius = s.op('SQRT', s.add(s.square(s.x), s.square(s.z)))
    tread = s.remap(radius, 0.178, 0.201)
    tread = s.mul(tread, s.remap(s.absolute(s.y), 0.084, 0.060))

    color = s.ramp(field, [
        (0.12, (0.007, 0.008, 0.008)),
        (0.38, (0.014, 0.016, 0.016)),
        (0.56, (0.024, 0.027, 0.026)),
        (0.75, (0.040, 0.044, 0.042)),
        (0.92, (0.057, 0.061, 0.057))
    ])

    abrasion = s.noise(
        1.0, 2.4, 0.61, s.scale((17, 244, 17), vector))
    rub = s.mul(tread, s.remap(abrasion, 0.25, 0.72, 0.21, 0.79))
    color = s.mix(color, (0.048, 0.051, 0.048), rub)

    dust_field = s.weighted(
        (broad, 0.48), (fine, 0.27), (scuff, 0.25))
    dust = s.remap(dust_field, 0.474, 0.657)
    dust = s.mul(dust, s.lerp(0.37, 0.74, tread))
    color = s.mix(color, (0.081, 0.078, 0.064),
                  s.mul(dust, 0.53))

    nickfield = s.noise(72.0, 3.8, 0.74, vector, 0.31)
    cuts = s.weighted(
        (nickfield, 0.58), (fine, 0.29), (broad, 0.13))
    cuts = s.mul(s.remap(cuts, 0.631, 0.663),
                 s.lerp(0.38, 1.0, wear))

    shoulder = s.mul(
        s.remap(s.absolute(s.y), 0.048, 0.068),
        s.remap(radius, 0.173, 0.199))
    tears = s.noise(
        1.0, 3.2, 0.72, s.scale((45, 103, 47), vector), 0.23)
    tears = s.mul(s.remap(tears, 0.636, 0.678), shoulder)
    cuts = s.maximum(cuts, tears)

    color = s.mix(color, (0.005, 0.006, 0.006), cuts)

    grit_cell = s.voronoi(184.0, 'F1', vector)
    grit = s.remap(grit_cell.outputs['Distance'], 0.195, 0.109)
    grit = s.mul(grit, s.remap(fine, 0.458, 0.66))
    grit = s.mul(grit, s.lerp(0.24, 0.88, tread))

    grit_color = s.ramp(broad, [
        (0.20, (0.055, 0.051, 0.041)),
        (0.54, (0.132, 0.127, 0.105)),
        (0.80, (0.237, 0.223, 0.184))
    ])
    color = s.mix(color, grit_color, grit)

    rough = s.remap(broad, 0.16, 0.83, 0.695, 0.868)
    rough = s.lerp(rough, 0.742, rub)
    rough = s.lerp(rough, 0.885, dust)
    rough = s.lerp(rough, 0.91, cuts)
    rough = s.lerp(rough, 0.78, grit)

    normal = s.bump(
        s.weighted((grain, 0.52), (fine, 0.48)),
        0.41, 0.00085)
    normal = s.bump(abrasion, 0.22, 0.00057, normal)
    normal = s.bump(s.invert(cuts), 0.63, 0.0028, normal)
    normal = s.bump(grit, 0.48, 0.0010, normal)
    return s.finish(color, 0.0, rough, normal)


# ---------------------------------------------------------------------------
# Packed white flake ice
# ---------------------------------------------------------------------------

def ice_material():
    s = Surface('Ice | packed flakes and loose wet shards')
    x, y, z = s.x, s.y, s.z

    loose = s.remap(s.attr('wear'), 0.51, 0.74)
    shard_variation = s.attr('phase')

    broad = s.noise(3.9, 3.5, 0.63, distortion=0.18)
    packing = s.noise(13.5, 2.8, 0.61, distortion=0.16)
    melt = s.noise(27.5, 2.5, 0.58, distortion=0.11)

    # Isotropic three-dimensional coordinates retain the physical grain
    # size on the shovel cut, the crest and the tilted loose flakes.
    warp = s.noise(19.8, 2.1, 0.57, color=True)
    warp = s.vscale(s.vsub(warp, (0.5, 0.5, 0.5)), 0.0027)
    position = s.vadd(s.coord, warp)

    def flake_bed(vector, scale, amplitude):
        coords = s.vscale(vector, scale)
        cell = s.voronoi(1.0, 'F1', coords)
        rgb = s.sep(cell.outputs['Color'])
        a, b, c = rgb.outputs[:3]

        local = s.vsub(coords, cell.outputs['Position'])
        tilt = s.combine(
            s.remap(b, 0.0, 1.0, -amplitude, amplitude),
            s.remap(c, 0.0, 1.0, -amplitude, amplitude),
            s.remap(a, 0.0, 1.0, -amplitude, amplitude))

        direction = s.vec('NORMALIZE', s.combine(
            s.remap(c, 0.0, 1.0, -1.0, 1.0),
            s.remap(a, 0.0, 1.0, -1.0, 1.0),
            s.remap(b, 0.0, 1.0, -1.0, 1.0)))

        plane = s.vec('DOT_PRODUCT', local, direction)
        cut = s.remap(s.sub(plane, s.mul(b, 0.11)), 0.13, 0.19)
        cut = s.mul(cut, s.remap(c, 0.18, 0.39))

        tilt = s.vadd(tilt, s.vscale(direction, s.mul(cut, -0.17)))
        brightness = s.remap(a, 0.0, 1.0, 0.695, 0.845)
        brightness = s.sub(brightness, s.mul(cut, 0.036))

        # Localized shadows occupy only short, broken parts of contacts.
        # No continuous cell perimeter is used for color or height.
        radial = cell.outputs['Distance']
        pocket = s.remap(radial, 0.55, 0.86)
        pocket = s.mul(pocket, s.remap(plane, 0.11, 0.41))
        pocket = s.mul(pocket, s.remap(c, 0.36, 0.72))

        lip = s.mul(s.remap(plane, 0.11, 0.16),
                    s.remap(plane, 0.25, 0.185))
        lip = s.mul(lip, s.remap(b, 0.63, 0.87))

        return brightness, tilt, pocket, lip, b

    large = flake_bed(position, 60.0, 0.33)
    small = flake_bed(
        s.vadd(position, (0.134, 0.273, 0.091)), 126.0, 0.27)

    use_small = s.remap(
        s.weighted((packing, 0.72), (melt, 0.28)),
        0.365, 0.605, 0.19, 0.86)

    brightness = s.lerp(large[0], small[0], use_small)
    tilt = s.vlerp(large[1], small[1], use_small)
    pocket = s.maximum(s.mul(large[2], 0.87),
                       s.mul(small[2], use_small))
    sparkle = s.maximum(large[3], s.mul(small[3], use_small))
    wet_cell = s.lerp(large[4], small[4], use_small)

    # Rounded, discontinuous pockets between packed ice fragments.
    cavity_noise = s.noise(76.0, 2.1, 0.62, position, 0.15)
    cavity = s.remap(cavity_noise, 0.60, 0.76)
    cavity = s.mul(cavity, s.remap(packing, 0.37, 0.63))
    pocket = s.maximum(pocket, s.mul(cavity, 0.75))
    pocket = s.mul(pocket, s.remap(melt, 0.20, 0.77, 0.36, 0.96))

    shard_value = s.remap(shard_variation, 0.0, 1.0, 0.704, 0.875)
    brightness = s.lerp(
        brightness, s.lerp(brightness, shard_value, 0.78), loose)

    white = s.combine(
        s.mul(brightness, 0.987),
        s.mul(brightness, 0.995),
        brightness)

    packed_shadow = s.remap(broad, 0.19, 0.78, 0.092, 0.0)
    color = s.mix(white, (0.543, 0.562, 0.573), packed_shadow)

    pocket = s.mul(pocket, s.lerp(1.0, 0.18, loose))
    shadow_color = s.ramp(packing, [
        (0.12, (0.333, 0.374, 0.401)),
        (0.49, (0.435, 0.474, 0.493)),
        (0.84, (0.556, 0.587, 0.596))
    ])
    color = s.mix(color, shadow_color, s.mul(pocket, 0.76))

    sparkle = s.mul(sparkle, s.remap(melt, 0.36, 0.64))
    color = s.mix(color, (0.887, 0.898, 0.901),
                  s.mul(sparkle, 0.39))

    wall_x = s.remap(s.absolute(x), 0.787, 0.942)
    wall_y = s.remap(s.absolute(y), 0.542, 0.683)
    wall = s.maximum(wall_x, wall_y)
    wall = s.mul(wall, s.remap(z, 2.054, 1.963, 0.18, 1.0))

    stainfield = s.noise(8.7, 4.0, 0.67, distortion=0.30)
    stain = s.mul(wall, s.remap(stainfield, 0.29, 0.64))
    color = s.mix(color, (0.281, 0.313, 0.270),
                  s.mul(stain, 0.51))

    rustwater = s.mul(stain, s.remap(packing, 0.48, 0.68))
    color = s.mix(color, (0.280, 0.204, 0.137),
                  s.mul(rustwater, 0.40))

    wet = s.weighted(
        (wet_cell, 0.38), (melt, 0.30),
        (broad, 0.22), (packing, 0.10))
    rough = s.remap(wet, 0.18, 0.84, 0.585, 0.285)
    rough = s.lerp(rough, 0.21, s.mul(pocket, 0.52))
    rough = s.lerp(rough, 0.135, s.mul(sparkle, 0.93))
    rough = s.lerp(rough, 0.235, s.mul(wall, 0.56))

    clear_shard = s.mul(loose, s.remap(shard_variation, 0.51, 0.89))
    rough = s.lerp(rough, 0.224, s.mul(clear_shard, 0.79))

    geo = s.node('ShaderNodeNewGeometry', -1870)
    surface_normal = geo.outputs['Normal']

    transform = s.node('ShaderNodeVectorTransform', 320)
    transform.vector_type = 'VECTOR'
    transform.convert_from = 'OBJECT'
    transform.convert_to = 'WORLD'
    s.put(transform.inputs['Vector'], tilt)
    world_tilt = transform.outputs['Vector']

    projection = s.vec('DOT_PRODUCT', world_tilt, surface_normal)
    tangent = s.vsub(world_tilt, s.vscale(surface_normal, projection))
    strength = s.lerp(0.83, 0.19, loose)

    normal = s.vec(
        'NORMALIZE',
        s.vadd(surface_normal, s.vscale(tangent, strength)))
    normal = s.bump(s.invert(pocket), 0.41, 0.00105, normal)
    normal = s.bump(sparkle, 0.17, 0.00026, normal)

    return s.finish(color, 0.0, rough, normal)


PAINT = enamel('Petrol green | weathered tub enamel')
FRAME = enamel('Petrol green | chipped chassis and forks', True)
GALV = rolled_steel()

IRON = alloy(
    'Cast iron | aged and grease stained',
    [(0.018, 0.023, 0.023),
     (0.069, 0.081, 0.078),
     (0.169, 0.183, 0.169)],
    0.73, 0.45, 0.49, True)

STEEL = alloy(
    'Steel | worn zinc and salt',
    [(0.066, 0.081, 0.082),
     (0.237, 0.263, 0.256),
     (0.450, 0.479, 0.467)],
    0.88, 0.28, 0.23)

DARK = alloy(
    'Steel | blackened and oily',
    [(0.004, 0.006, 0.006),
     (0.018, 0.025, 0.026),
     (0.062, 0.074, 0.068)],
    0.61, 0.36, 0.28)

BRASS = tarnished_brass()
TYRE = rubber('Rubber | dull worn solid tyre')
GRIP = rubber('Rubber | cracked grey hand grip', True)
ICE = ice_material()


# ---------------------------------------------------------------------------
# Mesh assembly and triangle accounting
# ---------------------------------------------------------------------------

class Builder:
    def __init__(self, phase=0.0):
        self.verts = []
        self.faces = []
        self.mats = []
        self.smooth = []
        self.details = []
        self.wear = []
        self.phases = []
        self.tris = 0
        self.phase = phase

    def vertex(self, point, wear=0.0, phase=None):
        self.verts.append(tuple(point))
        self.wear.append(max(0.0, min(1.0, float(wear))))
        self.phases.append(self.phase if phase is None else phase)
        return len(self.verts) - 1

    def face(self, ids, mat, detail=1.0, smooth=False):
        ids = tuple(ids)
        self.faces.append(ids)
        self.mats.append(mat)
        self.details.append(float(detail))
        self.smooth.append(bool(smooth))
        self.tris += len(ids) - 2

    def bridge(self, a, b, mat, detail=1.0, smooth=True):
        na, nb = len(a), len(b)
        if na == nb:
            for i in range(na):
                k = (i + 1) % na
                self.face((a[i], a[k], b[k], b[i]),
                          mat, detail, smooth)
            return

        i, j = 0, 0
        while i < na or j < nb:
            ai = a[i % na]
            bj = b[j % nb]
            next_a = (i + 1) * nb
            next_b = (j + 1) * na

            if next_a == next_b:
                self.face((ai, a[(i + 1) % na],
                           b[(j + 1) % nb], bj),
                          mat, detail, smooth)
                i += 1
                j += 1
            elif next_a < next_b:
                self.face((ai, a[(i + 1) % na], bj),
                          mat, detail, smooth)
                i += 1
            else:
                self.face((ai, b[(j + 1) % nb], bj),
                          mat, detail, smooth)
                j += 1

    def loft(self, loops, mat, detail=1.0, wear=0.0, smooth=True,
             closed=False, side_mats=None, side_details=None,
             cap_mats=None, cap_detail=None):
        rings = []
        for j, loop in enumerate(loops):
            w = wear[j] if isinstance(wear, (tuple, list)) else wear
            rings.append([
                self.vertex(p, w[i] if isinstance(w, (tuple, list)) else w)
                for i, p in enumerate(loop)
            ])

        spans = len(rings) if closed else len(rings) - 1
        for j in range(spans):
            m = side_mats[j] if side_mats is not None else mat
            d = side_details[j] if side_details is not None else detail
            sm = smooth[j] if isinstance(smooth, (tuple, list)) else smooth
            self.bridge(rings[j], rings[(j + 1) % len(rings)], m, d, sm)

        if not closed:
            d = detail if cap_detail is None else cap_detail
            if isinstance(d, (tuple, list)):
                d0, d1 = d
            else:
                d0 = d1 = d
            m0, m1 = cap_mats if cap_mats is not None else (mat, mat)
            self.face(tuple(reversed(rings[0])), m0, d0, False)
            self.face(rings[-1], m1, d1, False)

    def build(self, name, parent=None):
        mesh = bpy.data.meshes.new(name + '_Mesh')
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()

        for material in materials:
            mesh.materials.append(material)

        for polygon, material, smooth in zip(
                mesh.polygons, self.mats, self.smooth):
            polygon.material_index = material
            polygon.use_smooth = smooth

        detail = mesh.attributes.new('detail', 'FLOAT', 'FACE')
        for item, value in zip(detail.data, self.details):
            item.value = value

        wear = mesh.attributes.new('wear', 'FLOAT', 'POINT')
        for item, value in zip(wear.data, self.wear):
            item.value = value

        phase = mesh.attributes.new('phase', 'FLOAT', 'POINT')
        for item, value in zip(phase.data, self.phases):
            item.value = value

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()

        for f in bm.faces:
            f.tag = False

        # Resolve the winding of every disconnected closed component.
        for seed in bm.faces:
            if seed.tag:
                continue

            component = []
            stack = [seed]
            seed.tag = True

            while stack:
                f = stack.pop()
                component.append(f)
                for edge in f.edges:
                    for other in edge.link_faces:
                        if not other.tag:
                            other.tag = True
                            stack.append(other)

            origin = component[0].verts[0].co.copy()
            volume6 = 0.0

            for f in component:
                points = [v.co - origin for v in f.verts]
                for j in range(1, len(points) - 1):
                    volume6 += points[0].dot(
                        points[j].cross(points[j + 1]))

            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()

        for edge in bm.edges:
            if len(edge.link_faces) != 2:
                bm.free()
                raise RuntimeError('Non-manifold geometry in ' + name)

            a, b = edge.link_faces
            if a.material_index == ICE:
                threshold = 0.43
            elif a.material_index == TYRE:
                threshold = 0.30
            elif a.material_index == GRIP:
                threshold = 0.30
            elif a.material_index == GALV:
                threshold = 0.45
            elif a.material_index == IRON:
                threshold = 0.48
            else:
                threshold = 0.58

            edge.smooth = (
                a.smooth and b.smooth and
                a.material_index == b.material_index and
                a.normal.dot(b.normal) > threshold
            )

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()

        if len(mesh.loop_triangles) != self.tris:
            raise RuntimeError('Triangle accounting mismatch in ' + name)

        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        if parent is not None:
            ob.parent = parent
        return ob


body = Builder()
wheels = []


def basis(axis):
    n = V(axis).normalized()
    helper = V((0, 0, 1)) if abs(n.z) < 0.88 else V((1, 0, 0))
    u = n.cross(helper).normalized()
    v = n.cross(u).normalized()
    return n, u, v


def revolve(builder, origin, axis, profile, sides, mat,
            detail=1.0, wear=0.0, closed=False, smooth=True,
            angle=0.0, side_mats=None, cap_mats=None,
            cap_detail=None, side_details=None):
    n, u, v = basis(axis)
    origin = V(origin)
    loops = []

    for j, (t, radius) in enumerate(profile):
        count = sides[j] if isinstance(sides, (tuple, list)) else sides
        center = origin + n * t
        loops.append([
            center + radius * (
                u * cos(angle + tau * i / count) +
                v * sin(angle + tau * i / count))
            for i in range(count)
        ])

    builder.loft(
        loops, mat, detail, wear, smooth, closed,
        side_mats=side_mats, cap_mats=cap_mats,
        cap_detail=cap_detail, side_details=side_details)


def bar(builder, a, b, radius, sides, mat, detail=1.0, wear=0.0,
        smooth=True, angle=0.0):
    a, b = V(a), V(b)
    revolve(builder, a, b - a,
            [(0.0, radius), ((b - a).length, radius)],
            sides, mat, detail, wear, smooth=smooth, angle=angle)


def prism(builder, polygon, start, end, along, mat, detail=1.0,
          wear=0.0, smooth=False, cap_detail=None):
    def loop(t):
        if along == 'X':
            return [(t, a, b) for a, b in polygon]
        if along == 'Y':
            return [(a, t, b) for a, b in polygon]
        return [(a, b, t) for a, b in polygon]

    builder.loft([loop(start), loop(end)],
                 mat, detail, wear, smooth, cap_detail=cap_detail)


def chamfer(cx, cy, hx, hy, c):
    return [
        (cx - hx + c, cy - hy), (cx + hx - c, cy - hy),
        (cx + hx, cy - hy + c), (cx + hx, cy + hy - c),
        (cx + hx - c, cy + hy), (cx - hx + c, cy + hy),
        (cx - hx, cy + hy - c), (cx - hx, cy - hy + c)
    ]


def rounded(hx, hy, radius, z, steps=3, mids=False):
    loop = []
    for k in range(4):
        sx = 1 if k in (0, 3) else -1
        sy = 1 if k in (0, 1) else -1

        for j in range(steps + 1):
            a = k * pi / 2 + j * pi / (2 * steps)
            loop.append((
                sx * (hx - radius) + radius * cos(a),
                sy * (hy - radius) + radius * sin(a), z
            ))

        if mids and k in (0, 2):
            if k == 0:
                loop.append((0.316, sy * hy, z))
                loop.append((-0.304, sy * hy, z))
            else:
                loop.append((-0.265, sy * hy, z))
                loop.append((0.360, sy * hy, z))
    return loop


def torus(builder, center, axis, major, minor, n, m, mat,
          detail=1.0, wear=0.0):
    ax, u, v = basis(axis)
    center = V(center)
    loops = []
    for i in range(n):
        a = tau * i / n
        radial = u * cos(a) + v * sin(a)
        mid = center + radial * major
        loops.append([
            mid + minor * (
                radial * cos(tau * j / m) +
                ax * sin(tau * j / m))
            for j in range(m)
        ])
    builder.loft(loops, mat, detail, wear, True, closed=True)


def sweep(builder, path, radii, sides, mat, detail=1.0,
          wear=0.0, tangents=None):
    points = [V(p) for p in path]
    loops = []
    previous = None

    for i, p in enumerate(points):
        if tangents is not None:
            tangent = V(tangents[i]).normalized()
        elif i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            tangent = (
                (p - points[i - 1]).normalized() +
                (points[i + 1] - p).normalized()
            ).normalized()

        if previous is None:
            _, u, v = basis(tangent)
        else:
            u = (previous - tangent * tangent.dot(previous)).normalized()
            v = tangent.cross(u).normalized()

        previous = u
        radius = radii[i] if isinstance(radii, (tuple, list)) else radii

        loops.append([
            p + radius * (
                u * cos(tau * j / sides) +
                v * sin(tau * j / sides))
            for j in range(sides)
        ])

    builder.loft(loops, mat, detail, wear, True, cap_detail=0.15)


def rivet(pos, axis, radius=0.013, mat=STEEL, detail=1.0):
    n, u, v = basis(axis)
    pos = V(pos)
    a = rng.uniform(0, pi)
    count = 5

    ring = [
        body.vertex(
            pos - n * 0.0020 +
            radius * (u * cos(a + tau * i / count) +
                      v * sin(a + tau * i / count)),
            0.71)
        for i in range(count)
    ]

    apex = body.vertex(pos + n * radius * 0.57, 0.91)
    body.face(tuple(reversed(ring)), mat, 0.15, False)

    for i in range(count):
        body.face((ring[i], ring[(i + 1) % count], apex),
                  mat, detail, True)


# ---------------------------------------------------------------------------
# Wheels with 32-step tread and rounded shoulders
# ---------------------------------------------------------------------------

wheel_specs = [
    ('Move_WheelFrontLeft', -0.71, 0.68),
    ('Move_WheelFrontRight', -0.71, -0.68),
    ('Move_WheelBackLeft', 0.71, 0.68),
    ('Move_WheelBackRight', 0.71, -0.68)
]


def make_rolling_wheel(index, sign):
    w = Builder(0.73 + index * 2.417)
    axis = V((0, sign, 0))
    n, u, v = basis(axis)

    profile = [
        (-0.061, 0.124),
        (-0.080, 0.185),
        (-0.058, 0.205),
        (0.057, 0.205),
        (0.076, 0.196),
        (0.081, 0.150),
        (0.062, 0.124)
    ]
    counts = [20, 32, 32, 32, 32, 32, 28]
    exposure = [0.20, 0.42, 0.95, 0.98, 0.69, 0.31, 0.54]
    loops = []

    torn = (
        ((3, 0.0058), (14, 0.0032), (27, 0.0041)),
        ((6, 0.0045), (18, 0.0054), (29, 0.0029)),
        ((1, 0.0031), (12, 0.0056), (22, 0.0043)),
        ((5, 0.0036), (16, 0.0048), (26, 0.0057))
    )[index]

    for j, (t, radius) in enumerate(profile):
        loop = []
        for k in range(counts[j]):
            angle = tau * k / counts[j]
            r = radius
            axial = t

            if j in (1, 2, 3, 4):
                for nk, amount in torn:
                    if k in (8, 24):
                        continue

                    delta = min((k - nk) % 32, (nk - k) % 32)
                    if delta == 0:
                        if j == 3:
                            r -= amount
                            axial -= amount * 1.35
                        elif j == 4:
                            r -= amount * 0.69
                            axial -= amount * 0.74
                        elif j == 2 and nk % 2 == 0:
                            r -= amount * 0.43
                            axial += amount * 0.65
                    elif delta == 1 and j == 4:
                        r -= amount * 0.12

            loop.append(n * axial +
                        r * (u * cos(angle) + v * sin(angle)))
        loops.append(loop)

    w.loft(
        loops, TYRE, 1.0, exposure,
        [True, True, True, True, True, False, True],
        closed=True,
        side_mats=[TYRE, TYRE, TYRE, TYRE, TYRE, IRON, IRON],
        side_details=[0.21, 0.66, 0.88, 1.0, 1.0, 1.0, 0.72])

    revolve(
        w, (0, 0, 0), axis,
        [(-0.094, 0.043), (-0.038, 0.060),
         (0.041, 0.060), (0.094, 0.043)],
        [10, 14, 28, 12], IRON, 0.98,
        [0.36, 0.24, 0.43, 0.69],
        angle=pi / 12, cap_detail=(0.15, 0.96),
        side_details=[0.19, 0.73, 1.0])

    phase = (0.37, 2.48, 4.11, 5.48)[index]

    for j in range(5):
        angle = phase + tau * j / 5
        radial = V((cos(angle), 0, sin(angle)))
        tangent = V((-sin(angle), 0, cos(angle)))
        spoke_loops = []

        for radius, width, depth in (
                (0.042, 0.024, 0.035),
                (0.137, 0.027, 0.029)):
            center = radial * radius
            spoke_loops.append([
                center - tangent * width - axis * depth,
                center + tangent * width - axis * depth,
                center + tangent * (width * 0.78) + axis * depth,
                center - tangent * (width * 0.78) + axis * depth
            ])

        w.loft(spoke_loops, IRON, 0.96, [0.28, 0.47],
               True, cap_detail=0.15)

    radial = V((cos(phase), 0, sin(phase)))
    nipple = radial * 0.092 + axis * 0.025

    revolve(
        w, nipple, axis + radial * 0.28,
        [(-0.004, 0.009), (0.020, 0.0055)],
        5, STEEL, 1.0, 0.82, smooth=False, angle=phase)
    return w


# ---------------------------------------------------------------------------
# Fork plates, pressed ribs and swivel bearings
# ---------------------------------------------------------------------------

def fork_rib(x, y, outward_sign):
    p0 = V((x - 0.033, y, 0.875))
    p1 = V((x - 0.080, y, 1.047))
    along = (p1 - p0).normalized()
    across = V((along.z, 0.0, -along.x)).normalized()
    outward = V((0.0, outward_sign, 0.0))

    rings = []
    for f, width, rise in (
            (0.15, 0.0125, 0.0078),
            (0.85, 0.0155, 0.0094)):
        center = p0.lerp(p1, f)
        section = [
            (-width, -0.0035),
            (-width * 0.69, rise * 0.67),
            (0.0, rise),
            (width * 0.69, rise * 0.67),
            (width, -0.0035)
        ]

        rings.append([
            body.vertex(center + across * a + outward * b, w)
            for (a, b), w in zip(
                section, (0.32, 0.51, 0.68, 0.53, 0.30))
        ])

    body.bridge(rings[0], rings[1], FRAME, 1.0, True)
    root = body.vertex(p0 - outward * 0.0022, 0.47)
    tip = body.vertex(p1 - outward * 0.0022, 0.51)

    for j in range(5):
        k = (j + 1) % 5
        body.face((rings[0][k], rings[0][j], root),
                  FRAME, 1.0, True)
        body.face((rings[1][j], rings[1][k], tip),
                  FRAME, 1.0, True)


def make_fork(x, y, sign, index):
    axis = V((0, sign, 0))
    outline = [
        (-0.111, 1.076), (0.111, 1.076),
        (0.108, 1.036), (0.059, 0.870),
        (0.050, 0.824), (0.023, 0.803),
        (-0.022, 0.803), (-0.049, 0.824),
        (-0.059, 0.870), (-0.108, 1.036)
    ]

    loops = []
    for offset, inset in (
            (0.091, 0.000), (0.102, 0.000), (0.106, 0.0045)):
        loop = []
        for dx, z in outline:
            px = x + dx
            pz = z
            if inset:
                px -= math.copysign(inset, dx)
                pz += (0.938 - z) * 0.027
            loop.append((px, y + sign * offset, pz))
        loops.append(loop)

    body.loft(
        loops, FRAME, 1.0,
        [0.38, 0.67, 0.49],
        [False, True],
        cap_detail=(0.15, 1.0))
    fork_rib(x, y + sign * 0.106, sign)

    inner = [
        (x - 0.110, 1.076), (x + 0.110, 1.076),
        (x + 0.051, 0.827), (x + 0.024, 0.803),
        (x - 0.024, 0.803), (x - 0.051, 0.827)
    ]
    prism(body, inner, y - sign * 0.091, y - sign * 0.106,
          'Y', FRAME, 0.18, 0.44, cap_detail=0.15)

    shoe = chamfer(x, y, 0.118, 0.109, 0.017)
    prism(body, shoe, 1.063, 1.083, 'Z', FRAME,
          0.55, 0.53, cap_detail=(0.15, 0.16))

    revolve(
        body, (x, y, 0), (0, 0, 1),
        [(1.078, 0.078), (1.089, 0.090),
         (1.100, 0.085), (1.119, 0.089)],
        10, IRON, 0.76,
        [0.40, 0.76, 0.61, 0.38],
        side_mats=[IRON, STEEL, FRAME],
        cap_detail=0.15)

    # The washer, axle nut and exposed stub share one continuous profile.
    revolve(
        body, (x, y, 0.85), axis,
        [(0.1025, 0.0205), (0.1095, 0.0205),
         (0.1095, 0.0135), (0.1215, 0.0135),
         (0.1215, 0.0090), (0.125, 0.0090)],
        [8, 8, 6, 6, 6, 6], STEEL, 1.0, 0.84,
        smooth=[True, False, False, False, True],
        angle=pi / 6 + index * 0.23,
        side_mats=[STEEL, STEEL, STEEL, STEEL, DARK],
        cap_mats=(DARK, DARK), cap_detail=(0.15, 0.94))

    revolve(
        body, (x, y, 0.85), -axis,
        [(0.1045, 0.0165), (0.115, 0.0165)],
        6, IRON, 0.18, 0.55,
        smooth=False, angle=index * 0.32)


for index, (name, x, y) in enumerate(wheel_specs):
    sign = 1 if y > 0 else -1
    wheels.append(make_rolling_wheel(index, sign))
    make_fork(x, y, sign, index)


# ---------------------------------------------------------------------------
# Welded chassis and closed mitred perimeter channel
# ---------------------------------------------------------------------------

outer_x = 1.028
outer_y = 0.728
corner_cut = 0.051
mitre_factor = sqrt(2.0) - 1.0

stations = [
    (-outer_x + corner_cut, -outer_y, -mitre_factor, -1.0),
    (outer_x - corner_cut, -outer_y, mitre_factor, -1.0),
    (outer_x, -outer_y + corner_cut, 1.0, -mitre_factor),
    (outer_x, outer_y - corner_cut, 1.0, mitre_factor),
    (outer_x - corner_cut, outer_y, mitre_factor, 1.0),
    (-outer_x + corner_cut, outer_y, -mitre_factor, 1.0),
    (-outer_x, outer_y - corner_cut, -1.0, mitre_factor),
    (-outer_x, -outer_y + corner_cut, -1.0, -mitre_factor)
]

channel_section = [
    (0.000, 1.088), (0.068, 1.088),
    (0.068, 1.101), (0.016, 1.101),
    (0.016, 1.124), (0.068, 1.124),
    (0.068, 1.139), (0.000, 1.139)
]

channel_loops = []
for x, y, mx, my in stations:
    channel_loops.append([
        (x - mx * depth, y - my * depth, z)
        for depth, z in channel_section
    ])

body.loft(
    channel_loops, FRAME, 0.72,
    [[0.69, 0.51, 0.35, 0.27, 0.25, 0.37, 0.47, 0.62]
     for _ in channel_loops],
    False, closed=True)

for sx in (-1, 1):
    section = [
        (sx * 0.940, 1.031), (sx * 1.009, 1.031),
        (sx * 1.026, 1.045), (sx * 1.026, 1.109),
        (sx * 1.013, 1.125), (sx * 0.940, 1.125)
    ]
    prism(body, section, -0.694, 0.694,
          'Y', FRAME, 0.83, 0.54, cap_detail=0.19)

for sy in (-1, 1):
    section = [
        (0.424, 1.025), (0.549, 1.025),
        (0.549, 1.045), (0.446, 1.045),
        (0.446, 1.141), (0.424, 1.141)
    ]
    prism(body, [(sy * a, b) for a, b in section],
          -0.968, 0.968, 'X', FRAME, 0.15, 0.37)

for sx in (-1, 1):
    for sy in (-1, 1):
        weld_profile = [
            (sx * 1.007, sy * 0.695),
            (sx * 1.016, sy * 0.685),
            (sx * 1.021, sy * 0.691),
            (sx * 1.011, sy * 0.701)
        ]
        prism(body, weld_profile, 1.087, 1.134,
              'Z', FRAME, 0.94, 0.79, True)

deck = [
    rounded(1.018, 0.736, 0.050, 1.110, 2),
    rounded(1.039, 0.757, 0.062, 1.128, 2),
    rounded(1.039, 0.757, 0.062, 1.158, 2),
    rounded(1.021, 0.739, 0.050, 1.178, 2)
]

body.loft(
    deck, GALV, 0.5,
    [0.24, 0.39, 0.59, 0.94],
    [True, False, True],
    cap_mats=(FRAME, FRAME), cap_detail=(0.15, 0.18),
    side_details=[0.38, 1.0, 1.0])


# ---------------------------------------------------------------------------
# Thick tub and rolled upper return
# ---------------------------------------------------------------------------

profile = [
    (0.928, 0.667, 0.075, 1.158, 0.34),
    (0.949, 0.689, 0.069, 1.181, 0.57),
    (0.955, 0.696, 0.064, 1.215, 0.27),
    (0.960, 0.701, 0.062, 1.505, 0.08),
    (0.965, 0.708, 0.060, 1.916, 0.12),
    (0.973, 0.716, 0.061, 1.944, 0.39),
    (0.991, 0.738, 0.067, 1.951, 0.43),
    (0.999, 0.749, 0.071, 1.967, 0.52),
    (0.998, 0.748, 0.071, 1.993, 0.69),
    (0.986, 0.735, 0.067, 2.009, 0.97),
    (0.966, 0.711, 0.061, 2.015, 1.00),
    (0.947, 0.692, 0.057, 2.007, 0.87),
    (0.939, 0.684, 0.055, 1.987, 0.63),
    (0.940, 0.684, 0.054, 1.932, 0.34),
    (0.906, 0.645, 0.058, 1.200, 0.19)
]

loops, exposures = [], []

for j, (hx, hy, radius, z, wear) in enumerate(profile):
    loop, ws = [], []
    for i, (x, y, zz) in enumerate(
            rounded(hx, hy, radius, z, 2, True)):
        corner = abs(x) > hx - 0.095 and abs(y) > hy - 0.095

        if 2 <= j <= 4 and abs(x) < 0.50:
            if y < 0:
                dent = 0.0073 if x < 0 else 0.0046
            else:
                dent = 0.0033 if x < 0 else 0.0053
            dent *= 1.0 if j == 3 else 0.16
            y -= math.copysign(dent, y)

        if 2 <= j <= 4 and corner:
            y += 0.0016 * sin(2.97 * i + j * 1.37)

        if 6 <= j <= 12:
            zz += 0.0016 * sin(3.18 * x + 5.7 * y)
            zz += 0.0009 * cos(7.4 * y - x)
            if abs(x) < 0.50:
                influence = max(0.0, 1.0 - abs(j - 9.5) / 4.0)
                if y < 0:
                    severity = 0.0062 if x > 0 else 0.0032
                else:
                    severity = 0.0022 if x > 0 else 0.0041
                zz -= severity * influence
                y -= math.copysign(0.0037 * influence, y)
            elif x > 0.88 and y > 0.55:
                zz -= 0.0028 * max(
                    0.0, 1.0 - abs(j - 10) / 4.0)

        loop.append((x, y, zz))
        ws.append(min(
            1.0, wear + (0.12 if corner else 0.0) +
            rng.uniform(-0.04, 0.04)))

    loops.append(loop)
    exposures.append(ws)

body.loft(
    loops, PAINT, 1.0, exposures, True,
    cap_detail=0.15,
    side_mats=[
        PAINT, PAINT, PAINT, PAINT, PAINT,
        GALV, GALV, GALV, GALV, GALV,
        GALV, GALV, PAINT, PAINT
    ],
    side_details=[
        0.16, 0.81, 1.0, 1.0, 1.0,
        1.0, 1.0, 1.0, 1.0, 1.0,
        1.0, 1.0, 0.72, 0.15
    ])


# ---------------------------------------------------------------------------
# Pressed stiffeners, rivets and corner gussets
# ---------------------------------------------------------------------------

def pressed_rib(axis, sign, offset, gate=False, fasteners=False):
    half = rng.uniform(0.026, 0.0295)
    depth = rng.uniform(0.024, 0.030)
    bottom = 1.194 + rng.uniform(-0.003, 0.005)
    top = 1.935 + rng.uniform(-0.007, 0.003)
    drift = rng.uniform(-0.0035, 0.0035)

    def center_at(z):
        f = (z - 1.19) / 0.745
        base = (0.695 + f * 0.013 if axis == 'Y'
                else 0.954 + f * 0.011)
        if gate:
            base = 0.985
        if axis == 'Y' and abs(offset) < 0.30:
            base -= 0.003
        return offset + drift * (f - 0.2), base

    def point(center, base, a, b, z):
        if axis == 'Y':
            return (center + a, sign * (base + b), z)
        return (sign * (base + b), center + a, z)

    rings = []
    for z, rise in ((bottom + 0.043, 0.98),
                    (top - 0.043, 1.0)):
        center, base = center_at(z)
        height = depth * rise
        section = [
            (-half, -0.014),
            (-half * 0.57, height * 0.87),
            (0.0, height),
            (half * 0.57, height * 0.87),
            (half, -0.014)
        ]
        rings.append([
            body.vertex(point(center, base, a, b, z), w)
            for (a, b), w in zip(
                section, (0.13, 0.35, 0.46, 0.35, 0.13))
        ])

    body.bridge(rings[0], rings[1], PAINT, 1.0, True)

    c0, b0 = center_at(bottom)
    c1, b1 = center_at(top)
    p0 = body.vertex(point(c0, b0, 0, -0.003, bottom), 0.52)
    p1 = body.vertex(point(c1, b1, 0, -0.003, top), 0.58)

    for i in range(5):
        k = (i + 1) % 5
        body.face((rings[0][k], rings[0][i], p0),
                  PAINT, 0.96, True)
        body.face((rings[1][i], rings[1][k], p1),
                  PAINT, 1.0, True)

    if fasteners:
        for z in (bottom + 0.066, top - 0.068):
            center, base = center_at(z)
            height = depth * (
                0.98 + 0.02 * (z - bottom) / (top - bottom))
            rivet((center, sign * (base + height), z),
                  (0, sign, 0), rng.uniform(0.0120, 0.0132),
                  STEEL if rng.random() < 0.63 else PAINT)


for sy in (-1, 1):
    for x in (-0.88, -0.53, -0.17, 0.17, 0.53, 0.88):
        pressed_rib('Y', sy, x, fasteners=True)

for sx in (-1, 1):
    for sy in (-1, 1):
        shape = [
            (0.851, 0.700), (0.851, 0.719),
            (0.908, 0.719), (0.944, 0.707),
            (0.971, 0.676), (0.978, 0.640),
            (0.978, 0.593), (0.956, 0.593),
            (0.947, 0.657), (0.917, 0.690)
        ]
        lower = [
            (sx * (a - 0.008), sy * (b - 0.010), 1.166)
            for a, b in shape
        ]
        upper = [(sx * a, sy * b, 1.954) for a, b in shape]

        body.loft([lower, upper], PAINT, 1.0,
                  [0.57, 0.77], True, cap_detail=0.20)

        gusset = [
            (sx * 0.724, 1.166), (sx * 0.965, 1.166),
            (sx * 0.965, 1.346), (sx * 0.942, 1.346),
            (sx * 0.747, 1.188)
        ]
        prism(body, gusset, sy * 0.693, sy * 0.731,
              'Y', FRAME, 1.0, 0.52, cap_detail=(0.15, 1.0))

        for z in (1.412, 1.696, 1.888):
            y = 0.709 + (z - 1.166) * 0.01269
            rivet((sx * 0.906, sy * y,
                   z + rng.uniform(-0.003, 0.003)),
                  (0, sy, 0), 0.012, STEEL)

        rivet((sx * 0.928, sy * 0.730, 1.215),
              (0, sy, 0), 0.014, STEEL)


# ---------------------------------------------------------------------------
# Tailgate, hinges and drop pins
# ---------------------------------------------------------------------------

gasket = chamfer(0, 1.563, 0.644, 0.389, 0.042)
gate = chamfer(0, 1.563, 0.629, 0.378, 0.035)

prism(body, gasket, -0.974, -0.945, 'X', DARK,
      0.76, 0.31, cap_detail=0.15)
prism(body, gate, -0.986, -0.970, 'X', PAINT,
      1.0, 0.22, cap_detail=(1.0, 0.15))

for sy in (-1, 1):
    for a in (0.20, 0.60):
        pressed_rib('X', 1, sy * a)
    for a in (0.20, 0.544):
        pressed_rib('X', -1, sy * a, True)

    y = sy * 0.373
    leaf = [
        (y - 0.049, 1.162), (y + 0.049, 1.162),
        (y + 0.049, 1.327), (y + 0.025, 1.368),
        (y - 0.025, 1.368), (y - 0.049, 1.327)
    ]
    prism(body, leaf, -1.006, -0.981,
          'X', FRAME, 1.0, 0.56, cap_detail=(1.0, 0.15))

    bar(body, (-1.012, y - 0.113, 1.165),
        (-1.012, y + 0.113, 1.165),
        0.033, 8, IRON, 1.0, 0.55)
    bar(body, (-1.012, y - 0.046, 1.165),
        (-1.012, y + 0.046, 1.165),
        0.039, 8, STEEL, 1.0, 0.67)

    rivet((-1.005, y, 1.316), (-1, 0, 0), 0.014, STEEL)
    rivet((-1.005, y, 1.234), (-1, 0, 0), 0.014, STEEL)

    pin_x, pin_y = -1.023, sy * 0.622

    for z, dz in ((1.734, 0.050), (1.843, 0.058)):
        collar = [
            (-0.959, pin_y - 0.042),
            (-1.026, pin_y - 0.042),
            (-1.050, pin_y - 0.023),
            (-1.050, pin_y + 0.023),
            (-1.027, pin_y + 0.042),
            (-0.959, pin_y + 0.042)
        ]
        prism(body, collar, z - dz / 2, z + dz / 2, 'Z',
              FRAME if z < 1.8 else PAINT, 1.0, 0.68)

    bar(body, (pin_x, pin_y, 1.672),
        (pin_x, pin_y, 1.918),
        0.0135, 6, STEEL, 1.0, 0.78)
    bar(body, (pin_x, pin_y, 1.899),
        (pin_x, pin_y, 1.922),
        0.022, 6, IRON, 1.0, 0.71)

    torus(body, (pin_x, pin_y, 1.948), (1, 0, 0),
          0.031, 0.0068, 10, 4, STEEL, 1.0, 0.77)


# ---------------------------------------------------------------------------
# Bent handle and moulded rubber grip
# ---------------------------------------------------------------------------

tube_radius = 0.0315
lower_radius = 0.070
upper_radius = 0.068
start_x = 1.042
start_z = 1.101
end_x = 1.290
end_z = 1.690

dx = end_x - start_x
dz = end_z - start_z

theta = math.atan2(dz - lower_radius, dx)
theta += math.asin(
    lower_radius / math.hypot(dx, dz - lower_radius))

direction = V((cos(theta), 0, sin(theta)))

for sy in (-1, 1):
    lower_start = V((start_x, sy * 0.320, start_z))
    path = []
    tangents = []
    tube_wear = []

    for j in range(7):
        t = theta * j / 6
        point = lower_start + V((
            lower_radius * sin(t),
            0.0,
            lower_radius * (1.0 - cos(t))
        ))
        path.append(point)
        tangents.append(V((cos(t), 0, sin(t))))
        tube_wear.append(0.56 - 0.20 * j / 6)

    cross_direction = V((0, -sy, 0))
    top_end = V((end_x, sy * (0.320 - upper_radius), end_z))
    upper_start = top_end - upper_radius * (
        direction + cross_direction)

    for j in range(7):
        t = 0.5 * pi * j / 6
        point = upper_start + upper_radius * (
            direction * sin(t) +
            cross_direction * (1.0 - cos(t)))
        path.append(point)
        tangents.append(direction * cos(t) +
                        cross_direction * sin(t))
        tube_wear.append(0.54 + 0.36 * sin(t * 1.3))

    sweep(body, path, tube_radius, 14, PAINT, 1.0,
          tube_wear, tangents)

    revolve(
        body, (1.024, sy * 0.320, start_z), (1, 0, 0),
        [(-0.005, 0.049), (0.020, 0.050), (0.029, 0.036)],
        8, FRAME, 0.96,
        [0.51, 0.73, 0.83], cap_detail=0.20)

    brace = [
        (0.965, 1.125), (1.101, 1.184),
        (1.108, 1.224), (0.954, 1.313)
    ]
    prism(body, brace, sy * 0.308, sy * 0.332,
          'Y', FRAME, 0.89, 0.53)

grip_profile = [
    (-0.264, 0.0330), (-0.257, 0.0420),
    (-0.241, 0.0430), (-0.233, 0.0388),
    (0.232, 0.0388), (0.241, 0.0430),
    (0.257, 0.0420), (0.264, 0.0330)
]

grip_loops = []
for j, (y, radius) in enumerate(grip_profile):
    ring = []
    for k in range(12):
        a = tau * k / 12
        r = radius
        offset = y

        # A small torn section interrupts the near moulded collar.
        if k == 1 and j in (0, 1, 2, 3):
            r -= (0.0010, 0.0062, 0.0041, 0.0010)[j]
            offset += (0.0020, 0.0044, 0.0020, 0.0004)[j]
        elif k == 0 and j == 1:
            r -= 0.0018

        ring.append((
            1.290 + r * cos(a), offset, 1.690 + r * sin(a)))
    grip_loops.append(ring)

body.loft(
    grip_loops, GRIP, 1.0,
    [0.48, 0.58, 0.68, 0.89, 0.93, 0.61, 0.55, 0.48],
    True, cap_detail=0.35)


# ---------------------------------------------------------------------------
# Drain valve and welded towing eye
# ---------------------------------------------------------------------------

tapx, tapz = -0.358, 1.267

revolve(
    body, (tapx, -0.702, tapz), (0, -1, 0),
    [(-0.014, 0.050), (0.008, 0.052),
     (0.016, 0.043), (0.027, 0.024)],
    8, IRON, 1.0, [0.30, 0.52, 0.64, 0.41])

revolve(
    body, (tapx, -0.722, tapz), (0, -1, 0),
    [(0.000, 0.023), (0.017, 0.023),
     (0.029, 0.032), (0.057, 0.030),
     (0.067, 0.020)],
    8, BRASS, 1.0, 0.69)

revolve(
    body, (tapx, -0.776, 1.264), (0, 0, -1),
    [(-0.009, 0.023), (0.030, 0.022),
     (0.064, 0.017), (0.074, 0.022),
     (0.084, 0.021), (0.084, 0.012),
     (0.063, 0.012)],
    7, BRASS, 1.0, 0.63,
    side_mats=[BRASS, BRASS, BRASS, BRASS, BRASS, DARK],
    cap_mats=(BRASS, DARK))

bar(body, (tapx, -0.759, 1.277),
    (tapx, -0.759, 1.328),
    0.011, 6, BRASS, 1.0, 0.61)

tap_handle = [
    (tapx - 0.022, -0.772),
    (tapx + 0.069, -0.772),
    (tapx + 0.083, -0.762),
    (tapx + 0.075, -0.747),
    (tapx - 0.022, -0.747)
]
prism(body, tap_handle, 1.319, 1.334,
      'Z', BRASS, 1.0, 0.77)

tongue = [
    (-0.947, 1.075), (-1.029, 1.075),
    (-1.029, 1.022), (-1.004, 0.997),
    (-0.977, 0.987), (-0.947, 1.002)
]
prism(body, tongue, -0.031, 0.031,
      'Y', FRAME, 0.81, 0.67)

torus(body, (-1.024, 0, 1.002), (0, 0, 1),
      0.043, 0.011, 12, 4, STEEL, 0.92, 0.85)

for sy in (-1, 1):
    prism(body,
          [(-1.022, 1.045), (-0.948, 1.045),
           (-0.975, 0.999)],
          sy * 0.024, sy * 0.041,
          'Y', FRAME, 0.74, 0.78)


# ---------------------------------------------------------------------------
# Closed asymmetric heap with a scooped hollow and raised loose bank
# ---------------------------------------------------------------------------

ice_rng = random.Random(812176)
shard_rng = random.Random(971283)

TRIANGLE_LIMIT = 10000
SHARD_COUNT = 462
PENTAGON_COUNT = 24

# A thin four-corner shard has two triangles on each side.
# Five-corner shards have three on each side.
shard_budget = SHARD_COUNT * 4 + PENTAGON_COUNT * 2
fixed_triangles = body.tris + sum(w.tris for w in wheels)
grid_budget = TRIANGLE_LIMIT - fixed_triangles - shard_budget

assert grid_budget >= 350, (fixed_triangles, grid_budget)


def smoothstep(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def gaussian(x, y, cx, cy, rx, ry):
    return math.exp(
        -((x - cx) / rx) ** 2 -
        ((y - cy) / ry) ** 2)


def ice_height(x, y):
    side_x = smoothstep((0.949 - abs(x)) / 0.205)
    side_y = smoothstep((0.696 - abs(y)) / 0.195)
    bank = min(side_x, side_y)

    h = 0.021
    h += 0.083 * gaussian(x, y, -0.110, 0.073, 0.530, 0.395)
    h += 0.038 * gaussian(x, y, -0.318, 0.165, 0.290, 0.235)
    h += 0.051 * gaussian(x, y, -0.677, -0.159, 0.265, 0.302)
    h += 0.043 * gaussian(x, y, 0.625, 0.085, 0.274, 0.282)
    h += 0.028 * gaussian(x, y, 0.326, 0.224, 0.214, 0.212)
    h += 0.017 * gaussian(x, y, -0.044, -0.126, 0.212, 0.208)

    sx = x - 0.225 + 0.31 * (y + 0.334)
    sy = y + 0.345
    sx += 0.020 * sin(16.5 * y + 0.42)

    ellipse = sqrt((sx / 0.369) ** 2 + (sy / 0.253) ** 2)
    floor = 1.0 - smoothstep((ellipse - 0.32) / 0.69)
    h -= 0.079 * floor

    lip = math.exp(-((ellipse - 1.005) / 0.184) ** 2)
    lip *= smoothstep((sy + 0.035) / 0.201)
    h += 0.028 * lip

    h -= 0.019 * gaussian(x, y, 0.276, -0.505, 0.376, 0.170)

    h += 0.0062 * sin(11.3 * x + 8.7 * y + 0.65)
    h += 0.0045 * cos(17.7 * y - 5.9 * x)
    h += 0.0041 * sin(19.1 * x - 14.9 * y + 0.25)
    h += 0.0027 * cos(25.0 * x + 13.0 * y)

    return 1.961 + bank * max(-0.021, h)


nx, ny = 8, 6
best = -1.0e12

for a in range(8, 55):
    for b in range(6, 42):
        count = 2 * a * b + 2 * (a + b)
        if count > grid_budget:
            continue
        ratio = (a / b) / (1.90 / 1.392)
        score = count - abs(math.log(ratio)) * 105.0
        if score > best:
            best = score
            nx, ny = a, b

grid = []
positions = []
ice_triangles = []

for j in range(ny + 1):
    row, p_row = [], []

    for i in range(nx + 1):
        x = (2.0 * i / nx - 1.0) * 0.950
        y = (2.0 * j / ny - 1.0) * 0.696

        if 0 < i < nx:
            x += ice_rng.uniform(-0.205, 0.205) * 1.90 / nx
        if 0 < j < ny:
            y += ice_rng.uniform(-0.205, 0.205) * 1.392 / ny

        dx = abs(x) - 0.886
        dy = abs(y) - 0.632

        if dx > 0 and dy > 0:
            distance = sqrt(dx * dx + dy * dy)
            if distance > 0.064:
                x = math.copysign(0.886 + dx * 0.064 / distance, x)
                y = math.copysign(0.632 + dy * 0.064 / distance, y)

        edge = i in (0, nx) or j in (0, ny)

        if edge:
            z = 1.961 + ice_rng.uniform(-0.003, 0.003)
            age = ice_rng.uniform(0.14, 0.32)
        else:
            z = ice_height(x, y)
            z += ice_rng.uniform(-0.007, 0.008)
            if ice_rng.random() < 0.14:
                z += ice_rng.uniform(0.003, 0.008)
            z = max(1.939, min(2.096, z))
            age = ice_rng.uniform(0.14, 0.39)

        point = V((x, y, z))
        row.append(body.vertex(point, age))
        p_row.append(point)

    grid.append(row)
    positions.append(p_row)


def ice_face(ids, points):
    body.face(ids, ICE, 1.0, True)
    ice_triangles.append(tuple(points))


for j in range(ny):
    for i in range(nx):
        a, b = grid[j][i], grid[j][i + 1]
        c, d = grid[j + 1][i + 1], grid[j + 1][i]
        pa, pb = positions[j][i], positions[j][i + 1]
        pc, pd = positions[j + 1][i + 1], positions[j + 1][i]

        if ((pa - pc).length * ice_rng.uniform(0.89, 1.11) <
                (pb - pd).length):
            ice_face((a, b, c), (pa, pb, pc))
            ice_face((a, c, d), (pa, pc, pd))
        else:
            ice_face((a, b, d), (pa, pb, pd))
            ice_face((b, c, d), (pb, pc, pd))

perimeter = (
    grid[0][:-1] +
    [grid[j][-1] for j in range(ny)] +
    list(reversed(grid[-1][1:])) +
    [grid[j][0] for j in range(ny, 0, -1)]
)

center = body.vertex((0.0, 0.0, 1.322), 0.12)

for i, a in enumerate(perimeter):
    body.face(
        (perimeter[(i + 1) % len(perimeter)], a, center),
        ICE, 0.15, False)


def sampled_heap(x, y):
    for a, b, c in ice_triangles:
        denominator = (
            (b.y - c.y) * (a.x - c.x) +
            (c.x - b.x) * (a.y - c.y))

        if abs(denominator) < 1.0e-12:
            continue

        wa = (
            (b.y - c.y) * (x - c.x) +
            (c.x - b.x) * (y - c.y)
        ) / denominator
        wb = (
            (c.y - a.y) * (x - c.x) +
            (a.x - c.x) * (y - c.y)
        ) / denominator
        wc = 1.0 - wa - wb

        if min(wa, wb, wc) >= -1.0e-7:
            height = wa * a.z + wb * b.z + wc * c.z
            normal = (b - a).cross(c - a).normalized()
            if normal.z < 0:
                normal.negate()
            return height, normal

    raise RuntimeError('Ice sample outside the closed heap')


# ---------------------------------------------------------------------------
# Loose, overlapping, individually inclined shards
# ---------------------------------------------------------------------------

# The paired triangulations share their entire fracture perimeter.
# Opposing diagonals have a small separation, giving each flake a real,
# closed wedge-shaped volume without coincident or open back faces.

clusters = [
    (-0.181, 0.102, 0.127, 0.076, 25),
    (-0.342, 0.207, 0.093, 0.072, 22),
    (-0.627, -0.155, 0.112, 0.088, 18),
    (0.586, 0.123, 0.120, 0.089, 19),
    (0.035, -0.121, 0.108, 0.058, 22),
    (0.323, -0.135, 0.111, 0.059, 30),
    (0.512, -0.273, 0.081, 0.103, 26),
    (0.160, -0.444, 0.135, 0.078, 25),
    (-0.334, -0.528, 0.130, 0.075, 16),
    (-0.815, 0.218, 0.057, 0.110, 15),
    (-0.692, -0.523, 0.088, 0.065, 14),
    (0.784, -0.399, 0.075, 0.095, 14),
    (0.666, 0.484, 0.100, 0.080, 13),
    (-0.062, 0.530, 0.125, 0.080, 14),
    (0.290, 0.318, 0.096, 0.083, 17)
]

sites = []


def valid_site(x, y):
    return abs(x) <= 0.905 and abs(y) <= 0.649


def shard_diameter(large=False):
    if large:
        return shard_rng.uniform(0.034, 0.050)
    return 0.015 + 0.035 * shard_rng.random() ** 0.79


def add_cluster(cx, cy, rx, ry, count):
    local = []
    direction = shard_rng.uniform(0.0, tau)

    for i in range(count):
        diameter = shard_diameter(i % 7 == 0)
        chosen = None
        best_score = -1.0e10

        for attempt in range(22):
            if local and shard_rng.random() < 0.52:
                px, py, pd, _ = shard_rng.choice(local)
                angle = shard_rng.uniform(0.0, tau)
                distance = shard_rng.uniform(0.32, 0.89) * (
                    diameter + pd) * 0.5
                x = px + cos(angle) * distance
                y = py + sin(angle) * distance
            else:
                angle = shard_rng.uniform(0.0, tau)
                radius = sqrt(shard_rng.random())
                x = cx + rx * cos(angle) * radius
                y = cy + ry * sin(angle) * radius

            if not valid_site(x, y):
                continue

            if local:
                nearest = min(
                    math.hypot(x - px, y - py) /
                    (0.5 * (diameter + pd))
                    for px, py, pd, _ in local)
            else:
                nearest = 0.78

            score = -abs(nearest - 0.71)
            score -= 0.18 * (
                ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)

            if score > best_score:
                best_score = score
                orientation = (
                    direction + shard_rng.uniform(-1.12, 1.12)
                    if shard_rng.random() < 0.48
                    else shard_rng.uniform(0.0, tau))
                chosen = (x, y, diameter, orientation)

            if 0.37 < nearest < 0.94:
                break

        if chosen is None:
            chosen = (cx, cy, diameter, direction)

        local.append(chosen)
        sites.append(chosen)


for cluster in clusters:
    add_cluster(*cluster)

# Smaller groups follow the curved crest of the shovel cut.
for j in range(9):
    a = 0.18 + 2.82 * j / 8.0
    y = -0.345 + 0.252 * sin(a)
    x = 0.225 + 0.367 * cos(a) - 0.31 * (y + 0.334)
    if valid_site(x, y):
        add_cluster(x, y, 0.044, 0.036, 5)

# Scatter the remainder between clusters, favoring higher banks.
while len(sites) < SHARD_COUNT:
    x = shard_rng.uniform(-0.903, 0.903)
    y = shard_rng.uniform(-0.646, 0.646)
    h = ice_height(x, y)
    acceptance = 0.48 + 0.46 * smoothstep((h - 1.96) / 0.119)

    if shard_rng.random() > acceptance:
        continue

    diameter = shard_diameter()
    direction = shard_rng.uniform(0.0, tau)
    sites.append((x, y, diameter, direction))

assert len(sites) == SHARD_COUNT
shard_rng.shuffle(sites)

five_sided = set(
    shard_rng.sample(range(SHARD_COUNT), PENTAGON_COUNT))


def make_shard(x, y, diameter, direction, serial):
    z, surface_normal = sampled_heap(x, y)

    tangent = V((1.0, 0.0, 0.0))
    tangent = (
        tangent - surface_normal * tangent.dot(surface_normal)
    ).normalized()
    bitangent = surface_normal.cross(tangent).normalized()

    across = tangent * cos(direction) + bitangent * sin(direction)
    along = -tangent * sin(direction) + bitangent * cos(direction)

    angle = math.radians(shard_rng.uniform(10.0, 70.0))
    if shard_rng.random() < 0.28:
        angle = math.radians(shard_rng.uniform(12.0, 37.0))

    raised = across * cos(angle) + surface_normal * sin(angle)
    plane_normal = raised.cross(along).normalized()

    spin = shard_rng.uniform(-1.22, 1.22)
    u = raised * cos(spin) + along * sin(spin)
    v = -raised * sin(spin) + along * cos(spin)

    count = 5 if serial in five_sided else 4
    phase = shard_rng.uniform(0.0, tau)
    ratio = shard_rng.uniform(0.44, 0.91)

    if serial % 9 == 0:
        ratio = shard_rng.uniform(0.31, 0.58)

    # Points sampled on a perturbed ellipse remain convex in projection.
    # Occasional closely spaced corners give triangular broken silhouettes.
    if count == 4 and serial % 6 == 0:
        angles = [
            phase,
            phase + shard_rng.uniform(0.35, 0.67),
            phase + shard_rng.uniform(2.33, 2.80),
            phase + shard_rng.uniform(4.15, 4.85)
        ]
    else:
        angles = [
            phase + tau * j / count +
            shard_rng.uniform(-0.26, 0.26)
            for j in range(count)
        ]

    projected = [
        V((cos(a), ratio * sin(a))) for a in angles
    ]

    centroid = sum(projected, V((0.0, 0.0))) / count
    projected = [p - centroid for p in projected]

    longest = max(
        (a - b).length for a in projected for b in projected)
    size = diameter / longest
    projected = [p * size for p in projected]

    thickness = shard_rng.uniform(0.00075, 0.00185)
    thickness = min(thickness, diameter * 0.061)

    if count == 4:
        heights = [
            thickness * 0.55, -thickness * 0.48,
            thickness * 0.46, -thickness * 0.55
        ]
    else:
        heights = [
            thickness * 0.78, -thickness * 0.76,
            0.0, 0.0, 0.0
        ]

    local = [
        u * p.x + v * p.y + plane_normal * h
        for p, h in zip(projected, heights)
    ]

    # Center the fracture across the actual supporting triangle.
    # This guarantees a buried portion even on the steep shovel bank.
    distances = [p.dot(surface_normal) for p in local]
    low = min(distances)
    high = max(distances)
    fraction = shard_rng.uniform(0.43, 0.57)

    depth = low + (high - low) * fraction
    base = V((x, y, z)) - surface_normal * depth

    points = [base + p for p in local]

    # Correct for the occasional crossing of an adjacent heap triangle.
    # At least one corner must be buried and another must remain exposed.
    clearance = []
    for p in points:
        hh, unused_normal = sampled_heap(p.x, p.y)
        clearance.append(p.z - hh)

    shift = 0.0
    if min(clearance) > -0.00028:
        shift = -0.00028 - min(clearance)
    elif max(clearance) < 0.00028:
        shift = 0.00028 - max(clearance)

    if shift != 0.0:
        points = [p + V((0.0, 0.0, shift)) for p in points]

    variation = shard_rng.uniform(0.03, 0.98)
    wetness = shard_rng.uniform(0.77, 0.99)
    ids = [body.vertex(p, wetness, variation) for p in points]

    if count == 4:
        # Two opposed diagonal fans form a thin, closed fracture.
        faces = [
            (0, 1, 2), (0, 2, 3),
            (1, 0, 3), (1, 3, 2)
        ]
    else:
        faces = [
            (0, 1, 2), (0, 2, 3), (0, 3, 4),
            (1, 0, 4), (1, 4, 3), (1, 3, 2)
        ]

    for face in faces:
        a, b, c = [points[k] for k in face]
        face_normal = (b - a).cross(c - a)
        support = face_normal.dot(surface_normal)
        average_height = sum(
            (points[k] - base).dot(surface_normal)
            for k in face) / 3.0

        density = 1.0
        if support < 0.0 and average_height < -0.001:
            density = 0.33

        body.face(tuple(ids[k] for k in face), ICE, density, False)


before_shards = body.tris

for serial, (x, y, diameter, direction) in enumerate(sites):
    make_shard(x, y, diameter, direction, serial)

assert body.tris - before_shards == shard_budget


# ---------------------------------------------------------------------------
# Static body and four axle-centered rolling assemblies
# ---------------------------------------------------------------------------

total_triangles = body.tris + sum(w.tris for w in wheels)
assert total_triangles <= TRIANGLE_LIMIT, total_triangles

cart = body.build('IceCart')
cart.location = (0.0, 0.0, 0.0)

mesh_objects = [cart]

for (name, x, y), builder in zip(wheel_specs, wheels):
    pivot = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(pivot)

    pivot.empty_display_type = 'PLAIN_AXES'
    pivot.empty_display_size = 0.075
    pivot.parent = cart
    pivot.location = (x, y, 0.85)
    pivot.rotation_euler = (0.0, 0.0, 0.0)

    wheel = builder.build(
        name.replace('Move_', '') + '_Casting', pivot)
    wheel.location = (0.0, 0.0, 0.0)
    wheel.rotation_euler = (0.0, 0.0, 0.0)
    mesh_objects.append(wheel)


# ---------------------------------------------------------------------------
# Shared texture allocation
# ---------------------------------------------------------------------------

# The visible ice receives approximately forty percent of the area-weighted
# texture allocation. Exposed fork plates and the chassis perimeter receive
# additional density at the expense of buried and underside surfaces.

face_records = []
ice_top_area = 0.0
hidden_ice_area = 0.0

for ob in mesh_objects:
    mesh = ob.data
    detail = mesh.attributes['detail']
    is_wheel = ob != cart

    for polygon in mesh.polygons:
        value = detail.data[polygon.index].value
        area = polygon.area
        mat = polygon.material_index
        center = polygon.center
        normal = polygon.normal

        is_ice = mat == ICE
        visible_ice = is_ice and value > 0.50
        priority = 1.0
        hidden = False

        if visible_ice:
            value = 1.0
            ice_top_area += area

        elif is_ice:
            value = 0.15 if value < 0.20 else 0.25
            hidden_ice_area += area * value * value

        elif is_wheel:
            outward = 1.0 if ob.parent.location.y > 0 else -1.0
            facing = normal.y * outward

            if facing < -0.43:
                value = min(value, 0.22)
            elif facing > 0.23:
                value = max(value, 0.98)
                priority = 1.15

            if mat == TYRE and abs(facing) <= 0.43:
                value = max(value, 0.87)

            if value <= 0.155:
                hidden = True

        else:
            ax = abs(center.x)
            ay = abs(center.y)
            z = center.z

            if z < 1.18 and normal.z < -0.57:
                hidden = True

            if z < 1.115 and ay < 0.55:
                hidden = True

            if mat == PAINT and 1.19 < z < 1.925:
                inward = center.x * normal.x + center.y * normal.y
                if inward < -0.36:
                    hidden = True

            if mat == GALV and z > 1.939:
                value = max(value, 0.98)
                priority = 1.10

            if center.x > 1.058 and z > 1.185:
                value = max(value, 0.96)
                priority = 1.10

            if mat == GRIP:
                value = 1.0
                priority = 1.17

            if mat == BRASS:
                value = 1.0
                priority = 1.18

            if area > 0.5 and abs(normal.z) > 0.89:
                hidden = True

            # Outside fork legs, pressed ribs and axle hardware.
            near_wheel = abs(ax - 0.71) < 0.145
            if near_wheel and 0.79 < z < 1.088:
                if ay > 0.766 and normal.z > -0.55:
                    outward = 1.0 if center.y > 0 else -1.0
                    facing = normal.y * outward
                    if facing > -0.24:
                        value = 1.0
                        priority = 1.70
                        hidden = False
                    else:
                        hidden = True
                elif ay < 0.605:
                    hidden = True

            # Exposed steel lips and the outside web of the perimeter.
            if 1.026 < z < 1.183 and mat in (FRAME, GALV):
                outside = (
                    (ay > 0.706 and center.y * normal.y > 0.08) or
                    (ax > 1.006 and center.x * normal.x > 0.08)
                )
                if outside and normal.z > -0.62:
                    value = 1.0
                    priority = 1.58
                    hidden = False
                elif ay < 0.66 and ax < 0.94:
                    hidden = True

            if value <= 0.155:
                hidden = True

            if hidden:
                value = 0.15

        face_records.append((
            detail, polygon.index, area, value,
            is_ice, visible_ice, priority, hidden))


def nonice_area(scale):
    total = 0.0
    for attr, index, area, value, is_ice, visible, priority, hidden in face_records:
        if is_ice:
            continue
        density = (
            0.15 if hidden else
            max(0.15, min(1.0, value * priority * scale)))
        total += area * density * density
    return total


target_nonice_area = max(
    0.0, ice_top_area * 1.5 - hidden_ice_area)

low, high = 0.0, 4.0
for iteration in range(44):
    middle = 0.5 * (low + high)
    if nonice_area(middle) > target_nonice_area:
        high = middle
    else:
        low = middle

density_scale = 0.5 * (low + high)

for attr, index, area, value, is_ice, visible, priority, hidden in face_records:
    if is_ice:
        density = value
    elif hidden:
        density = 0.15
    else:
        density = max(0.15, min(1.0, value * priority * density_scale))

    attr.data[index].value = density


# ---------------------------------------------------------------------------
# Final topology, pivot and budget checks
# ---------------------------------------------------------------------------

for ob in mesh_objects:
    ob.data.update()
    ob.data.calc_loop_triangles()

actual_triangles = sum(
    len(ob.data.loop_triangles) for ob in mesh_objects)

assert actual_triangles == total_triangles
assert actual_triangles <= 10000
assert len(mesh_objects) == 5
assert 450 <= len(sites) <= 600

for ob in mesh_objects:
    detail = ob.data.attributes['detail']
    assert detail.domain == 'FACE'
    assert detail.data_type == 'FLOAT'
    assert len(ob.data.uv_layers) == 0
    assert len(ob.data.materials) == len(materials)

for name, x, y in wheel_specs:
    pivot = bpy.data.objects[name]
    assert pivot.parent == cart
    assert (pivot.location - V((x, y, 0.85))).length < 0.000001
    assert len(pivot.children) == 1

bpy.context.view_layer.update()
