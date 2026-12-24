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


# ---------------------------------------------------------------- the duck

BILL = (((0, -.339, .632), (.112, .094, .030), -16), ((0, -.318, .572), (.082, .074, .024), 17))
EYE = Vector((.121, -.281, .728))

up, down = [ball(c, r, Matrix.Rotation(math.radians(t), 3, "X")) for c, r, t in BILL]
torso, breast, rump = ball((0, .035, .245), (.282, .350, .262)), ball((0, -.130, .262), (.248, .225, .245)), ball((0, .215, .300), (.215, .185, .170))
fin = limb([(0, -.060, -.012, .046), (0, .050, -.006, .045), (0, .120, .004, .036), (0, .165, .014, .026), (0, .192, .024, .016)])


def tail(x, y, z):
    """Broad flat tail swept up from the rump: a round limb, widened sideways."""
    y, z = y - .262, z - .412
    return fin(x * .40, (y + z) * .7071, (z - y) * .7071)


head, crown = ball((0, -.115, .668), (.208, .212, .202)), ball((0, -.125, .600), (.196, .205, .150))
neck = limb([(0, -.085, .40, .175), (0, -.105, .58, .165)])
lean = Matrix.Rotation(math.radians(-17), 3, "X")
wing, tip = ball((.258, .080, .315), (.042, .200, .108), lean), limb([(.252, .16, .345, .052), (.250, .270, .412, .020)])
hollow = limb([(.088, -.362, .600, .002), (.050, -.386, .601, .013), (0, -.408, .602, .018), (-.050, -.386, .601, .013), (-.088, -.362, .600, .002)])


def duck(x, y, z):
    s = abs(x)
    d = melt(melt(torso(x, y, z), breast(x, y, z), .12), rump(x, y, z), .10)
    d = melt(d, tail(x, y, z), .070)
    d = melt(d, neck(x, y, z), .09)
    d = melt(d, melt(head(x, y, z), crown(x, y, z), .06), .055)
    d = melt(d, melt(wing(s, y, z), tip(s, y, z), .05), .026)
    lips = melt(up(x, y, z), down(x, y, z), .010)
    d = melt(d, lips, .022)
    d = -melt(-d, hollow(x, y, z), .010)
    floor = -z                                           # moulded flat to stand on, with a rounded edge
    return -melt(-d, -floor, .018) if z < .10 else d


vinyl = Coat("Vinyl")
skin(duck, (-.34, -.48, -.03), (.34, .46, .90), .0125, 5850, "Duck", vinyl)

p = Paint(vinyl.m, 4.0)
warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03, 3, .6, colour=True), (.5, .5, .5)), scale=.018)
wobble = p.vec("ADD", p.here, warp)
broad, mid, fine, dust = p.noise(.22, 2), p.noise(.045, 4, .62), p.noise(.009, 4, .68), p.noise(.0032, 2, .6)
side = p.x.op("ABSOLUTE")
mirror = p.node("ShaderNodeCombineXYZ")
for slot, item in zip(mirror.inputs, (side, p.y, p.z)):
    put(p.t, slot, item)
mirror = Value(p.t, mirror.outputs[0])

# sun has bleached the top, the shaded lower half kept its colour
sun = (p.up * .32 + p.z * .42 + (broad - .5) * .9 + (mid - .5) * .35).smooth(.05, .62)
yellow = p.mix(sun, (.690, .330, .012), (.735, .520, .135))
yellow = p.mix((mid * .5 + broad * .5).smooth(.47, .36) * .30, yellow, (.520, .235, .012))
# beak, sprayed by hand so its edge wanders a little
place = p.vec("ADD", p.here, p.vec("SCALE", warp, scale=.22))
bill = None
for c, r, turn in BILL:
    t = math.radians(turn)
    rel = p.vec("SUBTRACT", place, c)
    split = p.node("ShaderNodeSeparateXYZ")
    put(p.t, split.inputs[0], rel)
    x, y, z = (Value(p.t, o) for o in split.outputs)
    q = p.node("ShaderNodeCombineXYZ")
    for slot, item in zip(q.inputs, (x, y * math.cos(t) + z * math.sin(t), z * math.cos(t) - y * math.sin(t))):
        put(p.t, slot, item)
    d = egg(p, (0, 0, 0), r, Value(p.t, q.outputs[0]))
    bill = d if bill is None else bill.low(d)
mouth = p.lines([((.088, -.335, .601), (0, -.375, .603), .052, 1.0), ((-.088, -.335, .601), (0, -.375, .603), .052, 1.0)], p.here)
bill = (bill.smooth(.0072, .0052)).high(mouth.smooth(.35, .5))
spray = (mid * .6 + broad * .4)
orange = p.mix(spray.smooth(.38, .62), (.560, .098, .010), (.640, .190, .042))
colour = p.mix(bill, yellow, orange)

# eyes: flat paint, a white oval, a black pupil looking slightly forward, a small highlight
def spot(centre, wide, high, soft=.03):
    away = p.vec("MULTIPLY", p.vec("SUBTRACT", p.vec("ADD", mirror, p.vec("SCALE", warp, scale=.07)), tuple(centre)), (1 / wide, 1 / wide, 1 / high))
    return p.vec("LENGTH", away, out=1).smooth(1.0 + soft, 1.0 - soft)
white, black, glint = spot(EYE, .050, .060), spot(EYE + Vector((-.006, -.006, -.003)), .034, .043), spot(EYE + Vector((-.012, -.014, .019)), .0115, .013, .08)
flake = ((mid - .5) * .8 + (fine - .5) * .9 + (dust - .5) * .2).smooth(.330, .350)      # thin paint has flaked in places
eye = white * (1.0 - flake * .9)
colour = p.mix(eye, colour, p.mix(mid.smooth(.4, .6), (.600, .575, .480), (.720, .700, .620)))
colour = p.mix(black * (1.0 - flake), colour, (.011, .011, .013))
colour = p.mix(glint * (1.0 - flake), colour, (.64, .62, .55))

# relief moulded into the skin: feathers on wings and tail, the seam where the two halves met
grooves = []
flat = p.vec("MULTIPLY", mirror, (0, 1, 1))              # feathers end in three scallops along the wing
for bend in (((.000, .243), (.075, .240), (.140, .262), (.190, .300), (.222, .345)),
             ((.010, .290), (.080, .292), (.145, .316), (.195, .350), (.236, .388)),
             ((.040, .345), (.100, .350), (.155, .368), (.205, .394), (.250, .418))):
    for k, (a, b) in enumerate(zip(bend, bend[1:])):
        grooves.append(((0, *a), (0, *b), .0125, (.30, .75, 1.0, .85)[k]))
cut = p.lines(grooves, flat) * side.smooth(.215, .262)
grooves = []
for (a, b), (e, f) in (((.0, .420), (.0, .553)), ((.046, .415), (.024, .545)), ((.088, .405), (.050, .522))):      # tail feathers, seen from front and back
    grooves.append(((a, 0, b), (e, 0, f), .0085, 1.0))
fade = (p.z + (side * -.15)).smooth(.405, .455) * (p.z + side * .45).smooth(.560, .515)
cut = cut.high(p.lines(grooves, p.vec("MULTIPLY", mirror, (1, 0, 1))) * p.y.smooth(.30, .335) * fade)
seam = side.smooth(.0030, .0012)
trace = side.smooth(.010, .002)
scuffs = [((0, -.13, .868), (0, .02, .845), .05, .22), ((.19, -.17, .74), (.2, -.12, .70), .05, .2), ((-.2, -.1, .70), (-.2, -.02, .66), .06, .24),
          ((0, .40, .55), (0, .41, .56), .03, .22), ((.30, .05, .36), (.29, .2, .39), .035, .16), ((-.30, .0, .34), (-.29, .16, .38), .035, .16),
          ((.08, -.43, .64), (-.08, -.43, .64), .022, .34), ((.05, -.395, .56), (-.05, -.395, .56), .02, .26), ((0, -.35, .27), (.1, -.33, .22), .07, .2), ((-.24, -.2, .2), (-.2, -.28, .16), .06, .22)]
hurt = (mid - .5) * .55 + (fine - .5) * .55 + (broad - .5) * .3 + p.lines(scuffs, wobble)
scuff = hurt.smooth(.13, .25)
colour = p.mix(scuff * .42, colour, p.mix(bill, (.740, .590, .290), (.640, .330, .170)))
gouge = hurt.smooth(.285, .305)
colour = p.mix(gouge * .62, colour, (.150, .082, .022))
hair = p.noise(.005, 2, .5, (1, .03, 1), bend=.7).high(p.noise(.005, 2, .5, (.05, 1, .3), bend=.9)).smooth(.63, .74) * broad.smooth(.44, .56)
colour = p.mix(hair * .26, colour, (.360, .215, .055))
colour = p.mix((cut.smooth(.25, 1.0) * (mid * .4 + .16)).high(trace * mid.smooth(.38, .56) * .50), colour, (.165, .095, .022))

# grime washed down from the top, green slime and a brown float line below
down = p.noise(.020, 3, .55, (1, 1, .07))
wash = down.smooth(.53, .68) * (mid * .5 + broad * .5).smooth(.42, .56) * p.up.smooth(.75, .1)
colour = p.mix(wash * .34, colour, (.180, .125, .045))
wave = p.z + (mid - .5) * .16 + (broad - .5) * .22 + (fine - .5) * .05 + (down - .5) * .10
line = wave.smooth(.215, .185) * wave.smooth(.120, .165)
low = wave.smooth(.235, .060)
crust = wave.smooth(.300, .235) * wave.smooth(.185, .225) * (fine * .6 + dust * .4).smooth(.46, .56)
algae = low * (mid * .45 + fine * .35 + down * .2).smooth(.40, .55)
colour = p.mix(crust * broad.smooth(.40, .60) * .42, colour, (.640, .600, .480))
colour = p.mix(line * .34, colour, (.150, .088, .024))
colour = p.mix(algae * .82, colour, p.mix(fine.smooth(.38, .62), (.030, .046, .010), (.105, .128, .028)))
speck = p.noise(.0065, 2, .5).smooth(.66, .69) * broad.smooth(.44, .58)               # black mildew
colour = p.mix(speck * .75, colour, (.040, .034, .018))

rough = .42 + sun * .13 + scuff * .16 + algae * .18 + crust * .2 + (fine - .5) * .16 - (black + bill * .3) * .06 + hair * .08
dent = p.noise(.30, 1, .4)
height = dent * .010 + mid * .0007 + fine * .00014 - cut * .0065 + seam * .0016 - gouge * .0004 + algae * fine * .0010 + eye * .00012 + speck * .0001
weathered(p, Coat("Plain"), colour, p.x * 0.0, rough, height, wobble, .6)
