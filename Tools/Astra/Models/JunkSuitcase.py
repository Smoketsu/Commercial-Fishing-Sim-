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



# ---------------------------------------------------------------- the suitcase

rnd = random.Random(73)
HIDE, PATCH, LINING, STRAP, METAL = Coat("Leather"), Coat("Corners"), Coat("Lining"), Coat("Straps"), Coat("Brass")
WIDE, DEEP, MIDDLE = 1.034, .660, .018                          # centre sits a little back: the handle needs the front


def ring(inset, z, bow=.005, sag=0.0):
    """Outline of the case at height z, inset from its largest size. bow: old sides belly out. sag: the middle sinks."""
    w, d = WIDE - 2 * inset, DEEP - 2 * inset
    r = max(.055 - inset * .8, .012)
    corner = rounded(w, d, r, 4)
    pts = []
    for i, (x, y) in enumerate(corner):
        pts.append((x, y))
        if i % 5 == 4:                                          # three more points along each straight side
            u, v = corner[(i + 1) % 20]
            pts += [(x + (u - x) * k, y + (v - y) * k) for k in (.22, .5, .78)]
    out = []
    for x, y in pts:
        a, b = min(1, abs(x) / (w / 2)), min(1, abs(y) / (d / 2))
        out.append((x + math.copysign(bow, x) * (1 - b * b) * a ** 6, y + math.copysign(bow, y) * (1 - a * a) * b ** 6 + MIDDLE,
                    z - sag * (1 - a * a) * (1 - b * b)))
    return out


BODY = [(.034, .0), (.012, .0045), (.0015, .021), (0, .10), (0, .20), (0, .30), (.0005, .372), (.002, .3985)]
LID = [(.002, .4015), (.0005, .428), (0, .470), (.0005, .528), (.006, .555), (.020, .5695), (.040, .5745)]
low = loft([ring(*r) for r in BODY] + [ring(.014, .3985, .003), ring(.016, .385, .003), ring(.018, .20, .003), ring(.020, .040, .003), ring(.034, .024, 0), ring(.16, .023, 0)],
           "Body", HIDE, angle=60, skin=(len(BODY), LINING))


def on_side(z, x=0.0, lift=0.0, table=BODY, front=True):
    """Point on the front or back of the case."""
    rows = sorted(table[1:] if table is BODY else table, key=lambda r: r[1])
    inset = rows[0][0]
    for p, q in zip(rows, rows[1:]):
        if p[1] <= z <= q[1]:
            inset = p[0] + (q[0] - p[0]) * (z - p[1]) / (q[1] - p[1])
    s = -1 if front else 1
    half = DEEP / 2 - inset + .005 * (1 - (x / (WIDE / 2)) ** 2) + lift
    return Vector((x, MIDDLE + s * half, z))


def corners(table, name, rows):
    """Leather caps sewn over the four corners, lying on the shell."""
    outer = [ring(i - .0032, z + (.0024 if z > .56 else -.0 if z > .03 else 0)) for i, z in rows]
    under = [ring(i + .004, z - (.003 if z > .56 else 0)) for i, z in rows]
    n = len(outer[0])
    for c in range(4):
        ks = [(c * 8 + k) % n for k in range(-1, 6)]
        pts, m = [], len(ks)
        for a, b in zip(outer, under):
            pts += [Vector(a[k]).lerp(Vector(a[(ks[1] if j == 0 else ks[-2])]), .55 if j in (0, m - 1) else 0) for j, k in enumerate(ks)]
        base = len(pts)
        for a, b in zip(outer, under):
            pts += [Vector(b[k]).lerp(Vector(b[(ks[1] if j == 0 else ks[-2])]), .55 if j in (0, m - 1) else 0) for j, k in enumerate(ks)]
        rows_n = len(rows)
        at = lambda i, j: i * m + j
        faces = [(at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)) for i in range(rows_n - 1) for j in range(m - 1)]
        rim = [at(0, j) for j in range(m)] + [at(i, m - 1) for i in range(1, rows_n)] + [at(rows_n - 1, j) for j in range(m - 2, -1, -1)] + [at(i, 0) for i in range(rows_n - 2, 0, -1)]
        faces += [(rim[k], rim[(k + 1) % len(rim)], rim[(k + 1) % len(rim)] + base, rim[k] + base) for k in range(len(rim))]
        build(pts, faces, name, PATCH, angle=55)
        for j in (1, 3, 5):                                     # brass studs
            q = Vector(outer[-2 if table is BODY else 1][ks[j]])
            way = Vector((q.x, (q.y - MIDDLE) * 1.4, 0)).normalized()
            stud(q, way)


def stud(at, way, r=.0058):
    u = way.orthogonal().normalized()
    v = way.cross(u)
    pts = [at + (u * math.cos(math.tau * i / 7) + v * math.sin(math.tau * i / 7)) * r * f + way * h for f, h in ((1, -.0008), (.62, .0030)) for i in range(7)]
    build(pts, [(i, (i + 1) % 7, 7 + (i + 1) % 7, 7 + i) for i in range(7)] + [tuple(range(7, 14))], "Stud", METAL, angle=80)


def band(path, x, wide, thick, name, coat=None, turn=None):
    """Flat strap along a path in the (y, z) plane at x."""
    path = [Vector(q) for q in path]
    rows = []
    for i, q in enumerate(path):
        way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        out = Vector((1, 0, 0)).cross(way) * (turn or 1)
        w = wide * rnd.uniform(.985, 1.015) / 2
        rows.append([q + Vector((-w, 0, 0)) - out * .002, q + Vector((w, 0, 0)) - out * .002, q + Vector((w, 0, 0)) + out * thick, q + Vector((-w, 0, 0)) + out * thick])
    return loft(rows, name, coat or STRAP, angle=40)


def frame(centre, wide, tall, bar, name="Buckle"):
    """Rectangular buckle standing just off the front."""
    x, y, z = centre
    path = [(x + u * wide / 2, y, z + v * tall / 2) for u, v in ((-1, -.8), (-.8, -1), (.8, -1), (1, -.8), (1, .8), (.8, 1), (-.8, 1), (-1, .8))]
    tube(path, bar, name, METAL, sides=6, closed=True)


corners(BODY, "CornerLow", BODY[1:5])
# tarnished frame along the mouth of the case
def rim(z0, z1, table):
    loft([ring(-.0006, z0), ring(-.0040, z0 + .002), ring(-.0040, z1 - .002), ring(-.0006, z1)], "Frame", METAL, False, False, angle=40)


rim(.384, .3992, BODY)
for x in (-.300, .300):
    front = [on_side(z, x, .0015) for z in (.392, .34, .28, .20, .12, .045, .020)]
    band(front, x, .042, .0045, "StrapFront", turn=1)
    band([on_side(z, x, .0015, front=False) for z in (.392, .30, .20, .10, .045, .020)], x, .042, .0045, "StrapBack", turn=-1)
    band([on_side(z, x, y) for z, y in ((.352, .0065), (.300, .0085), (.255, .0075), (.205, .0125))], x + rnd.uniform(-.004, .004), .038, .0040, "Tail", turn=1)
    at = on_side(.322, x, .0105)
    frame(at, .062, .050, .0040)
    tube([at + Vector((0, -.001, -.025)), at + Vector((.002, -.0040, 0)), at + Vector((.001, -.0045, .027))], .0028, "Prong", METAL, sides=5)
    band([on_side(z, x, .0120) for z in (.262, .248)], x, .054, .0035, "Keeper", turn=1)
    for z in (.10, .16):
        stud(on_side(z, x, .0060), Vector((0, -1, 0)))
# clasps: the plate and catch on the body
for x in (-.180, .180):
    box((.052, .0045, .046), on_side(.352, x, .0030), "ClaspPlate", METAL, bevel=.0012, steps=1)
    box((.030, .0075, .020), on_side(.360, x, .0075), "Catch", METAL, bevel=.0020, steps=1)
    for d in (-.019, .019):
        stud(on_side(.336, x + d, .0050), Vector((0, -1, 0)), .0036)
# handle hanging from two loops on the front
for x in (-.082, .082):
    box((.030, .0040, .040), on_side(.312, x, .0028), "LoopPlate", METAL, bevel=.0012, steps=1)
    q = on_side(.306, x, .0085)
    tube([q + Vector((.0125 * math.cos(math.tau * i / 10), -.002 + .0015 * math.sin(math.tau * i / 10), .0105 * math.sin(math.tau * i / 10))) for i in range(10)], .0030, "Loop", METAL, sides=5, closed=True)
grip = []
for i in range(13):
    t = i / 12
    drop = math.sin(math.pi * t) ** .55
    q = on_side(.300 - .058 * drop, -.082 + .164 * t, .0115 + .0045 * math.sin(math.pi * t))
    grip.append((q, .0062 + .0056 * math.sin(math.pi * t) ** .7))
rings = []
for i, (q, r) in enumerate(grip):
    way = (grip[min(i + 1, 12)][0] - grip[max(i - 1, 0)][0]).normalized()
    out = Vector((0, -1, 0))
    up = way.cross(out).normalized()
    rings.append([q + (up * math.cos(math.tau * k / 9) * 1.10 + out * math.sin(math.tau * k / 9) * .80) * r for k in range(9)])
loft(rings, "Grip", PATCH, angle=70)
# hinges at the back
for x in (-.36, 0, .36):
    q = on_side(.372, x, .0025, front=False)
    box((.056, .0040, .034), q, "HingeLow", METAL, bevel=.001, steps=1)
    tube([(x - .028, .3530, .400), (x - .010, .3530, .400)], .0050, "Knuckle", METAL, sides=7)
    tube([(x + .010, .3530, .400), (x + .028, .3530, .400)], .0050, "Knuckle", METAL, sides=7)
# a torn flap of lining hangs off the back wall
flap = [((-.215, .331, .372), (-.020, .331, .366)), ((-.205, .318, .352), (-.030, .312, .345)), ((-.190, .296, .318), (-.048, .283, .318)), ((-.176, .286, .270), (-.066, .270, .279)), ((-.150, .290, .222), (-.086, .278, .246))]
rows = []
for a, b in flap:
    a, b = Vector(a), Vector(b)
    m = (a + b) / 2 + Vector((0, -.012, -.006))
    back = Vector((0, .0022, 0))
    rows.append([a, m, b, b + back, m + back, a + back])
loft(rows, "Flap", LINING, angle=80)

# ---------------------------------------------------------------- the lid, a part of its own
before = set(bpy.context.scene.objects)
inner = [ring(.17, .560, 0, .010), ring(.036, .560, 0), ring(.018, .546, .003), ring(.016, .470, .003), ring(.014, .4015, .003)]
shell = [ring(*r) for r in LID] + [ring(.12, .5765, .005, .003), ring(.23, .5765, .005, .009)]
lid = loft(shell[::-1] + inner[::-1], "Lid", HIDE, angle=60, skin=(len(shell), LINING))
corners(LID, "CornerTop", LID[1:7])
rim(.4008, .416, LID)
for x in (-.300, .300):
    over = [on_side(z, x, .0015, LID) for z in (.408, .47, .528, .553)]
    over += [Vector((x, MIDDLE + s * (DEEP / 2 - i), z + .0015)) for s, i, z in ((-1, .019, .5710), (-1, .042, .5765), (-1, .12, .5782), (-1, .24, .5782), (1, .24, .5782), (1, .12, .5782), (1, .042, .5765), (1, .019, .5710))]
    over += [on_side(z, x, .0015, LID, False) for z in (.553, .528, .47, .408)]
    band(over, x, .042, .0045, "StrapLid", turn=-1)
for x in (-.180, .180):
    box((.040, .0045, .038), on_side(.432, x, .0030, LID), "Hasp", METAL, bevel=.0012, steps=1)
    box((.022, .0040, .056), on_side(.408, x, .0100, LID), "Tongue", METAL, bevel=.0012, steps=1)
for x in (-.36, 0, .36):
    box((.056, .0040, .034), on_side(.428, x, .0025, LID, False), "HingeTop", METAL, bevel=.001, steps=1)
    tube([(x - .0095, .3530, .400), (x + .0095, .3530, .400)], .0051, "Knuckle", METAL, sides=7)
one = joined(before, "Lid", (0, .35, .40))
METAL.edge((-.5, -.316, .392), (.5, -.316, .392), .010, .18)

# ---------------------------------------------------------------- materials
# travel labels: where, half size, turn, paper, ink, picture (lines in label units). Pictures only, no words.
SHIP = [((-.55, -.12), (.55, -.12)), ((-.55, -.12), (-.38, -.40)), ((.55, -.12), (.42, -.40)), ((-.38, -.40), (.42, -.40)), ((-.15, -.10), (-.15, .22)), ((.15, -.10), (.15, .22)), ((-.15, .30), (-.45, .42))]
PEAK = [((-.60, -.35), (-.12, .38)), ((-.12, .38), (.18, -.05)), ((.10, .06), (.32, .28)), ((.32, .28), (.62, -.35)), ((-.60, -.38), (.62, -.38))]
PALM = [((-.05, -.45), (.05, .15)), ((.05, .15), (-.38, .08)), ((.05, .15), (-.25, .40)), ((.05, .15), (.30, .42)), ((.05, .15), (.45, .10)), ((-.45, -.45), (.45, -.45))]
STAR = [((0, .5), (0, -.5)), ((-.5, 0), (.5, 0)), ((-.30, .30), (.30, -.30)), ((-.30, -.30), (.30, .30))]
LABELS = [("top", (-.085, -.090), (.105, .070), 12, (.50, .42, .27), (.055, .115, .170), SHIP, 0), ("top", (.110, .075), (.068, .068), -20, (.47, .36, .20), (.280, .050, .030), STAR, 1),
          ("top", (-.120, .125), (.078, .052), -8, (.40, .43, .34), (.050, .130, .080), PEAK, 0), ("top", (.415, -.120), (.066, .085), 9, (.52, .43, .25), (.300, .110, .025), PALM, 1),
          ("top", (-.425, .060), (.062, .080), -14, (.45, .38, .27), (.060, .060, .100), PEAK, 0), ("front", (.060, .150), (.066, .046), 7, (.50, .42, .27), (.250, .045, .030), SHIP, 0),
          ("front", (-.165, .175), (.052, .052), -11, (.44, .39, .28), (.050, .110, .150), STAR, 1)]


def leather(c, seed, light, dark, labels=(), sewn=()):
    """Cracked, water-stained hide. labels: old paper pasted on it."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.016)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.17, 2), p.noise(.034, 4, .62), p.noise(.0065, 3, .65)
    pores = p.node("ShaderNodeTexVoronoi")
    put(p.t, pores.inputs["Vector"], wobble)
    pores.inputs["Scale"].default_value = 1 / .0062
    grain = Value(p.t, pores.outputs["Distance"])
    crease = (p.noise(.030, 3, .55, bend=.8) - .5).op("ABSOLUTE").smooth(.020, .004) * p.noise(.10, 2).smooth(.55, .66)
    colour = p.mix((broad * .55 + mid * .45).smooth(.36, .64), dark, light)
    worn = p.lines(c.edges, wobble) * 2.2 + (mid - .5) * .9 + (fine - .5) * .5 + (broad - .5) * .6
    scuff = worn.smooth(.22, .48)
    colour = p.mix(scuff * .55, colour, tuple(min(1, v * 1.9 + .03) for v in light))
    colour = p.mix(crease * .70, colour, tuple(v * .35 for v in dark))
    line = p.z + (mid - .5) * .09 + (broad - .5) * .20
    wet = line.smooth(.24, .10)
    tide = line.smooth(.290, .245) * line.smooth(.195, .235) * (fine * .5 + mid * .5).smooth(.42, .56)
    colour = p.mix(wet * .58, colour, tuple(v * .42 for v in dark))
    colour = p.mix(tide * .42, colour, (.46, .43, .35))
    mould = (mid * .5 + fine * .3 + broad * .2 + wet * .10).smooth(.555, .62)
    colour = p.mix(mould * .55, colour, p.mix(fine.smooth(.4, .6), (.060, .075, .035), (.190, .205, .140)))
    rough = .60 + scuff * .16 + mould * .2 - wet * .14 + (fine - .5) * .14
    height = grain * .0009 - crease * .0008 + mid * .0016 + broad * .004 - scuff * .0002
    if sewn:                                                   # two rows of thread
        run = p.lines(sewn, p.here).smooth(.2, .8)
        beat = ((p.x + p.y + p.z) * (math.tau / .011)).op("SINE").smooth(-.35, .05)
        colour = p.mix(run * beat * .8, colour, (.36, .29, .175))
        height = height + run * beat * .0007 - run * .0005
    for plane, (cx, cy), (hw, hh), turn, paper, ink, picture, disc_ in labels:
        t = math.radians(turn)
        flat = p.up.smooth(.6, .8) * p.z.smooth(.55, .56) if plane == "top" else p.up.op("ABSOLUTE").smooth(.5, .3) * p.y.smooth(-.300, -.305)
        a, b = p.x - cx, (p.y if plane == "top" else p.z) - cy
        a, b = a + (mid - .5) * .010, b + (mid - .5) * .010
        u, v = (a * math.cos(t) + b * math.sin(t)) * (1 / hw), (b * math.cos(t) - a * math.sin(t)) * (1 / hh)
        far = (u * u + v * v).op("POWER", .5) if disc_ else u.op("ABSOLUTE").high(v.op("ABSOLUTE"))
        whole = far.smooth(1.01, .985) * flat
        peel = ((mid - .5) * .8 + (broad - .5) * .7 + (fine - .5) * .35 + far.smooth(.55, 1.0) * .10)
        torn = peel.smooth(.105, .120)
        shown = whole * (1.0 - torn)
        sheet = p.mix((mid * .6 + fine * .4).smooth(.38, .62), tuple(v * .62 for v in paper), paper)
        print_ = far.smooth(.80, .82) * far.smooth(.93, .91)
        spot = p.node("ShaderNodeCombineXYZ")
        put(p.t, spot.inputs[0], u)
        put(p.t, spot.inputs[1], v)
        lines = p.lines([((*e, 0), (*f, 0), .085, 1.0) for e, f in picture], Value(p.t, spot.outputs[0])).smooth(.2, .5)
        ground = far.smooth(.80, .78) * v.smooth(-.05, -.09) * .45
        sheet = p.mix(print_.high(lines).high(ground) * (fine * .5 + mid * .5).smooth(.36, .46) * .86, sheet, ink)
        sheet = p.mix(wet * .5 + (broad.smooth(.52, .62) * .35), sheet, (.130, .095, .050))
        colour = p.mix(whole * torn * .38, colour, tuple(v * .8 for v in paper))
        colour = p.mix(shown, colour, sheet)
        rough = rough + shown * (.84 - .62)
        height = height * (1.0 - shown * .65) + shown * .0009
    p.up = p.up * .6
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .7)


def cloth(c, seed):
    """Faded striped lining, stained, torn open down to grey board."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.035, 3, .6, colour=True), (.5, .5, .5)), scale=.022)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.16, 2), p.noise(.035, 4, .62), p.noise(.006, 3, .65)
    stripe = ((p.x + p.y * .001) * (math.tau / .046)).op("SINE")
    thin = ((p.x + p.y * .001) * (math.tau / .046) + 1.7).op("SINE").smooth(.93, .97)
    colour = p.mix(stripe.smooth(-.12, .12), (.255, .205, .150), (.150, .068, .055))
    colour = p.mix(thin * .8, colour, (.36, .30, .19))
    colour = p.mix((broad * .6 + mid * .4).smooth(.42, .60) * .50, colour, (.235, .185, .120))
    stain = (p.z * -1.4 + .44 + (broad - .5) * 1.2 + (mid - .5) * .5).smooth(.12, .42) * p.z.smooth(.405, .395)
    colour = p.mix(stain * .66, colour, (.052, .044, .027))
    edge = (broad * .35 + mid * .45 + stain * .30 - .36).smooth(.20, .24) * stain.smooth(.0, .25)
    tears = [((-.215, .33, .37), (-.05, .33, .30), .055, 1.0), ((-.10, .33, .28), (-.12, .33, .20), .050, 1.0), ((.30, .02, .02), (.38, -.12, .02), .060, 1.0), ((-.30, -.10, .56), (-.18, .02, .56), .055, 1.0)]
    rip = (p.lines(tears, wobble) + (mid - .5) * .6 + (fine - .5) * .3).smooth(.36, .40)
    fray = (p.lines(tears, wobble) + (mid - .5) * .6 + (fine - .5) * .3).smooth(.26, .36)
    colour = p.mix(fray * .55, colour, (.330, .275, .190))
    colour = p.mix(rip, colour, p.mix(mid.smooth(.4, .6), (.120, .098, .068), (.215, .180, .125)))
    mould = (mid * .5 + fine * .3 + broad * .2 + stain * .08).smooth(.56, .63)
    colour = p.mix(mould * .6, colour, (.075, .090, .050))
    height = mid * .0022 + broad * .004 - rip * .0014 + fray * .0005
    p.up = p.x * 0.0
    weathered(p, Coat("Plain"), colour, p.x * 0.0, .90 - stain * .2, height, wobble, .3)


HIDE.edge((-.49, -.312, .57), (.49, -.312, .57), .022, .30)
HIDE.edge((-.49, .345, .57), (.49, .345, .57), .022, .24)
HIDE.edge((-.52, -.29, .57), (-.52, .32, .57), .022, .28)
HIDE.edge((.52, -.29, .57), (.52, .32, .57), .022, .30)
HIDE.edge((-.45, -.31, .012), (.45, -.31, .012), .018, .25)
HIDE.edge((-.1, -.31, .22), (.12, -.31, .16), .05, .16)
seams = [((-.46, -.317, .368), (.46, -.317, .368), .0034, 1.0), ((-.46, -.317, .430), (.46, -.317, .430), .0034, 1.0),
         ((-.527, -.25, .368), (-.527, .29, .368), .0034, 1.0), ((.527, -.25, .368), (.527, .29, .368), .0034, 1.0),
         ((-.527, -.25, .430), (-.527, .29, .430), .0034, 1.0), ((.527, -.25, .430), (.527, .29, .430), .0034, 1.0)]
leather(HIDE, 6.0, (.205, .098, .040), (.095, .041, .017), LABELS, seams)
leather(PATCH, 19.0, (.110, .050, .022), (.045, .020, .010))
leather(STRAP, 33.0, (.135, .066, .028), (.058, .027, .013))
cloth(LINING, 47.0)
zinc(METAL, 61, (.300, .220, .100), (.085, .072, .045), rust=1.2, gloss=.02)
