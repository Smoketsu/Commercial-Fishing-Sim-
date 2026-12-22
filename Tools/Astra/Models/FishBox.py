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


def enamel(c, seed, base, faded, deep, chips=1.0, metal=(.33, .35, .35), primer=(.20, .21, .185), wet=1.0, rust=0.0, grit=0.0):
    """Old paint over primer over steel, gone where the coat's edges and knocks say."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.022)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.21, 2), p.noise(.036, 4, .6), p.noise(.0085, 4, .68)
    dust, streak = p.noise(.0032, 2, .6), p.noise(.017, 3, .55, (1, 1, .045))
    paint = p.mix((broad * .5 + mid * .3 + streak * .2 + p.up * .05).smooth(.40, .61), base, faded)
    paint = p.mix(streak.smooth(.56, .70) * broad.smooth(.45, .6) * .42, paint, faded)
    paint = p.mix((streak * .6 + mid * .4).smooth(.47, .34) * .55, paint, deep)
    field = (broad - .5) * .34 + (mid - .5) * .52 + (fine - .5) * .58 + (dust - .5) * .10
    spell = p.noise(.085, 2, .5).smooth(.40, .60) * .75 + .35
    hurt = field + p.lines(c.edges, wobble) * spell * chips + p.lines(c.knocks, wobble)
    rub = hurt.smooth(.07, .21)
    paint = p.mix(rub * .38, paint, p.mix(.5, faded, primer))
    thin, gone = hurt.smooth(.178, .192), hurt.smooth(.212, .226)
    red = (hurt * -.55 + (p.noise(.034, 4, .55) - .5) * .95 + (fine - .5) * .22 + rust).smooth(-.17, -.05)
    steel = p.mix(fine.smooth(.35, .65), tuple(v * .55 for v in metal), metal)
    colour = p.mix(thin, paint, p.mix(fine.smooth(.4, .6), primer, tuple(v * .55 for v in primer)))
    colour = p.mix(gone, colour, p.mix(red, steel, oxide(p, fine)))
    rough = broad * .22 + .31 + rub * .14 + (fine - .5) * .16 + gone * (red * .36 + .02)
    height = (thin * -.00016) + gone * -.00026 + gone * red * fine * .0007 + dust * .00005 + mid * .0011 + (fine * .6 + mid * .4) * grit
    weathered(p, c, colour, gone * (1.0 - red) * .92, rough, height, wobble, wet)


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


def plastic(c, seed, base, faded, stain=(.075, .062, .030), low=0.0, sun=.5, wet=1.0, gloss=0.0):
    """Moulded plastic: bleached on top, scuffed pale on edges, stained toward the bottom. low: stain height."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.020)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.17, 2), p.noise(.032, 4, .62), p.noise(.0075, 4, .68)
    hair = p.noise(.004, 2, .5, (1, .035, 1), bend=.6).high(p.noise(.004, 2, .5, (.05, 1, .25), bend=.8))
    spell = p.noise(.085, 2, .5).smooth(.40, .60) * .7 + .35
    colour = p.mix((broad * .6 + mid * .4 + p.up * .06 * sun).smooth(.40, .62), base, faded)
    hurt = (mid - .5) * .55 + (fine - .5) * .5 + (broad - .5) * .3 + p.lines(c.edges, wobble) * spell + p.lines(c.knocks, wobble)
    scuff = hurt.smooth(.12, .26)
    pale = tuple(v * .55 + .16 for v in faded)
    colour = p.mix(scuff * .62, colour, pale)
    gouge = hurt.smooth(.28, .31)
    colour = p.mix(gouge * .55, colour, tuple(v * .35 for v in base))
    lines = hair.smooth(.62, .74) * broad.smooth(.46, .58)
    colour = p.mix(lines * .15, colour, pale)
    soak = (broad * .5 + mid * .3 + fine * .2).smooth(.50, .62) * .45
    if low:
        soak = soak.high((p.z * -1.0 + low + (mid - .5) * low * 1.6).smooth(-low * .4, low * .6) * fine.smooth(.35, .55) * .8)
    colour = p.mix(soak * .62, colour, stain)
    rough = .40 - gloss + broad * .1 + scuff * .22 + lines * .10 + soak * .15 + (fine - .5) * .12
    height = mid * .0007 + fine * .00012 + gouge * -.0004
    weathered(p, c, colour, p.x * 0.0, rough, height, wobble, wet)


def rubber(c, seed, colour=(.013, .014, .015), worn=(.060, .062, .060), wet=1.0):
    p = Paint(c.m, seed)
    broad, mid, fine = p.noise(.10, 2), p.noise(.022, 4, .62), p.noise(.006, 4, .68)
    rub = p.lines(c.edges + c.knocks, p.here) * 3.0 * mid.smooth(.38, .58)
    tone = p.mix(((mid * .5 + fine * .3 + broad * .2).smooth(.42, .64) * .6).high(rub.low(1.0)), colour, worn)
    weathered(p, c, tone, p.x * 0.0, .66 - rub * .28 + (fine - .5) * .25, mid * .0006 + fine * .0002, p.here, wet)


def cordage(c, seed, tan=(.23, .135, .055), tar=(.060, .034, .015), pale=(.40, .29, .155), strands=3, lay=.026):
    """Twisted rope. Tubes made with rope=True carry the place along and round the rope."""
    p = Paint(c.m, seed)
    where = p.node("ShaderNodeAttribute")
    where.attribute_name = "rope"
    part = p.node("ShaderNodeSeparateXYZ")
    put(p.t, part.inputs[0], Value(p.t, where.outputs["Vector"]))
    along, u, v = (Value(p.t, o) for o in part.outputs)
    turn = v.op("ARCTAN2", u) * float(strands) + along * (math.tau * strands / lay)
    ridge = turn.op("COSINE") * .5 + .5
    broad, mid, fine = p.noise(.12, 2), p.noise(.02, 4, .62), p.noise(.004, 3, .7)
    colour = p.mix((broad * .55 + mid * .45).smooth(.38, .60), tar, tan)
    colour = p.mix(ridge.smooth(.45, 1.0) * (mid * .5 + fine * .5).smooth(.45, .62) * .7, colour, pale)
    colour = p.mix(ridge.smooth(.42, .02) * .75, colour, tuple(q * .30 for q in tar))
    weathered(p, c, colour, p.x * 0.0, .74 - ridge * .08 + (fine - .5) * .2, ridge * .0011 + fine * .0004, p.here, .8)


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


def bend(points, r, steps=4):
    """Round the corners of a path."""
    points = [Vector(q) for q in points]
    out = [points[0]]
    for a, q, b in zip(points, points[1:], points[2:]):
        s, e = q + (a - q).normalized() * r, q + (b - q).normalized() * r
        out += [s.lerp(q, t).lerp(q.lerp(e, t), t) for t in (i / steps for i in range(steps + 1))]
    return out + [points[-1]]


def lathe(profile, sides, name, coat, at=None, angle=35, **how):
    """Turn (radius, height) points round the Z axis. Radius 0 closes the end."""
    at = at or Matrix()
    pts, rings = [], []
    for r, z in profile:
        count = 1 if r < 1e-6 else sides
        rings.append((len(pts), count))
        pts += [at @ Vector((r * math.cos(math.tau * k / sides), r * math.sin(math.tau * k / sides), z)) for k in range(count)]
    faces = []
    for (a, na), (b, nb) in zip(rings, rings[1:]):
        for k in range(sides):
            face = [a + k % na, a + (k + 1) % na, b + (k + 1) % nb, b + k % nb]
            face = list(dict.fromkeys(face))
            if len(face) > 2:
                faces.append(tuple(face))
    return build(pts, faces, name, coat, angle=angle, **how)


def bolt(at, way, r, coat, washer=None):
    """Hexagon bolt head with a washer. way: outward direction. r: half the width across corners."""
    way = Vector(way).normalized()
    m = Matrix.Translation(at) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rnd.random() * 6, 4, "Z")
    h = r * .85
    if washer:
        lathe([(r * 1.45, -.001), (r * 1.45, r * .16), (r * .7, r * .18)], 10, "washer", washer, m)
    lathe([(r, r * .1), (r, h * .86), (r * .84, h), (0, h * 1.02)], 6, "bolt", coat, m, angle=25)


def weld(a, b, r, coat, lumps=None):
    """Hand-run weld bead."""
    a, b = Vector(a), Vector(b)
    n = lumps or max(3, int((b - a).length / .013))
    tube([a.lerp(b, i / n) + Vector([rnd.uniform(-.0008, .0008) for _ in range(3)]) for i in range(n + 1)], r, "weld", coat, 6, lump=.22)


GREEN = dict(base=(.026, .078, .046), faded=(.066, .128, .088), deep=(.010, .034, .021))
TEAL = dict(base=(.018, .135, .130), faded=(.062, .235, .205))


def loft(rings, name, coat, **how):
    """Skin over closed outlines of equal length, each [(x, y), ...] with a height. Ends are capped."""
    n = len(rings[0][0])
    pts = [(x, y, z) for ring, z in rings for x, y in ring]
    faces = [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
              for j in range(len(rings) - 1) for i in range(n)]
    return build(pts, faces, name, coat, **how)


ACROSS = Matrix.Rotation(math.pi / 2, 4, "Y")                # lathe axis Z -> X

# ================================================================ closed fish box, 0.64 x 0.42 x 0.33 m

body, lid, strap, plug, pocket = (Coat(n) for n in ("Box body", "Lid", "Latch rubber", "Plug", "Grip pocket"))

# tapered body with a grip pocket in each end
pockets = []
for s in (-1, 1):
    pockets.append(prism([(u, v + .205) for u, v in rounded(.170, .062, .020, 3)], s * .272, s * .34, "X", "pocket", pocket))
loft([(rounded(.578, .358, .030, 4), 0), (rounded(.594, .374, .036, 4), .010), (rounded(.616, .396, .036, 4), .292)],
     "body", body, bevel=.003, steps=2, angle=40, cut=pockets)
for s in (-1, 1):                                            # rounded lip over the pocket, where fingers pull
    tube([(s * .3085, y, .238) for y in (-.082, -.04, 0, .04, .082)], .0062, "grip lip", body, 8)
    for y in (-1, 1):
        tube([(s * .3085, y * .080, .238), (s * .3065, y * .086, .2375), (s * .299, y * .090, .236)], .0060, "grip lip end", body, 8)
    body.edge((s * .312, -.08, .238), (s * .312, .08, .238), .016, .30)
half = lambda z: .297 + .011 * z / .292                      # half width of the body at height z
deep = lambda z: .187 + .011 * z / .292
for x in (-.262, -.206, -.055, .055, .206, .262):
    for s in (-1, 1):
        if s < 0 and abs(x) == .206:
            continue
        rib = [(-s * -0.0, 0)]
        prism([(s * (deep(.018) - .004), .018), (s * (deep(.018) + .0075), .026), (s * (deep(.262) + .0075), .258), (s * (deep(.262) - .004), .268)],
              x - .009, x + .009, "X", "rib", body, bevel=.003, steps=2)
        body.edge((x, s * (deep(.02) + .008), .02), (x, s * (deep(.26) + .008), .26), .010, rnd.choice((.12, .18, .24, .28)))
for y in (-.135, .135):
    for s in (-1, 1):
        prism([(s * (half(.018) - .004), .018), (s * (half(.018) + .0075), .026), (s * (half(.262) + .0075), .258), (s * (half(.262) - .004), .268)],
              y - .009, y + .009, "Y", "rib", body, bevel=.003, steps=2)
        body.edge((s * (half(.02) + .008), y, .02), (s * (half(.26) + .008), y, .26), .010, rnd.choice((.12, .18, .26)))
ring = rounded(.628, .408, .040, 4)                          # moulded collar under the lid
loft([(rounded(.614, .394, .036, 4), .262), (ring, .268), (ring, .291)], "collar", body, bevel=.002, steps=1, angle=40)

# lid with a shallow stacking recess, notched for the latches
notch = [box((.064, .034, .060), (x, -.2165, .305), "notch", lid) for x in (-.17, .17)]
notch.append(prism(rounded(.52, .30, .030, 4), .3262, .36, name="recess", coat=lid))
loft([(rounded(.634, .414, .044, 5), .290), (rounded(.640, .420, .046, 5), .294), (rounded(.640, .420, .046, 5), .323),
      (rounded(.628, .408, .040, 5), .330)], "lid", lid, bevel=.0025, steps=2, angle=30, cut=notch)
for x in (-.19, .19):                                        # hinge knuckles at the back
    tube([(x - .035, .2035, .287), (x + .035, .2035, .287)], .0062, "hinge", strap, 8)

# rubber latches: anchor on the body, strap over the lid edge, pull tab
for x in (-.17, .17):
    lean = rnd.uniform(-.0015, .0015)
    prism([(u + x, v + .213) for u, v in rounded(.056, .034, .006, 2)], -.190, -.2015, "Y", "anchor", strap, bevel=.002, steps=2)
    side = [(-.1995, .216), (-.2065, .214), (-.2075, .232), (-.2062, .290), (-.2055, .318), (-.1990, .3295), (-.1890, .3300), (-.1890, .3255),
            (-.1960, .3240), (-.1990, .312), (-.1995, .290)]
    prism(side, x - .019 + lean, x + .019 + lean, "X", "strap", strap, bevel=.0014, steps=1)
    for z in (.246, .258, .270):
        box((.034, .0035, .005), (x + lean, -.2078, z), "grip rib", strap, bevel=.001, steps=1)
    prism([(-.1995, .216), (-.2065, .214), (-.2095, .190), (-.2060, .188)], x - .015, x + .015, "X", "tab", strap, bevel=.0012, steps=1)
    strap.edge((x - .019, -.206, .31), (x + .019, -.206, .31), .012, .35)
    body.knock((x + .035, -.198, .235), .030, .16)

# drain plug low on the right end
out = Matrix.Translation((half(.045) - .004, .045, .045)) @ ACROSS
lathe([(.024, 0), (.024, .008), (.021, .0105), (0, .0105)], 16, "drain seat", body, out)
lathe([(.016, .010), (.016, .0165), (.0135, .0185), (0, .0185)], 12, "plug", plug, out)
box((.0045, .024, .006), (half(.045) + .0155, .045, .045), "plug grip", plug, bevel=.001, steps=1)

# where it slides, stacks and bumps
for s in (-1, 1):
    for t in (-1, 1):
        body.edge((s * .285, t * .175, .004), (s * .304, t * .194, .285), .020, rnd.choice((.16, .22, .28)))
        lid.edge((s * .312, t * .200, .300), (s * .312, t * .200, .325), .030, rnd.choice((.14, .24, .30)))
    body.edge((-.27, s * .187, .004), (.27, s * .187, .004), .016, .30)
    body.edge((s * .297, -.16, .004), (s * .297, .16, .004), .018, .32)
    lid.edge((-.28, s * .209, .322), (.28, s * .209, .322), .012, rnd.choice((.16, .26)))
    lid.edge((s * .319, -.17, .322), (s * .319, .17, .322), .013, rnd.choice((.2, .28)))
for at, reach, k in (((-.10, -.195, .12), .08, .13), ((.02, -.195, .19), .05, .16), ((.25, -.193, .07), .06, .22), ((.305, -.10, .08), .06, .2),
                     ((-.305, .08, .11), .07, .17), ((-.2, .195, .10), .09, .14), ((.13, .195, .20), .06, .18)):
    body.knock(at, reach, k)
for at, reach, k in (((-.12, .05, .326), .10, .13), ((.17, -.07, .326), .07, .17), ((.23, .11, .326), .05, .19), ((0, -.2, .32), .05, .18)):
    lid.knock(at, reach, k)
for a, b in (((-.18, -.05, .326), (.02, .03, .326)), ((.05, .09, .326), (.16, -.02, .326)), ((-.08, -.11, .326), (-.02, .08, .326)), ((.12, .02, .326), (.24, .06, .326))):
    lid.edge(a, b, .0042, .33)
for a, b in (((-.03, -.195, .09), (.10, -.196, .13)), ((-.25, -.194, .20), (-.20, -.193, .12)), ((-.10, .194, .16), (.02, .194, .11))):
    body.edge(a, b, .0042, .30)

plastic(body, 5, **TEAL, low=.05)
plastic(pocket, 9, (.010, .075, .074), (.030, .130, .118), low=0, sun=0)
plastic(lid, 33, (.41, .40, .335), (.56, .55, .47), stain=(.19, .145, .075), sun=1, wet=.7)
rubber(strap, 51)
plastic(plug, 63, (.40, .39, .33), (.50, .49, .42), stain=(.10, .075, .035))
