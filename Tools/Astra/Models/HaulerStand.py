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

# ================================================================ stand of the line hauler. Crew at -Y, sea at +Y

green, dark, zink, iron, black, yellow, red, seam, hole = (Coat(n) for n in (
    "Stand enamel", "Foot enamel", "Galvanised", "Bolts", "Hose and boot", "Yellow enamel", "Stop button", "Welds", "Slot"))

# foot plate with four bolts and gussets
prism(rounded(.45, .50, .022, 3), 0, .014, name="foot", coat=dark, wear=.30, bevel=.0022, steps=1)
for x, y in ((-.18, -.205), (.18, -.205), (-.18, .205), (.18, .205)):
    bolt((x, y, .014), (0, 0, 1), .0150, iron, zink)
    dark.knock((x, y, .014), .032, rnd.choice((.12, .2, .27)))
for i in range(4):
    turn = Matrix.Rotation(math.pi / 4 + i * math.pi / 2, 4, "Z")
    prism([(.070, .012), (.158, .012), (.158, .022), (.090, .125), (.070, .125)], -.004, .004, "Y", "gusset", green, at=turn, wear=.24, bevel=.0012, steps=1)
    a, b = turn @ Vector((.080, .006, .015)), turn @ Vector((.155, .006, .015))
    weld(a, b, .0042, seam)
    for q in (a, b):
        dark.knock(q, .025, rnd.choice((.1, .2)))

# post
lathe([(.075, .012), (.075, .16), (.075, .34), (.075, .50), (.075, .66), (.075, .805)], 32, "post", green)
for z, r in ((.0155, .0775), (.797, .0775)):
    tube([(r * math.cos(t), r * math.sin(t), z) for t in (math.tau * i / 30 for i in range(30))], .0052, "weld", seam, 7, closed=True, lump=.22)
lathe([(.0745, .43), (.0792, .43), (.0792, .464), (.0745, .464)], 32, "clip band", zink)
bolt((0, -.0785, .447), (0, -1, 0), .0068, iron)

# motor box with a bolted lid
MID = -.05
slot = prism(rounded(.022, .100, .010, 4, 0, -.20), .985, 1.05, name="slot", coat=hole)
prism(rounded(.350, .430, .020, 3, 0, MID), .800, .982, name="box", coat=green, bevel=.003, steps=2, cut=[slot])
prism(rounded(.360, .440, .024, 3, 0, MID), .982, 1.0, name="lid", coat=green, bevel=.0030, steps=2, cut=[slot])
prism(rounded(.022, .100, .010, 3, 0, -.20), .980, .986, name="slot floor", coat=hole)
for sx in (-1, 1):
    for y in (-.250, -.055, .150):
        at = (sx * .160, y, 1.0)
        bolt(at, (0, 0, 1), .0072, iron, zink)
        green.knock(at, .020, rnd.choice((.05, .16, .24)))
# seat for the lever: frame round the slot
slot2 = prism(rounded(.022, .100, .010, 4, 0, -.20), .99, 1.03, name="slot2", coat=hole)
prism(rounded(.066, .150, .012, 3, 0, -.195), .999, 1.0055, name="lever seat", coat=zink, bevel=.0014, steps=1, cut=[slot2])
for x, y in ((-.023, -.258), (.023, -.258), (-.023, -.132), (.023, -.132)):
    bolt((x, y, 1.0055), (0, 0, 1), .0046, iron)

# red stop button in a yellow collar with a guard
B = Matrix.Translation((.13, -.20, 1.0))
lathe([(.0440, -.001), (.0440, .005), (.0415, .0075), (.024, .0085), (0, .0085)], 24, "collar", yellow, B)
lathe([(.0165, .008), (.0165, .022), (0, .022)], 16, "stem", black, B)
lathe([(.018, .0195), (.0265, .0205), (.0285, .0250), (.0282, .0330), (.0250, .0385), (.0140, .0415), (0, .0420)], 24, "button", red, B)
yellow.edge((.13 - .042, -.20, 1.006), (.13, -.242, 1.006), .016, .3)
yellow.edge((.13 + .040, -.21, 1.006), (.13 + .02, -.236, 1.006), .012, .28)
red.edge((.115, -.222, 1.033), (.150, -.215, 1.033), .009, .22)

# hydraulic motor on the left cheek
M = Matrix.Translation((-.174, .03, .885)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")
prism([(u, v) for u, v in rounded(.120, .120, .016, 3)], 0, .012, "Z", "motor flange", dark, at=M, wear=.2, bevel=.0015, steps=1)
lathe([(.046, .010), (.046, .050), (.0425, .054), (.0425, .064), (.040, .068), (0, .068)], 24, "motor", dark, M)
for x, y in ((-.045, -.045), (.045, -.045), (-.045, .045), (.045, .045)):
    bolt(M @ Vector((x, y, .012)), (-1, 0, 0), .0070, iron, zink)

# cooling ribs and an inspection plate on the front
prism(rounded(.200, .110, .010, 2, 0, .888), -.265, -.2705, "Y", "front plate", green, wear=.24, bevel=.0012, steps=1)
for x, z in ((-.086, .846), (.086, .846), (-.086, .930), (.086, .930)):
    bolt((x, -.2705, z), (0, -1, 0), .0056, iron)
    green.run((x, -.27, z - .006), rnd.uniform(.03, .08), .007, rnd.uniform(.3, .8))
for i in range(5):
    y = -.150 + i * .034
    prism([(.172, .845), (.1835, .852), (.1835, .928), (.172, .935)], y - .004, y + .004, "Y", "rib", green, bevel=.0015, steps=1)
    green.edge((.1835, y, .85), (.1835, y, .93), .006, rnd.choice((.14, .22, .3)))

# horn cleat on its bracket, 0.26 m right, 1.02 m up
prism([(.170, .860), (.180, .860), (.262, .945), (.292, .985), (.292, .995), (.225, .995), (.180, .985), (.170, .985)], .053, .067, "Y", "cleat bracket", green, wear=.28, bevel=.0018, steps=1)
prism(rounded(.090, .050, .010, 3, .260, .060), .993, 1.0, name="cleat seat", coat=green, wear=.25, bevel=.0014, steps=1)
for s in (-1, 1):
    bolt((.260 + s * .034, .060, 1.0), (0, 0, 1), .0062, iron)
lathe([(.0185, .998), (.0140, 1.004), (.0135, 1.018)], 14, "cleat neck", zink, Matrix.Translation((.260, .060, 0)))
horn = [(-.110, 1.030, .0055), (-.104, 1.030, .0085), (-.080, 1.0265, .0105), (-.045, 1.0220, .0135), (0, 1.0200, .0160), (.045, 1.0220, .0135), (.080, 1.0265, .0105), (.104, 1.030, .0085), (.110, 1.030, .0055)]
pts, faces = [], []
for x, z, r in horn:
    pts += [(.260 + x, .060 + r * math.cos(math.tau * k / 12), z + r * .85 * math.sin(math.tau * k / 12)) for k in range(12)]
faces = [tuple(range(12)), tuple(range(96, 108))] + [(j * 12 + k, j * 12 + (k + 1) % 12, (j + 1) * 12 + (k + 1) % 12, (j + 1) * 12 + k) for j in range(8) for k in range(12)]
build(pts, faces, "horns", zink, angle=60)
zink.edge((.19, .06, 1.035), (.33, .06, 1.035), .02, .3)
weld((.182, .052, .875), (.182, .052, .975), .0042, seam)

# clamp that grips the side rail: bar, saddle, hinged keeper and hand screw
RZ, RY, RR = 1.005, .340, .0275
box((.070, .165, .016), (0, .245, .966), "clamp bar", green, wear=.28, bevel=.002, steps=1)
half_ring = lambda r, a0, a1, k: [(RY + r * math.cos(math.radians(a0 + (a1 - a0) * i / k)), RZ + r * math.sin(math.radians(a0 + (a1 - a0) * i / k))) for i in range(k + 1)]
prism(half_ring(RR + .012, 180, 360, 12) + half_ring(RR, 360, 180, 12), -.045, .045, "X", "saddle", yellow, wear=.0, bevel=.0014, steps=1)
prism(half_ring(RR + .010, 2, 178, 12) + half_ring(RR, 178, 2, 12), -.038, .038, "X", "keeper", yellow, bevel=.0014, steps=1)
for s in (-1, 1):
    y = RY + s * (RR + .020)
    box((.070, .024, .009), (0, y, RZ - .0055), "ear", yellow, bevel=.0015, steps=1)
    box((.064, .024, .008), (0, y, RZ + .0045), "ear", yellow, bevel=.0015, steps=1)
    bolt((-.018 if s > 0 else .018, y + s * .002, RZ + .0085), (0, 0, 1), .0068, iron, zink)
tube([(0, RY + RR + .022, RZ - .045), (0, RY + RR + .022, RZ + .040)], .0055, "screw", zink, 8)
tube([(-.034, RY + RR + .022, RZ + .038), (.034, RY + RR + .022, RZ + .038)], .0048, "screw handle", zink, 8)
for a in range(8):
    t = math.pi * a / 7
    yellow.knock((0, RY + .038 * math.cos(t), RZ + .038 * math.sin(t)), .022, rnd.choice((.08, .18, .26)))

# braced arm up to the fork; the wheel turns between the plates, axle 0.59 m back and 1.23 m up
AX = Vector((0, .590, 1.230))
foot = Vector((0, .085, 1.000))
way = (AX - foot).normalized()
yoke = AX - way * .182
box((.100, .165, .012), (0, .088, 1.005), "arm seat", green, wear=.2, bevel=.0018, steps=1)
tube([foot - way * .075, foot.lerp(yoke, .5), yoke], .0270, "arm", green, 16)
box((.146, .036, .066), yoke, "yoke", green, turn=(way.to_track_quat("Y", "Z").to_matrix().to_4x4()), wear=.26, bevel=.0025, steps=1)
ring = [foot + Vector((.0285 * math.cos(t), .066 * math.sin(t) + .023, .0115)) for t in (math.tau * i / 18 for i in range(18))]
tube(ring, .0048, "weld", seam, 6, closed=True, lump=.22)
for s in (-1, 1):
    brace = [Vector((s * .118, .148, .985)), Vector((s * .118, .156, 1.012)), Vector((s * .058, yoke.y - .022, yoke.z - .020))]
    tube(bend(brace, .02, 3), .0105, "brace", green, 9)
    lathe([(.0165, .998), (.0160, 1.003), (.0095, 1.0065)], 14, "brace foot", seam, Matrix.Translation((s * .118, .1525, 0)))
    # fork plate: broad at the yoke, round at the axle
    up = way.cross(Vector((1, 0, 0)))
    if up.z < 0:
        up = -up
    prof = [(-.198, -.030), (-.150, -.032), (-.040, -.036)] + [(.036 * math.sin(t), -.036 * math.cos(t)) for t in (math.pi * i / 10 for i in range(11))] + [(-.040, .036), (-.150, .032), (-.198, .030)]
    clean = []
    for q in prof:
        if not clean or (Vector(q) - Vector(clean[-1])).length > .002:
            clean.append(q)
    flat = [((AX + way * u + up * v).y, (AX + way * u + up * v).z) for u, v in clean]
    prism(flat, s * .0605, s * .0695, "X", "fork", green, wear=.30, bevel=.0018, steps=1)
    boss = Matrix.Translation((s * .0695, AX.y, AX.z)) @ (ACROSS if s > 0 else ACROSS @ Matrix.Rotation(math.pi, 4, "X"))
    lathe([(.0240, -.001), (.0240, .006), (.0215, .008), (.0125, .008)], 20, "boss", zink, boss)
    bolt((s * .0755, AX.y, AX.z), (s, 0, 0), .0135, iron, zink)
    weld(yoke + up * .028 + Vector((s * .0715, .012, 0)), yoke - up * .028 + Vector((s * .0715, .012, 0)), .0038, seam)
    green.knock((s * .0695, AX.y, AX.z), .045, rnd.choice((.17, .25)))
    green.run((s * .0695, AX.y - .012, AX.z - .018), .05, .009, .7)
tube([(-.074, AX.y, AX.z), (.074, AX.y, AX.z)], .0118, "axle pin", zink, 14)

# two hoses from the back of the box down to the deck
for s, sway in ((-1, .010), (1, -.014)):
    x = s * .050 - .045
    fitting = Matrix.Translation((x, .164, .850)) @ Matrix.Rotation(-math.pi / 2, 4, "X")
    lathe([(.0150, 0), (.0150, .013), (.0125, .015), (.0125, .034), (.0105, .036)], 10, "fitting", zink, fitting, angle=30)
    tube(bend([(x, .195, .850), (x, .246, .846), (x + sway, .226 + .006 * s, .55), (x - sway, .150, .24), (x + sway * .5, .118, .06), (x + sway, .165, .0225), (x + sway * 2, .235, .0225)], .045, 5),
         .0092, "hose", black, 9)
box((.150, .022, .010), (-.045, .160, .021), "hose clamp", zink, bevel=.0015, steps=1)

# where hands, line and boxes touch
for a, b, k in (((-.17, -.268, .998), (.17, -.268, .998), .33), ((.178, -.25, .998), (.178, .15, .998), .27), ((-.178, -.25, .998), (-.178, .15, .998), .18),
                ((-.17, .168, .998), (.17, .168, .998), .22), ((-.17, -.262, .802), (.17, -.262, .802), .2)):
    green.edge(a, b, rnd.uniform(.012, .020), k)
for sx in (-1, 1):
    for y in (-.255, .155):
        green.edge((sx * .165, y, .81), (sx * .165, y, .98), .014, rnd.choice((.16, .24, .3)))
for at, reach, k in (((-.09, -.21, 1.0), .055, .17), ((.05, -.08, 1.0), .07, .13), ((-.10, .06, 1.0), .05, .2), ((.175, -.21, .90), .05, .2), ((-.175, -.17, .90), .07, .17),
                     ((.03, -.265, .815), .04, .22), ((-.05, -.055, .20), .06, .24), ((.05, -.055, .33), .07, .16), ((-.06, .04, .60), .07, .18), ((.07, .02, .16), .06, .25),
                     ((.02, -.073, .56), .05, .2), ((0, .30, 1.13), .05, .2)):
    green.knock(at, reach, k)
for a, b in (((-.075, -.02, .72), (-.06, -.045, .60)), ((.03, -.07, .42), (-.03, -.07, .30)), ((-.13, -.08, 1.0), (-.05, .02, 1.0)), ((.04, .02, 1.0), (.12, .10, 1.0))):
    green.edge(a, b, .0045, .28)
for a, length in ((-1.9, .20), (-1.1, .12), (.3, .24), (2.4, .16), (3.6, .10)):
    green.run((.075 * math.cos(a), .075 * math.sin(a), .79), length, .011, rnd.uniform(.4, .8))
green.run((-.175, .03, .82), .02, .02, .6)
green.scale((.02, .05, 1.0), .05)

enamel(green, 8, **GREEN)
enamel(dark, 43, (.020, .060, .037), (.050, .100, .070), (.008, .027, .018), chips=1.1)
zinc(zink, 61)
zinc(iron, 15, light=(.24, .25, .25), dark=(.09, .092, .09), rust=1.4)
rubber(black, 27)
enamel(yellow, 35, (.50, .27, .018), (.55, .36, .075), (.27, .13, .012), primer=(.14, .10, .06), rust=.04)
plastic(red, 47, (.42, .012, .008), (.50, .045, .028), stain=(.09, .02, .012), gloss=.1)
enamel(seam, 28, (.020, .060, .037), (.050, .100, .070), (.010, .030, .020))
rubber(hole, 73, (.004, .004, .004), (.012, .012, .012))
