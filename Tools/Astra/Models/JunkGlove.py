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


# ---------------------------------------------------------------- helpers for the odd finds

def begin(c, seed, size=1.0):
    """Paint with the usual clouds: paint, wobbling place, broad, mid, fine, dust."""
    p = Paint(c.m, seed)
    warp = p.vec("SCALE", p.vec("SUBTRACT", p.noise(.03 * size, 3, .6, colour=True), (.5, .5, .5)), scale=.016 * size)
    return p, p.vec("ADD", p.here, warp), p.noise(.17 * size, 2), p.noise(.036 * size, 4, .62), p.noise(.008, 4, .68), p.noise(.0032, 2, .6)


def bent(points, steps=4):
    """More points along a soft curve through the given ones (any number of values each)."""
    out = []
    for i in range(len(points) - 1):
        a, b, c, d = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, len(points) - 1)]
        for k in range(steps):
            t = k / steps
            out.append(tuple(.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - s) * t * t + (3 * q - o - 3 * r + s) * t ** 3) for o, q, r, s in zip(a, b, c, d)))
    return out + [tuple(points[-1])]


def join(p, x, y, z=0.0):
    node = p.node("ShaderNodeCombineXYZ")
    for slot, item in zip(node.inputs, (x, y, z)):
        put(p.t, slot, item)
    return Value(p.t, node.outputs[0])


def chance(a, b, k=0.0):
    """One random number, 0 to 1, for each pair of whole numbers."""
    return ((a * 12.9898 + b * 78.233 + k).op("SINE") * 4375.85).op("FRACT")


def shingles(p, along, across):
    """Moulded feathers in overlapping rows. along, across in feathers. Returns height, shadow under the tips, own tone."""
    row = along.op("FLOOR")
    v = along - row

    def tip(line):
        shift = across + (line * .5).op("FRACT")
        column = shift.op("FLOOR")
        u = shift - column - .5
        own = chance(line, column)
        return u * u * -1.7 + .66 + (own - .5) * .12, own
    reach, tone = tip(row - 1.0)
    own_reach, own_tone = tip(row)
    gap = reach - v
    covered = gap.smooth(-.05, .05)
    left = gap * covered + (own_reach + 1.0 - v) * (1.0 - covered)
    shadow = (1.0 - covered) * gap.smooth(-.34, 0.0)
    return 1.0 - left * .6 - shadow * .3, shadow, tone * covered + own_tone * (1.0 - covered)


def enamel(c, seed, light, dark, chips=.0):
    """Old paint on steel, chipped to rust."""
    p, wobble, broad, mid, fine, dust = begin(c, seed)
    colour = p.mix((mid * .5 + broad * .5).smooth(.36, .64), dark, light)
    hurt = p.lines(c.edges, wobble) + (mid - .5) * .8 + (fine - .5) * .6 + (broad - .5) * .4 + chips
    bare = hurt.smooth(.24, .26)
    colour = p.mix(hurt.smooth(.14, .24) * .4, colour, tuple(v * 2.2 + .03 for v in light))
    colour = p.mix(bare, colour, oxide(p, fine))
    weathered(p, c, colour, p.x * 0.0, .46 + bare * .4 + (fine - .5) * .2, fine * .0002 - bare * .0004 + bare * fine * .0006, wobble, .6)


# ---------------------------------------------------------------- the glove on its spring

rnd = random.Random(44)
RED, WHITE, STEEL, LACE = Coat("Leather"), Coat("Cuff"), Coat("Spring"), Coat("Laces")

# spring: closed coils at both ends, open between
path, turns, per = [], 7.5, 17
z = .0115
for i in range(int(turns * per) + 1):
    t = i / per
    a = math.tau * t - math.pi / 2
    r = .104 - .010 * t / turns
    path.append((r * math.cos(a) + .004 * math.sin(t * .9), r * math.sin(a), z))
    open_ = min(1, max(0, (t - .55) / .5), max(0, (turns - .55 - t) / .5))
    z += (.022 * (1 - open_) + .1005 * open_) / per
top = path[-1][2]
grow = (.665 - .0115) / (top - .0115)
path = [(x, y, .0115 + (h - .0115) * grow) for x, y, h in path]
tube(path, .0112, "Spring", STEEL, sides=7)

fist = ball((-.018, .016, 1.035), (.172, .128, .165))
back = ball((-.020, .042, .930), (.128, .098, .130))
fingers = ball((-.024, -.062, 1.030), (.158, .112, .112))
palm = ball((-.015, -.045, .885), (.110, .080, .085))
thumb = limb(bent([(.070, -.020, .850, .056), (.126, -.066, .910, .061), (.134, -.108, .972, .059), (.104, -.132, 1.030, .053), (.066, -.140, 1.066, .044)], 3))
wrist = limb([(-.010, .006, .80, .098), (-.012, .008, .88, .106)])
fold = limb([(-.20, -.070, .945, .003), (-.13, -.128, .934, .012), (-.03, -.140, .929, .016), (.07, -.134, .932, .014)])


def glove(x, y, z):
    d = melt(melt(fist(x, y, z), back(x, y, z), .06), fingers(x, y, z), .075)
    d = melt(d, melt(palm(x, y, z), wrist(x, y, z), .05), .022)
    d = -melt(-d, y + .134 + .10 * (z - 1.0) + .25 * x * x, .045)          # the flat palm side
    d = -melt(-d, fold(x, y, z), .020)
    d = melt(d, thumb(x, y, z), .012)
    return max(d, .800 - z)


skin(glove, (-.22, -.23, .78), (.25, .19, 1.22), .0100, 3950, "Glove", RED)
# padded cuff, open below, with a disc the spring is bolted to
def hoop(r, z, d=0.0):
    return [((r + .003 * math.sin(3 * a + z * 30)) * math.cos(a) * 1.03 - .008, (r + .002 * math.cos(2 * a)) * math.sin(a) * .97 + .005 * (z > .7), z) for a in (math.tau * i / 34 for i in range(34))]


loft([hoop(.090, .668), hoop(.106, .655), hoop(.117, .652), hoop(.1235, .660), hoop(.1240, .674), hoop(.1195, .686), hoop(.1215, .720), hoop(.1215, .765), hoop(.1185, .792), hoop(.1220, .802), hoop(.1215, .815), hoop(.1100, .822)], "Cuff", WHITE, angle=75)
# laces over a slit at the front
def on_cuff(x, z, lift=.004):
    a = math.asin(max(-1, min(1, (x + .008) / .1252)))
    return (x, -(.1215 + lift) * math.cos(a) * .97 + .004, z)


levels = [.698, .726, .754, .782]
for i, h in enumerate(levels):
    for s in (-1, 1):
        x = s * .026 - .008
        q = on_cuff(x, h, .0015)
        tube([(q[0] + .0055 * math.cos(math.tau * k / 8), q[1] - .0008, q[2] + .0055 * math.sin(math.tau * k / 8)) for k in range(8)], .0017, "Eyelet", STEEL, sides=4, closed=True)
    if i < 3:
        for s in (-1, 1):
            lift = .0055 if s > 0 else .0095
            tube([on_cuff(-s * .026 - .008, h, .0025), on_cuff(-s * .013 - .008, h + .007, lift), on_cuff(-.008, h + .014, lift), on_cuff(s * .013 - .008, h + .021, lift), on_cuff(s * .026 - .008, levels[i + 1], .0025)], .0040, "Lace", LACE, sides=5, squash=.6)
for s, tail in ((-1, .060), (1, .088)):
    tube([on_cuff(s * .026 - .008, .698, .003), on_cuff(s * .030 - .008, .684, .0095), on_cuff(s * .036 - .008, .665, .010), (s * .040 - .008, -.134, .640), (s * .034 - .008, -.131, .652 - tail)], .0040, "End", LACE, sides=5, squash=.6)


def hide(c, seed, light, dark, bare, seams=(), bands=()):
    """Cracked padded leather. bare: colour under the worn surface. seams: stitched lines."""
    p, wobble, broad, mid, fine, dust = begin(c, seed)
    ridge = Value(p.t, p.here.s.node.outputs["Pointiness"])
    pores = p.node("ShaderNodeTexVoronoi")
    put(p.t, pores.inputs["Vector"], wobble)
    pores.inputs["Scale"].default_value = 1 / .0065
    grain = Value(p.t, pores.outputs["Distance"])
    net = p.node("ShaderNodeTexVoronoi")
    net.feature = "DISTANCE_TO_EDGE"
    put(p.t, net.inputs["Vector"], p.vec("ADD", wobble, p.vec("SCALE", p.noise(.012, 2, colour=True), scale=.012)))
    net.inputs["Scale"].default_value = 1 / .021
    area = ((broad - .5) * 1.2 + (mid - .5) * .6 + p.up * .10 + p.lines(c.knocks, wobble)).smooth(.04, .30)
    crack = Value(p.t, net.outputs["Distance"]).smooth(.075, .02) * area * mid.smooth(.34, .48)
    colour = p.mix((broad * .55 + mid * .45).smooth(.36, .64), dark, light)
    colour = p.mix(p.up.smooth(.1, 1.0) * .25, colour, tuple(min(1, v * 1.35 + .03) for v in light))
    worn = (p.lines(c.edges + c.knocks, wobble) + (mid - .5) * .8 + (fine - .5) * .7 + (broad - .5) * .5)
    scuff, gone = worn.smooth(.10, .30), worn.smooth(.31, .34)
    colour = p.mix(scuff * .38, colour, tuple(min(1, v * 1.5 + .06) for v in light))
    colour = p.mix(gone * .85, colour, p.mix(fine.smooth(.4, .6), tuple(v * .6 for v in bare), bare))
    colour = p.mix(crack * .80, colour, tuple(v * .55 for v in bare))
    height = grain * .00040 - crack * .0013 + mid * .0018 + broad * .006 - gone * .0004
    rough = .43 + scuff * .20 + gone * .25 + crack * .2 + (fine - .5) * .16
    if seams:
        line = p.lines([(a, b, .0085, 1.0) for a, b in seams], p.here)
        ring = p.x * 0.0
        for h in bands:                                      # stitched all the way round at this height
            ring = ring.high((p.z - h).op("ABSOLUTE").smooth(.0085, .0007))
        line = line.high(ring)
        groove, thread = line.smooth(.60, .95), line.smooth(.74, .88)
        beat = ((p.x.op("ABSOLUTE") * -.8 + p.y * .9 + p.z * 1.1) * (math.tau / .0125)).op("SINE").smooth(-.35, .0)
        turn = (p.y.op("ARCTAN2", p.x + .008) * 56.0).op("SINE").smooth(-.35, .0)
        beat = beat * (1.0 - ring.smooth(.0, .1)) + turn * ring.smooth(.0, .1)
        colour = p.mix(line.smooth(.1, .9) * .45, colour, tuple(v * .35 for v in dark))
        colour = p.mix(thread * beat * .85, colour, (.44, .37, .25))
        height = height - line.smooth(0, 1) * .0028 + thread * beat * .0011
    run = p.noise(.016, 3, .55, (1, 1, .07))
    stain = run.smooth(.52, .68) * (mid * .5 + broad * .5).smooth(.42, .56) * p.up.smooth(.8, .1)
    colour = p.mix(stain * .40, colour, (.085, .050, .030))
    mould = (mid * .5 + fine * .3 + broad * .2 - p.up * .02).smooth(.575, .63)
    colour = p.mix(mould * .45, colour, p.mix(fine.smooth(.4, .6), (.070, .080, .045), (.23, .24, .18)))
    weathered(p, Coat("Plain"), colour, p.x * 0.0, rough + mould * .2, height, wobble, .6)


def chain(points):
    return list(zip(points, points[1:]))


for at, r in (((-.02, .03, 1.19), .09), ((-.10, -.14, 1.0), .05), ((.05, -.16, 1.01), .05), ((.125, -.17, .99), .05), ((-.17, .03, 1.03), .06)):
    RED.knock(at, r, .24)
over = [(-.018 + .174 * math.cos(a), .030, 1.030 + .168 * math.sin(a)) for a in (math.radians(d) for d in range(-35, 216, 14))]
root = [(.040, -.105, .872), (.064, -.120, .905), (.070, -.135, .945), (.055, -.140, .985), (.030, -.142, 1.020)]
edge = [(-.180, -.03, .965), (-.145, -.09, .960), (-.100, -.13, .957), (-.045, -.14, .955), (.010, -.14, .954), (.045, -.14, .952), (.078, -.135, .948)]


def onto(points):
    """Points along a soft curve, pulled onto the leather."""
    out = []
    for q in bent(points, 2):
        q = Vector(q)
        for _ in range(12):
            d, e = glove(*q), .003
            g = Vector([glove(*(q + Vector(v))) - d for v in ((e, 0, 0), (0, e, 0), (0, 0, e))])
            if g.length < 1e-9:
                break
            q -= g.normalized() * d * .8
        out.append(tuple(q))
    return out


hide(RED, 10.0, (.430, .028, .022), (.200, .012, .012), (.230, .120, .065), chain(onto(over)) + chain(onto(root)) + chain(onto(edge)))
for i in range(8):
    a, b = math.tau * i / 8, math.tau * (i + .6) / 8
    WHITE.edge((.124 * math.cos(a) - .008, .121 * math.sin(a), .668), (.124 * math.cos(b) - .008, .121 * math.sin(b), .668), .014, (.12, .28, .18)[i % 3])
hide(WHITE, 23.0, (.600, .555, .455), (.420, .370, .275), (.300, .210, .120), [((-.008, -.1135, .694), (-.008, -.1135, .794))], (.692, .796))
hide(LACE, 31.0, (.520, .470, .370), (.330, .280, .200), (.250, .190, .120))
for i in range(10):
    STEEL.knock(path[8 + i * 12], .045, rnd.choice((.10, .22, .30)))
zinc(STEEL, 52, (.34, .34, .33), (.13, .125, .12), rust=1.8)
