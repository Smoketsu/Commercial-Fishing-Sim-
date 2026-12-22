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
        self.edges, self.knocks, self.runs, self.scales = [], [], [], []

    def edge(self, a, b, width=.012, strength=.24): self.edges.append((a, b, width, strength))
    def knock(self, at, radius, strength=.2): self.knocks.append((at, at, radius, strength))
    def run(self, at, length, width=.008, strength=.7): self.runs.append((at, length, width, strength))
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


def enamel(c, seed, base, faded, deep, chips=1.0, metal=(.33, .35, .35), primer=(.20, .21, .185), wet=1.0):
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
    red = (hurt * -.55 + (p.noise(.034, 4, .55) - .5) * .95 + (fine - .5) * .22).smooth(-.17, -.05)
    steel = p.mix(fine.smooth(.35, .65), tuple(v * .55 for v in metal), metal)
    colour = p.mix(thin, paint, p.mix(fine.smooth(.4, .6), primer, tuple(v * .55 for v in primer)))
    colour = p.mix(gone, colour, p.mix(red, steel, oxide(p, fine)))
    rough = broad * .22 + .31 + rub * .14 + (fine - .5) * .16 + gone * (red * .36 + .02)
    height = (thin * -.00016) + gone * -.00026 + gone * red * fine * .0007 + dust * .00005 + mid * .0011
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
    weathered(p, c, colour, (1.0 - red) * (1.0 - bloom * .35) * .95, rough, height, wobble, wet)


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


def tube(path, radius, name, coat, sides=8, closed=False, lump=0.0, squash=1.0):
    """Round bar or hose along path. lump: how uneven its thickness is, 0 to 1 (weld beads)."""
    path = [Vector(q) for q in path]
    n = len(path)
    pts, faces, across = [], [], None
    for i, q in enumerate(path):
        a = path[(i - 1) % n] if closed or i else q
        b = path[(i + 1) % n] if closed or i < n - 1 else q
        way = (b - a).normalized()
        if across is None:
            across = way.orthogonal().normalized()
        across = (across - way * across.dot(way)).normalized()
        other = way.cross(across)
        r = radius * (1 + rnd.uniform(-lump, lump))
        for k in range(sides):
            t = math.tau * k / sides
            pts.append(q + across * math.cos(t) * r + other * math.sin(t) * r * squash)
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
    return build(pts, faces, name, coat, angle=75)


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

# ================================================================ receiving well, 0.76 x 0.71 x 0.87 m

green, dark, rim, floor, iron, seam = (Coat(n) for n in ("Hopper enamel", "Leg enamel", "Galvanised rim", "Worn floor", "Bolts", "Welds"))
W, FRONT, BACK = .352, -.295, .339                           # outside of the hopper walls
DEEP, MID = BACK - FRONT, (BACK + FRONT) / 2
LOW, TOP = .335, .852
OPEN = ((-.29, -.05), (.05, .29))                            # outlets left to right
OZ0, OZ1 = .44, .68

# hopper: one folded sheet with round corners, two outlets cut out
shell = prism(rounded(W * 2, DEEP, .034, 4, cy=MID), LOW, TOP, name="outer", coat=green)
inner = prism(rounded(W * 2 - .024, DEEP - .024, .024, 4, cy=MID), LOW - .05, TOP + .05, name="inner", coat=floor)
bpy.data.objects.remove(shell)
holes = [inner]
for x0, x1 in OPEN:
    holes.append(prism([(u + (x0 + x1) / 2, v + (OZ0 + OZ1) / 2) for u, v in rounded(x1 - x0, OZ1 - OZ0, .016, 3)],
                       FRONT - .05, FRONT + .05, "Y", "hole", green))
mesh = bpy.data.meshes.new("hopper")
outline = rounded(W * 2, DEEP, .034, 4, cy=MID)
n = len(outline)
mesh.from_pydata([(x, y, z) for z in (LOW, TOP) for x, y in outline], [],
                 [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)])
keep(mesh, "hopper", green, bevel=.0022, steps=1, cut=holes)

# floor: slides forward to the outlets, curls up the back wall
path = [(FRONT + .010, OZ0 - .002), (.17, .512), (.235, .530), (.285, .560), (.315, .605), (BACK - .010, .665)]
under = [(y + .004, z - .012) for y, z in path[::-1]]
under[0] = (BACK - .008, .650)
prism(path + under, -W + .010, W - .010, "X", "floor", floor, angle=30)
box((.064, .012, .245), (0, FRONT + .018, OZ0 + .115), "divider", floor, bevel=.003)

# rim: sheet rolled round a bar, dented where the scoop lands
r = .0165
ring = [Vector((x, y, .87 - r)) for x, y in rounded(W * 2 + .023, DEEP + .008, .044, 5, cy=MID - .0045)]
full = []
for a, b in zip(ring, ring[1:] + ring[:1]):
    k = max(1, round((b - a).length / .09))
    full += [a.lerp(b, i / k) for i in range(k)]
for q in full:
    for centre, reach, push in (((-.12, -.30), .09, .005), ((.30, -.05), .07, .004), ((.02, .345), .10, .003)):
        near = max(0, 1 - (Vector(centre) - q.xy).length / reach)
        q += Vector((-q.x, MID - q.y, 0)).normalized() * push * near * near
        q.z -= push * .7 * near
tube(full, r, "rim", rim, 14, closed=True)
for side in (-1, 1):
    weld((side * (W + .001), -.02, TOP - .012), (side * (W + .001), .06, TOP - .012), .0042, seam)

# folded stiffeners: hat section round the sides and back, angle frame under the hopper
hat = [(0, -.024), (.006, -.021), (.012, -.012), (.012, .012), (.006, .021), (0, .024)]
for side in (-1, 1):
    prism([(side * (W - .001 + u), .745 + v) for u, v in hat], FRONT + .055, BACK - .045, "Y", "stiffener", green, wear=.27, bevel=.0015, steps=1)
prism([(BACK - .001 + u, .745 + v) for u, v in hat], -W + .05, W - .05, "X", "stiffener", green, wear=.2, bevel=.0015, steps=1)
for side in (-1, 1):
    prism([(side * u, v) for u, v in ((W - .03, LOW - .004), (W + .009, LOW - .004), (W + .009, LOW + .036), (W - .001, LOW + .036))],
          FRONT + .012, BACK - .012, "Y", "frame", dark, wear=.26, bevel=.002, steps=1)
for y, s in ((FRONT, -1), (BACK, 1)):
    prism([(y - s * .03, LOW - .004), (y + s * .008, LOW - .004), (y + s * .008, LOW + .036), (y - s * .001, LOW + .036)],
          -W - .004, W + .004, "X", "frame", dark, wear=.28, bevel=.002, steps=1)

# legs of angle steel, gussets, bolted feet
for sx in (-1, 1):
    for y, sy in ((FRONT + .004, -1), (BACK - .004, 1)):
        cx = sx * (W + .006)
        t, w = .007, .052
        angle_ = [(cx, y + sy * .006), (cx - sx * w, y + sy * .006), (cx - sx * w, y + sy * .006 - sy * t),
                  (cx - sx * t, y + sy * .006 - sy * t), (cx - sx * t, y + sy * .006 - sy * w), (cx, y + sy * .006 - sy * w)]
        prism(angle_, .010, LOW + .03, "Z", "leg", dark, wear=.24, bevel=.0018, steps=1)
        prism([(cx - sx * .05, LOW - .002), (cx - sx * .13, LOW - .002), (cx - sx * .05, LOW - .085)],
              y + sy * .003 - sy * .006, y + sy * .003, "Y", "gusset", dark, wear=.2, bevel=.001, steps=1)
        fx, fy = sx * (.38 - .056), (-.355 + .056) if sy < 0 else (.355 - .056)
        prism(rounded(.112, .112, .014, 2, fx, fy), 0, .011, name="foot", coat=dark, wear=.3, bevel=.002, steps=1)
        for bx, by in ((-sx * .034, sy * .034), (sx * .036, -sy * .036), (-sx * .030, -sy * .034)):
            if (bx * sx > 0) or by * sy > 0 or rnd.random() < .8:
                at = (fx + bx, fy + by, .011)
                bolt(at, (0, 0, 1), .0105, iron, rim)
                dark.knock(at, .024, rnd.choice((.1, .2, .26)))
        weld((cx - sx * .004, y + sy * .008, .013), (cx - sx * w, y + sy * .008, .013), .0045, seam)
        dark.knock((cx, y, .02), .07, rnd.choice((.08, .15, .2)))
        dark.run((cx - sx * .02, y + sy * .006, LOW), rnd.uniform(.10, .26), .012, rnd.uniform(.4, .8))
for sx in (-1, 1):
    tube([(sx * (W - .012), FRONT + .02, .135), (sx * (W - .012), BACK - .02, .135)], .0095, "tie", dark, 8)
tube([(-W + .02, BACK - .010, .135), (W - .02, BACK - .010, .135)], .0095, "tie", dark, 8)

# gate guides: four folded channels, open toward the opening they serve
for x, way in ((OPEN[0][0], 1), (OPEN[0][1], -1), (OPEN[1][0], 1), (OPEN[1][1], -1)):
    u = lambda v: x - way * v
    chan = [(u(.030), FRONT + .001), (u(.004), FRONT + .001), (u(.004), FRONT - .003), (u(.017), FRONT - .003),
            (u(.017), FRONT - .014), (u(-.002), FRONT - .014), (u(-.002), FRONT - .019), (u(.022), FRONT - .019),
            (u(.022), FRONT - .003), (u(.030), FRONT - .003)]
    prism(chan, OZ0 - .012, .826, "Z", "guide", rim, bevel=.001, steps=1)
    rim.edge((u(-.002), FRONT - .019, OZ0), (u(-.002), FRONT - .019, .80), .010, .22)
    for z in (.835, OZ0 - .02):
        box((.030, .017, .010), (u(.012), FRONT - .009, z), "stop", rim, bevel=.0015, steps=1)
    weld((u(.030), FRONT - .002, .72), (u(.030), FRONT - .002, .80), .003, seam)
    weld((u(.030), FRONT - .002, .47), (u(.030), FRONT - .002, .54), .003, seam)
    green.run((u(.031), FRONT, rnd.uniform(.46, .55)), rnd.uniform(.06, .16), .009, .75)

# one drip lip under both outlets
lip = [(FRONT + .002, OZ0 - .004), (FRONT - .020, OZ0 - .006), (-.349, OZ0 - .024), (-.355, OZ0 - .038),
       (-.351, OZ0 - .040), (-.345, OZ0 - .029), (FRONT - .020, OZ0 - .012), (FRONT + .002, OZ0 - .010)]
prism(lip, -.325, .325, "X", "lip", rim, bevel=0, angle=30)
for s in (-1, 1):
    prism([(FRONT + .001, OZ0 + .018), (FRONT - .018, OZ0 + .012), (-.351, OZ0 - .014), (-.354, OZ0 - .040), (FRONT + .001, OZ0 - .042)],
          s * .322, s * .327, "X", "cheek", rim, bevel=.001, steps=1)
for x in (-.24, 0, .24):
    prism([(FRONT + .001, OZ0 - .012), (-.338, OZ0 - .028), (FRONT + .001, OZ0 - .066)], x - .003, x + .003, "X", "lip bracket", green, wear=.2)
    green.run((x + .004, FRONT, OZ0 - .05), rnd.uniform(.04, .055), .012, .6)
rim.edge((-.32, -.352, OZ0 - .03), (.32, -.352, OZ0 - .03), .012, .25)

# bolted patch on the right side, and a lashing eye on the left
prism([(u + .06, v + .56) for u, v in rounded(.17, .13, .016, 2)], W - .001, W + .004, "X", "patch", dark, wear=.24, bevel=.0012, steps=1)
for u, v in ((-.068, -.048), (.068, -.048), (-.068, .048), (.068, .048)):
    at = (W + .004, .06 + u, .56 + v)
    bolt(at, (1, 0, 0), .0072, iron)
    dark.knock(at, .016, rnd.choice((.05, .2, .25)))
    green.run((W, .06 + u, .56 + v - .03), rnd.uniform(.05, .13), .008, rnd.uniform(.3, .8))
tube(bend([(-W + .002, -.06, .60), (-W - .022, -.06, .60), (-W - .022, .01, .60), (-W + .002, .01, .60)], .014, 3), .0055, "eye", rim, 7)
green.run((-W, -.06, .597), .15, .010, .8)
green.run((-W, .01, .597), .08, .008, .6)

# where things touch
for x0, x1 in OPEN:
    for a, b, k in (((x0, OZ0), (x1, OZ0), .34), ((x0, OZ0), (x0, OZ1), .22), ((x1, OZ0), (x1, OZ1), .28), ((x0, OZ1), (x1, OZ1), .15)):
        green.edge((a[0], FRONT, a[1]), (b[0], FRONT, b[1]), rnd.uniform(.010, .017), k)
for x, y, k in ((-1, FRONT, .30), (1, FRONT, .24), (-1, BACK, .14), (1, BACK, .21)):
    green.edge((x * (W - .008), y - .008 * (1 if y < 0 else -1) * -1, LOW), (x * (W - .008), y + (.008 if y < 0 else -.008), TOP), .020, k)
for at, reach, k in (((-.10, FRONT, .80), .11, .17), ((.24, FRONT, .77), .07, .22), ((-.20, FRONT, .72), .06, .15), ((0, FRONT, .55), .07, .20),
                     ((W, -.18, .60), .13, .16), ((W, -.24, .45), .08, .24), ((W, .24, .80), .09, .2), ((W, .20, .42), .06, .16),
                     ((-W, -.20, .52), .10, .20), ((-W, .16, .68), .08, .17), ((-W, .23, .45), .06, .23), ((-W, -.05, .80), .12, .14),
                     ((-.2, BACK, .50), .09, .15), ((.14, BACK, .62), .11, .16), ((.25, BACK, .42), .05, .24)):
    green.knock(at, reach, k)
for a, b in (((W, -.20, .66), (W, -.07, .62)), ((W, -.12, .52), (W, -.03, .55)), ((-W, -.02, .70), (-W, .12, .655)),
             ((-W, -.24, .62), (-W, -.17, .50)), ((-.03, FRONT, .74), (.02, FRONT, .66)), ((-.10, BACK, .67), (.03, BACK, .64))):
    green.edge(a, b, .0045, .21)
for x, z in ((-.345, .69), (.30, .70), (-.01, .66)):
    green.run((x, FRONT, z), rnd.uniform(.08, .2), .010, rnd.uniform(.35, .7))
for at in ((-.33, FRONT + .02, .45), (.33, FRONT + .02, .45), (.0, FRONT + .03, .46), (-.32, .29, .58), (.31, .30, .60)):
    floor.scale(at, .10)
    floor.knock(at, .035, .10)
for x in (-.17, .17):
    floor.edge((x, FRONT, OZ0), (x * .8, .15, .51), .13, .24)
rim.scale((.31, FRONT - .03, OZ0 - .01), .06)
for at, reach, k in (((-.36, .20, .855), .06, .2), ((.36, -.26, .855), .05, .16), ((.10, .345, .855), .07, .2), ((-.30, FRONT, .45), .03, .18),
                     ((.05, FRONT, .82), .03, .2), ((.31, -.33, .42), .05, .2)):
    rim.knock(at, reach, k)
rim.edge((-.30, FRONT - .005, .866), (.22, FRONT - .005, .868), .022, .3)
rim.edge((.364, -.2, .866), (.364, .1, .868), .018, .2)

enamel(green, 3, **GREEN)
enamel(dark, 41, (.020, .060, .037), (.050, .100, .070), (.008, .027, .018), chips=1.1)
zinc(rim, 77)
zinc(floor, 91, light=(.36, .38, .385), dark=(.15, .162, .165), rust=.8, gloss=.05, wet=1.1)
zinc(iron, 15, light=(.24, .25, .25), dark=(.09, .092, .09), rust=1.5)
enamel(seam, 28, (.020, .060, .037), (.050, .100, .070), (.010, .030, .020), chips=1)
