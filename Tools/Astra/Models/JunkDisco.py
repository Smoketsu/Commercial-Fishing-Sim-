import bpy
import bmesh
import math
import random
from mathutils import Matrix, Vector

# Written by hand. Shape first, then materials: each material collects the worn edges, knocks,
# rust runs and scale corners of the parts that use it, so wear sits where things really touch.


# ---------------------------------------------------------------- shader arithmetic

class Value:
    """One number or colour flowing through a node tree, with ordinary arithmetic."""

    def __init__(self, tree, socket):
        self.t, self.s = tree, socket

    def op(self, kind, *others):
        node = self.t.nodes.new("ShaderNodeMath")
        node.operation = kind
        for slot, item in zip(node.inputs, (self,) + others):
            put(self.t, slot, item)
        return Value(self.t, node.outputs[0])

    def __add__(self, o): return self.op("ADD", o)
    def __sub__(self, o): return self.op("SUBTRACT", o)
    def __mul__(self, o): return self.op("MULTIPLY", o)
    def __rsub__(self, o): return (self * -1.0) + o
    __radd__, __rmul__ = __add__, __mul__

    def high(self, o): return self.op("MAXIMUM", o)
    def low(self, o): return self.op("MINIMUM", o)

    def smooth(self, a, b):
        """0 below a, 1 above b, soft between. Pass a > b to turn it round."""
        node = self.t.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        put(self.t, node.inputs[0], self)
        node.inputs[1].default_value, node.inputs[2].default_value = min(a, b), max(a, b)
        node.inputs[3].default_value, node.inputs[4].default_value = (0, 1) if a < b else (1, 0)
        return Value(self.t, node.outputs[0])


def put(tree, slot, item):
    if isinstance(item, Value):
        tree.links.new(item.s, slot)
    elif isinstance(item, (tuple, list)) and len(item) == 3 and slot.type == "RGBA":
        slot.default_value = (*item, 1)
    else:
        slot.default_value = item


class Paint:
    """A material being written. seed shifts all its patterns."""

    def __init__(self, material, seed):
        material.use_nodes = True
        self.t = material.node_tree
        self.shader = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.seed = seed
        self.here = Value(self.t, self.node("ShaderNodeNewGeometry").outputs["Position"])
        split = self.node("ShaderNodeSeparateXYZ")
        put(self.t, split.inputs[0], self.here)
        self.x, self.y, self.z = (Value(self.t, o) for o in split.outputs)
        face = self.node("ShaderNodeSeparateXYZ")
        put(self.t, face.inputs[0], Value(self.t, self.here.s.node.outputs["Normal"]))
        self.up = Value(self.t, face.outputs[2])

    def node(self, kind):
        return self.t.nodes.new(kind)

    def vec(self, kind, a, b=None, scale=None, out=0):
        node = self.node("ShaderNodeVectorMath")
        node.operation = kind
        put(self.t, node.inputs[0], a)
        if b is not None:
            put(self.t, node.inputs[1], b)
        if scale is not None:
            put(self.t, node.inputs["Scale"], scale)
        return Value(self.t, node.outputs[out])

    def noise(self, size, detail=3.0, rough=.55, stretch=(1, 1, 1), bend=0.0, colour=False):
        """Cloudy pattern, about 0.3 to 0.7. size: metres per feature."""
        self.seed += 7.13
        place = self.vec("ADD", self.vec("MULTIPLY", self.here, stretch), (self.seed, self.seed * .37, -self.seed))
        node = self.node("ShaderNodeTexNoise")
        put(self.t, node.inputs["Vector"], place)
        for key, value in (("Scale", 1 / size), ("Detail", detail), ("Roughness", rough), ("Distortion", bend)):
            node.inputs[key].default_value = value
        return Value(self.t, node.outputs["Color" if colour else 0])

    def mix(self, amount, a, b):
        node = self.node("ShaderNodeMix")
        node.data_type = "RGBA"
        put(self.t, node.inputs[0], amount)
        put(self.t, node.inputs[6], a)
        put(self.t, node.inputs[7], b)
        return Value(self.t, node.outputs[2])

    def corners(self, reach, samples=24):
        """1 in open places, toward 0 in tight corners."""
        node = self.node("ShaderNodeAmbientOcclusion")
        node.samples = samples
        node.inputs["Distance"].default_value = reach
        return Value(self.t, node.outputs["AO"])

    def lines(self, marks, wobble):
        """Strongest of many soft lines. marks: (start, end, half width, strength)."""
        total = None
        for a, b, width, strength in marks:
            a, b = Vector(a), Vector(b)
            along = b - a
            off = self.vec("SUBTRACT", wobble, tuple(a))
            t = self.vec("DOT_PRODUCT", off, tuple(along / max(along.length_squared, 1e-9)), out=1)
            t = t.high(0.0).low(1.0)
            away = self.vec("DISTANCE", off, self.vec("SCALE", tuple(along), scale=t), out=1)
            mark = away.smooth(width, width * .08) * strength
            total = mark if total is None else total.high(mark)
        return total if total is not None else self.x * 0.0

    def finish(self, colour, metallic, roughness, height):
        put(self.t, self.shader.inputs["Base Color"], colour)
        put(self.t, self.shader.inputs["Metallic"], metallic.high(0.0).low(1.0))
        put(self.t, self.shader.inputs["Roughness"], roughness.high(.08).low(.97))
        bump = self.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 1
        bump.inputs["Distance"].default_value = 1
        put(self.t, bump.inputs["Height"], height)
        self.t.links.new(bump.outputs[0], self.shader.inputs["Normal"])


class Coat:
    """A material and everything that has happened to it."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.edges, self.knocks, self.runs, self.scales, self.marks = [], [], [], [], []

    def edge(self, a, b, width=.012, strength=.24): self.edges.append((a, b, width, strength))
    def knock(self, at, radius, strength=.2): self.knocks.append((at, at, radius, strength))
    def run(self, at, length, width=.008, strength=.7): self.runs.append((at, length, width, strength))
    def mark(self, a, b, width): self.marks.append((a, b, width, 1.0))
    def scale(self, at, radius): self.scales.append((at, at, radius, 1.0))


def weathered(p, c, colour, metallic, rough, height, wobble, wet=1.0):
    """Add what lands on every surface: rust runs, dirt in corners, dried salt and fish scales."""
    drip = p.noise(.011, 2, .5, (1, 1, .05))
    for (x, y, z), length, width, strength in c.runs:
        side = p.vec("DISTANCE", p.vec("MULTIPLY", wobble, (1, 1, 0)), (x, y, 0), out=1)
        down = (p.z * -1.0 + z) * (1 / length)
        thin = side + down * width * .35
        m = thin.smooth(width, width * .15) * down.smooth(-.03, .03) * down.smooth(1.0, .15)
        m = m * (drip.smooth(.36, .58) * .75 + .25) * strength
        colour = p.mix(m, colour, p.mix(drip.smooth(.4, .6), (.105, .036, .012), (.21, .083, .028)))
        rough, metallic = rough + m * .25, metallic * (1.0 - m)
    open_ = p.corners(.05)
    patch, grain = p.noise(.05, 4, .62), p.noise(.006, 3, .65)
    dirt = open_.smooth(.86, .38) * (patch * .6 + grain * .4).smooth(.36, .56)
    colour = p.mix(dirt * .72, colour, (.022, .021, .014))
    rough = rough + dirt * .22
    metallic = metallic * (1.0 - dirt * .8)
    salt = (patch * .45 + p.noise(.018, 5, .7) * .55).smooth(.53, .63) * grain.smooth(.40, .62)
    salt = salt * (1.0 - dirt) * (p.up.smooth(-.2, .8) * .5 + .5)
    colour = p.mix(salt * .30, colour, (.46, .49, .47))
    rough, metallic = rough + salt * .2, metallic * (1.0 - salt * .4)
    pool = p.noise(.13, 3, .5).smooth(.50, .60) * (1.0 - salt)
    rough = rough - pool * .17 * wet
    colour = p.mix(pool * .22 * wet, colour, (.012, .017, .015))
    if c.scales:
        cell = p.node("ShaderNodeTexVoronoi")
        put(p.t, cell.inputs["Vector"], p.vec("ADD", p.here, p.vec("SCALE", p.noise(.02, 1, colour=True), scale=.004)))
        cell.inputs["Scale"].default_value = 1 / .0105
        luck = p.node("ShaderNodeSeparateColor")
        put(p.t, luck.inputs[0], Value(p.t, cell.outputs["Color"]))
        area = p.lines(c.scales, wobble)
        away = Value(p.t, cell.outputs["Distance"])
        one = away.smooth(.43, .37) * (Value(p.t, luck.outputs[0]) + area * .42).smooth(1.12, 1.14)
        shine = Value(p.t, luck.outputs[1])
        colour = p.mix(one * .8, colour, p.mix(shine, (.17, .19, .18), (.36, .39, .38)))
        rough = rough * (1.0 - one) + one * (shine * .2 + .2)
        height = height + one * .00025 - one * away * .0004
    p.finish(colour, metallic, rough, height)


def oxide(p, fine):
    blot = p.noise(.016, 3, .6)
    dull = p.mix(blot.smooth(.40, .60), (.030, .014, .009), (.088, .034, .015))
    return p.mix(fine.smooth(.52, .68) * .55, dull, (.150, .058, .022))


def zinc(c, seed, light=(.40, .42, .42), dark=(.17, .18, .18), rust=1.0, gloss=0.0, wet=1.0):
    """Galvanised or bare steel. Edges are polished by use, knocks rust."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.018)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.15, 2), p.noise(.028, 4, .62), p.noise(.007, 4, .68)
    polish = (p.lines(c.edges, wobble) * 3.0 + (mid - .5) * 1.4).smooth(.15, .75)
    hair = p.noise(.0035, 2, .55, (1, .07, .5)).high(p.noise(.0035, 2, .55, (.07, 1, .5)))
    colour = p.mix((broad * .45 + mid * .25 + fine * .30).smooth(.33, .67), dark, light)
    colour = p.mix(hair.smooth(.60, .72) * .35, colour, tuple(v * 1.25 for v in light))
    bloom = (mid * .4 + fine * .35 + broad * .25).smooth(.53, .63) * (1.0 - polish)
    colour = p.mix(bloom * .26, colour, (.47, .49, .48))
    colour = p.mix(polish * .5, colour, tuple(min(1, v * 1.35) for v in light))
    red = (p.lines(c.knocks, wobble) + (mid - .5) * .6 + (fine - .5) * .5 + (broad - .5) * .5 - polish * .1)
    red = red.smooth(.19 / max(rust, .01), .26 / max(rust, .01))
    colour = p.mix(red, colour, oxide(p, fine))
    rough = .50 - gloss + bloom * .2 - polish * .20 + (fine - .5) * .22 + hair.smooth(.60, .72) * .06 + red * .32
    height = red * fine * .0006 + mid * .0006 + fine * .00012
    metallic = (1.0 - red) * (1.0 - bloom * .35) * .95
    if c.marks:                                              # a brushed-on paint mark, half worn away
        brush = p.lines(c.marks, wobble).smooth(.03, .10) * (mid * .5 + fine * .5).smooth(.40, .47)
        colour = p.mix(brush, colour, p.mix(broad.smooth(.4, .6), (.62, .33, .022), (.44, .23, .022)))
        metallic, rough, height = metallic * (1.0 - brush), rough + brush * .1, height + brush * .00025
    weathered(p, c, colour, metallic, rough, height, wobble, wet)


# ---------------------------------------------------------------- shapes

rnd = random.Random(1)


def keep(mesh, name, coat, bevel=0.0, steps=2, angle=35, cut=(), soft=True):
    """Put a mesh in the scene with rounded edges and clean shading. cut: objects to subtract."""
    body = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(body)
    mesh.materials.append(coat.m)
    for tool in cut:
        tool.hide_render = True
        m = body.modifiers.new("cut", "BOOLEAN")
        m.operation, m.object, m.solver = "DIFFERENCE", tool, "EXACT"
    if bevel:
        m = body.modifiers.new("round", "BEVEL")
        m.width, m.segments, m.limit_method, m.angle_limit = bevel, steps, "ANGLE", math.radians(angle)
        m.use_clamp_overlap = True
    if soft:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        if not bevel:
            mesh.set_sharp_from_angle(angle=math.radians(angle))
        m = body.modifiers.new("flat", "WEIGHTED_NORMAL")
        m.keep_sharp = True
    return body


def build(points, faces, name, coat, **how):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(q) for q in points], [], faces)
    b = bmesh.new()
    b.from_mesh(mesh)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(mesh)
    b.free()
    return keep(mesh, name, coat, **how)


def prism(outline, a, b, axis="Z", name="plate", coat=None, wear=0.0, width=.011, at=None, **how):
    """Extrude a 2D outline from a to b along axis. Z: (x, y). Y: (x, z). X: (y, z)."""
    put3 = {"Z": lambda u, v, w: Vector((u, v, w)), "Y": lambda u, v, w: Vector((u, w, v)),
            "X": lambda u, v, w: Vector((w, u, v))}[axis]
    at = at or Matrix()
    n = len(outline)
    pts = [at @ put3(u, v, w) for w in (a, b) for u, v in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    if wear:
        for i in range(n):
            j = (i + 1) % n
            for s, e in ((i, j), (i + n, j + n), (i, i + n)):
                if (pts[s] - pts[e]).length > .035:
                    coat.edge(pts[s], pts[e], width * rnd.uniform(.6, 1.5), wear * rnd.choice((.45, .7, .9, 1.1, 1.25)))
    return build(pts, faces, name, coat, **how)


def box(size, centre, name, coat, turn=None, **how):
    x, y, z = (v / 2 for v in size)
    at = Matrix.Translation(centre) @ (turn or Matrix())
    return prism([(-x, -y), (x, -y), (x, y), (-x, y)], -z, z, "Z", name, coat, at=at, **how)


def rounded(w, d, r, steps=4, cx=0.0, cy=0.0):
    """Outline of a rectangle w by d with corner radius r."""
    out = []
    for sx, sy, start in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(steps + 1):
            t = math.radians(start + 90 * i / steps)
            out.append((cx + sx * (w / 2 - r) + r * math.cos(t), cy + sy * (d / 2 - r) + r * math.sin(t)))
    return out


def disc(r, steps, cx=0.0, cy=0.0, turn=0.0):
    return [(cx + r * math.cos(turn + math.tau * i / steps), cy + r * math.sin(turn + math.tau * i / steps))
            for i in range(steps)]


def tube(path, radius, name, coat, sides=8, closed=False, lump=0.0, squash=1.0, rope=False):
    """Round bar or hose along path. lump: how uneven its thickness is, 0 to 1 (weld beads)."""
    path = [Vector(q) for q in path]
    n = len(path)
    pts, faces, across, marks, gone = [], [], None, [], 0.0
    for i, q in enumerate(path):
        a = path[(i - 1) % n] if closed or i else q
        b = path[(i + 1) % n] if closed or i < n - 1 else q
        way = (b - a).normalized()
        if across is None:
            across = way.orthogonal().normalized()
        across = (across - way * across.dot(way)).normalized()
        other = way.cross(across)
        r = radius * (1 + rnd.uniform(-lump, lump))
        gone += (q - path[i - 1]).length if i else 0
        for k in range(sides):
            t = math.tau * k / sides
            pts.append(q + across * math.cos(t) * r + other * math.sin(t) * r * squash)
            marks.append((gone, math.cos(t), math.sin(t)))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        twist = 0
        if closed and j == 0:                                # meet the first ring where it is nearest
            twist = min(range(sides), key=lambda s: (pts[i * sides] - pts[s]).length)
        for k in range(sides):
            faces.append((i * sides + k, i * sides + (k + 1) % sides, j * sides + (k + 1 + twist) % sides,
                          j * sides + (k + twist) % sides))
    if not closed:
        faces += [tuple(range(sides))[::-1], tuple(range((n - 1) * sides, n * sides))]
    body = build(pts, faces, name, coat, angle=75)
    if rope:
        info = body.data.attributes.new("rope", "FLOAT_VECTOR", "POINT")
        info.data.foreach_set("vector", [q for m in marks for q in m])
    return body


# ---------------------------------------------------------------- shapes through rings

def loft(rings, name, coat, first=True, last=True, angle=50, skin=()):
    """Closed skin through rings of points. skin: (from ring, coat) for a second material further along."""
    n, m = len(rings[0]), len(rings)
    pts = [q for r in rings for q in r]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n)]
    faces += [tuple(range(n))[::-1]] * first + [tuple(range((m - 1) * n, m * n))] * last
    body = build(pts, faces, name, coat, angle=angle)
    if skin:
        row, other = skin
        body.data.materials.append(other.m)
        body.data.polygons.foreach_set("material_index", [int(i >= row * n and i != (m - 1) * n) for i in range(len(body.data.polygons))])
    return body


def joined(before, name, pivot):
    """Join everything made since before into one moving part that turns about pivot."""
    new = [o for o in bpy.context.scene.objects if o not in before and not o.hide_render]
    bpy.ops.object.select_all(action="DESELECT")
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    one = bpy.context.view_layer.objects.active
    one.name = "Move_" + name
    pivot = Vector(pivot)
    one.data.transform(Matrix.Translation(-pivot) @ one.matrix_world)
    one.matrix_world = Matrix.Translation(pivot)
    bpy.ops.object.select_all(action="DESELECT")
    return one


# ---------------------------------------------------------------- helpers for the odd finds

def begin(c, seed, size=1.0):
    """Paint with the usual clouds: paint, wobbling place, broad, mid, fine, dust."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03 * size, 3, .6, colour=True), (.5, .5, .5)), scale=.016 * size)
    return p, p.vec("ADD", p.here, warp), p.noise(.17 * size, 2), p.noise(.036 * size, 4, .62), p.noise(.008, 4, .68), p.noise(.0032, 2, .6)


def bent(points, steps=4):
    """More points along a soft curve through the given ones (any number of values each)."""
    out = []
    for i in range(len(points) - 1):
        a, b, c, d = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, len(points) - 1)]
        for k in range(steps):
            t = k / steps
            out.append(tuple(.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - s) * t * t + (3 * q - o - 3 * r + s) * t ** 3) for o, q, r, s in zip(a, b, c, d)))
    return out + [tuple(points[-1])]


def join(p, x, y, z=0.0):
    node = p.node("ShaderNodeCombineXYZ")
    for slot, item in zip(node.inputs, (x, y, z)):
        put(p.t, slot, item)
    return Value(p.t, node.outputs[0])


def chance(a, b, k=0.0):
    """One random number, 0 to 1, for each pair of whole numbers."""
    return ((a * 12.9898 + b * 78.233 + k).op("SINE") * 4375.85).op("FRACT")


def shingles(p, along, across):
    """Moulded feathers in overlapping rows. along, across in feathers. Returns height, shadow under the tips, own tone."""
    row = along.op("FLOOR")
    v = along - row

    def tip(line):
        shift = across + (line * .5).op("FRACT")
        column = shift.op("FLOOR")
        u = shift - column - .5
        own = chance(line, column)
        return u * u * -1.7 + .66 + (own - .5) * .12, own
    reach, tone = tip(row - 1.0)
    own_reach, own_tone = tip(row)
    gap = reach - v
    covered = gap.smooth(-.05, .05)
    left = gap * covered + (own_reach + 1.0 - v) * (1.0 - covered)
    shadow = (1.0 - covered) * gap.smooth(-.34, 0.0)
    return 1.0 - left * .6 - shadow * .3, shadow, tone * covered + own_tone * (1.0 - covered)


def enamel(c, seed, light, dark, chips=.0):
    """Old paint on steel, chipped to rust."""
    p, wobble, broad, mid, fine, dust = begin(c, seed)
    colour = p.mix((mid * .5 + broad * .5).smooth(.36, .64), dark, light)
    hurt = p.lines(c.edges, wobble) + (mid - .5) * .8 + (fine - .5) * .6 + (broad - .5) * .4 + chips
    bare = hurt.smooth(.24, .26)
    colour = p.mix(hurt.smooth(.14, .24) * .4, colour, tuple(v * 2.2 + .03 for v in light))
    colour = p.mix(bare, colour, oxide(p, fine))
    weathered(p, c, colour, p.x * 0.0, .46 + bare * .4 + (fine - .5) * .2, fine * .0002 - bare * .0004 + bare * fine * .0006, wobble, .6)


# ---------------------------------------------------------------- the mirror ball

R, C, STEP = .300, .420, .0262
GLASS, BLACK = Coat("Mirror"), Coat("Stand")
rows, around = 28, 52
rings = [[(R * math.sin(math.pi * k / rows) * math.cos(math.tau * i / around), R * math.sin(math.pi * k / rows) * math.sin(math.tau * i / around), C - R * math.cos(math.pi * k / rows)) for i in range(around)] for k in range(1, rows)]
loft(rings, "Ball", GLASS, angle=180)
# short round stand: foot, post, cup that carries the ball
stand = [(.150, .0), (.158, .004), (.158, .013), (.150, .019), (.100, .028), (.050, .040), (.030, .054), (.026, .080), (.030, .096), (.060, .108), (.098, .122), (.118, .136), (.121, .142), (.116, .146), (.100, .139)]
loft([[(r * math.cos(math.tau * i / 36), r * math.sin(math.tau * i / 36), z) for i in range(36)] for r, z in stand], "Stand", BLACK, angle=40)
for i in range(3):
    a = math.tau * i / 3 + .5
    tube([(.128 * math.cos(a), .128 * math.sin(a), .017), (.128 * math.cos(a), .128 * math.sin(a), .0275)], .0085, "Screw", BLACK, sides=6)
for i in range(9):
    a, b = math.tau * i / 9, math.tau * (i + .7) / 9
    for r, z in ((.158, .010), (.120, .142)):
        BLACK.edge((r * math.cos(a), r * math.sin(a), z), (r * math.cos(b), r * math.sin(b), z), .012, (.10, .24, .16)[i % 3])
enamel(BLACK, 8.0, (.030, .030, .032), (.013, .013, .015))

p, wobble, broad, mid, fine, dust = begin(GLASS, 3.0)
unit = p.vec("NORMALIZE", p.vec("SUBTRACT", p.here, (0, 0, C)))
node = p.node("ShaderNodeSeparateXYZ")
put(p.t, node.inputs[0], unit)
x, y, z = (Value(p.t, o) for o in node.outputs)
lat = z.high(-.99999).low(.99999).op("ARCSINE") * (R / STEP) + 60.0
row = lat.op("FLOOR")
v = (lat - row - .5) * STEP                                  # metres from the middle of the tile
middle = (row - 59.5) * (STEP / R)
count = (middle.op("COSINE") * (math.tau * R / STEP)).op("ROUND").high(3.0)
turn = (y.op("ARCTAN2", x) * (1 / math.tau) + .5 + chance(row, row * 0.0, 2.1)).op("FRACT") * count
col = turn.op("FLOOR")
wide = (middle.op("COSINE") * (math.tau * R)).op("DIVIDE", count)
u = (turn - col - .5) * wide
one, two, three, four = (chance(row, col, k) for k in (0.0, 3.7, 9.2, 14.9))
gap = (u.op("ABSOLUTE") - wide * .5) * -1.0
gap = gap.low(v.op("ABSOLUTE") * -1.0 + STEP / 2)
glass = gap.smooth(.0009, .0026)                             # 1 on the mirror, 0 in the joint
# whole patches have dropped off, and single ones here and there
turned = ((col + .5).op("DIVIDE", count) - chance(row, row * 0.0, 2.1) - .5) * math.tau
flat_r = middle.op("COSINE") * R
where = join(p, turned.op("COSINE") * flat_r, turned.op("SINE") * flat_r, middle.op("SINE") * R + C)      # middle of this tile
bald = (one + p.lines([((.20, -.20, .52), (.20, -.20, .52), .085, .75), ((-.26, -.10, .30), (-.24, -.14, .34), .07, .75), ((.05, .27, .56), (.05, .27, .56), .09, .75), ((-.10, .20, .22), (-.10, .20, .22), .08, .75)], where)).smooth(.952, .956)
broken = two.smooth(.875, .88) * (1.0 - bald)
bend = p.noise(.030, 2, .5, colour=True)
cell = p.node("ShaderNodeTexVoronoi")
cell.feature = "DISTANCE_TO_EDGE"
cell.inputs["Scale"].default_value = 1 / .021
put(p.t, cell.inputs["Vector"], p.vec("ADD", p.here, p.vec("SCALE", bend, scale=.012)))
crack = Value(p.t, cell.outputs["Distance"]).smooth(.075, .030) * broken
mirror = p.mix(three, (.660, .690, .710), (.860, .870, .860))
mirror = p.mix(four.smooth(.80, 1.0) * .45, mirror, (.62, .54, .40))      # some have yellowed
spoilt = ((mid - .5) * 1.0 + (fine - .5) * .6 + gap.smooth(.007, .001) * .16 + (three - .5) * .10).smooth(.16, .24)      # silver eaten away from the edge
mirror = p.mix(spoilt * .75, mirror, (.095, .080, .060))
haze = ((broad - .5) * 1.1 + (mid - .5) * .9 + (three - .5) * .22 + p.up * .06).smooth(.02, .26)
mirror = p.mix(haze * .34, mirror, (.62, .64, .62))
glue = p.mix((fine * .5 + mid * .5).smooth(.40, .60), (.062, .052, .040), (.190, .168, .130))
glue = p.mix(dust.smooth(.60, .66) * .5, glue, (.33, .31, .26))
grout = p.mix(fine.smooth(.4, .6), (.030, .028, .025), (.085, .078, .066))
colour = p.mix(glass, grout, mirror)
colour = p.mix(crack * glass * .85, colour, (.045, .043, .042))
colour = p.mix(bald, colour, glue)
shine = glass * (1.0 - bald)
rough = .74 - shine * (.64 - haze * .26 - spoilt * .34 - crack * .2) + (fine - .5) * .10
metal = shine * (1.0 - spoilt * .7) * (1.0 - crack * .7) * (1.0 - haze * .12)
# every tile is flat and sits a little askew, so the light jumps from one to the next
flat = (u * u + v * v) * (-.5 / R)
tilt = u * ((three - .5) * .11) + v * ((four - .5) * .11)
shard = p.noise(.016, 0, .5) * .0004
height = shine * (.0006 + flat + tilt) + broken * shard * glass - crack * .0004 + bald * (mid * .0012 + fine * .0005)
weathered(p, Coat("Plain"), colour, metal, rough, height, wobble, .2)
