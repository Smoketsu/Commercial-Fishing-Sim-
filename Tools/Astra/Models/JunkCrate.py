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



# ---------------------------------------------------------------- wood, rope and shells

def pine(c, seed, grain, dry=1.0):
    """Sea-soaked pine. grain: 0, 1 or 2 for boards along X, Y or Z. Every board carries its own shift of the pattern."""
    p = Paint(c.m, seed)
    seat = p.node("ShaderNodeAttribute")
    seat.attribute_name = "seat"
    part = p.node("ShaderNodeSeparateXYZ")
    put(p.t, part.inputs[0], Value(p.t, seat.outputs["Vector"]))
    luck, centre, tone = (Value(p.t, o) for o in part.outputs)
    real = p.here
    p.here = p.vec("ADD", real, p.vec("SCALE", (3.1, 5.3, 7.9), scale=luck))
    place = (p.x, p.y, p.z)
    along = lambda k: tuple(k if i == grain else 1 for i in range(3))
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.016)
    wobble = p.vec("ADD", real, warp)
    broad, mid, fine = p.noise(.20, 2), p.noise(.04, 4, .6), p.noise(.007, 3, .65)
    fibre, band = p.noise(.0040, 3, .6, along(.025)), p.noise(.016, 4, .62, along(.05))
    end = p.node("ShaderNodeAttribute")
    end.attribute_name = "end"
    end = Value(p.t, end.outputs["Fac"])
    checks = (p.noise(.012, 1, .3, along(.010)) - .5).op("ABSOLUTE").smooth(.024, .008) * p.noise(.07, 2, .5, along(.15)).smooth(.56, .62)      # a few thin drying cracks
    # sawn pine shows its rings as long nested curves: height lines of a slow, stretched field, soft at both sides
    field = p.noise(.120, 1, .25, along(.11), bend=.15)
    late = (field * math.tau * 13 + (band - .5) * 1.6).op("SINE").smooth(-.35, 1.0)
    grey = p.mix((fibre * .45 + band * .35 + mid * .2).smooth(.34, .66), (.150, .134, .110), (.300, .278, .238))
    brown = p.mix((band * .5 + fibre * .5).smooth(.34, .66), (.150, .094, .054), (.275, .180, .106))
    # every board is one hue, silvered where rain and sun reach it
    colour = p.mix(((tone - .5) * 1.5 + (broad - .5) * .55 + .5).smooth(.20, .80) * .85, grey, brown)
    colour = p.mix(p.up.smooth(.45, .9) * .55, colour, grey)
    colour = p.mix(late * .36, colour, (.108, .078, .050))
    knots = p.node("ShaderNodeTexVoronoi")
    put(p.t, knots.inputs["Vector"], p.vec("MULTIPLY", p.here, along(.42)))
    knots.inputs["Scale"].default_value = 1 / .17
    knot = Value(p.t, knots.outputs["Distance"]).smooth(.085, .045)
    colour = p.mix(knot * .75, colour, (.050, .024, .011))
    # stencil: this way up, sprayed on the front boards
    if c.marks:
        ink = p.lines(c.marks, p.vec("ADD", real, p.vec("SCALE", warp, scale=.12))).smooth(.30, .42) * p.y.smooth(-.420, -.424)
        ink = ink * (fine * .4 + mid * .35 + fibre * .25).smooth(.40, .50)
        colour = p.mix(ink * .90, colour, (.014, .015, .018))
    line = p.noise(.024, 2, .5, along(.025), bend=.2) - .5
    open_ = p.noise(.09, 2, .5, along(.4))
    split = line.op("ABSOLUTE").smooth(.0085, .0045) * open_.smooth(.545, .60)
    lifted = line.smooth(.0080, .0120) * line.smooth(.030, .018) * open_.smooth(.57, .62)      # a splinter standing up beside the crack
    colour = p.mix(lifted * .35, colour, (.430, .335, .215))
    colour = p.mix(checks * .75, colour, (.030, .022, .015))
    colour = p.mix(split * .94, colour, (.010, .008, .006))
    colour = p.mix(end * .85, colour, p.mix(late, (.225, .190, .145), (.140, .108, .075)))      # rings show on sawn ends
    # rust from the nails and brackets, running down
    rust = (p.lines(c.knocks, wobble) * (fibre * .5 + mid * .5).smooth(.34, .56) * 1.4).low(1.0)
    colour = p.mix(rust * .72, colour, p.mix(fine.smooth(.4, .6), (.082, .030, .011), (.195, .078, .029)))
    worn = p.lines(c.edges, wobble) * (band * .5 + fibre * .5).smooth(.40, .52)
    colour = p.mix((worn * 2.6).low(1.0) * .5, colour, (.40, .325, .225))
    # floated for months: soaked and green below the water line
    level = p.z + (mid - .5) * .16 + (broad - .5) * .28 + (band - .5) * .08
    wet = level.smooth(.47, .33)
    colour = p.mix(wet * .62, colour, (.036, .027, .017))
    slime = level.smooth(.42, .10) * (mid * .5 + fine * .3 + broad * .2).smooth(.42, .56)
    colour = p.mix(slime * .74, colour, p.mix(fine.smooth(.38, .62), (.020, .034, .009), (.072, .096, .024)))
    crust = level.smooth(.56, .48) * level.smooth(.40, .47) * (fibre * .5 + band * .3 + fine * .2).smooth(.50, .56)
    colour = p.mix(crust * .42, colour, (.50, .47, .39))
    rough = .84 - wet * .34 + slime * .06 + (fine - .5) * .16
    height = late * .0008 + fibre * .0007 + band * .0012 + mid * .0012 - split * .0018 - checks * .0015 + lifted * .0008 - knot * .0006 + slime * fine * .0016
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .9)


def around(p):
    """Place along and round a swept part, as sweep() stored it."""
    where = p.node("ShaderNodeAttribute")
    where.attribute_name = "rope"
    part = p.node("ShaderNodeSeparateXYZ")
    put(p.t, part.inputs[0], Value(p.t, where.outputs["Vector"]))
    along, u, v = (Value(p.t, o) for o in part.outputs)
    return along, v.op("ARCTAN2", u)


def sweep(rows, name, coat, caps=True, angle=180):
    """rows: per ring (middle, across, other, [(radius, angle, texture angle)...], distance along)."""
    pts, marks, faces = [], [], []
    n = len(rows[0][3])
    for q, a, b, ring, gone in rows:
        for r, t, mark in ring:
            pts.append(q + a * math.cos(t) * r + b * math.sin(t) * r)
            marks += (gone, math.cos(mark), math.sin(mark))
    for i in range(len(rows) - 1):
        faces += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    if caps:
        faces += [tuple(range(n))[::-1], tuple(range(len(pts) - n, len(pts)))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(q) for q in pts], [], faces)
    mesh.attributes.new("rope", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", marks)
    return keep(mesh, name, coat, angle=angle)


def hemp(c, seed):
    p = Paint(c.m, seed)
    along, turn = around(p)
    ridge = (turn * 3.0).op("COSINE") * .5 + .5
    yarn = (turn * 18.0 + along * 900.0).op("SINE") * .5 + .5
    broad, mid, fine = p.noise(.09, 2), p.noise(.018, 4, .62), p.noise(.003, 3, .7)
    colour = p.mix((broad * .55 + mid * .45).smooth(.38, .60), (.130, .083, .040), (.360, .265, .150))
    colour = p.mix(yarn.smooth(.5, .0) * .35, colour, (.075, .045, .020))
    colour = p.mix(ridge.smooth(.42, .0) * .75, colour, (.030, .018, .008))
    height = ridge * .0012 + yarn * .0005 + fine * .0004
    weathered(p, Coat("Plain"), colour, p.x * 0.0, .86 + (fine - .5) * .15, height, p.here, .5)


def shell(c, seed):
    p = Paint(c.m, seed)
    rib, mid = p.noise(.004, 2, .5, (1, 1, .25)), p.noise(.014, 3, .6)
    colour = p.mix((rib * .6 + mid * .4).smooth(.40, .60), (.105, .098, .076), (.330, .315, .262))
    colour = p.mix(mid.smooth(.48, .62) * .6, colour, (.070, .078, .036))
    colour = p.mix(p.lines([(a, a, k * 1.25, 1.0) for a, k in HOLES], p.here).smooth(.1, .5), colour, (.012, .011, .008))
    weathered(p, Coat("Plain"), colour, p.x * 0.0, .80, rib * .0016, p.here, .4)


# ---------------------------------------------------------------- shape

rnd = random.Random(23)
IRON, SHELL, ROPE = Coat("Iron"), Coat("Shell"), Coat("Rope")
WOOD = [Coat("AlongX"), Coat("AlongY"), Coat("AlongZ")]


def board(size, at, grain, name, tone=None, bevel=.004, skew=.004, bite=None, tools=()):
    """One plank, slightly out of true. bite: (end, size) leaves a broken corner."""
    c = WOOD[grain]
    face = [i for i in range(3) if i != grain]
    thin = min(face, key=lambda i: size[i])
    turn = Matrix.Rotation(rnd.uniform(-skew, skew), 4, "XYZ"[thin])
    if bite:
        w = [i for i in face if i != thin][0]
        half, tall, end, deep = size[grain] / 2, size[w] / 2, *bite
        outline = [(-half, -tall), (half, -tall), (half, tall), (-half, tall)]
        cut = [(half, tall - deep * 1.1), (half - deep * .35, tall - deep * .75), (half - deep * .6, tall - deep * .62),
               (half - deep * 1.5, tall - deep * .18), (half - deep * 2.3, tall)]
        outline = outline[:2] + cut + outline[3:]
        if end < 0:
            outline = [(-u, v) for u, v in outline][::-1]
        axis = "XYZ"[thin]
        flip = {"X": (1, 2), "Y": (0, 2), "Z": (0, 1)}[axis]
        if flip[0] != grain:
            outline = [(v, u) for u, v in outline][::-1]
        body = prism(outline, -size[thin] / 2, size[thin] / 2, axis, name, c, at=Matrix.Translation(at) @ turn, bevel=bevel * .5, steps=1, wear=.4)
    else:
        body = box(size, at, name, c, turn, bevel=bevel * rnd.uniform(.7, 1.2), steps=1, cut=tools)
    mesh = body.data
    row = (rnd.uniform(0, 1), rnd.uniform(-.05, .05), rnd.uniform(.12, .85) if tone is None else tone)
    mesh.attributes.new("end", "FLOAT", "FACE").data.foreach_set("value", [float(abs(q.normal[grain]) > .8) for q in mesh.polygons])
    for m in [mesh] + [o.data for o in tools]:                  # the cutters too, or the pattern smears towards a cut
        m.attributes.new("seat", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", row * len(m.polygons))
    if rnd.random() < .55 and not bite:                       # a few edges are rubbed pale
        s = [v / 2 for v in size]
        k = rnd.choice((-1, 1))
        w = [i for i in face if i != thin][0]
        a, b = [0, 0, 0], [0, 0, 0]
        a[grain], b[grain] = -s[grain] * rnd.uniform(.2, 1), s[grain] * rnd.uniform(.2, 1)
        a[w] = b[w] = s[w] * k
        out = [0, 0, 0]
        out[thin] = s[thin] * (1 if at[thin] > (.4 if thin == 2 else 0) else -1)
        c.edge(Vector(at) + Vector(a) + Vector(out), Vector(at) + Vector(b) + Vector(out), .012, .6)
    return body


def nail(at, way, wood, r=.0062):
    """Forged nail head on a face that looks along way."""
    at, way = Vector(at), Vector(way)
    u = way.orthogonal().normalized()
    v, t0 = way.cross(u), rnd.uniform(0, 1)
    lift = rnd.uniform(.0015, .0032)
    pts = [at + (u * math.cos(t0 + math.tau * i / 6) + v * math.sin(t0 + math.tau * i / 6)) * r * f + way * h
           for f, h in ((1, -.001), (.72, lift)) for i in range(6)]
    faces = [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)] + [tuple(range(6, 12))]
    body = build(pts, faces, "Nail", IRON, angle=70)
    if wood is not None:
        run = Vector((0, 0, -rnd.uniform(.015, .055))) if abs(way.z) < .5 else Vector((rnd.uniform(-.02, .02), rnd.uniform(-.02, .02), 0))
        WOOD[wood].knocks.append((at, at + run, .013, rnd.uniform(.55, 1.0)))
    return body


# walls: five boards a side, none the same width
for wall, (axis, sign) in enumerate(((1, -1), (1, 1), (0, -1), (0, 1))):
    cuts = [.157, .149, .162, .140, .153]
    rnd.shuffle(cuts)
    z = .012
    for k, w in enumerate(cuts):
        gap = rnd.uniform(.0035, .0095) if k < 4 else 0
        top = z + w - gap if k < 4 else .798
        grain = 1 - axis
        size, at = [0, 0, top - z], [0, 0, (z + top) / 2]
        size[axis], at[axis] = .020, sign * .418
        size[grain] = .856 if axis else .814
        bite = {(0, 4): (1, .036), (2, 3): (-1, .028), (3, 4): (1, .030)}.get((wall, k))
        board(size, at, grain, f"Wall{wall}{k}", bite=bite)
        z += w
    for s in (-1, 1):                                          # upright battens at the corners
        size, at = [0, 0, .796], [0, 0, .398]
        size[axis], at[axis] = .022, sign * .439
        size[grain], at[grain] = (.088, s * .406) if axis else (.080, s * .387)
        board(size, at, 2, f"Upright{wall}{s}", skew=.003)
        for z0 in (.085, .235, .395, .545, .735):
            q = list(at)
            q[grain] += rnd.uniform(-.022, .022)
            q[axis], q[2] = sign * .450, z0 + rnd.uniform(-.02, .02)
            way = [0, 0, 0]
            way[axis] = sign
            nail(q, way, 2)
    if axis:                                                   # rails between them, front and back
        for z0 in (.050, .742):
            board([.718, .020, .070], [0, sign * .438, z0], 0, f"Rail{wall}{z0}")
            for x in (-.30, .02, .29):
                nail((x + rnd.uniform(-.02, .02), sign * .448, z0 + rnd.uniform(-.012, .012)), (0, sign, 0), 0)
for sx in (-1, 1):
    for sy in (-1, 1):
        board([.046, .046, .752], [sx * .384, sy * .384, .418], 2, f"Post{sx}{sy}", tone=.3, bevel=0)
x = -.407
for k, w in enumerate((.168, .155, .171, .149, .171)):
    board([w - .006, .814, .020], [x + w / 2, 0, .032], 1, f"Floor{k}", tone=.25)
    x += w
for y in (-.30, .30):
    board([.80, .085, .022], [0, y, .011], 0, f"Skid{y}", bevel=0)

# iron angles nailed round the corners
for sx in (-1, 1):
    for sy in (-1, 1):
        for z0, tall in ((.160, .046), (.655, .044)):
            o, t, leg = .4500, .0022, .088
            z1 = z0 + rnd.uniform(-.012, .012)
            line = [(o - leg, o), (o - leg, o + t), (o + t, o + t), (o + t, o - leg), (o, o - leg), (o, o)]
            line = [(sx * a, sy * b) for a, b in line]
            prism(line, z1, z1 + tall, "Z", "Angle", IRON)
            for d in (.028, .070):
                nail((sx * (o - d), sy * (o + t), z1 + tall * rnd.uniform(.35, .65)), (0, sy, 0), None, .0052)
                nail((sx * (o + t), sy * (o - d), z1 + tall * rnd.uniform(.35, .65)), (sx, 0, 0), None, .0052)
            WOOD[2].knocks.append(((sx * .45, sy * .41, z1), (sx * .45, sy * .41, z1 - .05), .035, .7))
            WOOD[2].knocks.append(((sx * .41, sy * .45, z1), (sx * .41, sy * .45, z1 - .06), .035, .8))
            IRON.knock((sx * .45, sy * .45, z1 + tall / 2), .05, .2)

# rope handles through a cleat on each side
for s in (-1, 1):
    board([.030, .420, .072], [s * .443, 0, .560], 1, f"Cleat{s}")
    drop, path = rnd.uniform(.100, .120), []
    for i in range(27):
        t = i / 26
        y = -.135 + .27 * t
        hang = math.sin(math.pi * t) ** .62
        path.append(Vector((s * (.452 + .026 * min(1, 4 * t, 4 * (1 - t)) + .004 * math.sin(9 * t)), y + .012 * math.sin(5 * t), .556 - drop * hang)))
    path = [Vector((s * .436, -.137, .560))] + path + [Vector((s * .436, .137, .560))]
    rows, across, far = [], Vector((s, 0, 0)), 0.0
    for i, q in enumerate(path):
        way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        across = (across - way * across.dot(way)).normalized()
        far += (q - path[i - 1]).length if i else 0
        r = .0128 * rnd.uniform(.96, 1.05)
        rows.append((q, across, way.cross(across), [(r * (1.06 if k % 2 == 0 else .86), math.tau * k / 6 - math.tau * far / .085, math.tau * k / 6) for k in range(6)], far))
    sweep(rows, f"Handle{s}", ROPE)

# barnacles, in clumps where it sat in the water
HOLES = []
clumps = [(-.31, -.428, .125, 7), (.39, -.45, .07, 4), (.428, .27, .11, 6), (-.45, -.38, .075, 4), (.12, -.448, .050, 4)]
for x, y, z, count in clumps:
    axis = 1 if abs(y) >= .428 else 0
    face = abs(y) if axis else abs(x)
    sign = 1 if (y if axis else x) > 0 else -1
    for _ in range(count):
        r = rnd.uniform(.007, .0155)
        a, b = rnd.gauss(0, .019), rnd.gauss(0, .019)
        at = Vector((x + a, sign * face, z + b)) if axis else Vector((sign * face, y + a, z + b))
        way = Vector((0, sign, 0)) if axis else Vector((sign, 0, 0))
        way = (way + Vector((rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), rnd.uniform(-.2, .2)))).normalized()
        u = way.orthogonal().normalized()
        v = way.cross(u)
        odd = [rnd.uniform(.93, 1.07) for _ in range(9)]
        pts = [at + (u * math.cos(math.tau * i / 9) + v * math.sin(math.tau * i / 9)) * r * f * odd[i] + way * r * h
               for f, h in ((1, -.15), (.76, .46), (.42, .74), (.26, .34)) for i in range(9)]
        faces = [(k * 9 + i, k * 9 + (i + 1) % 9, k * 9 + 9 + (i + 1) % 9, k * 9 + 9 + i) for k in range(3) for i in range(9)] + [tuple(range(27, 36))]
        build(pts, faces, "Barnacle", SHELL, angle=100)
        HOLES.append((at + way * r * .34, r * .30))

# strap hinges at the back: this half stays on the crate
HINGES = (-.235, .235)
for x in HINGES:
    board([.080, .020, .170], [x, .438, .620], 2, f"Block{x}", bevel=0)
    prism([(x - .028, .792), (x + .028, .792), (x + .019, .585), (x, .562), (x - .019, .585)], .4485, .4520, "Y", "Strap", IRON)
    for z in (.745, .668, .595):
        nail((x + rnd.uniform(-.006, .006), .4520, z), (0, 1, 0), None, .0062)
    WOOD[0].knocks.append(((x, .45, .715), (x, .45, .650), .040, .8))
    WOOD[2].knocks.append(((x, .45, .600), (x, .45, .530), .036, .9))
    for a, b, r in ((-.028, -.0105, .0078), (.0105, .028, .0078), (-.0325, .0325, .0036)):      # knuckles and the pin through them
        tube([(x + a, .4590, .8000), (x + b, .4590, .8000)], r, "Knuckle", IRON, sides=8 if r > .005 else 6)

def spare(objects, lid=False):
    """Give wood that is hardly seen a smaller share of the texture."""
    for o in objects:
        if o.type != "MESH" or o.hide_render:
            continue
        wish = []
        for q in o.data.polygons:
            c, n = q.center, q.normal
            seen = c + n * .03
            if lid:
                k = .32 if n.z < -.6 else 1.0
            elif max(abs(seen.x), abs(seen.y)) < .409 or max(abs(c.x), abs(c.y)) < .4085 and abs(n.z) < .5 and c.z > .02:
                k = .30                                        # inside
            elif n.z < -.6 or (abs(n.z) < .5 and c.z > .02 and max(abs(c.x), abs(c.y)) < .43 and abs(c.x * n.x + c.y * n.y) < .30):
                k = .14                                        # underside and board ends behind the battens
            else:
                k = 1.0
            wish.append(k)
        o.data.attributes.new("detail", "FLOAT", "FACE").data.foreach_set("value", wish)


spare(bpy.context.scene.objects)
# ---------------------------------------------------------------- the lid, a part of its own
before = set(bpy.context.scene.objects)
y = -.490


def notch():
    """Tools that let the hinges into the back edge."""
    return [box((.066, .080, .120), (x, .4935, .820), "Tool", WOOD[0], soft=False) for x in HINGES]


for x in HINGES:                                               # and this half turns with the lid
    prism([(x - .027, .4585), (x + .027, .4585), (x + .018, .235), (x, .212), (x - .018, .235)], .8485, .8525, "Z", "LidStrap", IRON)
    box((.054, .0036, .049), (x, .4567, .8240), "LidStrap", IRON)
    tube([(x - .0098, .4590, .8000), (x + .0098, .4590, .8000)], .0081, "LidKnuckle", IRON, sides=8)
    for q in (.405, .325, .250):
        nail((x + rnd.uniform(-.005, .005), q, .8525), (0, 0, 1), None, .0062)
    WOOD[0].knocks.append(((x, .40, .85), (x, .28, .85), .045, .7))

for k, w in enumerate((.201, .186, .205, .191, .197)):
    gap = rnd.uniform(.004, .008) if k < 4 else 0
    board([.980 - (0, .006, .002, .009, .003)[k], w - gap, .024], [(0, .002, -.001, .003, 0)[k], y + (w - gap) / 2, .838], 0, f"Lid{k}", skew=.0015,
          bite=(1, .040) if k == 0 else None, tools=notch() if k == 4 else ())
    y += w
for s in (-1, 1):
    board([.092, .940, .030], [s * .330, 0, .865], 1, f"LidBatten{s}", skew=.003)
    for k in range(5):
        for d in (-.022, .024):
            nail((s * .330 + d + rnd.uniform(-.008, .008), -.392 + .196 * k + rnd.uniform(-.03, .03), .880), (0, 0, 1), 1)
    board([.045, .960, .026], [s * .462, 0, .813], 1, f"RimSide{s}", skew=0, bevel=0)
    board([.876, .045, .026], [0, s * .458, .813], 0, f"RimEnd{s}", skew=0, bevel=0, tools=notch() if s > 0 else ())
top = [o for o in bpy.context.scene.objects if o not in before and not o.hide_render]
spare(top, True)
bpy.ops.object.select_all(action="DESELECT")
for o in top:
    o.select_set(True)
bpy.context.view_layer.objects.active = top[0]
bpy.ops.object.convert(target="MESH")
bpy.ops.object.join()
one = bpy.context.view_layer.objects.active
one.name = "Move_Lid"
pivot = Vector((0, .45, .80))
one.data.transform(Matrix.Translation(-pivot) @ one.matrix_world)
one.matrix_world = Matrix.Translation(pivot)
bpy.ops.object.select_all(action="DESELECT")

for x in (-.085, .085):                                        # two arrows over a bar: this way up
    f = -.43
    WOOD[0].mark((x, f, .315), (x, f, .500), .026)
    WOOD[0].mark((x, f, .515), (x - .055, f, .440), .024)
    WOOD[0].mark((x, f, .515), (x + .055, f, .440), .024)
WOOD[0].mark((-.150, f, .255), (.150, f, .255), .026)
for i, c in enumerate(WOOD):
    pine(c, 5.0 + 17 * i, i)
zinc(IRON, 44, (.20, .185, .17), (.070, .058, .050), rust=4.0, gloss=-.05)
hemp(ROPE, 63)
shell(SHELL, 77)
