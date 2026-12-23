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


# ---------------------------------------------------------------- materials

def ash(c, seed):
    """Old varnish on a turned ash bar: honey coloured where it lasts, grey and rough where it is gone. Grain along X."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.02, 3, .6, colour=True), (.5, .5, .5)), scale=.012)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.07, 2), p.noise(.016, 4, .62), p.noise(.0035, 3, .65)
    pores, band = p.noise(.0011, 2, .6, (.035, 1, 1)), p.noise(.007, 3, .6, (.05, 1, 1))
    ring = ((p.z + p.y * .35 + (p.noise(.09, 2, .5, (.4, 1, 1)) - .5) * .020) * (math.tau / .0052)).op("SINE") * .5 + .5
    wood = p.mix((band * .5 + pores * .5).smooth(.36, .64), (.270, .125, .036), (.560, .320, .118))
    wood = p.mix(ring.smooth(.55, .95) * .60, wood, (.180, .072, .020))
    dry = p.mix(pores.smooth(.36, .62), (.150, .115, .078), (.420, .345, .245))
    field = (broad - .5) * .7 + (mid - .5) * .8 + (fine - .5) * .4 + p.lines(c.edges, wobble) + p.lines(c.knocks, wobble)
    bare = field.smooth(.115, .150)
    dark = field.smooth(.06, .12) * (1.0 - bare)
    colour = p.mix(bare * .85, wood, dry)
    colour = p.mix(dark * .45, colour, (.090, .038, .012))
    nick = (p.lines(c.marks, wobble) + (fine - .5) * .4).smooth(.45, .60)
    colour = p.mix(nick * .75, colour, (.055, .030, .014))
    wetrim = p.lines(c.scales, wobble)
    colour = p.mix(wetrim * .72, colour, (.040, .024, .013))
    hair = p.noise(.0016, 2, .5, (1, .2, .2), bend=.5).smooth(.63, .72)
    colour = p.mix(hair * .22, colour, (.52, .42, .28))
    rough = .24 + bare * .42 + hair * .12 + (fine - .5) * .14 + (broad - .5) * .16
    height = pores * .00022 * (bare * .8 + .25) - bare * .00012 - nick * .0007 + ring * .00010
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .35)


def around(p):
    """Place along and round a swept part, as sweep() stored it."""
    where = p.node("ShaderNodeAttribute")
    where.attribute_name = "rope"
    part = p.node("ShaderNodeSeparateXYZ")
    put(p.t, part.inputs[0], Value(p.t, where.outputs["Vector"]))
    along, u, v = (Value(p.t, o) for o in part.outputs)
    return along, v.op("ARCTAN2", u)


def line_rope(c, seed):
    """Polished three-strand plastic rope, orange-yellow, a little bleached and dirty in the lay."""
    p = Paint(c.m, seed)
    along, turn = around(p)
    ridge = (turn * 3.0).op("COSINE") * .5 + .5
    yarn = (turn * 21.0 + along * 1500.0).op("SINE") * .5 + .5
    broad, mid, fine = p.noise(.07, 2), p.noise(.014, 4, .62), p.noise(.0022, 3, .7)
    colour = p.mix((broad * .6 + mid * .4).smooth(.38, .62), (.690, .255, .012), (.800, .385, .040))
    colour = p.mix(ridge.smooth(.6, 1.0) * mid.smooth(.46, .62) * .55, colour, (.850, .560, .170))
    colour = p.mix(yarn.smooth(.5, .0) * .28, colour, (.420, .125, .006))
    colour = p.mix(ridge.smooth(.34, .0) * .72, colour, (.150, .048, .008))
    soil = (mid * .6 + broad * .4).smooth(.55, .68) + p.lines(c.scales, p.here) * mid.smooth(.36, .54)
    colour = p.mix(soil.low(1.0) * .48, colour, (.115, .070, .028))
    fuzz = p.lines(c.knocks, p.here) * fine.smooth(.45, .60)
    colour = p.mix(fuzz * .6, colour, (.86, .66, .32))
    rough = .34 + (fine - .5) * .16 + soil * .22 + fuzz * .25 + ridge.smooth(.4, .0) * .2
    height = ridge * .0007 + yarn * .00022 + fine * .00012
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, p.here, .35)


def lashing(c, seed, pitch, light, dark, side=.0):
    """Thin cord wound tight round something. pitch: cord thickness in metres."""
    p = Paint(c.m, seed)
    along, turn = around(p)
    slack = (p.noise(.03, 2, .5) - .5) * 2.2
    lay = along * (math.tau / pitch) + turn + slack
    ridge = lay.op("COSINE") * .5 + .5
    strand = (lay * .5 + turn * 34.0).op("SINE") * .5 + .5
    broad, mid, fine = p.noise(.045, 2), p.noise(.012, 4, .62), p.noise(.002, 3, .7)
    colour = p.mix((broad * .5 + mid * .5).smooth(.38, .60), dark, light)
    colour = p.mix(strand.smooth(.5, .0) * .25, colour, tuple(v * .5 for v in dark))
    colour = p.mix(ridge.smooth(.42, .0) * .80, colour, tuple(v * .22 for v in dark))
    hand = p.lines(c.scales, p.here) * (mid * .5 + broad * .5).smooth(.36, .56)      # sweat and fish oil from the palms
    colour = p.mix(hand * .62, colour, (.070, .046, .026))
    lost = p.lines(c.knocks, p.here) * mid.smooth(.40, .54)
    colour = p.mix(lost * .55, colour, tuple(min(1, v * 1.35) for v in light))
    rough = .84 - hand * .26 + (fine - .5) * .15
    height = ridge.op("POWER", .6) * pitch * .30 + strand * .00012 + fine * .00012
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, p.here, .5)


# ---------------------------------------------------------------- shape

rnd = random.Random(5)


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


def turned(profile, name, coat, sides, **how):
    """Round part along X. profile: (x, radius)."""
    rows = [(Vector((x, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), [(r, math.tau * k / sides, math.tau * k / sides) for k in range(sides)], x)
            for x, r in profile]
    return sweep(rows, name, coat, **how)


HOLE, ROPE = .170, .0076
bar = Coat("Ash")
half = [(0, .0175), (.024, .0174), (.05, .0160), (.105, .0156), (.140, .0163), (.170, .0165), (.190, .0160), (.1965, .0145), (.200, .0105)]
turned([(-x, r) for x, r in half[:0:-1]] + half, "Bar", bar, 16, angle=60)
for s in (1, -1):
    bar.edge((s * .197, -.02, 0), (s * .197, .02, 0), .020, .34)
    bar.scale((s * HOLE, -.017, 0), .015)
    bar.scale((s * HOLE, .017, 0), .015)
for x, y, z, r, k in ((.006, -.012, .012, .016, .22), (-.017, .004, .017, .010, .2), (.150, -.004, .016, .012, .24), (-.152, -.010, .012, .009, .2), (.012, .010, -.014, .014, .2)):
    bar.knock((x, y, z), r, k)
bar.mark((-.012, -.010, .0145), (-.004, -.014, .010), .0022)
bar.mark((.153, .004, .016), (.158, -.006, .0155), .0018)
bar.mark((.183, -.012, .010), (.179, -.015, .004), .0020)
ash(bar, 8.0)

for s, (a, b) in enumerate(((-.137, -.029), (.027, .134))):    # cord wound where the hands go
    c = Coat(f"Grip{s}")
    xs = [a, a + .0012] + [a + (b - a) * i / 7 for i in range(1, 7)] + [b - .0012, b]
    turned([(x, .0158 if i in (0, len(xs) - 1) else .0179 + rnd.uniform(-.0003, .0003)) for i, x in enumerate(xs)], f"Grip{s}", c, 16, caps=False, angle=70)
    m = (a + b) / 2
    c.scale(((m - .02), -.005, .016), .035)
    c.scale(((m + .022), .012, .010), .030)
    c.knock((a + .006, 0, .017), .02, .8)
    c.knock((m + .01, -.017, 0), .02, .7)
    lashing(c, 20 + 9 * s, .0031, (.480, .405, .290), (.235, .180, .115))

# one rope: stopper knot behind the bar, through the hole, forward, round the thimble and back the same way
EYE, IN = Vector((0, -.283, 0)), .0125
R = IN + ROPE * .96
wide = ROPE * 1.05                                              # half the distance between the legs in the throat
reach = (R * R - wide * wide) ** .5


def smooth(path, times=2):
    for _ in range(times):
        out = [path[0]]
        for a, b in zip(path, path[1:]):
            out += [a.lerp(b, .25), a.lerp(b, .75)]
        path = out + [path[-1]]
    return path


# An overhand knot pulled tight, from the loose end to the bar, in rope radii. Worked out so that no two strands touch.
KNOT = [[0.27, 9.18, 0.75], [0.18, 8.39, 0.76], [0.1, 7.59, 0.81], [-0.02, 6.82, 1.0], [-0.22, 6.08, 1.2], [-0.49, 5.34, 1.36], [-0.83, 4.62, 1.43], [-1.21, 3.92, 1.4], [-1.59, 3.23, 1.24], [-1.92, 2.56, 0.94], [-2.14, 1.93, 0.51], [-2.2, 1.34, -0.03], [-2.09, 0.8, -0.61], [-1.76, 0.37, -1.2], [-1.19, 0.08, -1.68], [-0.45, 0.0, -1.98], [0.34, 0.11, -1.98], [1.03, 0.44, -1.74], [1.48, 0.95, -1.32], [1.73, 1.57, -0.88], [1.92, 2.24, -0.49], [2.06, 2.95, -0.15], [2.15, 3.68, 0.17], [2.17, 4.42, 0.48], [2.14, 5.15, 0.8], [2.05, 5.87, 1.14], [1.92, 6.55, 1.54], [1.72, 7.18, 1.99], [1.32, 7.71, 2.44], [0.66, 8.07, 2.71], [-0.13, 8.22, 2.76], [-0.88, 8.18, 2.49], [-1.49, 7.92, 2.04], [-1.87, 7.5, 1.47], [-2.04, 6.97, 0.9], [-2.04, 6.38, 0.36], [-1.87, 5.74, -0.08], [-1.59, 5.06, -0.4], [-1.25, 4.35, -0.58], [-0.91, 3.63, -0.63], [-0.61, 2.89, -0.57], [-0.36, 2.15, -0.43], [-0.18, 1.39, -0.24], [-0.09, 0.62, -0.06], [-0.05, -0.18, -0.01], [0.0, -0.98, 0.0]]
SQUEEZE = ROPE * .93                                            # rope is squeezed thinner in a tight knot


def leg(s):
    """From the loose end behind the bar to the throat of the eye. s: side."""
    knot = [Vector((s * (HOLE + x * SQUEEZE), .0170 + SQUEEZE + y * SQUEEZE, z * SQUEEZE)) for x, y, z in KNOT]
    nose = Vector((s * (HOLE - .002), -.006, 0))
    return knot + smooth([Vector((s * HOLE, .012, 0)), nose, Vector((s * .150, -.040, 0)), Vector((s * .031, -.192, 0)), Vector((s * (wide + .0004), -.2085, 0)), Vector((s * wide, -.232, 0)), Vector((s * wide, -.256, 0))])


loop = []
for i in range(25):                                             # round the thimble from the right leg to the left
    t = math.radians(38 - (180 + 76) * i / 24)
    loop.append(EYE + Vector((R * math.cos(t), R * math.sin(t), 0)))
raw = leg(1) + loop + leg(-1)[::-1]
path, left = [raw[0]], 0.0                                      # short steps round the knots, longer ones elsewhere
for a, b in zip(raw, raw[1:]):
    size, at = (b - a).length, 0.0
    while size - at > left:
        at += left
        path.append(a.lerp(b, at / size))
        left = .0052 if path[-1].y > .018 else .0078 if path[-1].y > -.255 else .0060
    left -= size - at
rope = Coat("Rope")
rows, across, far = [], Vector((0, 0, 1)), 0.0
LAY = .046
for i, q in enumerate(path):
    way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
    across = (across - way * across.dot(way)).normalized()
    other = way.cross(across)
    far += (q - path[i - 1]).length if i else 0
    r, y = ROPE * rnd.uniform(.975, 1.025), q.y
    if y > .018:
        r = SQUEEZE
    if y < -.212:                                               # even under the whipping
        r = ROPE
    if -.212 < y < -.150 and abs(q.x) < .11:                    # strands tucked back into the rope behind the eye
        r *= 1.0 + (.20 * ((-.150 - y) / .062) ** .7 + .04 * math.sin(far * math.tau / .0155)) * min(1, (-y - .150) / .02, (y + .212) / .012 + .1)
    if i in (0, len(path) - 1):
        r *= .86
    ring = [(r * (1.0 if k % 3 == 0 else .90), math.tau * k / 9 - math.tau * far / LAY, math.tau * k / 9) for k in range(9)]
    rows.append((q, across, other, ring, far))
sweep(rows, "Rope", rope)
skin = [q + a * math.cos(t) * r + b * math.sin(t) * r for q, a, b, ring, _ in rows for r, t, _ in ring]
for s in (1, -1):
    rope.scale((s * .155, -.02, 0), .03)
    rope.scale((s * .176, .045, 0), .03)
    rope.knock(raw[0] if s > 0 else raw[-1], .012, 1.0)
    rope.knock((s * .035, -.195, 0), .02, .7)
rope.scale((.01, -.30, 0), .025)
line_rope(rope, 31.0)

seize = Coat("Seizing")                                         # tarred twine binds the throat
rows = []
for y, k in ((-.2540, .72), (-.2540, .93), (-.2530, 1.0), (-.246, 1.02), (-.238, 1.03), (-.229, 1.02), (-.2210, 1.0), (-.2200, .93), (-.2200, .72)):
    near = [q for q in skin if abs(q.y - y) < .0060]             # wound tight round both legs, wherever they are here
    high = max(abs(q.z) for q in near) + .0011
    out = max(abs(q.x) for q in near if -.256 < q.y < -.2165) + .0011 - high
    ring = []
    for m in range(18):
        t = math.tau * m / 18
        flat = high / max(abs(math.sin(t)), 1e-6)
        end = out * abs(math.cos(t)) + math.sqrt(max(high * high - (out * math.sin(t)) ** 2, 0))
        ring.append((k * (flat if flat * abs(math.cos(t)) <= out else end), t, t))
    rows.append((Vector((0, y, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), ring, y))
sweep(rows, "Seizing", seize, angle=60)
seize.knock((0, -.236, .009), .012, .8)
lashing(seize, 52, .0027, (.115, .070, .036), (.042, .025, .014))

steel = Coat("Thimble")                                         # pear-shaped channel, lips either side of the rope
line = [EYE + Vector((IN * math.cos(t), IN * math.sin(t), 0)) for t in (math.radians(40 - 260 * i / 16) for i in range(17))]
line = [EYE + Vector((.0030, .0172, 0))] + line + [EYE + Vector((-.0030, .0172, 0))]
pts, faces = [], []
shape = ((0, -.0040), (.0058, -.0086), (.0068, -.0076), (.0012, -.0030), (.0012, .0030), (.0068, .0076), (.0058, .0086), (0, .0040))
shape = ((-.0014, -.0046),) + shape[1:7] + ((-.0014, .0046),)
for i, q in enumerate(line):
    way = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
    out = Vector((-way.y, way.x, 0))
    out = out if out.dot(q - EYE) > 0 else -out
    end = min(i, len(line) - 1 - i)                            # lips run out where the two ropes come together
    slim, low = ((.25, .80), (.50, .95), (.80, 1.0))[end] if end < 3 else (1.0, 1.0)
    pts += [q + out * o * slim + Vector((0, 0, z * low)) for o, z in shape]
for i in range(len(line) - 1):
    faces += [(i * 8 + k, i * 8 + (k + 1) % 8, i * 8 + 8 + (k + 1) % 8, i * 8 + 8 + k) for k in range(8)]
faces += [tuple(range(8))[::-1], tuple(range(len(pts) - 8, len(pts)))]
build(pts, faces, "Thimble", steel, angle=50)
steel.edge(EYE + Vector((-.012, -.004, .003)), EYE + Vector((.012, -.004, .003)), .010, .5)
steel.knock(EYE + Vector((.010, .010, .006)), .008, .30)
steel.knock(EYE + Vector((-.012, .004, -.006)), .007, .26)
zinc(steel, 61, (.40, .41, .41), (.15, .155, .155), rust=1.15, gloss=.08)
