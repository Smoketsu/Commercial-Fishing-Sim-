import bpy
import bmesh
import math
import random
import mathutils

random.seed(731942)

# IceScoop
# Geometry is constructed in millimetres and converted to metres once.
# The casting, reinforcing web, sleeve and drilled eye share one closed mesh.

PI = math.pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
exp = math.exp

def clamp(a, lo=0.0, hi=1.0):
    return max(lo, min(hi, a))

def bell(x, centre, width):
    return exp(-((x - centre) / width) ** 2)

def smooth(a):
    a = clamp(a)
    return a * a * (3.0 - 2.0 * a)


# -------------------------------------------------------------------------
# Material construction
# -------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.links = self.tree.links
        self.depth = {}
        self.rows = {}

        self.output = self.node("ShaderNodeOutputMaterial")
        self.shader = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.shader.outputs["BSDF"],
                       self.output.inputs["Surface"])

        coord = self.node("ShaderNodeTexCoord")
        self.p = self.vector("SCALE", coord.outputs["Object"], 1000.0)
        sep = self.node("ShaderNodeSeparateXYZ")
        self.put(sep.inputs[0], self.p)
        self.x = sep.outputs[0]
        self.y = sep.outputs[1]
        self.z = sep.outputs[2]

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        if label:
            n.label = label
        return n

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def op(self, operation, *args):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        for i, value in enumerate(args):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, *args):
        result = args[0]
        for value in args[1:]:
            result = self.op("MULTIPLY", result, value)
        return result

    def mad(self, a, b, c):
        return self.op("MULTIPLY_ADD", a, b, c)

    def maximum(self, *args):
        result = args[0]
        for value in args[1:]:
            result = self.op("MAXIMUM", result, value)
        return result

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def inv(self, a):
        return self.sub(1.0, a)

    def mixf(self, a, b, f):
        return self.mad(self.sub(b, a), f, a)

    def ramp(self, value, a, b, low=0.0, high=1.0):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs[0], value)
        n.inputs[1].default_value = a
        n.inputs[2].default_value = b
        n.inputs[3].default_value = low
        n.inputs[4].default_value = high
        return n.outputs[0]

    def band(self, value, a, b, fade):
        return self.mul(self.ramp(value, a - fade, a),
                        self.ramp(value, b, b + fade, 1.0, 0.0))

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if operation == 'SCALE':
            self.put(n.inputs[3], b)
        else:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def offset(self, p, xyz):
        return self.vector("ADD", p, xyz)

    def stretch(self, p, xyz):
        return self.vector("MULTIPLY", p, xyz)

    def noise(self, size, detail=3.0, rough=0.58, p=None,
              offset=None, distortion=0.0, color=False):
        if p is None:
            p = self.p
        if offset is not None:
            p = self.offset(p, offset)
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], p)
        n.inputs["Scale"].default_value = 1.0 / size
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Color"] if color else n.outputs["Fac"]

    def color(self, a, b, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], factor)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def tint(self, base, factor):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1.0
        self.put(n.inputs[1], base)
        self.put(n.inputs[2], factor)
        return n.outputs[0]

    def bump(self, height, strength, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = 0.001
        self.put(n.inputs["Height"], height)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs["Normal"]

    def ellipse(self, x, y, cx, cy, rx, ry):
        u = self.mul(self.sub(x, cx), 1.0 / rx)
        v = self.mul(self.sub(y, cy), 1.0 / ry)
        return self.add(self.mul(u, u), self.mul(v, v))

    def patch(self, x, y, cx, cy, rx, ry, noise, amount=0.55):
        d = self.ellipse(x, y, cx, cy, rx, ry)
        d = self.mad(self.sub(noise, 0.5), amount, d)
        return self.ramp(d, 0.35, 1.15, 1.0, 0.0)

    def scratch(self, u, v, start, finish, u0, u1, bow, width):
        # Broad, softly feathered quadratic cuts with independently curved paths.
        t = self.mul(self.sub(v, start), 1.0 / (finish - start))
        line = self.mad(t, u1 - u0, u0)
        line = self.mad(self.mul(t, self.inv(t)), 4.0 * bow, line)
        distance = self.absolute(self.sub(u, line))
        feather = self.ramp(distance, width * 0.35, width * 1.40,
                            1.0, 0.0)
        ends = self.mul(self.ramp(t, -0.035, 0.095),
                        self.ramp(t, 0.80, 1.035, 1.0, 0.0))
        return self.mul(feather, ends)

    def droplets(self, size, region, offset, small, large):
        p = self.offset(self.p, offset)
        n = self.node("ShaderNodeTexVoronoi", "Irregular water beads")
        n.voronoi_dimensions = '3D'
        n.feature = 'F1'
        n.distance = 'EUCLIDEAN'
        self.put(n.inputs["Vector"], p)
        n.inputs["Scale"].default_value = 1.0 / size
        n.inputs["Randomness"].default_value = 1.0

        sep = self.node("ShaderNodeSeparateXYZ")
        self.put(sep.inputs[0], n.outputs["Color"])
        radius = self.mad(sep.outputs[0], large - small, small)
        radius = self.mul(radius, 1.0 / size)
        d = self.op("DIVIDE", n.outputs["Distance"], radius)
        selected = self.ramp(sep.outputs[1], 0.22, 0.58)
        active = self.mul(region, selected)
        mask = self.mul(self.ramp(d, 0.67, 1.06, 1.0, 0.0), active)
        cap = self.maximum(0.0, self.sub(1.0, self.mul(d, d)))
        height = self.mul(cap, active, radius, size, 0.33)
        return mask, height

    def finish(self, color, metal, roughness, normal):
        for name, value in (("Base Color", color),
                            ("Metallic", metal),
                            ("Roughness", roughness),
                            ("Normal", normal)):
            self.put(self.shader.inputs[name], value)

        # Arrange the graph from source coordinates to the surface output.
        cache = {}

        def level(n):
            key = n.as_pointer()
            if key in cache:
                return cache[key]
            cache[key] = 0
            depths = []
            for socket in n.inputs:
                for link in socket.links:
                    depths.append(level(link.from_node) + 1)
            result = max(depths) if depths else 0
            cache[key] = result
            return result

        tracks = {}
        for n in self.nodes:
            col = level(n)
            row = tracks.get(col, 0)
            n.location = (col * 205.0, -row * 235.0)
            tracks[col] = row + 1

        self.shader.width = 245
        self.material.diffuse_color = (0.32, 0.35, 0.37, 1.0)
        return self.material


def make_aluminium():
    s = Surface("IceScoop | Salt-worn cast aluminium")
    x, y, z = s.x, s.y, s.z
    ax = s.absolute(x)

    broad = s.noise(57.0, 3.2, 0.63, offset=(41.0, -78.0, 19.0))
    mid = s.noise(15.5, 3.0, 0.62, offset=(-12.0, 96.0, 33.0))
    grain = s.noise(1.65, 2.4, 0.63, offset=(26.0, 12.0, -9.0))
    fine = s.noise(0.78, 1.5, 0.55, offset=(-71.0, 31.0, 12.0))
    haze = s.noise(6.3, 2.6, 0.61, offset=(19.0, 17.0, 67.0))

    # Directionally stretched abrasion, warped before sampling.
    wander = s.noise(34.0, 2.0, 0.55, offset=(99.0, 48.0, -23.0))
    drift = s.mad(s.sub(wander, 0.5), 8.5, x)
    streak_p = s.combine(drift, s.mul(y, 0.18), s.mul(z, 0.75))
    streak = s.noise(4.1, 2.4, 0.59, p=streak_p,
                     offset=(46.0, 13.0, 20.0))

    inside = s.mul(s.ramp(z, 0.9, 3.0),
                   s.ramp(z, 5.0, 15.5, 1.0, 0.0),
                   s.ramp(y, -17.0, 6.0, 1.0, 0.0))
    floor_width = s.ramp(s.add(ax, s.mul(s.sub(broad, 0.5), 21.0)),
                         43.0, 69.0, 1.0, 0.0)
    floor = s.mul(inside, floor_width)

    mouth = s.mul(s.ramp(y, -181.0, -147.0, 1.0, 0.0),
                  s.ramp(z, 3.2, 12.0, 1.0, 0.0))
    cutting_edge = s.mul(s.ramp(y, -182.8, -176.0, 1.0, 0.0),
                         s.ramp(z, 2.0, 6.0, 1.0, 0.0))

    heel = s.mul(s.ramp(y, -43.0, 4.0),
                 s.ramp(z, 7.0, 28.0, 1.0, 0.0))
    fillet = s.mul(s.ramp(ax, 51.0, 69.5),
                   s.ramp(z, 3.0, 7.5),
                   s.ramp(z, 10.0, 27.0, 1.0, 0.0))
    pocket = s.maximum(heel, fillet)

    rim = s.ramp(z, 51.0, 59.2)
    under = s.ramp(z, 0.3, 2.4, 1.0, 0.0)
    deck = s.mul(under,
                 s.maximum(s.patch(x, y, -23.0, -103.0, 40.0, 65.0,
                                   broad, 0.85),
                           s.patch(x, y, 37.0, -51.0, 24.0, 39.0,
                                   mid, 0.75),
                           s.mul(mouth, 0.90)))

    polish_field = s.add(s.mul(broad, 0.51),
                         s.add(s.mul(streak, 0.30), s.mul(mid, 0.19)))
    main_polish = s.mul(floor, s.ramp(polish_field, 0.28, 0.63),
                        s.ramp(y, -151.0, -18.0, 1.0, 0.43))
    polish = s.maximum(main_polish, s.mul(mouth, 0.82),
                       cutting_edge, s.mul(deck, 0.89),
                       s.mul(rim, s.ramp(mid, 0.32, 0.69), 0.76))

    # Different lengths, starting points, curvatures and widths.
    cuts = []
    for spec in (
        (-185.0, -116.0, -37.5, -29.4, 2.4, 0.94),
        (-183.0, -152.0, -30.0, -33.8, -1.2, 0.83),
        (-181.0, -90.0,  11.5,  23.9, -3.8, 1.03),
        (-177.0, -142.0,  18.7,  13.0, 1.4, 0.91),
        (-185.0, -159.0,  43.0,  48.5, -0.8, 1.15),
        (-172.0, -126.0,   3.4,  -5.0, 1.5, 0.88),
        (-184.0, -166.0, -53.0, -47.8, -1.0, 0.96),
        (-153.0, -110.0, -11.5,   2.6, -2.1, 0.91),
        (-122.0,  -68.0,  30.5,  34.2, 3.7, 0.92),
        (-107.0,  -77.0, -31.0, -17.0, -1.6, 1.10),
    ):
        cuts.append(s.scratch(x, y, *spec))

    blade_cuts = s.mul(s.maximum(*cuts),
                       s.maximum(floor, mouth),
                       s.mad(haze, 0.40, 0.60))

    side_cuts = s.maximum(
        s.scratch(z, y, -138.0, -80.0, 22.0, 33.0, 3.0, 1.03),
        s.scratch(z, y, -101.0, -72.0, 30.0, 23.0, -2.0, 0.94),
        s.scratch(z, y, -75.0, -22.0, 41.0, 33.0, 2.8, 1.08))
    side_cuts = s.mul(side_cuts, s.ramp(ax, 66.0, 77.5),
                      s.ramp(x, -74.0, 60.0, 0.35, 1.0))
    cuts = s.maximum(blade_cuts, s.mul(side_cuts, 0.74))

    oxide_field = s.add(s.mul(broad, 0.57), s.mul(mid, 0.43))
    oxide = s.mul(s.ramp(oxide_field, 0.35, 0.65),
                  s.inv(s.mul(polish, 0.86)))
    oxide = s.maximum(oxide, s.mul(pocket, 0.78))

    pitting = s.mul(s.ramp(grain, 0.58, 0.77),
                    s.ramp(mid, 0.39, 0.64),
                    s.inv(s.mul(polish, 0.85)))

    salt_field = s.add(s.mul(mid, 0.60), s.mul(haze, 0.40))
    salt_zone = s.maximum(s.mul(pocket, 0.95),
                          s.mul(rim, 0.72),
                          s.mul(oxide, 0.40))
    salt = s.mul(s.ramp(salt_field, 0.55, 0.69), salt_zone,
                 s.inv(s.mul(polish, 0.75)))

    cast = s.color((0.302, 0.326, 0.344, 1.0),
                   (0.505, 0.530, 0.540, 1.0),
                   s.ramp(broad, 0.24, 0.75))
    cast = s.color(cast, (0.206, 0.229, 0.237, 1.0),
                   s.mul(oxide, 0.77))
    cast = s.color(cast, (0.610, 0.632, 0.638, 1.0),
                   s.mul(polish, 0.84))
    cast = s.color(cast, (0.690, 0.710, 0.714, 1.0),
                   s.mul(cuts, 0.58))
    cast = s.color(cast, (0.110, 0.133, 0.141, 1.0),
                   s.mul(pitting, 0.48))
    cast = s.color(cast, (0.620, 0.637, 0.604, 1.0),
                   s.mul(salt, 0.74))
    cast = s.tint(cast, s.mad(grain, 0.105, 0.9475))

    rough = s.mad(mid, 0.135, 0.376)
    rough = s.add(rough, s.mul(oxide, 0.18))
    rough = s.mixf(rough, s.mad(streak, 0.107, 0.174), polish)
    rough = s.mixf(rough, 0.215, cuts)
    rough = s.mixf(rough, 0.674, salt)

    metal = s.mad(oxide, -0.35, 0.945)
    metal = s.mixf(metal, 0.985, polish)
    metal = s.mixf(metal, 0.20, salt)
    metal = s.mixf(metal, 0.49, s.mul(pitting, 0.5))

    # A small, translucent-looking organic smear represented in the four
    # retained material channels.
    smear_x = s.mad(s.sub(wander, 0.5), 13.0, x)
    slime = s.maximum(
        s.patch(smear_x, y, 43.0, -44.0, 9.5, 32.0, mid, 1.15),
        s.patch(smear_x, y, 50.0, -64.0, 5.5, 14.0, haze, 0.85))
    slime = s.mul(slime, inside, s.ramp(haze, 0.25, 0.57))
    cast = s.color(cast, (0.184, 0.218, 0.132, 1.0),
                   s.mul(slime, 0.35))

    film_field = s.add(s.mul(broad, 0.51), s.mul(mid, 0.49))
    film = s.mul(s.ramp(film_field, 0.31, 0.59),
                 s.maximum(s.mul(inside, 0.88),
                           s.mul(pocket, 0.96),
                           s.mul(s.ramp(z, 5.0, 24.0), 0.56)))
    film = s.maximum(film, slime)
    cast = s.tint(cast, s.mad(film, -0.12, 1.0))
    rough = s.mixf(rough, s.mad(haze, 0.065, 0.104),
                   s.mul(film, 0.73))
    metal = s.mixf(metal, 0.54, s.mul(slime, 0.73))

    beading = s.mul(s.ramp(broad, 0.32, 0.57),
                    s.ramp(mid, 0.29, 0.55),
                    s.inv(s.mul(under, 0.85)))
    big_drops, big_height = s.droplets(
        12.8, beading, (18.0, 49.0, 10.0), 1.15, 2.95)
    small_zone = s.mul(s.ramp(haze, 0.40, 0.64),
                       s.maximum(s.mul(film, 0.77), pocket))
    little_drops, little_height = s.droplets(
        7.7, small_zone, (-74.0, 31.0, 68.0), 0.95, 1.70)
    drops = s.maximum(big_drops, little_drops)
    rough = s.mixf(rough, 0.083, drops)
    metal = s.mixf(metal, 0.31, s.mul(drops, 0.69))
    cast = s.tint(cast, s.mad(drops, -0.105, 1.0))

    height = s.mul(s.sub(grain, 0.5), 0.054,
                   s.inv(s.mul(polish, 0.75)))
    height = s.add(height, s.mul(s.sub(fine, 0.5), 0.013))
    height = s.add(height, s.mul(s.sub(streak, 0.5), floor, 0.022))
    height = s.sub(height, s.mul(cuts, 0.046))
    height = s.sub(height, s.mul(pitting, 0.069))
    height = s.add(height, s.mul(salt, 0.043))
    normal = s.bump(height, 0.75)

    wet_height = s.add(s.maximum(big_height, little_height),
                       s.mul(slime, 0.065))
    normal = s.bump(wet_height, 0.82, normal)
    return s.finish(cast, metal, rough, normal)


def make_rubber():
    s = Surface("IceScoop | Worn marine-blue rubber")
    x, y, z = s.x, s.y, s.z

    broad = s.noise(33.0, 3.1, 0.59, offset=(57.0, 31.0, 68.0))
    mid = s.noise(9.0, 3.2, 0.61, offset=(17.0, -29.0, 9.0))
    grain = s.noise(1.32, 2.2, 0.58, offset=(87.0, -53.0, 24.0))
    mottling = s.noise(3.7, 2.8, 0.64,
                       offset=(-41.0, 8.0, 35.0))

    contact = s.band(y, 66.0, 136.0, 25.0)
    thumb = s.patch(x, y, -7.0, 79.0, 15.0, 31.0, mid, 0.88)
    thumb = s.mul(thumb, s.ramp(z, 39.0, 52.0))
    palm = s.mul(contact, s.ramp(z, 31.0, 54.0, 0.53, 1.0))
    fingers = s.mul(s.band(y, 57.0, 143.0, 13.0),
                    s.ramp(z, 30.0, 42.0, 1.0, 0.0),
                    s.ramp(broad, 0.28, 0.66))
    rub = s.maximum(s.mul(palm, 0.93), thumb, fingers)
    rub = s.mul(rub, s.mad(mid, 0.48, 0.72))

    forward = s.ramp(y, 29.0, 54.0, 1.0, 0.0)
    butt = s.ramp(y, 151.0, 183.0)
    end_wear = s.maximum(s.mul(forward, 0.87),
                         s.mul(butt, s.ramp(mid, 0.28, 0.62)))
    rope = s.mul(s.ramp(y, 155.0, 170.0),
                 s.ramp(s.absolute(x), 4.0, 12.0, 1.0, 0.0),
                 s.ramp(z, 42.0, 55.0))
    rub = s.maximum(rub, s.mul(rope, 0.93))

    dirt_field = s.add(s.mul(mid, 0.52), s.mul(broad, 0.48))
    grime = s.mul(s.ramp(dirt_field, 0.41, 0.64),
                  s.maximum(contact, s.mul(forward, 0.88),
                            s.mul(butt, 0.64)))
    grease = s.mul(s.ramp(mottling, 0.37, 0.67),
                   s.maximum(thumb, s.mul(fingers, 0.9)))

    blue = s.color((0.008, 0.022, 0.049, 1.0),
                   (0.025, 0.071, 0.137, 1.0),
                   s.ramp(broad, 0.27, 0.71))
    blue = s.color(blue, (0.011, 0.029, 0.058, 1.0),
                   s.mul(rub, 0.68))
    blue = s.color(blue, (0.042, 0.086, 0.138, 1.0),
                   s.mul(end_wear, 0.53))
    blue = s.color(blue, (0.037, 0.041, 0.036, 1.0),
                   s.mul(grime, 0.69))
    blue = s.color(blue, (0.015, 0.021, 0.022, 1.0),
                   s.mul(grease, 0.70))

    scuffs = s.maximum(
        s.scratch(x, y, 38.0, 58.0, -10.0, -4.0, 1.6, 1.18),
        s.scratch(x, y, 128.0, 151.0, 7.8, 3.8, -1.1, 1.06),
        s.scratch(x, y, 151.0, 179.0, -5.0, -10.0, 1.8, 1.14))
    scuffs = s.mul(scuffs, s.ramp(z, 42.0, 53.0),
                   s.mad(mid, 0.41, 0.59))

    tear = s.mul(s.ramp(y, 31.0, 42.0, 1.0, 0.0),
                 s.ramp(x, -11.0, -3.0, 1.0, 0.0),
                 s.ramp(z, 43.0, 55.0),
                 s.ramp(mottling, 0.31, 0.61))
    scuffs = s.maximum(scuffs, tear)
    blue = s.color(blue, (0.061, 0.094, 0.125, 1.0),
                   s.mul(scuffs, 0.63))

    salt = s.mul(s.ramp(mottling, 0.54, 0.72),
                 s.ramp(mid, 0.45, 0.66), end_wear)
    blue = s.color(blue, (0.33, 0.358, 0.345, 1.0),
                   s.mul(salt, 0.63))
    blue = s.tint(blue, s.mad(grain, 0.19, 0.905))

    rough = s.mad(mid, 0.165, 0.444)
    rough = s.mixf(rough, s.mad(grain, 0.078, 0.223), rub)
    rough = s.mixf(rough, 0.59, s.mul(scuffs, 0.76))
    rough = s.mixf(rough, 0.66, salt)
    rough = s.mixf(rough, 0.192, s.mul(grease, 0.68))

    film = s.mul(s.ramp(broad, 0.37, 0.64),
                 s.ramp(mid, 0.26, 0.56))
    rough = s.mixf(rough, 0.14, s.mul(film, 0.57))

    beads, bead_h = s.droplets(
        11.0, s.mul(s.ramp(mid, 0.30, 0.58),
                    s.inv(s.mul(rub, 0.45))),
        (63.0, -26.0, 17.0), 1.05, 2.35)
    rough = s.mixf(rough, 0.078, beads)
    blue = s.tint(blue, s.mad(beads, -0.16, 1.0))

    h = s.mul(s.sub(grain, 0.5), 0.082,
              s.inv(s.mul(rub, 0.75)))
    h = s.add(h, s.mul(s.sub(mottling, 0.5), 0.029))
    h = s.sub(h, s.mul(scuffs, 0.065))
    h = s.add(h, s.mul(salt, 0.037))
    normal = s.bump(h, 0.73)
    normal = s.bump(bead_h, 0.84, normal)

    material = s.finish(blue, 0.0, rough, normal)
    material.diffuse_color = (0.015, 0.045, 0.099, 1.0)
    return material


aluminium = make_aluminium()
rubber = make_rubber()


# -------------------------------------------------------------------------
# Indexed geometry
# -------------------------------------------------------------------------

verts = []
faces = []
materials = []

def vertex(x, y, z):
    verts.append((float(x), float(y), float(z)))
    return len(verts) - 1

def face(indices, mat=0):
    indices = tuple(indices)
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise RuntimeError("Degenerate construction face")
    faces.append(indices)
    materials.append(mat)

def quad(a, b, c, d, mat=0):
    face((a, b, c, d), mat)

def bridge(a, b, mat=0, closed=True, omit=()):
    count = len(a)
    if count != len(b):
        raise RuntimeError("Mismatched edge loops")
    for i in range(count if closed else count - 1):
        if i in omit:
            continue
        j = (i + 1) % count
        quad(a[i], a[j], b[j], b[i], mat)

def fan(loop, centre, mat=0):
    for i in range(len(loop)):
        face((loop[i], loop[(i + 1) % len(loop)], centre), mat)


# -------------------------------------------------------------------------
# U-shaped scoop casting
# -------------------------------------------------------------------------

# The first twelve points form the outside of the rolled-up casting.
# The remaining points return down the inside to the solid floor.
profile = [
    (22.00, 0.00),
    (16.65, 0.73),
    (11.80, 3.05),
    (8.30, 6.80),
    (6.40, 11.50),
    (5.45, 17.50),
    (4.90, 24.00),
    (3.80, 32.40),
    (2.65, 41.70),
    (1.45, 50.80),
    (0.32, 58.10),
    (0.94, 59.73),
    (2.35, 59.84),
    (3.59, 58.36),
    (4.68, 50.95),
    (5.94, 41.90),
    (7.08, 32.59),
    (8.17, 24.30),
    (8.96, 17.87),
    (9.77, 12.75),
    (11.56, 8.52),
    (14.48, 5.42),
    (18.02, 3.86),
    (22.00, 3.30),
]

stations = [
    -183.60, -182.90, -179.60, -170.50, -160.00,
    -149.00, -135.00, -121.00, -106.00, -92.00,
    -78.00, -64.00, -52.00
]
advance = [0.0, 0.86, 2.66, 4.83, 7.40, 10.35,
           14.15, 18.58, 23.24, 28.14, 33.06, 34.38]

lip_bottom = [0.37, 0.14, 0.0, 0.0]
lip_top = [1.27, 1.77, 2.64, 3.30]

def width_at(y):
    t = clamp((y + 183.60) / 131.60)
    return 85.0 - 3.70 * (t ** 1.65)

def side_point(sign, station_index, k):
    base_y = stations[station_index]
    d, raw_z = profile[k]
    edge_k = min(k, 23 - k)
    t = clamp((-52.0 - base_y) / 131.60)
    y = base_y + advance[edge_k] * (t ** 1.48)

    longitudinal = clamp((y + 184.0) / 132.0)
    wall_scale = 0.125 + 0.875 * (1.0 - (1.0 - longitudinal) ** 2.17)

    if station_index < 4:
        bottom = lip_bottom[station_index]
        thickness_scale = ((lip_top[station_index] - bottom) / 3.30)
    else:
        bottom = 0.0
        thickness_scale = 1.0

    if edge_k == 0:
        z = bottom if k == 0 else bottom + 3.30 * thickness_scale
    else:
        blend = clamp((4.6 - edge_k) / 4.6)
        zscale = wall_scale * (1.0 - blend) + thickness_scale * blend
        z = raw_z * zscale + bottom * blend

    x = width_at(base_y) - d

    # Broad working dents with smaller folded areas along the upper edge.
    high = smooth((raw_z - 6.0) / 39.0)
    edge = smooth((raw_z - 40.0) / 18.0)
    if sign < 0:
        dent = (-2.22 * bell(y, -107.0, 19.0) * bell(z, 33.0, 19.0)
                -1.18 * bell(y, -70.0, 10.0) * high
                -0.74 * bell(y, -146.0, 7.5) * edge
                +0.39 * bell(y, -126.0, 10.0) * high)
        rim_drop = (-1.45 * bell(y, -110.0, 10.8)
                    -0.83 * bell(y, -83.0, 5.6))
    else:
        dent = (-1.54 * bell(y, -137.0, 15.0) * bell(z, 23.0, 16.0)
                -2.13 * bell(y, -82.0, 12.0) * high
                +0.43 * bell(y, -101.0, 9.0) * high
                -0.56 * bell(y, -57.0, 9.0) * edge)
        rim_drop = (-1.64 * bell(y, -82.0, 7.2)
                    -0.54 * bell(y, -133.0, 11.0))

    fade_back = smooth((-52.0 - base_y) / 15.0)
    x += dent * fade_back
    z += rim_drop * edge * fade_back

    if edge_k >= 5:
        z += (0.16 * sin(y * 0.119 + sign * 0.7)
              + 0.11 * sin(y * 0.233 + 0.28)) * edge * fade_back

    return sign * x, y, z

left = []
right = []
for sign, output in ((-1, left), (1, right)):
    for i in range(len(stations)):
        output.append([vertex(*side_point(sign, i, k))
                       for k in range(24)])

arc_steps = 12

def arc_point(sign, theta, k):
    d, z = profile[k]
    x = 24.0 + (57.30 - d) * cos(theta)
    y = -52.0 + (70.0 - d) * sin(theta)

    transition = sin(theta * 2.0) ** 2
    high = smooth((z - 8.0) / 40.0)
    edge = smooth((z - 43.0) / 15.0)
    if sign < 0:
        damage = -1.29 * bell(theta, 0.78, 0.28) * high
        damage += 0.28 * bell(theta, 1.12, 0.17) * edge
        dz = -0.77 * bell(theta, 0.82, 0.15)
    else:
        damage = -0.96 * bell(theta, 0.52, 0.19) * high
        damage -= 0.75 * bell(theta, 1.03, 0.20) * edge
        dz = -1.02 * bell(theta, 1.05, 0.19)
    x += damage * cos(theta) * transition
    y += damage * sin(theta) * transition
    z += dz * edge * transition
    return sign * x, y, z

left_arc = []
right_arc = []
for sign, arr in ((-1, left_arc), (1, right_arc)):
    for i in range(1, arc_steps):
        theta = (PI * 0.5) * i / arc_steps
        arr.append([vertex(*arc_point(sign, theta, k))
                    for k in range(24)])

rear = []
for i in range(9):
    x = -24.0 + 6.0 * i
    row = []
    for k, (d, z) in enumerate(profile):
        row.append(vertex(x, 18.0 - d, z))
    rear.append(row)

perimeter = left + left_arc + rear + right_arc[::-1] + right[::-1]
rear_start = len(left) + len(left_arc)

for i in range(len(perimeter) - 1):
    for k in range(23):
        rear_col = i - rear_start

        # The handle root and the keel web grow from these two openings.
        shaft_opening = 0 <= rear_col < 8 and 6 <= k < 10
        web_opening = 3 <= rear_col < 5 and 2 <= k < 6
        if shaft_opening or web_opening:
            continue

        quad(perimeter[i][k], perimeter[i + 1][k],
             perimeter[i + 1][k + 1], perimeter[i][k + 1])

# The angled front ends of both side sheets have solid, worn edges.
for arr in (left, right):
    row = arr[0]
    for k in range(11):
        quad(row[k], row[k + 1], row[22 - k], row[23 - k])


# -------------------------------------------------------------------------
# Thin cutting edge, local nicks and the uninterrupted flat floor
# -------------------------------------------------------------------------

# Individually placed vertices describe actual silhouette damage.
# Each pair gives its transverse position and recession from the front.
edge_trace = [
    (-63.00, 1.40),
    (-59.80, 0.81),
    (-55.10, 0.58),
    (-51.70, 0.69),
    (-50.10, 1.41),
    (-48.80, 1.77),
    (-47.00, 0.89),
    (-42.20, 0.60),
    (-36.40, 0.46),
    (-32.80, 0.55),
    (-28.10, 0.28),
    (-22.60, 0.41),
    (-19.40, 0.75),
    (-17.60, 1.95),
    (-16.20, 2.25),
    (-14.70, 1.27),
    (-12.10, 0.83),
    (-7.60, 0.66),
    (-2.20, 0.38),
    (3.80, 0.13),
    (8.20, 0.00),
    (13.40, 0.21),
    (17.70, 0.46),
    (22.30, 0.33),
    (25.20, 0.68),
    (27.10, 1.24),
    (28.40, 1.37),
    (30.40, 0.62),
    (35.00, 0.44),
    (38.90, 0.61),
    (43.10, 0.89),
    (48.40, 0.98),
    (51.60, 1.14),
    (53.30, 1.88),
    (54.90, 1.47),
    (57.10, 1.10),
    (60.40, 1.02),
    (63.00, 1.40),
]

floor_rows = {0: [], 23: []}

for k in (0, 23):
    for j in range(4):
        row = [left[j][k]]
        halfwidth = width_at(stations[j]) - 22.0
        for xx, recession in edge_trace[1:-1]:
            x = xx * halfwidth / 63.0
            f = abs(xx) / 63.0
            local = 1.0 - f ** 5

            if j == 0:
                y = -185.0 + recession
            elif j == 1:
                y = -185.0 + recession + 0.70
            elif j == 2:
                y = -179.60 + (recession - 1.40) * 0.20
            else:
                y = -170.50

            bend = (0.18 * bell(xx, -17.0, 5.8)
                    + 0.13 * bell(xx, 29.0, 6.3)
                    - 0.08 * bell(xx, -40.0, 11.0)
                    + 0.035 * sin(xx * 0.31)) * local

            if k == 0:
                z = lip_bottom[j] + bend * (1.0, 0.52, 0.0, 0.0)[j]
            else:
                wear = (0.19 * bell(xx, -16.9, 2.3)
                        + 0.14 * bell(xx, 28.1, 2.0)
                        + 0.09 * bell(xx, -49.3, 2.3))
                z = lip_top[j] + bend * (0.90, 0.54, 0.12, 0.0)[j]
                z -= wear * (1.0, 0.50, 0.0, 0.0)[j]

            row.append(vertex(x, y, max(0.0, z)))
        row.append(right[j][k])
        floor_rows[k].append(row)

    for j in range(3):
        bridge(floor_rows[k][j], floor_rows[k][j + 1], closed=False)

bridge(floor_rows[0][0], floor_rows[23][0], closed=False)


# Transition from the dense damaged edge to the low-density planar floor.
def zipper(a, b, mat=0):
    i = 0
    j = 0
    while i < len(a) - 1 or j < len(b) - 1:
        if i == len(a) - 1:
            face((a[i], b[j + 1], b[j]), mat)
            j += 1
        elif j == len(b) - 1:
            face((a[i], a[i + 1], b[j]), mat)
            i += 1
        else:
            xa = verts[a[i + 1]][0]
            xb = verts[b[j + 1]][0]
            if abs(xa - xb) < 0.90:
                quad(a[i], a[i + 1], b[j + 1], b[j], mat)
                i += 1
                j += 1
            elif xa < xb:
                face((a[i], a[i + 1], b[j]), mat)
                i += 1
            else:
                face((a[i], b[j + 1], b[j]), mat)
                j += 1

for k in (0, 23):
    z = 0.0 if k == 0 else 3.30
    previous = floor_rows[k][-1]

    for j in range(4, len(stations)):
        y = stations[j]
        halfwidth = width_at(y) - 22.0
        row = [left[j][k]]
        for ratio in (-0.56, 0.0, 0.56):
            row.append(vertex(halfwidth * ratio, y, z))
        row.append(right[j][k])

        if j == 4:
            zipper(previous, row)
        else:
            bridge(previous, row, closed=False)

        floor_rows[k].append(row)
        previous = row

    rear_floor = (
        [left[-1][k]]
        + [r[k] for r in left_arc]
        + [r[k] for r in rear]
        + [r[k] for r in right_arc[::-1]]
        + [right[-1][k]]
        + previous[-2:0:-1]
    )
    centre = vertex(0.0, -36.5, z)
    fan(rear_floor, centre)


# -------------------------------------------------------------------------
# Cast handle socket and integral underside reinforcing web
# -------------------------------------------------------------------------

N = 24
ZC = 42.30

socket = [
    rear[8][8], rear[8][9],
    rear[8][10], rear[7][10], rear[6][10], rear[5][10],
    rear[4][10], rear[3][10], rear[2][10], rear[1][10],
    rear[0][10], rear[0][9], rear[0][8], rear[0][7],
    rear[0][6], rear[1][6], rear[2][6], rear[3][6],
    rear[4][6], rear[5][6], rear[6][6], rear[7][6],
    rear[8][6], rear[8][7],
]

angles = [2.0 * PI * i / N for i in range(N)]

# The forward rubber edge is stepped back over the cast web.
# A missing bite on the upper-left side exposes more of the shaft.
sleeve_edge = [
    25.20, 25.43, 25.12, 25.74, 25.54, 25.06,
    25.42, 26.05, 28.25, 33.73, 30.61, 26.48,
    25.85, 26.40, 27.07, 30.45, 37.30, 45.00,
    45.00, 45.00, 38.26, 30.18, 26.56, 25.43
]

root1 = []
root2 = []
root3 = []
root4 = []

for i, a in enumerate(angles):
    c, t = cos(a), sin(a)
    root1.append(vertex(19.20 * c,
                        19.15 + 1.15 * t,
                        ZC + 16.02 * t))
    root2.append(vertex(14.50 * c,
                        22.20 + 0.32 * t,
                        ZC + 14.25 * t))

    y3 = 23.63
    if i in (17, 18, 19):
        y3 = 34.00
    elif i in (16, 20):
        y3 = 29.00
    elif i in (15, 21):
        y3 = 25.20
    elif 7 <= i <= 11:
        y3 = min(24.05, sleeve_edge[i] - 0.95)

    root3.append(vertex(13.48 * c, y3, ZC + 13.48 * t))
    root4.append(vertex(13.40 * c, sleeve_edge[i],
                        ZC + 13.40 * t))

roots = [socket, root1, root2, root3, root4]
for j in range(4):
    bridge(roots[j], roots[j + 1], omit=(17, 18))

# The underside support tapers into the exposed shaft, closing both
# the handle opening and the small opening in the back of the bowl.
web0 = [
    rear[3][6], rear[3][5], rear[3][4], rear[3][3],
    rear[3][2], rear[4][2], rear[5][2], rear[5][3],
    rear[5][4], rear[5][5], rear[5][6]
]

web_profiles = [
    (
        (18.00, 21.12, 5.00),
        (16.90, 15.60, 5.06),
        (14.90, 10.49, 4.86),
        (12.10, 7.06, 4.20),
        (11.74, 6.45)
    ),
    (
        (22.20, 23.31, 4.18),
        (21.66, 17.72, 4.35),
        (19.95, 13.39, 4.12),
        (17.43, 10.61, 3.64),
        (17.06, 10.05)
    ),
    (
        (34.00, 25.91, 3.76),
        (33.00, 22.63, 3.82),
        (31.45, 19.93, 3.55),
        (29.06, 18.15, 3.03),
        (28.78, 17.69)
    ),
    (
        (44.81, 28.10, 3.45),
        (44.04, 27.15, 3.40),
        (42.92, 26.34, 3.18),
        (41.42, 25.76, 2.77),
        (41.13, 25.45)
    ),
]

web_loops = [web0]
for stage, data in enumerate(web_profiles, start=1):
    loop = [roots[stage][17]]
    for yy, zz, half in data[:4]:
        loop.append(vertex(-half, yy, zz))
    loop.append(vertex(0.0, data[4][0], data[4][1]))
    for yy, zz, half in reversed(data[:4]):
        loop.append(vertex(half, yy, zz))
    loop.append(roots[stage][19])
    web_loops.append(loop)

for j in range(4):
    bridge(web_loops[j], web_loops[j + 1], closed=False)

tip = web_loops[-1]
tip_middle = [root4[18]]
for level in range(1, 5):
    _, yy, zz = verts[tip[level]]
    tip_middle.append(vertex(0.0, yy + 0.16, zz - 0.10))
for i in range(4):
    quad(tip[i], tip[i + 1], tip_middle[i + 1], tip_middle[i])
    quad(tip_middle[i], tip_middle[i + 1], tip[9 - i], tip[10 - i])
face((tip[4], tip[5], tip_middle[4]))
face((tip_middle[4], tip[5], tip[6]))


# -------------------------------------------------------------------------
# Solid, irregularly abraded rubber sleeve
# -------------------------------------------------------------------------

def angular_distance(i, j):
    d = abs(i - j)
    return min(d, N - d)

def grip_radius(i, y):
    a = angles[i]
    hand = bell(y, 100.0, 42.0)
    thumb = bell(y, 78.0, 23.0) * bell(angular_distance(i, 8), 0, 2.8)
    palm = bell(y, 117.0, 31.0) * bell(angular_distance(i, 4), 0, 3.1)
    finger = bell(y, 92.0, 40.0) * bell(angular_distance(i, 18), 0, 3.0)
    return (17.00
            - 0.16 * hand
            - 0.34 * thumb
            - 0.23 * palm
            - 0.22 * finger
            + 0.042 * sin(a * 3.0 + 0.37) * hand)

def ring_variable(radii, ys):
    ring = []
    for i, a in enumerate(angles):
        r = radii[i] if isinstance(radii, (tuple, list)) else radii
        yy = ys[i] if isinstance(ys, (tuple, list)) else ys
        ring.append(vertex(r * cos(a), yy, ZC + r * sin(a)))
    return ring

def ordinary_grip_ring(y):
    return ring_variable([grip_radius(i, y) for i in range(N)], y)

grip = [root4]

edge_damage = [
    0.08, 0.03, 0.06, 0.20, 0.12, 0.05,
    0.10, 0.32, 0.87, 1.58, 0.66, 0.22,
    0.08, 0.13, 0.16, 0.15, 0.17, 0.11,
    0.07, 0.11, 0.19, 0.15, 0.16, 0.09
]

for step in range(4):
    radii = []
    ys = []
    for i in range(N):
        damage = edge_damage[i]
        if step == 0:
            r = 13.88 - 0.07 * damage
            y = sleeve_edge[i] + 0.12
        elif step == 1:
            r = 15.72 - 0.63 * damage
            y = sleeve_edge[i] + 0.42 + 0.12 * damage
        elif step == 2:
            r = 16.74 - 0.42 * damage
            y = sleeve_edge[i] + 1.41 + 0.23 * damage
        else:
            r = grip_radius(i, sleeve_edge[i] + 3.71) - 0.11 * damage
            y = sleeve_edge[i] + 3.71 + 0.12 * damage
        radii.append(r)
        ys.append(y)
    grip.append(ring_variable(radii, ys))

for y in (54.0, 70.5, 87.0, 105.0, 124.0, 143.0):
    grip.append(ordinary_grip_ring(y))

# Five rings define the rectangular boundary of the drilled-eye region.
eye_first = len(grip)
for y in (158.0, 163.0, 168.0, 173.0, 178.0):
    grip.append(ordinary_grip_ring(y))
eye_last = len(grip) - 1

for y, radius in (
    (180.66, 16.88),
    (182.71, 16.34),
    (184.17, 15.18),
    (184.89, 13.87),
    (185.00, 12.60)
):
    grip.append(ring_variable(radius, y))

for j in range(len(grip) - 1):
    omission = ()
    if eye_first <= j < eye_last:
        omission = (4, 5, 6, 7, 16, 17, 18, 19)
    bridge(grip[j], grip[j + 1], mat=1, omit=omission)

butt_centre = vertex(0.0, 185.00, ZC)
fan(grip[-1], butt_centre, mat=1)


# -------------------------------------------------------------------------
# True through-hole with softly worn lips and visible cast bore
# -------------------------------------------------------------------------

def eye_patch(top):
    # The boundary is traversed in XY order on both sides of the grip.
    if top:
        xindices = [8, 7, 6, 5, 4]
    else:
        xindices = [16, 17, 18, 19, 20]

    def point(col, row):
        return grip[eye_first + row][xindices[col]]

    return [
        point(4, 2), point(4, 3), point(4, 4), point(3, 4),
        point(2, 4), point(1, 4), point(0, 4), point(0, 3),
        point(0, 2), point(0, 1), point(0, 0), point(1, 0),
        point(2, 0), point(3, 0), point(4, 0), point(4, 1)
    ]

def eye_ring(top, rx, ry, depth, wear=0.0):
    ring = []
    sign = 1.0 if top else -1.0
    for i in range(16):
        a = 2.0 * PI * i / 16.0
        c, t = cos(a), sin(a)
        abrasion = wear * (0.65 * max(0.0, t) ** 3
                           + 0.24 * max(0.0, -c) ** 2)
        x = (rx + abrasion * 0.40) * c
        y = 168.0 + (ry + abrasion) * t
        surface_z = sqrt(max(0.0, 16.99 ** 2 - x * x))
        z = ZC + sign * (surface_z - depth)
        ring.append(vertex(x, y, z))
    return ring

eye_inner = []
for top in (True, False):
    boundary = eye_patch(top)
    shoulder = eye_ring(top, 7.17, 7.96, 0.08, 0.47)
    bevel = eye_ring(top, 6.24, 7.01, 0.51, 0.37)
    lip = eye_ring(top, 5.77, 6.42, 1.34, 0.22)
    exposed = eye_ring(top, 5.48, 6.12, 3.91, 0.12)

    bridge(boundary, shoulder, mat=1)
    bridge(shoulder, bevel, mat=1)
    bridge(bevel, lip, mat=1)
    bridge(lip, exposed, mat=1)
    eye_inner.append(exposed)

bridge(eye_inner[0], eye_inner[1], mat=0)


# -------------------------------------------------------------------------
# Build one manifold mesh, orient consistently and enforce the triangle cap
# -------------------------------------------------------------------------

# Remove construction vertices inside the socket and eye openings.
used = sorted({idx for polygon in faces for idx in polygon})
remap = {old: new for new, old in enumerate(used)}

mesh = bpy.data.meshes.new("IceScoop")
mesh.from_pydata(
    [(verts[i][0] * 0.001,
      verts[i][1] * 0.001,
      verts[i][2] * 0.001) for i in used],
    [],
    [tuple(remap[i] for i in polygon) for polygon in faces]
)
mesh.materials.append(aluminium)
mesh.materials.append(rubber)

for polygon, material_index in zip(mesh.polygons, materials):
    polygon.material_index = material_index

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bad_edges = [e for e in bm.edges if len(e.link_faces) != 2]
if bad_edges:
    bm.free()
    raise RuntimeError("IceScoop construction produced a non-manifold edge")

# Triangulation makes the normals and final game triangle count explicit.
bmesh.ops.triangulate(
    bm,
    faces=list(bm.faces),
    quad_method='BEAUTY',
    ngon_method='BEAUTY'
)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if bm.calc_volume(signed=True) < 0.0:
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.normal_update()

for f in bm.faces:
    f.smooth = True

# Hold the thin blade, the rubber interface and the flat butt cleanly.
# The rounded transitions retain interpolated vertex normals.
for e in bm.edges:
    e.smooth = True
    if len(e.link_faces) == 2:
        f0, f1 = e.link_faces
        if f0.material_index != f1.material_index:
            e.smooth = False
        elif e.calc_face_angle(0.0) > math.radians(54.0):
            e.smooth = False

triangle_count = len(bm.faces)
if triangle_count > 5000:
    bm.free()
    raise RuntimeError("IceScoop exceeded the 5000 triangle budget")

if any(not e.is_manifold for e in bm.edges):
    bm.free()
    raise RuntimeError("IceScoop failed final manifold validation")

if any(f.calc_area() < 1.0e-13 for f in bm.faces):
    bm.free()
    raise RuntimeError("IceScoop contains a zero-area triangle")

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("IceScoop", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
