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



# ---------------------------------------------------------------- the tub

rnd = random.Random(58)
ENAMEL, FOOT, BRASS, IRON = Coat("Enamel"), Coat("Feet"), Coat("Brass"), Coat("Nails")
PLANK, BAR = Coat("Planks"), Coat("Bars")
COUNT = 60


def oval(a, b, z):
    """One ring of the tub: a rounded oblong."""
    pts = []
    for i in range(COUNT):
        c, s = math.cos(math.tau * i / COUNT), math.sin(math.tau * i / COUNT)
        pts.append((math.copysign(abs(c) ** .72, c) * a, math.copysign(abs(s) ** .80, s) * b, z))
    return pts


outside = [(.33, .150, .128), (.430, .215, .136), (.505, .262, .162), (.556, .296, .215), (.590, .322, .300), (.612, .340, .420), (.624, .350, .540), (.630, .355, .578)]
roll = [(.6335, .358, .5835), (.652, .377, .5815), (.668, .393, .5880), (.675, .400, .6010), (.668, .393, .6145), (.652, .377, .6200), (.632, .357, .6165)]
inside = [(.617, .342, .600), (.609, .334, .540), (.597, .325, .420), (.575, .307, .300), (.541, .281, .225), (.490, .247, .178), (.415, .200, .156), (.30, .13, .150)]
tub = loft([oval(*r) for r in outside + roll + inside], "Tub", ENAMEL, angle=60)
spare(tub, lambda c, n: n.z < -.75 and c.z < .3, .5)

# drain with its brass collar and a stub of chain, overflow plate
def clear(x, y, z):
    """About how far a point lies outside the tub wall."""
    rows = outside
    if z <= rows[0][2]:
        return 9.0
    for q, w in zip(rows, rows[1:]):
        if z <= w[2]:
            k = (z - q[2]) / (w[2] - q[2])
            a, b = q[0] + (w[0] - q[0]) * k, q[1] + (w[1] - q[1]) * k
            return ((abs(x / a) ** (2 / .72) + abs(y / b) ** (2 / .80)) ** .38 - 1) * b
    return 9.0


def flat_ring(centre, r, thick, name, coat, way="Z", count=16):
    x, y, z = centre
    path = []
    for i in range(count):
        c, s = r * math.cos(math.tau * i / count), r * math.sin(math.tau * i / count)
        path.append((x + c, y + s, z) if way == "Z" else (x, y + c, z + s))
    return tube(path, thick, name, coat, sides=6, closed=True)


flat_ring((.22, 0, .1520), .026, .0050, "Drain", BRASS)
flat_ring((.598, 0, .470), .027, .0050, "Overflow", BRASS, "X")
DARK = [((.22, 0, .150), (.22, 0, .150), .025, 1.0), ((.603, 0, .470), (.603, 0, .470), .026, 1.0)]

# four cast feet: a leaf against the tub, an S-shaped leg, a paw with four toes
for sx in (-1, 1):
    for sy in (-1, 1):
        out = Vector((.80, .60, 0))
        side = Vector((-.60, .80, 0))
        base = Vector((.420, .222, 0))
        spot = lambda d, w, z: base + out * d + side * w + Vector((0, 0, z))
        leaf = limb([(*spot(-.030, 0, .235), .030), (*spot(.004, 0, .205), .043), (*spot(.034, 0, .160), .037)])
        leg = limb([(*spot(.034, 0, .165), .036), (*spot(.056, 0, .125), .029), (*spot(.052, 0, .082), .021), (*spot(.044, 0, .050), .023)])
        paw = ball(spot(.052, 0, .030), (.043, .043, .029))
        toes = []
        for w in (-.031, -.0105, .0105, .031):
            reach = .096 - abs(w) * .55
            toes.append(limb([(*spot(.056, w * .75, .036), .0135), (*spot(reach - .012, w * 1.05, .029), .0132), (*spot(reach, w * 1.1, .014), .0125), (*spot(reach + .003, w * 1.12, .006), .0060)]))
        curl = [limb([(*spot(.018, w, .205), .0125), (*spot(.044, w * 1.25, .172), .0110), (*spot(.060, w * .9, .140), .0085)]) for w in (-.028, .028)]

        def foot(x, y, z):
            x, y = x * sx, y * sy
            d = melt(melt(leaf(x, y, z), leg(x, y, z), .012), paw(x, y, z), .014)
            for t in toes:
                d = melt(d, t(x, y, z), .0045)
            for t in curl:
                d = melt(d, t(x, y, z), .004)
            return max(d, -z, -clear(x * sx, y * sy, z) - .007)

        lo = [min(sx * .37, sx * .555), min(sy * .17, sy * .375), -.012]
        hi = [max(sx * .37, sx * .555), max(sy * .17, sy * .375), .285]
        skin(foot, lo, hi, .0068, 640, "Foot", FOOT)

# where the enamel has been knocked off, and the rust that ran from it
def on_wall(t, z, inner=False):
    """Point on the wall at angle t and height z."""
    rows = [r for r in (inside if inner else outside) if .16 < r[2] < .59]
    rows.sort(key=lambda r: r[2])
    for p, q in zip(rows, rows[1:]):
        if p[2] <= z <= q[2]:
            k = (z - p[2]) / (q[2] - p[2])
            a, b = p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k
            break
    c, s = math.cos(t), math.sin(t)
    return Vector((math.copysign(abs(c) ** .72, c) * a, math.copysign(abs(s) ** .80, s) * b, z))


for t, z, r, long, inner in ((-1.95, .47, .046, .26, 0), (-1.20, .52, .026, .30, 0), (-.72, .36, .040, .16, 0), (-2.65, .30, .036, .12, 0), (.25, .50, .034, .28, 0), (1.2, .40, .046, .20, 0),
                             (2.1, .53, .030, .30, 0), (2.9, .45, .038, .22, 0), (-1.62, .25, .030, .08, 0), (1.75, .44, .030, .20, 1), (.9, .52, .020, .30, 1), (-1.9, .46, .026, .24, 1), (3.0, .38, .034, .16, 1)):
    at = on_wall(t, z, inner)
    ENAMEL.knocks.append((at, at + Vector((rnd.uniform(-.02, .02), 0, rnd.uniform(-.02, .02))), r, 1.0))
    ENAMEL.run(at, long, rnd.uniform(.016, .030), 1.2)
    if long > .2:
        ENAMEL.run(at + Vector((.018 * math.sin(t), -.018 * math.cos(t), 0)), long * .6, .008, .8)
for t in (-2.2, -1.72, -1.05, -.4, .5, 1.5, 2.45, 3.1):        # chips along the rim
    c, s = math.cos(t), math.sin(t)
    at = Vector((math.copysign(abs(c) ** .72, c) * .670, math.copysign(abs(s) ** .80, s) * .395, .606))
    ENAMEL.knocks.append((at - Vector((-s, c, 0)) * rnd.uniform(.005, .05), at + Vector((-s, c, 0)) * rnd.uniform(.005, .05), rnd.uniform(.014, .024), 1.0))
    ENAMEL.run(on_wall(t, .575), rnd.uniform(.10, .30), rnd.uniform(.008, .016), .8)
ENAMEL.run((.603, 0, .445), .28, .020, 1.0)

# ---------------------------------------------------------------- rough boards nailed over it
before = set(bpy.context.scene.objects)
y = -.425
widths = (.171, .158, .182, .163, .176)
for k, w in enumerate(widths):
    gap = rnd.uniform(.006, .014) if k < 4 else 0
    a, b = -.700 + rnd.uniform(0, .022), .700 - rnd.uniform(0, .022)
    if k == 1:
        b = .700
    if k == 3:
        a = -.700
    lo, hi = y, y + w - gap
    outline = [(a, lo), (b, lo), (b + (0 if k != 4 else -.03), hi), (a, hi)]
    if k == 0:                                               # a corner has split off
        outline = [(a, lo), (b - .115, lo), (b - .080, lo + .022), (b - .062, lo + .026), (b - .018, lo + .060), (b, lo + .066), (b, hi), (a, hi)]
    turn = Matrix.Translation((0, (lo + hi) / 2, .636)) @ Matrix.Rotation(rnd.uniform(-.005, .005), 4, "Z") @ Matrix.Rotation(rnd.uniform(-.004, .004), 4, "X") @ Matrix.Translation((0, -(lo + hi) / 2, -.636))
    body = grained(prism(outline, .6225, .6495, "Z", f"Plank{k}", PLANK, at=turn, bevel=.0035, steps=1), 0)
    spare(body, lambda c, n: n.z < -.6, .4)
    y += w
for x in (-.44, .43):
    turn = Matrix.Rotation(rnd.uniform(-.025, .025), 4, "Z")
    bar = grained(box((.094, .820, .0300), (x, 0, .6645), "Bar", BAR, turn, bevel=.004, steps=1), 1)
    spare(bar, lambda c, n: n.z < -.6, .3)
    y = -.425
    for w in widths:
        for d in (-.026, .024):
            nail((x + d + rnd.uniform(-.01, .01), y + w * rnd.uniform(.25, .7), .6795), (0, 0, 1), IRON, .0068)
        BAR.knocks.append(((x, y + w / 2, .68), (x + .02, y + w / 2 + .03, .68), .030, rnd.uniform(.4, .9)))
        y += w
joined(before, "Lid", (0, .40, .62))


# ---------------------------------------------------------------- materials
def enamel(c, seed):
    """Old white bath enamel over cast iron: yellowed, crazed, chipped to black iron and rust."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.022, 4, .65, colour=True), (.5, .5, .5)), scale=.034)
    wobble = p.vec("ADD", p.here, warp)
    broad, mid, fine = p.noise(.18, 2), p.noise(.035, 4, .62), p.noise(.007, 4, .68)
    down = p.noise(.020, 3, .55, (1, 1, .06))
    colour = p.mix((broad * .6 + mid * .4).smooth(.36, .64), (.560, .535, .455), (.690, .680, .620))
    inner = p.vec("LENGTH", p.vec("MULTIPLY", p.here, (1 / .62, 1 / .347, 0)), out=1)
    # stains: dirt washed down, a scum line inside, algae low
    wash = down.smooth(.50, .66) * (mid * .5 + broad * .5).smooth(.40, .56)
    colour = p.mix(wash * .42, colour, (.300, .230, .120))
    level = p.z + (mid - .5) * .10 + (broad - .5) * .16 + (down - .5) * .10
    low = level.smooth(.40, .20)
    algae = low * (mid * .5 + fine * .3 + down * .2).smooth(.36, .49)
    colour = p.mix(low * .62, colour, (.140, .125, .062))
    colour = p.mix(algae * .90, colour, p.mix(fine.smooth(.38, .62), (.034, .052, .012), (.110, .140, .034)))
    hit = p.lines(c.knocks, wobble) + (mid - .5) * .55 + (fine - .5) * .45 + (broad - .5) * .30
    halo, chip, core = hit.smooth(.17, .42), hit.smooth(.345, .365), hit.smooth(.44, .56)
    colour = p.mix(halo * .72, colour, p.mix(fine.smooth(.4, .6), (.300, .140, .042), (.420, .235, .085)))
    bare = p.mix(core, p.mix(fine.smooth(.4, .6), (.018, .018, .021), (.045, .043, .043)), oxide(p, fine))
    colour = p.mix(chip, colour, bare)
    hole = p.lines(DARK, p.here).smooth(.10, .5)
    colour = p.mix(hole, colour, (.006, .006, .005))
    rough = .24 + wash * .18 + low * .22 + algae * .22 + halo * .2 + chip * .42 + (fine - .5) * .14 + (mid - .5) * .16
    height = mid * .0007 + broad * .003 - chip * .0016 + core * fine * .0014 + algae * fine * .0010
    p.up = p.x * 0.0                                         # wiped by spray: no thick salt on the rim
    p.corners = lambda reach, samples=24: p.x * 0.0 + 1.0    # nor a black line where the boards rest
    weathered(p, c, colour, p.x * 0.0, rough, height, wobble, .5)


enamel(ENAMEL, 5.0)
zinc(FOOT, 71, (.150, .135, .120), (.050, .043, .038), rust=6.0, gloss=-.10)
zinc(BRASS, 83, (.330, .235, .095), (.095, .085, .050), rust=.4)
zinc(IRON, 44, (.20, .185, .17), (.070, .058, .050), rust=6.0, gloss=-.05)
pine(PLANK, 12.0, 0)
pine(BAR, 25.0, 1)
