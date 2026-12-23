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


# ---------------------------------------------------------------- old softwood

STRAPS = (-.42, .42)
dice = random.Random(23)
BOLTS = [(x + dice.uniform(-.006, .006), y + dice.uniform(-.004, .004), dice.uniform(-.35, .35), dice.uniform(.05, .13), dice.uniform(.05, .15), dice.uniform(.55, 1))
         for y in STRAPS for x in (-.322, -.232, -.130, -.040, .055, .145, .243, .328)]      # place, turn, rust before and behind


def timber(c, seed, centre, knots=(), across=False, under=False):
    """Weathered softwood: raised grain, checks, old green paint, rust from the straps. across: the grain runs along X."""
    p = Paint(c.m, seed)
    long, side = (p.x, p.y) if across else (p.y, p.x)
    lean = lambda k: (k, 1, 1) if across else (1, k, 1)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.016)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.20, 2), p.noise(.04, 4, .6), p.noise(.006, 3, .65)
    wander = p.noise(.13, 2, .5, lean(.28))
    fibre, band = p.noise(.0034, 3, .6, lean(.025)), p.noise(.016, 4, .62, lean(.05))
    near = p.lines([(k, k, r * 3.4, 1.0) for k, r in knots], p.here)
    off = side - centre + (wander - .5) * .075
    deep = p.z + .055
    ring = (off * off + deep * deep).op("POWER", .5) + near * .020
    ring = (ring * (math.tau / .0092) + band * 3.0).op("SINE") * .5 + .5
    late = ring.smooth(.42, .95)
    grey = p.mix((fibre * .45 + band * .35 + mid * .2).smooth(.38, .62), (.100, .090, .074), (.330, .312, .275))
    grey = p.mix(late * .55, grey, (.125, .098, .070))
    brown = p.mix((band * .5 + fibre * .5).smooth(.38, .62), (.135, .072, .034), (.300, .182, .092))
    brown = p.mix(late * .65, brown, (.105, .048, .020))
    colour = p.mix((broad * .6 + mid * .4).smooth(.50, .66) * .45, grey, brown)
    top = p.up.smooth(.5, .9)
    # bare feet have rubbed the middle smooth
    walk = (p.x * p.x * 11.0 + p.y * p.y * 7.0 + (mid - .5) * 1.4 + (broad - .5) * 1.2).smooth(1.05, .20) * top
    colour = p.mix(walk * .62, colour, brown)
    # paint survives in the hollows between the hard grain, away from the feet
    cover = (broad * .45 + mid * .35 + band * .3 - .55) * 1.6 - late * .16 - walk * .5 + (fine - .5) * .5
    cover = cover + p.lines(c.scales, wobble) * .10 - p.lines(c.edges, wobble) * .8
    paint = cover.smooth(-.045, .035) * (.12 if under else 1.0)
    green = p.mix(mid.smooth(.38, .62), (.040, .098, .066), (.092, .170, .118))
    colour = p.mix(paint * .86, colour, p.mix(fibre.smooth(.52, .66) * .5, green, (.20, .25, .20)))
    # rust runs out of the iron along the grain
    rust = None
    for y in STRAPS:
        d = (p.y - y).op("ABSOLUTE")
        m = (d + (band - .5) * .17 + (fibre - .5) * .05).smooth(.105, .012)
        rust = m if rust is None else rust.high(m)
    if under:
        rust = rust * .55
    else:                                                      # each bolt weeps its own streak along the grain
        weep = p.lines([((x, y - a, 0), (x, y + b, 0), .015, k) for x, y, _, a, b, k in BOLTS if abs(x - centre) < .14], wobble)
        weep = weep * (band * .6 + fibre * .4).smooth(.30, .56)
        rust = rust.high((weep * 1.5).low(1.0))
    colour = p.mix(rust * .74, colour, p.mix(fibre.smooth(.4, .62), (.092, .034, .013), (.215, .092, .036)))
    # splits
    ck = (p.noise(.021, 2, .5, lean(.022), bend=.2) - .5).op("ABSOLUTE")
    tips = long.op("ABSOLUTE").smooth(.36, .60)
    split = ck.smooth(.011, .003) * (p.noise(.09, 2, .5, lean(.4)) + tips * .16).smooth(.52, .60)
    colour = p.mix(split * .88, colour, (.014, .011, .008))
    knot = p.lines([(k, k, r, 1.0) for k, r in knots], wobble)
    colour = p.mix(knot.smooth(.05, .55) * .8, colour, (.055, .026, .012))
    # soaked dark edges, slime below
    rim = (p.x.op("ABSOLUTE") * (1 / .375)).high(p.y.op("ABSOLUTE") * (1 / .625))
    soak = (rim + (mid - .5) * .16 + (band - .5) * .10).smooth(.90, 1.0)
    low = p.z.smooth(-.012, -.05)
    soak = soak.high(low * .75)
    colour = p.mix(soak * .60, colour, (.040, .034, .024))
    slime = low * (mid * .55 + broad * .3 + fine * .15).smooth(.44, .60)
    colour = p.mix(slime * .72, colour, p.mix(fine.smooth(.4, .6), (.022, .038, .010), (.070, .098, .026)))
    worn = p.lines(c.edges, wobble) * (mid * .6 + fine * .4).smooth(.40, .56) * (broad * .5 + band * .5).smooth(.40, .56)
    dent = p.lines(c.knocks, wobble)
    colour = p.mix(dent.smooth(.1, .8) * .5, colour, (.060, .042, .026))
    colour = p.mix((worn * 3.0).low(1.0) * .5, colour, (.36, .30, .215))
    rough = .82 - walk * .30 - paint * .10 + (fine - .5) * .16 - soak * .26 - slime * .12 + late * -.05
    proud = 1.0 - walk * .65
    height = (late * .0008 + fibre * .0008 + band * .0010) * proud + mid * .0010 - split * .0022 + paint * .00015 - knot * .0004 - dent * .0030
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .8)


# ---------------------------------------------------------------- shape

rnd = random.Random(11)
LONG, WIDE, THICK = 1.25, .75, .06
widths, gaps = [.198, .176, .190, .171], [.0045, .0065, .0040]


def plank(k, left, right, coat, cut):
    """One board: eight-cornered section along Y, round nose at the front, chewed edges."""
    rear = LONG / 2 - (0, .0035, .0012, .0050)[k]
    front = -LONG / 2 + (.0022, 0, .0014, .0036)[k]
    spots = [(front, .40), (front + .0045, .70), (front + .013, .91), (front + .027, 1.0)]
    spots += [(y + rnd.uniform(-.02, .02), 1.0) for y in (-.53, -.40, -.26, -.10, .07, .22, .37, .50)]
    spots += [(rear - .016, 1.0), (rear - .004, .985), (rear, .93)]
    pts, faces = [], []
    for i, (y, f) in enumerate(spots):
        sides = []
        for x, way, outer in ((left, 1, k == 0), (right, -1, k == 3)):
            into = rnd.choice((0, .0004, .0009, .0016)) if i not in (6, 9) else 0
            if outer:                                          # the cover's own corners are rounded in plan
                r, gone = (.045, y + LONG / 2) if y < 0 else (.012, LONG / 2 - y)
                if gone < r:
                    into = r - math.sqrt(max(r * r - (r - gone) ** 2, 0))
            sides.append(x + way * into)
        a, b = sides
        half = THICK / 2 * f
        e = rnd.uniform(.0045, .0085) * (.8 if f == 1 else .55)
        for x, z in ((a + e, half), (b - e, half), (b, half - e), (b, -half + e), (b - e, -half), (a + e, -half), (a, -half + e), (a, half - e)):
            pts.append((x, y, z - THICK / 2))
    n = len(spots)
    for i in range(n - 1):
        for j in range(8):
            m = (j + 1) % 8
            faces.append((i * 8 + j, i * 8 + m, i * 8 + 8 + m, i * 8 + 8 + j))
    faces += [tuple(range(8))[::-1], tuple(range(n * 8 - 8, n * 8))]
    for i in range(1, n - 2):
        for j in (0, 1, 4, 5):
            coat.edge(pts[i * 8 + j], pts[i * 8 + 8 + j], .007 * rnd.uniform(.6, 1.6), rnd.choice((.15, .35, .6, .9)))
    # the front edge is rubbed only where a rope ran over it and boots catch it
    for x0, x1, wide, how in RUBBED:
        a, b = max(x0, left + .004), min(x1, right - .004)
        if b - a > .008:
            coat.edge((a, front + rnd.uniform(.004, .010), -.003), (b, front + rnd.uniform(.004, .016), -.002), wide, how)
    return build(pts, faces, f"Board{k}", coat, angle=62, cut=cut)


RUBBED = ((-.335, -.300, .010, .5), (-.215, -.120, .024, 1.0), (-.150, -.128, .034, .9), (.012, .034, .009, .45), (.118, .176, .017, .9), (.300, .318, .012, .6))
cups = [(-.274, -.532, .4), (.288, .530, 2.3)]


def splinter(x, wide, length, deep, lean):
    """Tool for a sliver of wood that broke off the front edge: wide and deep in front, running out to a point."""
    f = -LONG / 2 - .012
    pts = [(x - wide * .5, f, -deep * .75), (x + wide * .45, f, -deep), (x + wide * .62, f, .012), (x - wide * .60, f, .012),
           (x + lean, f + length, .0010), (x + lean + wide * .15, f + length * .8, .012)]
    return build(pts, [(0, 1, 2, 3), (0, 4, 1), (1, 4, 5), (1, 5, 2), (2, 5, 3), (3, 5, 4), (3, 4, 0)], "Tool", blank, soft=False)
left = -WIDE / 2
blank = Coat("Tool")
BROKEN = ((), ((-.142, .017, .088, .017, .004), (-.071, .008, .046, .010, -.002)), ((.047, .010, .060, .012, .003), (.134, .024, .110, .020, -.006)), ((.236, .012, .070, .014, .002),))
for k, w in enumerate(widths):
    right = left + w if k < 3 else WIDE / 2
    c = Coat(f"Board{k}")
    if k in (0, 3):
        x, y, _ = cups[0 if k == 0 else 1]
        tool = [prism(disc(.0465, 18, x, y), -.0215, .05, "Z", "Tool", blank, soft=False)]
    else:
        tool = []
    tool += [splinter(*b) for b in BROKEN[k]]
    plank(k, left, right, c, tool)
    for _ in range(4):                                         # dents along the front
        c.knock((rnd.uniform(left + .02, right - .02), -.625 + rnd.uniform(.004, .05), 0), rnd.uniform(.006, .013), rnd.uniform(.5, 1))
    c.scale((rnd.uniform(left, right), rnd.choice((-.3, .3, -.5)), 0), .16)
    knots = [((left + w * rnd.uniform(.25, .75), y, 0), rnd.uniform(.008, .013)) for y in ((-.17,), (.31, -.29), (.12,), (-.33, .24))[k]]
    timber(c, 3.1 + 11.7 * k, (left + right) / 2 + (.03, -.05, .015, .06)[k], knots)
    left = right + (gaps[k] if k < 3 else 0)

for k, (y, w) in enumerate(((-.42, .088), (.01, .080), (.42, .092))):
    c = Coat(f"Batten{k}")
    b = box((.704 - .008 * k, w, .024), (.004 * (k - 1), y, -.0718), f"Batten{k}", c, Matrix.Rotation(rnd.uniform(-.012, .012), 4, "Z"), bevel=.005, steps=1, wear=.5)
    timber(c, 71 + 9 * k, y + .02, (), across=True, under=True)

iron = Coat("Iron")
for s, y in enumerate(STRAPS):                                 # hammered flat bar, never quite straight
    pts, faces = [], []
    xs = [-.360, -.352] + [-.27 + .09 * i + rnd.uniform(-.015, .015) for i in range(7)] + [.351, .359]
    for i, x in enumerate(xs):
        h = .024 if 0 < i < len(xs) - 1 else .017
        a, b = y - h + rnd.uniform(-.0007, .0007), y + h + rnd.uniform(-.0007, .0007)
        t = .0050 + rnd.uniform(-.0005, .0003)
        for q, z in ((a, -.001), (a, t - .0014), (a + .0014, t), (b - .0014, t), (b, t - .0014), (b, -.001)):
            pts.append((x, q, z))
    n = len(xs)
    for i in range(n - 1):
        faces += [(i * 6 + j, i * 6 + (j + 1) % 6, i * 6 + 6 + (j + 1) % 6, i * 6 + 6 + j) for j in range(6)]
        iron.edge(pts[i * 6 + 2], pts[i * 6 + 8], .005, rnd.choice((.05, .15, .3)))
        iron.edge(pts[i * 6 + 3], pts[i * 6 + 9], .005, rnd.choice((.05, .15, .3)))
    faces += [tuple(range(6))[::-1], tuple(range(n * 6 - 6, n * 6))]
    build(pts, faces, f"Strap{s}", iron, angle=50)
heads = Coat("Bolts")                                          # domed carriage bolts on square washers
for m, (x, q, turn, *_) in enumerate(BOLTS):
    r, h = .0136 * dice.uniform(.96, 1.04), .0168 * dice.uniform(.95, 1.04)
    top = dice.uniform(.0114, .0120)
    box((h * 2, h * 2, .0034), (x, q, .0055), f"Washer{m}", iron, Matrix.Rotation(turn, 4, "Z"))
    pts = [(x + r * f * math.cos(math.tau * i / 10), q + r * f * math.sin(math.tau * i / 10), z)
           for f, z in ((1.0, .0070), (.95, .0088), (.68, top - .0009), (.32, top)) for i in range(10)]
    faces = [(a * 10 + i, a * 10 + (i + 1) % 10, a * 10 + 10 + (i + 1) % 10, a * 10 + 10 + i) for a in range(3) for i in range(10)]
    faces.append(tuple(range(30, 40)))
    build(pts, faces, f"Bolt{m}", heads, angle=75)
    heads.edge((x - .003, q, top), (x + .003, q + .002, top), .0085, .30)
    iron.knock((x, q, .005), .024, .20)
    if m % 2 == 0:                                             # the nut below
        prism([(x + .0105 * math.cos(math.tau * i / 6 + m), q + .0105 * math.sin(math.tau * i / 6 + m)) for i in range(6)],
              -.0915, -.0825, "Z", f"Nut{m}", iron)

for s, (x, y, turn) in enumerate(cups):                        # sunk iron dish with a ring lying in it
    rows, m = ((.0545, .0001), (.0532, .0019), (.0470, .0016), (.0440, -.0045), (.0415, -.0165)), 18
    pts = [(x + r * math.cos(math.tau * i / m), y + r * math.sin(math.tau * i / m), z) for r, z in rows for i in range(m)] + [(x, y, -.0185)]
    faces = [(a * m + i, a * m + (i + 1) % m, a * m + m + (i + 1) % m, a * m + m + i) for a in range(4) for i in range(m)]
    faces += [(4 * m + i, 4 * m + (i + 1) % m, 5 * m) for i in range(m)]
    dish = bpy.data.meshes.new(f"Dish{s}")
    dish.from_pydata(pts, [], faces)
    keep(dish, f"Dish{s}", iron, angle=60)
    dx, dy = math.cos(turn), math.sin(turn)
    tube([(x - dx * .006 + .0285 * math.cos(math.tau * i / 18), y - dy * .006 + .0285 * math.sin(math.tau * i / 18),
           -.0062 - .0035 * math.cos(math.tau * i / 18 - turn)) for i in range(18)], .0048, f"Ring{s}", iron, sides=7, closed=True)
    bx, by = x + dx * .0245, y + dy * .0245                    # staple that holds the ring
    tube([(bx - dy * a, by + dx * a, z) for a, z in ((-.009, -.018), (-.009, -.006), (-.004, -.0008), (.004, -.0008), (.009, -.006), (.009, -.018))],
         .0033, f"Staple{s}", iron, sides=6)
    iron.edge((x - dx * .034, y - dy * .034, 0), (x - dx * .030, y - dy * .030, 0), .02, .5)
zinc(heads, 47, (.350, .325, .290), (.170, .140, .115), rust=1.5, gloss=.06)
zinc(iron, 41, (.215, .200, .185), (.070, .060, .054), rust=4.2, gloss=.0)
