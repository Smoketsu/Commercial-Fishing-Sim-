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


# ---------------------------------------------------------------- sculpting: one skin round softly blended forms

def ball(centre, radii, turn=None):
    """Egg shape. turn: its rotation."""
    cx, cy, cz = centre
    a, b, c = radii
    m = turn.transposed().to_3x3() if turn else None

    def f(x, y, z):
        x, y, z = x - cx, y - cy, z - cz
        if m:
            x, y, z = m @ Vector((x, y, z))
        x, y, z = x / a, y / b, z / c
        k = math.sqrt(x * x + y * y + z * z)
        g = math.sqrt((x / a) ** 2 + (y / b) ** 2 + (z / c) ** 2)
        return k * (k - 1) / g if g > 1e-9 else -min(a, b, c)
    return f


def limb(points):
    """Round limb through points (x, y, z, radius)."""
    bits = []
    for p, q in zip(points, points[1:]):
        d = [q[i] - p[i] for i in range(3)]
        bits.append((p, d, max(sum(v * v for v in d), 1e-12), q[3] - p[3]))

    def f(x, y, z):
        best = 9.0
        for p, d, n, grow in bits:
            u, v, w = x - p[0], y - p[1], z - p[2]
            t = min(1.0, max(0.0, (u * d[0] + v * d[1] + w * d[2]) / n))
            e = math.sqrt((u - d[0] * t) ** 2 + (v - d[1] * t) ** 2 + (w - d[2] * t) ** 2) - p[3] - grow * t
            best = e if e < best else best
        return best
    return f


def melt(a, b, k):
    """Union with a soft fillet of size k."""
    h = k - abs(a - b)
    return min(a, b) - (h * h / (4 * k) if h > 0 else 0)


def skin(f, low, high, cell, triangles, name, coat):
    """Mesh the surface f = 0 inside a box, thin it out to a triangle count, pull it back onto f and shade it by f."""
    n = [int((high[i] - low[i]) / cell / 4 + 1) * 4 for i in range(3)]
    at = lambda i, j, k: (low[0] + i * cell, low[1] + j * cell, low[2] + k * cell)
    value = {}

    def v(i, j, k):
        key = (i, j, k)
        if key not in value:
            value[key] = f(*at(i, j, k))
        return value[key]
    cells = []
    for i in range(0, n[0], 4):                              # skip big blocks far from the surface
        for j in range(0, n[1], 4):
            for k in range(0, n[2], 4):
                if abs(f(*at(i + 2, j + 2, k + 2))) < cell * 5.5:
                    cells += [(i + a, j + b, k + c) for a in range(4) for b in range(4) for c in range(4)]
    corner = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    spot, pts, faces = {}, [], []
    for i, j, k in cells:
        s = [v(i + a, j + b, k + c) for a, b, c in corner]
        if min(s) < 0 <= max(s):
            total, m = [0, 0, 0], 0
            for p in range(8):
                for bit in (1, 2, 4):
                    q = p | bit
                    if q != p and (s[p] < 0) != (s[q] < 0):
                        t = s[p] / (s[p] - s[q])
                        for x in range(3):
                            total[x] += corner[p][x] + (corner[q][x] - corner[p][x]) * t
                        m += 1
            spot[i, j, k] = len(pts)
            pts.append(at(i + total[0] / m, j + total[1] / m, k + total[2] / m))
    for i, j, k in list(spot):
        here = v(i, j, k) < 0
        for (di, dj, dk), ring in (((1, 0, 0), ((0, 0, 0), (0, -1, 0), (0, -1, -1), (0, 0, -1))),
                                   ((0, 1, 0), ((0, 0, 0), (0, 0, -1), (-1, 0, -1), (-1, 0, 0))),
                                   ((0, 0, 1), ((0, 0, 0), (-1, 0, 0), (-1, -1, 0), (0, -1, 0)))):
            if (v(i + di, j + dj, k + dk) < 0) != here:
                q = [spot.get((i + a, j + b, k + c)) for a, b, c in ring]
                if None not in q:
                    faces.append(tuple(q if here else q[::-1]))
    e = cell * .2

    def slope(x, y, z):
        return Vector((f(x + e, y, z) - f(x - e, y, z), f(x, y + e, z) - f(x, y - e, z), f(x, y, z + e) - f(x, y, z - e))) / (2 * e)

    def settle(mesh, times):
        for p in mesh.vertices:
            for _ in range(times):
                g = slope(*p.co)
                d = f(*p.co) / max(g.length_squared, .2)
                p.co -= g * max(-cell, min(cell, d))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(pts, [], faces)
    settle(mesh, 2)
    body = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(body)
    m = body.modifiers.new("thin", "DECIMATE")
    m.ratio = min(1.0, triangles / (2 * len(faces)))
    done = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    body.modifiers.clear()
    body.data = done
    done.name = name
    settle(done, 2)
    done.materials.clear()
    done.materials.append(coat.m)
    done.polygons.foreach_set("use_smooth", [True] * len(done.polygons))
    done.normals_split_custom_set_from_vertices([slope(*p.co).normalized() for p in done.vertices])
    return body


def egg(p, centre, radii, place=None):
    """In a material: rough distance to an egg shape, for painting it."""
    q = p.vec("MULTIPLY", p.vec("SUBTRACT", place or p.here, centre), tuple(1 / r for r in radii))
    return (p.vec("LENGTH", q, out=1) - 1.0) * min(radii)


# ---------------------------------------------------------------- old paint on cast concrete

def cast(c, seed, base, faded, chips=0.0, more=None, sheen=0.0, carve=0.0):
    """Hand-painted concrete that stood outside for thirty years. more: adds painted details, returns colour and what to spare."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.02, 3, .6, colour=True), (.5, .5, .5)), scale=.012)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine, sand = p.noise(.12, 2), p.noise(.028, 4, .62), p.noise(.007, 4, .68), p.noise(.0026, 2, .6)
    streak = p.noise(.014, 3, .55, (1, 1, .08))
    ridge = Value(p.t, p.here.s.node.outputs["Pointiness"])
    colour = p.mix(((broad - .5) * .9 + (mid - .5) * .5 + p.up * .22 + .5).smooth(.35, .80), base, faded)
    colour = p.mix(streak.smooth(.50, .66) * .30, colour, tuple(v * .45 for v in base))
    spare = None
    if more:
        colour, spare = more(p, colour, warp, mid, fine)
    grey = p.mix((mid * .5 + sand * .5).smooth(.40, .60), (.150, .142, .125), (.340, .325, .290))
    grey = p.mix(sand.smooth(.62, .68), grey, (.075, .070, .062))
    grey = p.mix(sand.smooth(.36, .31) * .6, grey, (.46, .44, .39))
    hurt = (mid - .5) * .95 + (fine - .5) * .75 + (broad - .5) * .75 + (ridge.smooth(.505, .56) - .2) * .22 + p.up.smooth(.3, 1.0) * .05 + chips
    hurt = hurt + p.lines(c.knocks, wobble)
    if spare is not None:
        hurt = hurt - spare * .35
    thin, gone = hurt.smooth(.095, .150), hurt.smooth(.150, .168)
    colour = p.mix(thin * .45, colour, p.mix(.5, faded, (.42, .40, .35)))
    colour = p.mix(gone, colour, grey)
    # moss sits in the creases and climbs from the ground
    shut = p.corners(.045)
    crease = shut.smooth(.86, .44)
    seam = shut.smooth(.66, .30)
    damp = (crease * 1.35 + (p.z * -1.0 + .20) * 1.4 + p.up.smooth(.2, .9) * .12 + (broad - .5) * .9 + .10).smooth(.14, .62)
    moss = damp * (mid * .45 + fine * .55).smooth(.40, .53)
    colour = p.mix((crease * .62).high(seam * .88), colour, (.034, .030, .020))
    colour = p.mix(moss * .86, colour, p.mix(fine.smooth(.38, .62), (.030, .047, .010), (.125, .160, .032)))
    lichen = p.noise(.022, 3, .7).smooth(.62, .645) * broad.smooth(.46, .56) * fine.smooth(.36, .50)
    colour = p.mix(lichen * .62, colour, p.mix(sand.smooth(.4, .6), (.36, .37, .28), (.52, .50, .38)))
    cut = p.lines(c.marks, p.here)
    colour = p.mix(cut * .55, colour, (.040, .034, .024))
    comb = p.noise(.0055, 2, .6, (1, 1, .10), bend=.4) if carve else mid
    if carve:                                                  # chisel lines along the locks
        colour = p.mix(comb.smooth(.47, .36) * .50, colour, (.085, .078, .062))
    rough = .66 - sheen + gone * .24 + moss * .2 + (fine - .5) * .16
    pores = p.noise(.0055, 1, .5).smooth(.70, .75)
    height = comb * carve + mid * .0014 + fine * .0004 + sand * (gone * .0006 + .0001) - gone * .0007 - cut * .0030 - pores * .0012 + moss * fine * .0030
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .5)


# ---------------------------------------------------------------- the gnome

def ground(d, z, floor, k=.006):
    return -melt(-d, -(floor - z), k)


foot, shaft = ball((.082, -.118, .078), (.054, .080, .046), Matrix.Rotation(math.radians(14), 3, "Z")), limb([(.082, -.055, .075, .050), (.080, -.012, .080, .051), (.078, .000, .122, .052)])
cuffs = limb([(.078, .001, .128, .0600), (.078, .001, .136, .0590)])


def boots(x, y, z):
    s = abs(x)
    d = melt(melt(foot(s, y, z), shaft(s, y, z), .035), cuffs(s, y, z), .008)
    return ground(d, z, .030)


def trousers(x, y, z):
    s = abs(x)
    return leg(s, y, z)


leg = limb([(.078, .003, .150, .0640), (.077, .004, .170, .0610), (.070, .008, .27, .080)])
belly, hem, chest = ball((0, -.018, .335), (.176, .160, .140)), ball((0, .000, .240), (.172, .146, .060)), ball((0, .012, .455), (.142, .116, .125))
arm = limb([(.128, .014, .500, .056), (.170, -.012, .425, .053), (.176, -.060, .368, .051), (.128, -.140, .352, .044)])
cuff = limb([(.120, -.150, .352, .049), (.114, -.157, .352, .049)])


def torso(x, y, z):
    d = melt(melt(belly(x, y, z), chest(x, y, z), .06), hem(x, y, z), .030)
    fold = math.cos(math.atan2(x, -y) * 9 + 1.1 * math.sin(x * 30)) * .0045 * max(0, min(1, (.262 - z) / .05))
    return d - fold


def coat(x, y, z):
    s = abs(x)
    return melt(torso(x, y, z), melt(arm(s, y, z), cuff(s, y, z), .008), .016)


def belt(x, y, z):
    level = .284 + y * .06
    return -melt(-(torso(x, y, z) - .0085), -(abs(z - level) - .021), .006)


BY = -.1735
buckle = limb([(-.030, BY, .248, .0062), (.030, BY, .248, .0062), (.030, BY - .002, .300, .0062), (-.030, BY - .002, .300, .0062), (-.030, BY, .248, .0062)])
prong = limb([(-.030, BY - .003, .274, .0052), (.026, BY - .006, .274, .0045)])

def on_belly(x, z, h):
    """Point h above the coat's front at (x, z)."""
    a, b = -.30, -.05
    for _ in range(26):
        m = (a + b) / 2
        a, b = (a, m) if coat(x, m, z) < 0 else (m, b)
    step = .004
    slope = Vector((coat(x + step, a, z) - coat(x - step, a, z), coat(x, a + step, z) - coat(x, a - step, z), coat(x, a, z + step) - coat(x, a, z - step))).normalized()
    return Vector((x, a, z)) + slope * h, slope


def hand(s, level, over):
    """One hand lying flat on the belly, fingers together, pointing past the middle. s: side, over: how far its fingers climb onto the other hand."""
    at = lambda x, z, h, r: (*on_belly(s * x, level + z, h)[0], r)
    middle, out = on_belly(s * .070, level, .0085)
    side = Vector((0, 0, 1)).cross(out).normalized()
    turn = Matrix((side, out, side.cross(out))).transposed().to_4x4()
    bits = [ball(middle, (.034, .0165, .0350), turn)]
    line = []
    for k, z in enumerate((-.0265, -.0088, .0090, .0262)):
        far = (-.018, -.031, -.034, -.024)[k]
        line.append(limb([at(.062, z * .95, .0100, .0125), at(.036, z * 1.02, .0110 + over * .35, .0124), at(.012, z + .002, .0110 + over, .0117),
                          at((far + .012) * .5, z + .003, .0108 + over, .0112), at(far, z + .003, .0085 + over, .0092)]))
    thumb = limb([at(.074, .024, .012, .0140), at(.056, .043, .012, .0126), at(.036, .050, .0115, .0108), at(.030, .050, .0110, .0095)])
    wrist = limb([(s * .120, -.150, .352, .031), (*(middle + Vector((s * .020, .010, 0))), .0225)])

    def f(x, y, z):
        d = 9.0
        for finger in line:
            d = melt(d, finger(x, y, z), .0022)
        return melt(melt(d, thumb(x, y, z), .005), melt(bits[0](x, y, z), wrist(x, y, z), .018), .008)
    return f


skull, jaw = ball((0, -.006, .612), (.096, .092, .100)), ball((0, -.030, .575), (.080, .074, .055))
cheek, nose, wings = ball((.046, -.080, .600), (.033, .026, .027)), ball((0, -.119, .611), (.0245, .0270, .0225)), ball((.017, -.104, .606), (.0125, .0130, .0110))
bridge, socket, eyeball = limb([(0, -.094, .655, .012), (0, -.112, .622, .016)]), ball((.037, -.106, .644), (.024, .020, .017)), ball((.0365, -.0765, .643), (.0210, .0165, .0165))
ear = ball((.099, -.004, .612), (.013, .022, .031))


def face(x, y, z):
    s = abs(x)
    d = melt(skull(x, y, z), jaw(x, y, z), .04)
    d = melt(melt(d, cheek(s, y, z), .020), bridge(x, y, z), .014)
    d = -melt(-d, socket(s, y, z), .012)
    d = melt(d, eyeball(s, y, z), .004)
    d = melt(melt(d, nose(x, y, z), .007), wings(s, y, z), .006)
    return melt(d, ear(s, y, z), .008)


cone = limb([(0, .000, .684, .106), (.001, .006, .738, .087), (.004, .012, .795, .064), (.013, .014, .855, .043), (.034, .006, .908, .028), (.064, -.008, .932, .0175)])


def hat(x, y, z):
    tilt = z - (.684 - .10 * y)
    r = math.sqrt(x * x + (y - .002) ** 2 * 1.06)
    rim = math.sqrt((r - .1030) ** 2 + (tilt * .80) ** 2) - .0165
    droop = .0035 * math.sin(z * 95 + 2.4 * math.atan2(y, x)) * max(0, min(1, (z - .75) / .06)) * max(0, min(1, (.90 - z) / .03))
    d = -melt(-(cone(x, y, z) - droop), tilt + .004, .004)
    return melt(d, rim, .012)


# beard, moustache and hair: strands laid side by side, as a sculptor would cut them
rnd = random.Random(9)
locks = [limb([(0, -.040, .575, .060), (0, -.080, .505, .050), (0, -.118, .440, .026)])]


def table(values, t):
    k = min(int(t * (len(values) - 1)), len(values) - 2)
    return values[k] + (values[k + 1] - values[k]) * (t * (len(values) - 1) - k)


for count, spread, reach, out, thick in ((10, 84, 1.0, .000, 1.0), (7, 60, .66, .010, .92)):
    for i in range(count):
        a = math.radians(-spread + 2 * spread * i / (count - 1) + rnd.uniform(-3, 3))
        side, front = math.sin(a), math.cos(a)
        end = reach * (1 - .42 * abs(side) ** 2) * rnd.uniform(.90, 1.05)
        ripple, lag, line = rnd.uniform(.005, .009), rnd.uniform(0, 1.2), []
        z0 = .562 + .070 * side * side                          # high at the ears, low under the lip
        for k in range(7):
            t = k / 6 * end
            wide = table((.092, .092, .082, .060, .030), t) + ripple * math.sin(k * 1.35 + lag) * k / 6 * (1 if i % 2 else -1)
            line.append((side * wide, -.010 - front * (.086 * (1 - t) + .030 * t + out + .005 * (i % 2)) - t * .122,
                         z0 + (.392 - z0) * t, (.0130, .0158, .0162, .0150, .0125, .0095, .0040)[k] * thick))
        locks.append(limb(line))
for i in range(11):                                            # hair at the back, below the hat
    a = math.radians(100 + 160 * i / 10)
    x, y = math.sin(a) * .096, -math.cos(a) * .094
    e = rnd.uniform(.50, .525)
    locks.append(limb([(x, y, .675, .017), (x * 1.09, y * 1.09, .600, .0185), (x * 1.02 + rnd.uniform(-.01, .01), y * 1.12, e, .0075)]))
curl = [limb([(.005, -.124, .590, .0120), (.030, -.137, .581, .0165), (.062, -.129, .567, .0145), (.088, -.112, .568, .0100), (.100, -.101, .586, .0068)]),
        limb([(.007, -.128, .580, .0105), (.028, -.141, .564, .0125), (.052, -.136, .548, .0095), (.071, -.124, .545, .0045)])]
brow = limb([(.013, -.110, .670, .0072), (.030, -.112, .6765, .0096), (.050, -.101, .674, .0090), (.069, -.084, .662, .0062)])


def hair(x, y, z):
    d = 9.0
    for f in locks:
        e = f(x, y, z)
        if e < d + .01:
            d = melt(d, e, .0028)
    s = abs(x)
    return d


def tash(x, y, z):
    s = abs(x)
    return melt(curl[0](s, y, z), curl[1](s, y, z), .005)


def base(x, y, z):
    r = math.sqrt((x / .212) ** 2 + ((y + .012) / .188) ** 2) + .02 * math.sin(3 * math.atan2(y, x) + 1)
    return -melt(-((r - 1) * .19), -max(z - .036, -z), .012)


STONE, LEATHER, CLOTH, WOOL, FLESH, WHITE, RED, GOLD, STRAP = [Coat(n) for n in ("Stone", "Leather", "Cloth", "Wool", "Flesh", "White", "Red", "Gold", "Strap")]
skin(base, (-.23, -.22, -.012), (.23, .20, .06), .0125, 300, "Base", STONE)
skin(boots, (-.16, -.22, .015), (.16, .08, .27), .0095, 700, "Boots", LEATHER)
skin(trousers, (-.17, -.10, .11), (.17, .11, .37), .013, 300, "Trousers", CLOTH)
skin(coat, (-.25, -.22, .16), (.25, .16, .60), .0100, 1320, "Coat", WOOL)
skin(belt, (-.21, -.21, .23), (.21, .18, .33), .0090, 420, "Belt", STRAP)
skin(lambda x, y, z: min(buckle(x, y, z), prong(x, y, z)), (-.045, -.195, .235), (.045, -.155, .315), .0036, 220, "Buckle", GOLD)
right, left = hand(-1, .345, 0), hand(1, .357, .0175)
skin(right, (-.16, -.25, .29), (.07, -.10, .43), .0052, 720, "RightHand", FLESH)
skin(left, (-.07, -.26, .29), (.16, -.10, .44), .0052, 720, "LeftHand", FLESH)
skin(face, (-.13, -.16, .50), (.13, .10, .73), .0070, 720, "Face", FLESH)
skin(lambda x, y, z: brow(abs(x), y, z), (-.085, -.13, .645), (.085, -.065, .695), .0040, 420, "Brows", WHITE)
skin(hat, (-.14, -.14, .63), (.14, .14, .96), .0090, 1140, "Hat", RED)
skin(hair, (-.13, -.21, .37), (.13, .13, .71), .0058, 1800, "Hair", WHITE)
skin(tash, (-.12, -.17, .52), (.12, -.08, .61), .0046, 660, "Moustache", WHITE)


def features(p, colour, warp, mid, fine):
    """Eyes, cheeks and nose, all brushed on flat."""
    s = p.node("ShaderNodeCombineXYZ")
    for slot, item in zip(s.inputs, (p.x.op("ABSOLUTE"), p.y, p.z)):
        put(p.t, slot, item)
    at = p.vec("ADD", Value(p.t, s.outputs[0]), p.vec("SCALE", warp, scale=.06))
    true = p.vec("ADD", p.here, p.vec("SCALE", warp, scale=.06))

    def spot(centre, size, soft, place=at):
        q = p.vec("MULTIPLY", p.vec("SUBTRACT", place, centre), tuple(1 / v for v in size))
        return p.vec("LENGTH", q, out=1).smooth(1 + soft, 1 - soft)
    blush = spot((.050, -.100, .600), (.030, .04, .026), .7).high(spot((0, -.135, .610), (.028, .04, .026), .6))
    colour = p.mix(blush * .55, colour, (.420, .110, .075))
    lid = spot((.0365, -.09, .6410), (.0200, .05, .0130), .07)
    ball_ = spot((.0365, -.09, .6400), (.0175, .05, .0108), .07) * p.z.smooth(.6478, .6462)
    colour = p.mix(lid, colour, (.150, .066, .042))
    colour = p.mix(ball_, colour, (.640, .620, .540))
    front = p.y.smooth(-.06, -.07)
    for sx in (-1, 1):
        look = sx * .0355 + .0022
        colour = p.mix(spot((look, -.09, .6405), (.0090, .05, .0092), .08, true) * ball_, colour, (.060, .150, .240))
        colour = p.mix(spot((look, -.09, .6405), (.0048, .05, .0050), .10, true) * ball_, colour, (.010, .010, .012))
        colour = p.mix(spot((look - .0026, -.09, .6432), (.0017, .05, .0017), .2, true) * ball_, colour, (.70, .70, .66))
    return colour, lid * front + blush * .3


for x in (-1, 1):                                              # sleeve creases, coat hem and the front edge
    WOOL.mark((x * .215, -.030, .400), (x * .165, -.085, .405), .006)
    WOOL.mark((x * .222, -.045, .372), (x * .170, -.100, .385), .006)
    WOOL.mark((x * .185, .000, .455), (x * .150, -.060, .450), .006)
    LEATHER.mark((x * .040, -.17, .046), (x * .135, -.18, .046), .005)
    LEATHER.mark((x * .135, -.18, .046), (x * .140, -.02, .046), .005)
    LEATHER.mark((x * .060, -.105, .125), (x * .108, -.100, .125), .005)
WOOL.mark((0, -.19, .200), (0, -.18, .470), .0055)
RED.knock((.064, -.012, .932), .022, .5)
RED.knock((-.10, -.05, .690), .030, .22)
WOOL.knock((.16, -.06, .34), .05, .2)
WOOL.knock((-.10, -.12, .24), .04, .2)
FLESH.knock((0, -.147, .608), .010, .28)
LEATHER.knock((.085, -.195, .085), .035, .32)
LEATHER.knock((-.09, -.19, .07), .028, .26)
cast(STONE, 3, (.090, .115, .045), (.180, .190, .095), chips=.13)
cast(LEATHER, 11, (.034, .026, .020), (.100, .084, .068), chips=-.05, sheen=.12)
cast(CLOTH, 19, (.115, .066, .032), (.215, .150, .092), chips=-.02)
cast(WOOL, 27, (.028, .085, .205), (.130, .215, .315), chips=-.025)
cast(FLESH, 35, (.510, .255, .160), (.590, .390, .275), chips=-.08, more=features)
cast(WHITE, 43, (.520, .490, .410), (.640, .620, .550), chips=-.065, carve=.0045)
cast(RED, 51, (.390, .034, .022), (.480, .145, .095), chips=-.02)
cast(GOLD, 59, (.470, .270, .045), (.520, .380, .150), chips=.0, sheen=.15)
cast(STRAP, 67, (.026, .020, .016), (.090, .076, .062), chips=-.02, sheen=.10)
