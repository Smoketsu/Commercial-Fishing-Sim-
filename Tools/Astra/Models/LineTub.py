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

# ================================================================ longline tub, 0.55 x 0.55 x 0.55 m, line to 0.35 m

shell, inside, cord, line, bed = (Coat(n) for n in ("Tub outside", "Tub inside", "Handle rope", "Ground line", "Line below"))
half = lambda z: .214 + .040 * z / .53                       # half width of the outside at height z
sq = lambda h, r: rounded(2 * h, 2 * h, r, 5)

holes = []
for i, (x, y) in enumerate(((-.12, -1), (.03, -1), (.15, -1), (-.06, 1), (.11, 1), (-1, -.10), (-1, .07), (1, -.04), (1, .12))):
    way = Vector((x if abs(x) == 1 else 0, y if abs(y) == 1 else 0, 0))
    at = Vector((x if abs(x) < 1 else 0, y if abs(y) < 1 else 0, .040)) + way * .20
    holes.append(lathe([(0, 0), (.0095, 0), (.0095, .05), (0, .05)], 10, "drain", inside,
                       Matrix.Translation(at) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()))
for s in (-1, 1):
    for y in (-.062, .062):
        holes.append(lathe([(0, 0), (.0095, 0), (.0095, .06), (0, .06)], 10, "handle hole", inside, Matrix.Translation((s * .225 if s > 0 else -.285, y, .435)) @ ACROSS))
outer = [(sq(half(0) - .012, .058), 0), (sq(half(0) - .002, .066), .006), (sq(half(.012), .070), .014), (sq(half(.17), .074), .17),
         (sq(half(.172) + .005, .076), .176), (sq(half(.20) + .005, .076), .200), (sq(half(.204), .076), .206),
         (sq(half(.47), .080), .47), (sq(half(.52), .082), .525)]
wall = [(sq(half(.525) - .007, .076), .525), (sq(half(.33) - .007, .071), .33), (sq(half(.02) - .007, .064), .020)]
n = len(outer[0][0])
for coat, rings, name, cut in ((shell, outer, "outside", holes), ):
    pts = [(x, y, z) for ring, z in outer + wall for x, y in ring]
    rows = len(outer) + len(wall)
    faces = [tuple(range(n))[::-1], tuple(range((rows - 1) * n, rows * n))]
    faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(rows - 1) for i in range(n)]
    build(pts, faces, "tub", shell, angle=50, cut=holes)

# thick rolled rim, a little squashed on one side
rim = []
corner = rounded(2 * .2595, 2 * .2595, .088, 6)
for a, b in zip(corner, corner[1:] + corner[:1]):
    a, b = Vector((*a, .5345)), Vector((*b, .5345))
    k = max(1, round((b - a).length / .09))
    rim += [a.lerp(b, i / k) for i in range(k)]
for q in rim:
    q.z -= .004 * max(0, 1 - (q.xy - Vector((.05, -.26))).length / .16)
tube(rim, .0155, "rim", shell, 10, closed=True)

# rope handles, knotted inside
for s in (-1, 1):
    tube(bend([(s * .232, -.062, .437), (s * .2585, -.063, .435), (s * .2645, -.050, .392), (s * .2655, 0, .372), (s * .2645, .048, .390),
               (s * .2585, .063, .435), (s * .232, .062, .437)], .020, 3), .0068, "handle", cord, 8, rope=True)
    for y in (-.062, .062):
        c = Vector((s * .229, y, .436))
        tube([c + Vector((s * rnd.uniform(-.003, .003), .011 * math.cos(t), .012 * math.sin(t))) for t in (i * 1.05 for i in range(7))], .0068, "knot", cord, 7, rope=True)
        tube([c, c + Vector((-s * .006, .004, -.016)), c + Vector((-s * .003, .010, -.034))], .0058, "tail", cord, 6, rope=True)

# ground line: one line laid down in wandering loops
loose = random.Random(6)
path = []
turns, steps = 21, 28
phase = [loose.uniform(0, 6) for _ in range(6)]
for i in range(turns * steps + 1):
    t = i / steps                                            # loop number
    a = math.tau * t
    size = .150 + .046 * math.sin(t * 2.4 + phase[0]) + .010 * math.sin(t * 7.1 + phase[1])
    c, s_ = math.cos(a), math.sin(a)
    square = (abs(c) ** 3.2 + abs(s_) ** 3.2) ** (-1 / 3.2)  # loops follow the tub's round square
    wave = 1 + .055 * math.sin(3 * a + t * 1.9 + phase[2]) + .03 * math.sin(5 * a + t * 3.1 + phase[3])
    mx, my = .016 * math.sin(t * 1.7 + phase[4]), .016 * math.sin(t * 2.3 + phase[5])
    reach = min(size * square * wave, .222 * square)
    x, y = reach * c + mx, reach * s_ + my
    top = .3185 + .0235 * t / turns - .020 * max(0, 1 - math.hypot(x, y) / .13) + .0035 * math.sin(a * 2 + t * 2.7)
    path.append((max(-.226, min(.226, x)), max(-.226, min(.226, y)), top))
tube(path, .0042, "line", line, 5, rope=True)
tail = Vector(path[-1])                                      # the end hangs over the rim, ready to bend on
tube(bend([tail, tail + Vector((.03, -.02, .012)), (.17, -.17, .375), (.180, -.232, .49)] + [(.183 + .001 * i, -.2595 + .0203 * math.cos(t), .5335 + .0203 * math.sin(t)) for i, t in enumerate(math.pi * j / 6 for j in range(7))] + [(.190, -.274, .485), (.184, -.268, .43)], .006, 1), .0042, "line end", line, 6, rope=True)

# the rest of the coil, seen only through the gaps
rings = []
for r, z in ((.05, .292), (.10, .300), (.15, .313), (.19, .318), (.233, .316)):
    rings.append(([(u * (1 + rnd.uniform(-.02, .02)), v * (1 + rnd.uniform(-.02, .02))) for u, v in sq(r, r * .35)], z + 0))
pts = [(x, y, z + rnd.uniform(-.002, .002)) for ring, z in rings for x, y in ring]
faces = [tuple(range(n))] + [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(4) for i in range(n)]
low = [(x, y, .06) for x, y in sq(.21, .06)]
pts += low
faces += [(4 * n + i, 4 * n + (i + 1) % n, 5 * n + (i + 1) % n, 5 * n + i) for i in range(n)] + [tuple(range(5 * n, 6 * n))]
build(pts, faces, "coil below", bed, angle=70)

# where line runs, hands hold and decks scrape
r = .255
for a, b, k in (((-.17, -r), (.17, -r), .34), ((r, -.17), (r, .17), .20), ((-.17, r), (.17, r), .16), ((-r, -.17), (-r, .17), .32)):
    shell.edge((*a, .545), (*b, .545), rnd.uniform(.014, .022), k)
for x, y, k in ((-1, -1, .28), (1, -1, .20), (1, 1, .27), (-1, 1, .14)):
    shell.edge((x * .188, y * .188, .01), (x * .228, y * .228, .50), .022, k)
for a, b in (((-.17, -.214), (.17, -.214)), ((.214, -.17), (.214, .17)), ((-.17, .214), (.17, .214)), ((-.214, -.17), (-.214, .17))):
    shell.edge((*a, .006), (*b, .006), .020, rnd.choice((.24, .3, .34)))
    shell.edge((a[0] * 1.075, a[1] * 1.075, .188), (b[0] * 1.075, b[1] * 1.075, .188), .012, rnd.choice((.12, .2, .28)))
for at, reach, k in (((-.09, -.236, .30), .09, .13), ((.11, -.245, .42), .06, .16), ((.07, -.225, .10), .06, .18), ((.24, .06, .30), .08, .15),
                     ((.235, -.12, .24), .06, .2), ((-.245, .02, .33), .07, .18), ((-.10, .24, .37), .10, .15), ((.13, .225, .13), .07, .18), ((-.225, -.12, .12), .07, .14)):
    shell.knock(at, reach, k)
for a, b in (((-.20, -.228, .22), (-.06, -.238, .33)), ((.02, -.243, .40), (.09, -.236, .27)), ((.238, -.02, .26), (.243, .11, .33)), ((-.10, .235, .25), (.05, .24, .31)),
             ((.15, -.236, .30), (.18, -.227, .19)), ((-.232, .02, .20), (-.24, -.12, .28))):
    shell.edge(a, b, .0042, .31)

plastic(shell, 17, **TEAL, low=.09)
cordage(cord, 71, tan=(.30, .235, .15), tar=(.12, .09, .055), pale=(.44, .38, .27), lay=.034)
cordage(line, 29)
cordage(bed, 37, tan=(.05, .029, .013), tar=(.012, .008, .005), pale=(.08, .05, .025))
