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


# ---------------------------------------------------------------- the trophy

rnd = random.Random(31)
GOLD, STONE, PLATE = Coat("Gilt"), Coat("Marble"), Coat("Plate")

# black marble in two steps, corners knocked off
def chip(at, size, turn):
    m = Matrix.Rotation(turn[0], 4, "X") @ Matrix.Rotation(turn[1], 4, "Y") @ Matrix.Rotation(turn[2], 4, "Z")
    return box(size, at, "Tool", STONE, turn=m, soft=False)


low = [chip((-.142, -.142, .083), (.06, .06, .05), (.6, .5, .7)), chip((.150, -.137, .030), (.05, .06, .05), (.4, -.7, .3)), chip((-.146, .08, .087), (.03, .08, .03), (.1, .7, .1)), chip((.147, .12, .080), (.045, .05, .04), (.5, .5, .4))]
box((.280, .280, .085), (0, 0, .0425), "Low", STONE, bevel=.004, steps=2, cut=low)
top = [chip((.112, -.112, .176), (.045, .045, .04), (.7, .5, .6)), chip((-.108, .02, .180), (.025, .06, .025), (.1, .75, .1))]
box((.212, .212, .090), (0, 0, .1295), "High", STONE, bevel=.004, steps=2, cut=top)

DENTS = [(Vector((-.062, -.116, .478)), .040, .024), (Vector((.050, -.112, .420)), .027, .015), (Vector((.10, .08, .50)), .04, .022), (Vector((.075, -.120, .550)), .030, .018), (Vector((-.05, .13, .44)), .05, .014), (Vector((.035, -.100, .594)), .036, .018)]


rnd2 = random.Random(8)
SLANT = [Vector((.022, -.004, .016)), Vector((-.004, 0, .018)), Vector((0, .02, .01)), Vector((-.016, 0, -.010)), Vector((.02, 0, .01)), Vector((.020, .004, -.006))]


def knocked(q, i):
    """Distance to a dent: a short slanting crease, not a round hole."""
    at, along = DENTS[i][0], SLANT[i]
    off = q - at
    t = max(-1, min(1, off.dot(along) / along.length_squared))
    return (off - along * t).length


def lathe(rows, name, coat, count=48, first=True, last=True, angle=50):
    """Turned metal, knocked about: rows of (radius, height)."""
    rings = []
    for r, z in rows:
        ring = []
        for i in range(count):
            a = math.tau * i / count
            q = Vector((r * math.cos(a), r * math.sin(a), z))
            for k, (at, wide, deep) in enumerate(DENTS):
                q -= Vector((q.x, q.y, 0)) / max(r, .02) * deep * math.exp(-(knocked(q, k) / (wide * .72)) ** 2.4) * min(1, r / .06)
            ring.append(q)
        rings.append(ring)
    return loft(rings, name, coat, first, last, angle)


cup = [(.082, .1745), (.084, .182), (.074, .189), (.050, .198), (.030, .214), (.021, .236), (.020, .252), (.034, .260), (.037, .268), (.033, .277), (.021, .285), (.026, .300), (.052, .318), (.086, .345), (.101, .364), (.112, .385), (.117, .398), (.121, .410), (.1245, .423), (.127, .435), (.1293, .448), (.131, .460), (.1322, .473), (.133, .485), (.1337, .497), (.134, .508), (.134, .530), (.139, .552), (.146, .561), (.146, .567), (.139, .571)]
lathe(cup, "Cup", GOLD)
lathe([(.143, .5705), (.146, .575), (.143, .581), (.118, .592), (.082, .608), (.050, .624), (.030, .634), (.026, .642), (.036, .648), (.036, .655), (.022, .660)], "Lid", GOLD, 48)

# two great handles, one bent
for s in (-1, 1):
    sag = -.012 if s > 0 else 0
    path = [(.112, .392), (.142, .380), (.180, .378), (.221, .394), (.252, .425), (.271, .466), (.277, .510), (.266, .550), (.240, .578), (.207, .588), (.178, .578), (.160, .556), (.150, .535), (.132, .528)]
    pts = [(s * (x + (.008 if s > 0 and 4 < i < 9 else 0)), .010 * math.sin(i * .5) * (s > 0), z + sag * math.sin(math.pi * i / 13)) for i, (x, z) in enumerate(path)]
    radii = [.0125, .0125, .0130, .0135, .0145, .0150, .0150, .0145, .0135, .0125, .0115, .0105, .0095, .0095]
    pts = [q[:3] for q in bent([(*q, r) for q, r in zip(pts, radii)], 4)]
    radii = [q[3] for q in bent([(0, 0, 0, r) for r in radii], 4)]
    rings = []
    for i, q in enumerate(pts):
        way = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        out = way.cross(Vector((0, 1, 0))).normalized()
        rings.append([Vector(q) + (out * math.cos(math.tau * k / 9) * .8 + Vector((0, 1, 0)) * math.sin(math.tau * k / 9) * 1.15) * radii[i] for k in range(9)])
    loft(rings, "Handle", GOLD, angle=70)

# a small fat cod leaping out of a wave
turned = lambda a: Matrix.Rotation(math.radians(a), 3, "Y")
flow = limb(bent([(.050, 0, .690, .0070), (.026, 0, .700, .0140), (-.002, 0, .718, .0240), (-.022, 0, .744, .0265), (-.031, 0, .770, .0200), (-.034, 0, .795, .0075)], 2))
flat = [ball((.018, 0, .744), (.030, .0040, .014), turned(48)), ball((-.036, 0, .714), (.017, .0038, .012), turned(-40)), ball((.066, 0, .710), (.025, .0040, .0095), turned(-48)), ball((.074, 0, .680), (.025, .0040, .0095), turned(14))]
side_fin = ball((-.004, .025, .733), (.019, .0034, .0085), turned(20) @ Matrix.Rotation(math.radians(25), 3, "Z"))
slit = limb([(-.055, .0, .786, .0020), (-.031, .0, .783, .0016)])
eye = ball((-.029, .0135, .778), (.0050, .0035, .0050))
wave = [ball((0, 0, .664), (.040, .034, .014)), limb([(.030, .012, .668, .010), (.044, .004, .684, .008), (.040, -.004, .700, .005)]), limb([(-.026, -.010, .668, .010), (-.044, -.006, .684, .008), (-.050, 0, .694, .004)]), limb([(.004, -.020, .668, .009), (.004, -.026, .684, .005)]), limb([(.0, .020, .668, .009), (-.006, .026, .686, .005)])]


def fish(x, y, z):
    a = abs(y)
    d = flow(x, y * 1.25, z)
    for f in flat:
        d = melt(d, f(x, y, z), .006)
    d = melt(d, side_fin(x, a, z), .003)
    d = -melt(-d, slit(x, y * .1, z), .002)
    d = melt(d, eye(x, a, z), .001)
    w = wave[0](x, y, z)
    for f in wave[1:]:
        w = melt(w, f(x, y, z), .008)
    return melt(d, w, .006)


skin(fish, (-.080, -.045, .645), (.108, .045, .812), .0040, 1450, "Fish", GOLD)
box((.120, .0035, .044), (0, -.1072, .1285), "Plate", PLATE, bevel=.0010, steps=1)
for x in (-.054, .054):
    tube([(x, -.108, .1285), (x, -.1105, .1285)], .0028, "Pin", GOLD, sides=6)


def gilt(c, seed, shine=(.730, .455, .130), deep=(.300, .165, .050), engraved=False):
    """Cheap gold plating: worn through to grey metal on the edges, brown and green in the hollows."""
    p, wobble, broad, mid, fine, dust = begin(c, seed, .7)
    open_ = p.corners(.030)
    ridge = Value(p.t, p.here.s.node.outputs["Pointiness"])
    colour = p.mix((mid * .45 + broad * .55).smooth(.36, .62), deep, shine)
    tarnish = ((1.0 - open_) * 1.0 + (mid - .5) * 1.1 + (broad - .5) * 1.0 + (fine - .5) * .4 - p.up * .05).smooth(.02, .46)
    colour = p.mix(tarnish * .78, colour, p.mix(fine.smooth(.4, .6), (.050, .026, .012), (.140, .068, .024)))
    worn = (ridge.smooth(.52, .60) * .5 + p.lines(c.edges, wobble) + (mid - .5) * .7 + (fine - .5) * .4).smooth(.28, .36) * (1.0 - tarnish)
    colour = p.mix(worn * .8, colour, (.42, .39, .34))
    green = ((1.0 - open_) * .8 + (mid - .5) * .9 + (fine - .5) * .5).smooth(.36, .50)
    colour = p.mix(green * .75, colour, p.mix(fine.smooth(.4, .6), (.060, .150, .105), (.180, .320, .230)))
    if not engraved:                                          # each dent: a rubbed bright crease round a dark hollow
        inside = p.lines([(at - Vector((at.x, at.y, 0)) * .08 - s, at - Vector((at.x, at.y, 0)) * .08 + s, wide * 1.25, 1.0) for (at, wide, deep), s in zip(DENTS, SLANT)], wobble) + (broad - .5) * .5 + (mid - .5) * .4
        colour = p.mix(inside.smooth(.30, 1.0) * .60, colour, (.075, .036, .013))
        rim = (inside - .24).op("ABSOLUTE").smooth(.17, .02) * broad.smooth(.46, .60) * inside.smooth(.05, .15)
        colour = p.mix(rim * .40, colour, (.80, .60, .28))
    pit = p.noise(.0055, 2, .5).smooth(.68, .72) * broad.smooth(.42, .56)
    colour = p.mix(pit * .75, colour, (.045, .030, .018))
    scratch = p.noise(.0035, 2, .55, (1, 1, .06)).high(p.noise(.0035, 2, .55, (.08, .08, 1))).smooth(.64, .72)
    around = (p.y.op("ARCTAN2", p.x) * (28 / math.tau)).op("FRACT") - .5
    flute = p.z.smooth(.318, .335) * p.z.smooth(.425, .395 ) if not engraved else p.x * 0.0      # raised petals round the bottom of the bowl
    petal = (1.0 - around * around * 4.0) * flute
    colour = p.mix(around.op("ABSOLUTE").smooth(.40, .49) * flute * .7, colour, (.060, .032, .014))
    rough = .27 + tarnish * .34 + green * .3 + pit * .3 + scratch * .12 + (fine - .5) * .20 + (mid - .5) * .2
    scales, shade, own = shingles(p, (p.x - p.z) * (.7071 / .0088) + 90.0, (p.x + p.z) * (.7071 / .0080) + 20.0)
    on = p.z.smooth(.690, .700) * p.z.smooth(.768, .758) * (p.y.op("ABSOLUTE")).smooth(.006, .011)
    gill = (((p.x + .030) * (p.x + .030) + (p.z - .792) * (p.z - .792)).op("SQRT") - .030).op("ABSOLUTE").smooth(.0022, .0004) * p.z.smooth(.69, .70)
    colour = p.mix((shade * on * .6).high(gill * .8), colour, (.060, .032, .014))
    height = petal * .0042 + scales * on * .0011 - gill * .0008 + mid * .0008 + fine * .00008 - pit * .0004 + green * fine * .0006
    metal = (1.0 - green * .85) * (1.0 - tarnish * .25) * (1.0 - pit * .5)
    if engraved:                                              # lines of script nobody can read any more
        marks = []
        pen = random.Random(9)
        for row, (half, tall) in enumerate(((.036, .0050), (.046, .0034), (.026, .0034))):
            x, z = -half, .1410 - row * .0125
            old = None
            while x < half:
                q = (x, 0, z + pen.uniform(-tall, tall))
                if old and pen.random() < .86:
                    marks.append((old, q, .0019, pen.uniform(.75, 1.0)))
                old = q
                x += pen.uniform(.0022, .0050)
        cut = p.lines(marks, join(p, p.x, p.x * 0.0, p.z)) * p.y.smooth(-.1086, -.1088) * mid.smooth(.30, .42)
        colour, height = p.mix(cut * .85, colour, (.035, .022, .012)), height - cut * .0005
        rub = p.noise(.004, 2, .5, (.10, 1, 1), bend=.5).smooth(.58, .66)
        colour = p.mix(rub * .45, colour, (.52, .40, .22))
        rough, metal = rough + rub * .1, metal * (1.0 - cut * .8)
    weathered(p, Coat("Plain"), colour, metal, rough, height, wobble, .5)


def marble(c, seed):
    p, wobble, broad, mid, fine, dust = begin(c, seed)
    vein = (p.noise(.075, 4, .58, bend=1.6) - .5).op("ABSOLUTE")
    thin = (p.noise(.040, 4, .60, bend=2.2) - .5).op("ABSOLUTE")
    white = vein.smooth(.020, .002) * mid.smooth(.40, .60) * .9 + thin.smooth(.05, .0) * broad.smooth(.50, .64) * .22
    colour = p.mix(mid.smooth(.38, .62), (.014, .014, .016), (.040, .040, .044))
    colour = p.mix(white.low(1.0) * .8, colour, (.52, .50, .46))
    ridge = Value(p.t, p.here.s.node.outputs["Pointiness"])
    inside = (p.x.op("ABSOLUTE").high(p.y.op("ABSOLUTE")))
    low = p.z.smooth(.0865, .0855)
    face = (inside - (low * .034 + .106)).op("ABSOLUTE").low((p.z - .085).op("ABSOLUTE")).low((p.z - .1745).op("ABSOLUTE")).low(p.z)
    broke = face.smooth(.0016, .0030)                          # not on any cut face: a broken place
    hurt = (ridge.smooth(.53, .62) * .5 + (mid - .5) * .8 + (fine - .5) * .7).smooth(.32, .36)
    raw = broke.high(hurt)
    colour = p.mix(raw * .88, colour, p.mix((fine * .6 + dust * .4).smooth(.38, .62), (.105, .105, .105), (.290, .285, .270)))
    dull = (broad * .5 + mid * .5).smooth(.42, .58)
    colour = p.mix(dull * .22, colour, (.16, .16, .15))
    weathered(p, Coat("Plain"), colour, p.x * 0.0, .27 + dull * .26 + raw * .45 + (fine - .5) * .1, raw * (fine * .0030 + dust * .0008) + mid * .0002, wobble, .5)


for z, r in ((.565, .146), (.268, .037), (.182, .084)):
    for i in range(6):
        a, b = math.tau * i / 6 + .3, math.tau * (i + .6) / 6 + .3
        GOLD.edge((r * math.cos(a), r * math.sin(a), z), (r * math.cos(b), r * math.sin(b), z), .010, rnd.uniform(.05, .30))
gilt(GOLD, 14.0)
gilt(PLATE, 27.0, (.560, .400, .170), (.300, .190, .075), engraved=True)
marble(STONE, 41.0)
