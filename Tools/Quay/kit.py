import bpy
import math
import random
from mathutils import Matrix, Vector

# Shared by every quay model. Shapes are written in Unity's axes: x east, y up, z north, in metres.
# Surfaces are written as arithmetic on Blender's shader nodes, and build.py bakes them to textures.


def at(x, y, z):
    """Unity position to Blender position."""
    return Vector((-x, -z, y))


# ---------------------------------------------------------------- surfaces

class Value:
    """One number or colour in a node tree, with ordinary arithmetic. t: tree, s: output socket."""

    def __init__(self, t, s):
        self.t, self.s = t, s

    def op(self, kind, *others):
        node = self.t.nodes.new("ShaderNodeMath")
        node.operation = kind
        for slot, item in zip(node.inputs, (self,) + others):
            put(self.t, slot, item)
        return Value(self.t, node.outputs[0])

    def __add__(self, o): return self.op("ADD", o)
    def __sub__(self, o): return self.op("SUBTRACT", o)
    def __mul__(self, o): return self.op("MULTIPLY", o)
    def __rsub__(self, o): return self * -1.0 + o
    __radd__, __rmul__ = __add__, __mul__

    def high(self, o): return self.op("MAXIMUM", o)

    def ramp(self, a, b):
        """0 at a, 1 at b, soft between. a may be the larger one."""
        node = self.t.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        put(self.t, node.inputs[0], self)
        node.inputs[1].default_value, node.inputs[2].default_value = min(a, b), max(a, b)
        node.inputs[3].default_value, node.inputs[4].default_value = (0, 1) if a < b else (1, 0)
        return Value(self.t, node.outputs[0])


def put(tree, slot, item):
    """Connect a Value to an input slot, or write a plain number or colour into it."""
    if isinstance(item, Value):
        tree.links.new(item.s, slot)
    elif isinstance(item, tuple) and slot.type == "RGBA":
        slot.default_value = (*item, 1)
    else:
        slot.default_value = item


class Paint:
    """A material being written. name: its name. base: finished material to copy and add to, or None."""

    made = {}                                                # finished materials by name

    def __init__(self, name, base=None):
        self.m = base.copy() if base else bpy.data.materials.new(name)
        self.m.name = name
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.shader = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        where = self.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]        # metres, in Blender's axes
        geometry = self.t.nodes.new("ShaderNodeNewGeometry")
        self.piece = Value(self.t, geometry.outputs["Random Per Island"])      # 0 to 1, one number for each plank or bolt
        self.facing, _, self.up = self.split(Value(self.t, geometry.outputs["Normal"]))      # facing: -1 east, 1 west. up: 1 on top faces, -1 below
        self.x, self.y, self.z = self.split(Value(self.t, where))
        self.where = Value(self.t, where)

    def split(self, v):
        node = self.t.nodes.new("ShaderNodeSeparateXYZ")
        put(self.t, node.inputs[0], v)
        return [Value(self.t, o) for o in node.outputs]

    def point(self, x, y, z):
        node = self.t.nodes.new("ShaderNodeCombineXYZ")
        for slot, item in zip(node.inputs, (x, y, z)):
            put(self.t, slot, item)
        return Value(self.t, node.outputs[0])

    def noise(self, sx, sy=None, sz=None, detail=5, own=True, rough=.55):
        """Cloudy pattern, 0 to 1. sx, sy, sz: patches per metre along each axis. own: differ between pieces."""
        sy, sz = sx if sy is None else sy, sx if sz is None else sz
        far = self.piece * 61.7 if own else 0.0              # moves each piece to its own part of the pattern
        node = self.t.nodes.new("ShaderNodeTexNoise")
        put(self.t, node.inputs["Vector"], self.point(self.x * sx + far, self.y * sy + far, self.z * sz + far))
        node.inputs["Scale"].default_value, node.inputs["Detail"].default_value = 1, detail
        node.inputs["Roughness"].default_value = rough
        return Value(self.t, node.outputs[0])

    def cells(self, scale):
        """Random number for each of many small cells, for zinc crystals. scale: cells per metre."""
        node = self.t.nodes.new("ShaderNodeTexVoronoi")
        put(self.t, node.inputs["Vector"], self.where)
        node.inputs["Scale"].default_value = scale
        return self.split(Value(self.t, node.outputs["Color"]))[0]

    def edge(self, radius):
        """Near 1 on outer corners within radius metres, where paint rubs off."""
        soft = self.t.nodes.new("ShaderNodeBevel")
        soft.samples, soft.inputs[0].default_value = 8, radius
        true = self.t.nodes.new("ShaderNodeNewGeometry")
        dot = self.t.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        self.t.links.new(soft.outputs[0], dot.inputs[0])
        self.t.links.new(true.outputs["Normal"], dot.inputs[1])
        return (Value(self.t, dot.outputs["Value"])).ramp(.995, .8)

    def shade(self, distance):
        """1 in the open, 0 deep in a corner within distance metres."""
        node = self.t.nodes.new("ShaderNodeAmbientOcclusion")
        node.samples, node.inputs["Distance"].default_value = 12, distance
        return Value(self.t, node.outputs["AO"])

    def mix(self, a, b, f):
        """Colour a where f is 0, colour b where f is 1."""
        node = self.t.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        put(self.t, node.inputs[0], f)
        put(self.t, node.inputs[6], a)
        put(self.t, node.inputs[7], b)
        return Value(self.t, node.outputs[2])

    def gain(self, colour, f):
        """Colour times brightness f."""
        node = self.t.nodes.new("ShaderNodeVectorMath")
        node.operation = "SCALE"
        put(self.t, node.inputs[0], colour)
        put(self.t, node.inputs["Scale"], f)
        return Value(self.t, node.outputs[0])

    def along(self):
        """(metres along, turns around) of a tube made by tube()."""
        node = self.t.nodes.new("ShaderNodeAttribute")
        node.attribute_name = "run"
        return self.split(Value(self.t, node.outputs["Vector"]))[:2]

    def done(self, colour, rough, height=None, deep=.002, metal=0.0):
        """Finish. height: 0 to 1 relief, deep: metres it stands for."""
        put(self.t, self.shader.inputs["Base Color"], colour)
        put(self.t, self.shader.inputs["Roughness"], rough)
        put(self.t, self.shader.inputs["Metallic"], metal)
        if height is not None:
            node = self.t.nodes.new("ShaderNodeBump")
            node.inputs["Distance"].default_value, node.inputs["Strength"].default_value = deep, 1
            put(self.t, node.inputs["Height"], height)
            self.t.links.new(node.outputs[0], self.shader.inputs["Normal"])
        Paint.made[self.m.name] = self.m
        return self.m


def hue(code):
    """0xRRGGBB, as seen on screen, to the linear numbers the renderer uses."""
    return tuple((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
                 for c in ((code >> 16 & 255) / 255, (code >> 8 & 255) / 255, (code & 255) / 255))


def wood(axis, light=0xa89a86, dark=0x54473a, paint=None, worn=.45, wet=None, rough=.82):
    """Sawn timber with its grain along Unity axis "x", "y" or "z".

    light, dark: colours of raised grain and of cracks. paint: colour of old paint over it, or None.
    worn: how much paint is gone, 0 to 1. wet: height above the origin under which the tide keeps it dark and green.
    """
    name = f"wood {axis} {light:x} {dark:x} {paint} {worn} {wet}"
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    # Patches per metre: few along the grain, many across it. Blender's axes are x, z, y of Unity.
    def grain(run, cross, detail=5):
        s = [run if axis == a else cross for a in "xzy"]
        return p.noise(*s, detail=detail)
    fibre, coarse = grain(1.4, 95), grain(.55, 21)
    split = (grain(.7, 34, 3) - .5).op("ABSOLUTE").ramp(.018, .003) * grain(.9, 7, 2).ramp(.5, .62)  # long dry cracks
    tone = fibre * .55 + coarse * .6 - .08
    bare = p.mix(hue(dark), hue(light), tone.ramp(.22, .78))
    bare = p.gain(bare, p.piece * .5 + .76 + (p.noise(1.1, detail=3) - .5) * .5)                     # no two boards alike
    bare = p.mix(bare, hue(0x1d1713), split * .85)
    height = fibre * .45 + coarse * .4 - split * 1.2
    rub = p.edge(.008)
    bare = p.gain(bare, 1 + rub * .28)
    colour, shine = bare, rough - fibre * .1
    if paint is not None:
        lost = grain(2.2, 30) * .5 + p.noise(3.1, detail=6) * .6 + rub * .22 + split * .3            # high where paint has let go
        coat = lost.ramp(.95 - worn * .72, .90 - worn * .72)
        film = p.gain(hue(paint), .84 + p.noise(1.7, detail=6) * .26 + p.piece * .1)
        colour = p.mix(bare, film, coat)
        height = height * (1 - coat * .7) + coat * .5
        shine = shine - coat * .2
    open_ = p.shade(.12)                                     # dirt gathers in corners
    colour = p.mix(p.gain(colour, .42), colour, open_.ramp(.25, .85))
    if wet is not None:
        edge = p.z + (p.noise(2.4, own=False) - .5) * .35    # uneven top of the tide mark
        soaked = edge.ramp(wet + .1, wet - .12)
        weed = edge.ramp(wet - .15, wet - .42) * p.noise(16, 16, 5, own=False).ramp(.36, .52)
        colour = p.mix(colour, p.gain(colour, .38), soaked)
        colour = p.mix(colour, p.mix(hue(0x1c2413), hue(0x4d5423), p.noise(45)), weed)
        shine = shine - soaked * .38
        height = height + weed * p.noise(60) * 2
    return p.done(colour, shine, height, .0022)


def steel(paint=None, worn=.3, rust=.5, zinc=False, rough=.45, name=None):
    """Metal in salt air. paint: coat colour or None. worn: chipping. rust: how far it has spread. zinc: galvanized."""
    name = name or f"steel {paint} {worn} {rust} {zinc} {rough}"
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    rub = p.edge(.009)
    blotch = p.noise(5, own=False, detail=8)
    run = p.noise(26, 26, .9, own=False, detail=4)           # streaks down from every rusty spot
    corner = 1 - p.shade(.05)
    eaten = blotch * .62 + p.noise(48, detail=4) * .28 + rub * .2 + corner * .16                       # high where metal shows
    red = p.mix(hue(0x3a1d12), hue(0x9a5428), p.noise(38, detail=7))
    if zinc:
        body = p.mix(hue(0x7f878a), hue(0xb4babb), p.cells(55) * .55 + blotch * .45)
        eaten = eaten - .06
        metal, shine = .75, .42 + p.cells(55) * .16
    elif paint is None:
        body = p.gain(hue(0x2b2f31), .75 + blotch * .6)
        metal, shine = .55, rough + .1
    else:
        body = p.gain(hue(paint), .82 + p.noise(1.3, detail=6, own=False) * .32)
        metal, shine = 0.0, rough + blotch * .12
    bite = eaten.ramp(1.02 - worn * .62, 1.08 - worn * .62)
    stain = run.ramp(.56, .78) * blotch.ramp(.42, .7) * rust
    colour = p.mix(body, p.gain(hue(0x7c4522), .9), stain * .75)
    colour = p.mix(colour, red, bite)
    colour = p.mix(p.gain(colour, .45), colour, p.shade(.09).ramp(.2, .8))
    height = p.noise(120, detail=2) * .12 + (1 - bite) * .55 + bite * p.noise(90) * .4
    return p.done(colour, shine + bite * .38 + stain * .15, height, .0012, (1 - bite) * metal)


def plain(code, rough=.6, speck=40, relief=.0006, dirt=.5, name=None):
    """Rubber, plastic, enamel or cloth. code: colour. speck: grain per metre. dirt: how dark corners get."""
    name = name or f"plain {code:x} {rough} {speck} {dirt}"
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    cloud = p.noise(4, detail=7)
    colour = p.gain(hue(code), .72 + cloud * .5 + p.edge(.006) * .22)
    colour = p.mix(p.gain(colour, 1 - dirt), colour, p.shade(.08).ramp(.2, .85))
    return p.done(colour, rough + (cloud - .5) * .25, p.noise(speck, detail=3), relief)


def cord(code, lay=.055, rough=.9):
    """Three-strand rope for tube(). code: colour. lay: metres for one turn of a strand."""
    name = f"cord {code:x} {lay}"
    if name in Paint.made:
        return Paint.made[name]
    p = Paint(name)
    run, turn = p.along()
    strand = ((run * (1 / lay) + turn) * 3 * 2 * math.pi).op("SINE") * .5 + .5   # 1 on a strand, 0 in the groove
    fibre = p.noise(180, detail=2)
    colour = p.gain(hue(code), (.34 + strand.ramp(0, .6) * .62) * (.7 + p.noise(5, own=False) * .6))
    colour = p.mix(p.gain(colour, .4), colour, p.shade(.06).ramp(.15, .8))
    return p.done(colour, rough, strand * .9 + fibre * .15, .0035)


def glass():
    """Old window glass, dark inside with a pale sky film."""
    if "glass" in Paint.made:
        return Paint.made["glass"]
    p = Paint("glass")
    film = p.noise(2.3, own=False, detail=6)
    colour = p.mix(hue(0x1a272d), hue(0x4d626b), film.ramp(.4, .8))
    colour = p.mix(hue(0x8a8778), colour, p.shade(.1).ramp(.35, .8))
    return p.done(colour, .08 + film.ramp(.5, .9) * .3)


# ---------------------------------------------------------------- shapes

def mesh(name, points, faces, material, smooth=False, out=None):
    """Add one object. points: Blender positions. faces: vertex numbers.
    out: Unity direction an open sheet is seen from. Blender can't tell its front from its back, and the game draws only the front."""
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(p) for p in points], [], faces)
    data.materials.append(material)
    data.validate()
    import bmesh
    work = bmesh.new()
    work.from_mesh(data)
    bmesh.ops.recalc_face_normals(work, faces=work.faces)
    if out and sum(f.normal.dot(at(*out)) for f in work.faces) < 0:
        bmesh.ops.reverse_faces(work, faces=work.faces)
    work.to_mesh(data)
    work.free()
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    thing = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def box(material, x, y, z, w, h, d, round_=.006, turn=None, about=None):
    """Block centred on x, y, z. w, h, d: size east, up, north. round_: bevel, 0 for none.
    turn: (degrees, "x" | "y" | "z") rotation about its centre."""
    c = []
    for i in (-.5, .5):
        for j in (-.5, .5):
            for k in (-.5, .5):
                c.append(Vector((i * w, k * d, j * h)))
    thing = mesh("box", c, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], material)
    if turn:
        axis = {"x": (-1, 0, 0), "y": (0, 0, 1), "z": (0, -1, 0)}[turn[1]]
        thing.matrix_world = Matrix.Translation(at(x, y, z)) @ Matrix.Rotation(-math.radians(turn[0]), 4, axis)
    else:
        thing.location = at(x, y, z)
    round_ = min(round_, min(w, h, d) * .3)
    if round_ > 0:
        edge = thing.modifiers.new("edge", "BEVEL")
        edge.width, edge.segments = round_, 1
    return thing


def rod(material, a, b, r, end=None, n=12, caps=True):
    """Round bar between Unity points a and b. r, end: radius at a and at b. n: sides."""
    a, b, end = at(*a), at(*b), r if end is None else end
    axis = (b - a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    ring = [u * math.cos(i * math.tau / n) + v * math.sin(i * math.tau / n) for i in range(n)]
    points = [a + q * r for q in ring] + [b + q * end for q in ring]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if caps:
        faces += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    thing = mesh("rod", points, faces, material)
    thing.data.polygons.foreach_set("use_smooth", [len(f) == 4 or n == 4 for f in faces] if n > 4 else [False] * len(faces))
    return thing


def turned(material, centre, profile, n=20, axis="y", smooth=True):
    """Lathe work. centre: Unity point. profile: (radius, distance along axis) pairs, first to last."""
    way = {"x": Matrix.Rotation(-math.pi / 2, 3, "Y"), "y": Matrix.Identity(3), "z": Matrix.Rotation(math.pi / 2, 3, "X")}[axis]
    c, points, faces = at(*centre), [], []
    for r, h in profile:
        for i in range(n):
            t = i * math.tau / n
            points.append(c + way @ Vector((r * math.cos(t), r * math.sin(t), h)))
    for j in range(len(profile) - 1):
        for i in range(n):
            k = (i + 1) % n
            faces.append((j * n + i, j * n + k, j * n + n + k, j * n + n + i))
    for j in (0, len(profile) - 1):
        if profile[j][0] > .0005:
            faces.append(tuple(j * n + i for i in range(n)))
    thing = mesh("turned", points, faces, material, smooth)
    if smooth:
        thing.data.set_sharp_from_angle(angle=math.radians(38))
    return thing


def tube(material, points, r, n=8, closed=False):
    """Rope, wire or pipe through Unity points. Keeps its length in the "run" attribute for cord()."""
    path = [at(*p) for p in points]
    if closed:
        path.append(path[0])
    lengths = [0]
    for a, b in zip(path, path[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    side, verts, run, faces = None, [], [], []
    for i, p in enumerate(path):
        ahead = path[1] if closed and i == len(path) - 1 else path[min(i + 1, len(path) - 1)]
        behind = path[-2] if closed and i == 0 else path[max(i - 1, 0)]
        way = (ahead - behind).normalized()
        side = way.orthogonal().normalized() if side is None else (side - way * side.dot(way)).normalized()
        other = way.cross(side)
        for k in range(n + 1):                               # the seam is doubled so the lay of the rope meets
            t = k * math.tau / n
            verts.append(p + (side * math.cos(t) + other * math.sin(t)) * r)
            run.append((lengths[i], k / n, 0))
    for i in range(len(path) - 1):
        for k in range(n):
            a = i * (n + 1) + k
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    if not closed:
        faces += [tuple(range(n))[::-1], tuple(len(verts) - n - 1 + k for k in range(n))]
    data = bpy.data.meshes.new("tube")
    data.from_pydata([tuple(v) for v in verts], [], faces)
    data.materials.append(material)
    data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    data.attributes.new("run", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [q for v in run for q in v])
    data.update()
    thing = bpy.data.objects.new("tube", data)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def ring(material, centre, r, thick, axis="y", n=24, m=8, squash=1, start=0, wobble=0, rise=0, turns=1):
    """Round loop of rope or tyre. r: middle radius. thick: tube radius. rise: height gained per turn. wobble: uneven lay."""
    rng, points = random.Random(int(centre[0] * 977 + centre[1] * 613 + centre[2] * 331)), []
    count = int(n * turns)
    for i in range(count + (turns != 1)):
        t = start + i * math.tau / n
        q = r + rng.uniform(-wobble, wobble)
        a, b, h = q * math.cos(t), q * squash * math.sin(t), rise * i / n
        points.append(tuple(c + d for c, d in zip(centre, {"y": (a, h, b), "x": (h, b, a), "z": (a, b, h)}[axis])))
    return tube(material, points, thick, m, turns == 1)


def bolt(material, x, y, z, r=.022, axis="x", out=.018):
    """Hexagon bolt head on a washer, facing along axis."""
    turned(material, (x, y, z), [(r * 1.5, 0), (r * 1.5, .005), (r, .005), (r, out), (r * .75, out + .003)], 6, axis, False)


def words(text, code, things, y, z, high, wide=1.0, worn=.3, both=False):
    """Paint lettering flat into the texture of things that are already made. It adds no geometry.

    code: paint colour. things: the objects under the letters. y, z: middle of the line. high: capital height.
    wide: stretch along z. worn: how much paint is gone, 0 to 1. It reads from +x, and with both also from -x.
    """
    data = bpy.data.curves.new(text, "FONT")
    data.body, data.align_x, data.align_y = text, "CENTER", "CENTER"
    data.size, data.space_character, data.resolution_u, data.offset = high / .7, 1.06, 12, high * .014
    curve = bpy.data.objects.new(text, data)
    bpy.context.scene.collection.objects.link(curve)
    flat = curve.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    flat.calc_loop_triangles()
    spots = [(v.co.x * wide, v.co.y) for v in flat.vertices]
    half = [max(abs(p[i]) for p in spots) + high * .1 for i in (0, 1)]       # half the picture's width and height, metres
    fine = 160 / high                                        # pixels per metre
    size = [math.ceil(2 * h * fine) for h in half]
    ink = [0.0] * (size[0] * size[1])                        # 1 inside a letter, bottom row first
    for t in flat.loop_triangles:
        c = [((spots[v][0] + half[0]) * fine, (spots[v][1] + half[1]) * fine) for v in t.vertices]      # corners in pixels
        for row in range(math.floor(min(q[1] for q in c)), math.ceil(max(q[1] for q in c))):
            line = row + .5                                  # fill between the two edges this row's middle crosses
            hits = [p[0] + (q[0] - p[0]) * (line - p[1]) / (q[1] - p[1]) for p, q in zip(c, c[1:] + c[:1]) if (p[1] > line) != (q[1] > line)]
            if hits:
                low, top = round(min(hits)), round(max(hits))
                ink[row * size[0] + low:row * size[0] + top] = [1.0] * (top - low)
    bpy.data.objects.remove(curve)
    image = bpy.data.images.new(text, *size)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set([i for i in ink for _ in range(4)])
    copies = {}                                              # material without the letters -> the same with them
    for thing in things:
        base = thing.data.materials[0]
        if base not in copies:
            p = Paint(base.name + " " + text, base)
            slot = p.shader.inputs["Base Color"]
            along = p.y * -1 - z                             # metres north of the middle
            out = p.facing * -1                              # 1 on faces that look toward the reader
            if both:
                along, out = along * p.x.op("SIGN") * -1, p.facing * p.x.op("SIGN")
            node = p.t.nodes.new("ShaderNodeTexImage")
            node.image, node.extension = image, "CLIP"
            put(p.t, node.inputs[0], p.point(along * (.5 / half[0]) + .5, (p.z - y) * (.5 / half[1]) + .5, 0.0))
            left = p.noise(3, 3, 40, own=False, detail=6) * .6 + p.noise(5, own=False, detail=6) * .4       # low where paint has gone
            mask = Value(p.t, node.outputs[0]) * out.ramp(.4, .6) * left.ramp(.2 + worn * .4, .25 + worn * .4)
            under = Value(p.t, slot.links[0].from_socket)
            put(p.t, slot, p.mix(under, p.gain(hue(code), .8 + p.noise(2, own=False) * .4), mask))
            copies[base] = p.m
        thing.data.materials[0] = copies[base]


def picture(file, corner, right, up, part=(0, 0, 1, 1), rough=.18, thick=0, back=None, disc=0):
    """A flat sheet that shows a picture of Tools/Quay/screens: a lit screen, a page or a photo.

    file: its name. corner: Unity point of its lower left corner, as the reader sees it. right, up: Unity vectors along its two edges, metres.
    part: left, bottom, right and top of the piece shown, as shares of the whole picture. rough: 0 for polished glass, 1 for paper.
    thick: thickness of a sheet that has a body, metres. back: material of that body. disc: corners of a round sheet inside the four edges, 0 for a square one.
    """
    name = f"picture {file} {rough}"
    if name not in Paint.made:
        p = Paint(name)
        spot = p.t.nodes.new("ShaderNodeAttribute")          # place in the picture, written on the corners below
        spot.attribute_name = "run"
        node = p.t.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load("screens/" + file) # build.py starts in Tools/Quay
        node.extension = "EXTEND"
        p.t.links.new(spot.outputs["Vector"], node.inputs[0])
        p.done(Value(p.t, node.outputs[0]), rough)
    c, r, u = Vector(corner), Vector(right), Vector(up)
    out = u.cross(r).normalized()                            # toward the reader. Unity's axes are left-handed
    if thick:
        points = [c - out * d + r * a + u * b for d in (.0004, thick) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        mesh("sheet", [at(*q) for q in points], [(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], back)
    shares = [(.5 + .5 * math.cos(i * math.tau / disc), .5 + .5 * math.sin(i * math.tau / disc)) for i in range(disc)] or [(0, 0), (1, 0), (1, 1), (0, 1)]  # corners, along right and up
    corners = [c + r * a + u * b for a, b in shares]
    thing = mesh(file, [at(*q) for q in corners], [tuple(range(len(corners)))], Paint.made[name], False, tuple(out))
    x0, y0, x1, y1 = part
    places = {tuple(round(q, 5) for q in at(*p)): (x0 + (x1 - x0) * a, y0 + (y1 - y0) * b) for p, (a, b) in zip(corners, shares)}
    flat = [q for v in thing.data.vertices for q in (*places[tuple(round(q, 5) for q in v.co)], 0)]
    thing.data.attributes.new("run", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", flat)
    return thing
