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


# ---------------------------------------------------------------- weathered wood and shells

HOLES = []


def pine(c, seed, grain, line=0.0, soak=.62, unroll=None):
    """Sea-soaked pine. grain: 0, 1 or 2 for boards along X, Y or Z. Every board carries its own shift of the pattern."""
    p = Paint(c.m, seed)
    seat = p.node("ShaderNodeAttribute")
    seat.attribute_name = "seat"
    part = p.node("ShaderNodeSeparateXYZ")
    put(p.t, part.inputs[0], Value(p.t, seat.outputs["Vector"]))
    luck, centre, tone = (Value(p.t, o) for o in part.outputs)
    real = p.here
    if unroll:                                               # curved staves: follow the bend, not the axis
        p.here = p.vec("MULTIPLY", real, unroll(p))
    p.here = p.vec("ADD", p.here, p.vec("SCALE", (3.1, 5.3, 7.9), scale=luck))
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
    level = p.z - line + (mid - .5) * .16 + (broad - .5) * .28 + (band - .5) * .08
    wet = level.smooth(.47, .33)
    colour = p.mix(wet * soak, colour, (.036, .027, .017))
    slime = level.smooth(.42, .10) * (mid * .5 + fine * .3 + broad * .2).smooth(.42, .56)
    colour = p.mix(slime * .74, colour, p.mix(fine.smooth(.38, .62), (.020, .034, .009), (.072, .096, .024)))
    crust = level.smooth(.56, .48) * level.smooth(.40, .47) * (fibre * .5 + band * .3 + fine * .2).smooth(.50, .56)
    colour = p.mix(crust * .42, colour, (.50, .47, .39))
    rough = .84 - wet * .34 + slime * .06 + (fine - .5) * .16
    height = late * .0008 + fibre * .0007 + band * .0012 + mid * .0012 - split * .0018 - checks * .0015 + lifted * .0008 - knot * .0006 + slime * fine * .0016
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .9)


def shell(c, seed):
    p = Paint(c.m, seed)
    rib, mid = p.noise(.004, 2, .5, (1, 1, .25)), p.noise(.014, 3, .6)
    colour = p.mix((rib * .6 + mid * .4).smooth(.40, .60), (.105, .098, .076), (.330, .315, .262))
    colour = p.mix(mid.smooth(.48, .62) * .6, colour, (.070, .078, .036))
    colour = p.mix(p.lines([(a, a, k * 1.25, 1.0) for a, k in HOLES], p.here).smooth(.1, .5), colour, (.012, .011, .008))
    weathered(p, Coat("Plain"), colour, p.x * 0.0, .80, rib * .0016, p.here, .4)


def grained(body, grain, tone=None):
    """Tell the wood which way its fibres run, and give this board its own piece of the pattern."""
    row = (rnd.uniform(0, 1), rnd.uniform(-.05, .05), rnd.uniform(.12, .85) if tone is None else tone)
    mesh = body.data
    mesh.attributes.new("end", "FLOAT", "FACE").data.foreach_set("value", [float(abs(q.normal[grain]) > .8) for q in mesh.polygons])
    mesh.attributes.new("seat", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", row * len(mesh.polygons))
    return body


def spare(body, test, share):
    """Give faces that are hardly seen less of the texture. test(centre, normal)."""
    body.data.attributes.new("detail", "FLOAT", "FACE").data.foreach_set(
        "value", [share if test(q.center, q.normal) else 1.0 for q in body.data.polygons])


def barnacle(at, way, r, coat):
    at, way = Vector(at), Vector(way).normalized()
    u = way.orthogonal().normalized()
    v = way.cross(u)
    odd = [rnd.uniform(.93, 1.07) for _ in range(9)]
    pts = [at + (u * math.cos(math.tau * i / 9) + v * math.sin(math.tau * i / 9)) * r * f * odd[i] + way * r * h
           for f, h in ((1, -.15), (.76, .46), (.42, .74), (.26, .34)) for i in range(9)]
    faces = [(k * 9 + i, k * 9 + (i + 1) % 9, k * 9 + 9 + (i + 1) % 9, k * 9 + 9 + i) for k in range(3) for i in range(9)] + [tuple(range(27, 36))]
    build(pts, faces, "Barnacle", coat, angle=100)
    HOLES.append((at + way * r * .34, r * .30))


def nail(at, way, coat, r=.0062):
    at, way = Vector(at), Vector(way).normalized()
    u = way.orthogonal().normalized()
    v, t0, lift = way.cross(u), rnd.uniform(0, 1), rnd.uniform(.0015, .0032)
    pts = [at + (u * math.cos(t0 + math.tau * i / 6) + v * math.sin(t0 + math.tau * i / 6)) * r * f + way * h
           for f, h in ((1, -.001), (.72, lift)) for i in range(6)]
    return build(pts, [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)] + [tuple(range(6, 12))], "Nail", coat, angle=70)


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



# ---------------------------------------------------------------- the barrel

rnd = random.Random(41)
IRON, SHELL = Coat("Iron"), Coat("Shell")
STAVE, HEAD, BAR = Coat("Staves"), Coat("Heads"), Coat("Bars")
TALL, BELLY, END = .900, .366, .306


def girth(z):
    """Outer radius of the staves at height z."""
    u = (z - TALL / 2) / (TALL / 2)
    return END + (BELLY - END) * (1 - abs(u) ** 2.1)


share = [rnd.uniform(.80, 1.22) for _ in range(20)]
turn, total = 0.0, sum(share)
seams = []
levels = (0, .10, .24, .45, .66, .80, TALL)
for k, w in enumerate(share):
    a0, a1 = math.tau * turn / total, math.tau * (turn + w) / total
    turn += w
    seams.append((a0, a1))
    out, short = rnd.uniform(-.0016, .0016), rnd.uniform(0, .007)
    broken = k == 13
    rings = []
    for i, z in enumerate(levels):
        r = girth(z) + out
        slit = .0011 / r
        q = z - (short if i == len(levels) - 1 else 0) + (rnd.uniform(0, .003) if i == 0 else 0)
        drop = (.004, .030, .058) if broken and i == len(levels) - 1 else (0, 0, 0)
        mid = (a0 + a1) / 2
        at = lambda rad, a, z: (rad * math.cos(a), rad * math.sin(a), z)
        inner = r - .021
        rings.append([at(r - .0014, a0 + slit, q - drop[0]), at(r + .0012, mid, q - drop[1]), at(r - .0014, a1 - slit, q - drop[2]),
                      at(inner, a1 + .001, q - drop[2]), at(inner, a0 - .001, q - drop[0])])
    body = grained(loft(rings, f"Stave{k}", STAVE, angle=28), 2)
    spare(body, lambda c, n: c.x * n.x + c.y * n.y < -.1 or abs(n.z) < .5 and abs(c.x * n.x + c.y * n.y) < .12, .45)

# bottom head, five boards let into the staves
def head(radius, z0, z1, widths, gap, name, coat, steps=7, wobble=0.0):
    x, made = -radius, []
    scale = 2 * radius / sum(widths)
    for k, w in enumerate(widths):
        lo, hi = max(x + (gap if k else 0), -radius * .9995), min(x + w * scale, radius * .9995)
        x += w * scale
        a, b = math.acos(hi / radius), math.acos(lo / radius)
        arc = [(radius * math.cos(a + (b - a) * i / steps), radius * math.sin(a + (b - a) * i / steps)) for i in range(steps + 1)]
        outline = [(v, u) for u, v in arc + [(u, -v) for u, v in arc[::-1]]][::-1]      # boards run left to right
        lift = rnd.uniform(-wobble, wobble)
        made.append(grained(prism(outline, z0 + lift, z1 + lift, "Z", f"{name}{k}", coat, angle=40), 0))
    return made


for body in head(.300, .040, .062, (1, .9, 1.1, .95), .002, "Bottom", HEAD, 5):
    spare(body, lambda c, n: True, .5)

# hoops: riveted flat iron, one has slipped
def hoop(z, wide, lean=0.0, lap=0.0):
    count, rings = 40, []
    for off, dz in ((-.004, 0), (.0034, .0006), (.0034, wide - .0006), (-.004, wide)):
        ring = []
        for i in range(count):
            t = math.tau * i / count
            q = z + dz + lean * math.sin(t + lap)
            r = max(girth(q), girth(z + wide / 2 + lean * math.sin(t + lap)) - .0008) + off + .0022
            ring.append((r * math.cos(t), r * math.sin(t), q))
        rings.append(ring)
    loft(rings, "Hoop", IRON, False, False, angle=40)
    mid = z + wide / 2 + lean * math.sin(lap)
    for d in (-.05, 0.02, .055):                             # overlap with its rivets
        a = lap - math.pi / 2 + d
        q = z + wide / 2 + lean * math.sin(a + lap)
        r = girth(q) + .0052
        nail((r * math.cos(a), r * math.sin(a), q), (math.cos(a), math.sin(a), 0), IRON, .0070)
    for _ in range(5):                                       # it has bled rust down the staves
        a = rnd.uniform(0, math.tau)
        q = z + lean * math.sin(a + lap)
        r = girth(q)
        STAVE.knocks.append(((r * math.cos(a), r * math.sin(a), q), (r * math.cos(a), r * math.sin(a), q - rnd.uniform(.03, .10)), rnd.uniform(.02, .045), rnd.uniform(.5, .9)))
        IRON.knock((r * math.cos(a), r * math.sin(a), q + wide / 2), rnd.uniform(.03, .07), .22)


hoop(.012, .040, lap=.4)
hoop(.118, .034, lap=2.3)
hoop(.268, .036, lap=4.4)
hoop(.585, .036, .010, lap=1.2)                                # slipped
hoop(.742, .034, lap=5.2)
hoop(.846, .040, lap=3.2)
IRON.edge((0, -.33, .866), (.2, -.27, .866), .02, .2)

for a, z, count in ((-1.95, .19, 6), (-1.05, .10, 4), (.5, .21, 4), (2.6, .15, 4)):
    taken = []
    while len(taken) < count:
        b, q, r = a + rnd.gauss(0, .075), max(.06, z + rnd.gauss(0, .028)), rnd.uniform(.007, .0145)
        if any(math.hypot((b - e) * .34, q - f) < (r + g) * .85 for e, f, g in taken):
            continue
        taken.append((b, q, r))
        barnacle(((girth(q) + .0005) * math.cos(b), (girth(q) + .0005) * math.sin(b), q), (math.cos(b), math.sin(b), rnd.uniform(-.25, .25)), r, SHELL)

# ---------------------------------------------------------------- the lid: the other head, resting on the rim
before = set(bpy.context.scene.objects)
for body in head(.348, .9005, .9235, (1, .85, 1.1, .95, .9), .0045, "Lid", HEAD, 7, .0009):
    spare(body, lambda c, n: n.z < -.6, .5)
for x in (-.150, .150):
    long = 2 * math.sqrt(.348 ** 2 - (abs(x) + .034) ** 2) - .02
    bar = box((.066, long, .021), (x, 0, .9335), "Bar", BAR, Matrix.Rotation(rnd.uniform(-.02, .02), 4, "Z"), bevel=.003, steps=1)
    grained(bar, 1, .4)
    for y in (-.23, -.09, .07, .22):
        nail((x + rnd.uniform(-.012, .012), y + rnd.uniform(-.015, .015), .9440), (0, 0, 1), IRON)
ring = [(.045 * math.cos(math.tau * i / 16), -.045 + .045 * math.sin(math.tau * i / 16) - .0, .9300 + .0035) for i in range(16)]
tube(ring, .0052, "Ring", IRON, sides=7, closed=True)
tube([(-.016, 0, .922), (-.012, 0, .940), (.012, 0, .940), (.016, 0, .922)], .0046, "Staple", IRON, sides=6)
joined(before, "Lid", (0, .35, .90))



def unroll(p):
    """Widen the narrow ends so the grain runs along every stave."""
    u = ((p.z - TALL / 2) * (2 / TALL)).op("ABSOLUTE").op("POWER", 2.1)
    grow = (u * (END - BELLY) + BELLY).op("POWER", -1.0) * BELLY
    both = p.node("ShaderNodeCombineXYZ")
    put(p.t, both.inputs[0], grow)
    put(p.t, both.inputs[1], grow)
    both.inputs[2].default_value = 1
    return Value(p.t, both.outputs[0])


pine(STAVE, 9.0, 2, .07, .82, unroll)
pine(HEAD, 31.0, 0)
pine(BAR, 25.0, 1)
zinc(IRON, 44, (.19, .172, .155), (.066, .052, .044), rust=5.0, gloss=-.08)
shell(SHELL, 77)
