"""Paints everything far away behind the main menu: sky, low sun, clouds, mountains, mist and the wooded shores.

Run: python Tools/Menu/backdrop.py [samples] (needs the bpy package, 5.x). It takes about 5 minutes on four cores.
Writes Assets/Minnow/Art/Menu/Backdrop.png. Its colours are final, so the game shows it without light, fog or exposure.
Its alpha is 1 only on the wooded shores: MenuScene.cs shows the picture twice, once far off and once, cut out, at the shoreline.
The game's own sea, buoy, animals and boat stand in front of it.
Units are metres. The viewer is at the origin, EYE above the sea, and looks along +Y, which is Unity's +Z.
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, noise

OUT = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Menu/Backdrop.png"
SAMPLES = int(sys.argv[1]) if len(sys.argv) > 1 else 48     # light paths per pixel
WIDE, TALL = 4096, 1024                     # picture size, pixels
SPAN, FOOT = 1.05, -.03                     # half its width, and its lower edge, both one metre ahead of the viewer. Same as in MenuScene.cs
HALF = .493                                 # half the width of a 16:9 screen, one metre ahead. Sideways places below are shares of it
EYE = 2.3                                   # height of the viewer's eyes
SUN_SIDE, SUN_HIGH = math.atan(.5 * HALF), math.radians(6.2)    # where the sun stands. Same as in MenuScene.cs
SUN = Vector((math.sin(SUN_SIDE) * math.cos(SUN_HIGH), math.cos(SUN_SIDE) * math.cos(SUN_HIGH), math.sin(SUN_HIGH)))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene, data = bpy.context.scene, bpy.data


def spot(far, across, high=0.):
    """A place in the view. far: metres ahead. across: -1 is the left edge of a 16:9 screen, 1 the right."""
    return Vector((far * HALF * across, far, high))


def soft(x, y, seed=0):
    """Smooth noise from -1 to 1."""
    return noise.noise(Vector((x, y, seed)))


def link(piece):
    """Puts an object into the scene."""
    scene.collection.objects.link(piece)
    return piece


class Graph:
    """Short way to wire up a material's or the sky's nodes."""

    def __init__(self, owner):
        self.nodes, self.links = owner.node_tree.nodes, owner.node_tree.links

    def add(self, kind, inputs=(), **settings):
        """A new node. inputs: number or name of an input, and the value or the socket that feeds it."""
        node = self.nodes.new("ShaderNode" + kind)
        for name, value in settings.items():
            setattr(node, name, value)
        for name, value in dict(inputs).items():
            if isinstance(value, bpy.types.NodeSocket):
                self.links.new(value, node.inputs[name])
            else:
                node.inputs[name].default_value = value
        return node

    def math(self, how, a, b=0.):
        """a and b joined by one sum, such as MULTIPLY."""
        return self.add("Math", {0: a, 1: b}, operation=how).outputs[0]

    def ramp(self, value, stops):
        """Turns a number into a colour. stops: (number, linear RGB) from low to high."""
        node = self.add("ValToRGB", {0: value})
        colours = node.color_ramp.elements
        for i, (at, colour) in enumerate(stops):
            stop = colours[0] if i == 0 else colours[-1] if i == len(stops) - 1 else colours.new(at)
            stop.position, stop.color = at, (*colour, 1)
        return node.outputs[0]


def material(name, colour=(.8, .8, .8), rough=.85, other=None, scale=1., painted=False):
    """A plain matt paint. other: a second colour mixed in as soft blotches. painted: take the colour from the mesh instead."""
    made = data.materials.new(name)
    made.use_nodes = True
    g, body = Graph(made), made.node_tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value, body.inputs["Roughness"].default_value = (*colour, 1), rough
    if painted:
        g.links.new(g.add("VertexColor", layer_name="Colour").outputs[0], body.inputs["Base Color"])
    if other:
        where = g.add("NewGeometry").outputs["Position"]
        blotch = g.add("TexNoise", {"Vector": where, "Scale": scale, "Detail": 2}).outputs[0]
        g.links.new(g.ramp(blotch, ((.4, colour), (.6, other))), body.inputs["Base Color"])
    return made


def haze(made, reach, low=0.):
    """Fades a material into the glow of the sky. reach: metres after which two thirds is gone. low: height of the mist at its foot."""
    g = Graph(made)
    out = next(n for n in made.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    surface = out.inputs["Surface"].links[0].from_socket
    far = g.math("SUBTRACT", 1, g.math("EXPONENT", g.math("DIVIDE", g.add("CameraData").outputs["View Distance"], -reach)))
    here = g.add("NewGeometry")
    if low:
        up = g.add("SeparateXYZ", {0: here.outputs["Position"]}).outputs[2]
        far = g.math("MAXIMUM", far, g.math("MULTIPLY", g.math("EXPONENT", g.math("DIVIDE", up, -low)), .75))
    toward = g.add("VectorMath", {0: here.outputs["Incoming"], 1: -SUN}, operation="DOT_PRODUCT").outputs["Value"]
    glow = g.ramp(toward, ((.72, (.42, .54, .76)), (.92, (.95, .56, .42)), (1, (1.2, .66, .28))))   # blue away from the sun, gold beside it
    light = g.add("Emission", {0: glow, 1: .95}).outputs[0]
    g.links.new(g.add("MixShader", {0: far, 1: surface, 2: light}).outputs[0], out.inputs["Surface"])
    return made


def paint(shape, colours):
    """Gives each point of a mesh its colour. colours: linear RGB, one row a point."""
    layer = shape.color_attributes.new("Colour", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", np.concatenate([colours, np.ones((len(colours), 1))], 1).astype("f").ravel())


def sheet(name, points, colours, made):
    """A surface from rows of points. points, colours: arrays of rows by columns by three."""
    rows, columns = points.shape[:2]
    n = np.arange(rows * columns).reshape(rows, columns)
    faces = np.stack([n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]], -1).reshape(-1, 4)
    shape = data.meshes.new(name)
    shape.from_pydata(points.reshape(-1, 3).tolist(), [], faces.tolist())
    shape.materials.append(made)
    shape.shade_smooth()
    paint(shape, colours.reshape(-1, 3))
    return link(data.objects.new(name, shape))


def mountains(name, far, deep, peaks, seed, rock, snow, snowline, made, columns=460, rows=46):
    """A range of hills. far, deep: metres to its foot and through it. peaks: (sideways place, height, half width, sharpness)."""
    points, colours = np.zeros((rows, columns, 3)), np.zeros((rows, columns, 3))
    for i, across in enumerate(np.linspace(-2.3, 2.3, columns)):
        tall = max(p[1] * max(0, 1 - abs(across - p[0]) / p[2]) ** p[3] for p in peaks)
        for j, u in enumerate(np.linspace(0, 1, rows)):         # u: 0 at the foot, 1 at the far side
            y = far + deep * u
            x = y * HALF * across
            a, b = x / far * 7, u * 3
            ridge, fold = 1 - abs(soft(a + .7 * b, b, seed)), 1 - abs(soft(a * 2.3 - b, b * 2.1, seed + 5))
            rise = min(1, u / .62) ** .85 if u < .62 else 1 - (u - .62) * .9
            z = tall * rise * (.62 + .3 * ridge + .16 * fold) - 6 * (u < .02)
            points[j, i], colours[j, i] = (x, y, z), snow if z > snowline * (1 + .35 * soft(a * 3, b * 3, seed + 9)) else rock
    sheet(name, points, colours, made)


def shore(name, far, deep, left, right, height, seed, made, columns=240, rows=50):
    """Low land rising from the water. height: metres of its top at a sideways place. Returns the object and its points."""
    points, colours = np.zeros((rows, columns, 3)), np.zeros((rows, columns, 3))
    for i, across in enumerate(np.linspace(left, right, columns)):
        for j in range(rows):
            u = j / (rows - 1)
            y = far + deep * u + deep * .05 * soft(across * 6, 0, seed)
            x = y * HALF * across
            k = min(1, u * 5.5)                                 # 0 at the water, 1 a little inland
            z = height(across) * ((1 - (1 - k) ** 2.2) * (.32 + .75 * min(1, u * 1.3)) + .1 * soft(x * .05, y * .05, seed) * k) - 1.2 * (1 - k)
            patch = soft(x * .09, y * .09, seed + 3)
            # Bare stone near the water runs into dark and light grass.
            stone = min(1, max(0, (height(across) * .18 + 1.6 + 1.2 * patch - z) / 1.6))
            grass = np.array((.1, .17, .05)) + np.array((.06, .04, .01)) * min(1, max(0, patch * 3 + .5))
            points[j, i], colours[j, i] = (x, y, z - .06), np.array((.3, .22, .17)) * stone + grass * (1 - stone)
    return sheet(name, points, colours, made), points


def spruce(seed, made):
    """One chunky spruce, a metre tall, made of six layers."""
    corners, faces, colours = [], [], []

    def hoop(radius, z, colour, ragged=0.):
        """Eleven points round the trunk. ragged: how far every third one sticks out."""
        first = len(corners)
        for k in range(11):
            a, out = 2 * math.pi * k / 11, 1 + ragged * ((k * 7 + seed) % 3 - 1)
            corners.append((radius * out * math.cos(a), radius * out * math.sin(a), z - (.02 if out > 1 else 0)))
            colours.append(colour)
        return first

    def join(a, b):
        faces.extend((a + k, a + (k + 1) % 11, b + (k + 1) % 11, b + k) for k in range(11))

    bark = (.1, .055, .03)
    join(hoop(.022, 0, bark), hoop(.018, .18, bark))
    for layer in range(6):
        u = layer / 6
        z, radius, high = .1 + .8 * u, .21 * (1 - u) ** .82 + .03, .27 * (1 - u * .35)
        green = (.016 + .035 * u, .095 + .1 * u, .058 + .018 * u)
        light = (green[0] * 2.3, green[1] * 1.75, green[2] * 1.2)
        under, rim = hoop(radius * .25, z + .03, tuple(.4 * c for c in green)), hoop(radius, z, green, .1)
        waist, tip = hoop(radius * .62, z + high * .35, light, .05), hoop(.004, z + high, light)
        join(under, rim), join(rim, waist), join(waist, tip)
    shape = data.meshes.new("Spruce")
    shape.from_pydata(corners, [], faces)
    shape.shade_smooth()
    paint(shape, np.array(colours))
    shape.materials.append(made)
    return shape


def forest(points, count, low, high, inland, seed, dice):
    """Trees on a shore. low, high: their height in metres. inland: how far up the first ones stand, 0 to 1. Returns them."""
    trees, (rows, columns) = [], points.shape[:2]
    while len(trees) < count:
        i, j = dice.randrange(columns), min(rows - 1, int(rows * (inland + (1 - inland) * dice.random())))
        x, y, z = points[j, i]
        thick = soft(x * .03, y * .03, seed)                    # trees stand in clumps, with clearings between
        if z < 2 or thick < -.22:
            count -= .2 if z < 2 else .3
            continue
        tree = link(data.objects.new("Tree", dice.choice(SPRUCES)))
        tall = dice.uniform(low, high) * (1 + .5 * max(0, thick)) * (1.35 if dice.random() < .08 else 1)
        tree.scale = (tall * dice.uniform(.95, 1.25),) * 2 + (tall,)
        tree.location = x + dice.uniform(-1, 1), y + dice.uniform(-1, 1), z - .3
        tree.rotation_euler = dice.uniform(-.04, .04), dice.uniform(-.04, .04), dice.random() * 6
        trees.append(tree)
    return trees


def boulder(at, size, seed, made, turn):
    """A rounded rock: a ball with soft slices taken off."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=at, rotation=(0, 0, turn))
    rock, cuts = bpy.context.object, np.random.default_rng(seed)
    out = cuts.normal(size=(12, 3))
    out /= np.linalg.norm(out, axis=1)[:, None]
    depths = cuts.uniform(.62, .86, 12)      # how far from the middle each slice is
    for corner in rock.data.vertices:
        p = np.array(corner.co)
        for way, depth in zip(out, depths):
            p = p - way * max(0, p @ way - depth) * .93
        corner.co = p * (1 + .03 * soft(p[0] * 2.5, p[1] * 2.5, p[2] * 2.5 + seed)) * size
    rock.data.materials.append(made)
    rock.data.shade_smooth()
    smooth = rock.modifiers.new("Smooth", "SMOOTH")
    smooth.factor, smooth.iterations = .5, 5
    return rock


def cloud(far, across, up, wide, high, seed, puffs):
    """A heap of balls melted into one cloud with a flat foot. up: degrees above the water. wide, high: metres."""
    dice, middle = random.Random(seed), spot(far, across, far * math.tan(math.radians(up)))
    bpy.ops.object.select_all(action="DESELECT")
    heap = []
    for _ in range(puffs):
        u = dice.uniform(-1, 1)
        size = high * (1 - abs(u) ** 1.7) * dice.uniform(.5, 1) + high * .12
        at = middle.x + u * wide, middle.y + dice.uniform(-1, 1) * high * .6, middle.z + size * .35
        bpy.ops.mesh.primitive_uv_sphere_add(radius=size, location=at, segments=20, ring_count=12)
        bpy.context.object.scale = 1.35, 1, .9
        heap.append(bpy.context.object)
    for puff in heap:
        puff.select_set(True)
    bpy.context.view_layer.objects.active = heap[0]
    bpy.ops.object.join()
    whole = bpy.context.object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    melt = whole.modifiers.new("Melt", "REMESH")
    melt.mode, melt.voxel_size, melt.use_smooth_shade = "VOXEL", high * .06, True
    lumps = data.textures.new(f"Lumps {seed}", "CLOUDS")
    lumps.noise_scale = high * .42
    swell = whole.modifiers.new("Swell", "DISPLACE")
    swell.texture, swell.strength, swell.texture_coords = lumps, high * .22, "GLOBAL"
    ease = whole.modifiers.new("Ease", "SMOOTH")
    ease.factor, ease.iterations = .5, 3
    for name in ("Melt", "Swell", "Ease"):
        bpy.ops.object.modifier_apply(modifier=name)
    foot = (whole.matrix_world.inverted() @ Vector((0, 0, middle.z))).z
    for corner in whole.data.vertices:
        if corner.co.z < foot:
            corner.co.z = foot + (corner.co.z - foot) * .18
    whole.data.materials.clear()
    whole.data.materials.append(CLOUD)
    whole.data.shade_smooth()


def mist(far, across, wide, high, up, thick, seed):
    """A soft upright sheet of mist between two ridges. wide, high: half its size. thick: 0 to 1."""
    made = data.materials.new("Mist")
    made.use_nodes = True
    g, out = Graph(made), next(n for n in made.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    place = g.add("TexCoord").outputs["UV"]
    round_ = g.add("Mapping", {0: place, "Location": (-1, -1, 0), "Scale": (2, 2, 0)}).outputs[0]
    middle = g.add("TexGradient", {0: round_}, gradient_type="SPHERICAL").outputs[1]
    streak = g.add("Mapping", {0: place, "Location": (seed, seed, 0), "Scale": (2.2, .7, 1)}).outputs[0]
    wisps = g.add("TexNoise", {0: streak, "Scale": 3, "Detail": 3}).outputs[0]
    much = g.add("Math", {0: g.math("MULTIPLY", middle, wisps), 1: thick * 2.2}, operation="MULTIPLY", use_clamp=True).outputs[0]
    light = g.add("Emission", {0: (1, .7, .48, 1)}).outputs[0]
    g.links.new(g.add("MixShader", {0: much, 1: g.add("BsdfTransparent").outputs[0], 2: light}).outputs[0], out.inputs[0])
    p, shape = spot(far, across, up), data.meshes.new("Mist")
    shape.from_pydata([(p.x + sx * wide, p.y, p.z + sz * high) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
    shape.uv_layers.new().data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    shape.materials.append(made)
    link(data.objects.new("Mist", shape))


# Two ranges of hills, snow on the far one. The outer peaks show only on very wide screens.
mountains("Far range", 7600, 2600, [(-.98, 1500, .55, 1.1), (-.42, 1750, .42, 1.05), (-.12, 1250, .36, 1.1), (.16, 820, .4, 1.2), (1.05, 900, .42, 1.3),
                                    (1.7, 1350, .5, 1.1), (-1.8, 1300, .55, 1.1)], 3, (.07, .12, .25), (1, .93, .9), 640, haze(material("Far", painted=True), 17000, 90))
mountains("Near range", 3300, 1200, [(-.8, 430, .6, 1), (-.22, 360, .45, 1.1), (.12, 190, .4, 1.2), (.95, 260, .36, 1.1), (1.3, 360, .5, 1), (1.95, 300, .5, 1),
                                     (-1.7, 420, .6, 1)], 11, (.035, .1, .13), (.05, .12, .13), 9999, haze(material("Near", painted=True), 6500, 40))

# The wooded headland on the left and the islet on the right. Everything in land also goes into the cut-out.
dice, land = random.Random(5), []           # the same trees on every run
TREE = haze(material("Tree", rough=.8, painted=True), 1700)
SPRUCES = [spruce(i, TREE) for i in (1, 2, 3, 4)]


def headland(across):
    """Height of the headland. It ends just left of the middle of the screen."""
    t = (across + .02) / -.98
    return 0 if t < 0 else 4 + 30 * min(1, t * 1.25) ** .9


def islet(across):
    """Height of the islet."""
    return max(0, 1 - abs(across - .93) / .2) ** .7 * 17


GROUND = haze(material("Ground", painted=True), 1500, 1.2)
head, head_points = shore("Headland", 165, 150, -1.25, .02, headland, 21, GROUND)
isle, isle_points = shore("Islet", 420, 120, .72, 1.3, islet, 33, haze(material("Islet ground", painted=True), 1500, 2))
more, more_points = shore("Headland for wide screens", 165, 150, -2.3, -1.2, headland, 21, GROUND)
land += [head, isle, more] + forest(head_points, 1100, 8, 15, .1, 2, dice) + forest(isle_points, 170, 9, 16, .12, 7, dice)
SHORE = haze(material("Shore rock", (.22, .17, .15), .85, (.33, .26, .21), .25), 1500, .8)
for k in range(34):                         # rocks along the waterline
    size = dice.uniform(1.3, 4.2)
    at = spot(165 + dice.uniform(-7, 6), -1.05 + 1.08 * k / 33 + dice.uniform(-.02, .02), -.3)
    land.append(boulder(at, (size * dice.uniform(1, 1.5), size, size * dice.uniform(.5, .95)), k, SHORE, dice.random() * 3))
for k in range(26):
    size = dice.uniform(1.5, 4)
    land.append(boulder(spot(165 + dice.uniform(-7, 6), -2.25 + 1.2 * k / 25, -.3), (size * 1.3, size, size * .7), 50 + k, SHORE, dice.random() * 3))
land += forest(more_points, 850, 8, 15, .1, 2, dice)

# Clouds glow a little, as the sun shines through them.
CLOUD = material("Cloud", (.95, .86, .84), 1)
g, body = Graph(CLOUD), CLOUD.node_tree.nodes["Principled BSDF"]
body.inputs["Emission Color"].default_value, body.inputs["Emission Strength"].default_value = (1, .62, .52, 1), .62
through = g.add("BsdfTranslucent", {0: (1, .72, .5, 1)}).outputs[0]
g.links.new(g.add("MixShader", {0: .45, 1: body.outputs[0], 2: through}).outputs[0], CLOUD.node_tree.nodes["Material Output"].inputs[0])
haze(CLOUD, 30000)
for one in ((11500, -.72, 8.6, 1500, 620, 1, 20), (12500, -.12, 6.8, 1300, 430, 2, 16), (12500, .93, 5.2, 1200, 420, 3, 16), (9500, .2, 12.6, 650, 170, 4, 10),
            (9500, -.98, 15.5, 900, 260, 6, 12), (13000, .27, 3.9, 900, 230, 5, 12), (11500, 1.7, 9, 1300, 460, 8, 16), (11500, -1.8, 7, 1300, 480, 9, 16)):
    cloud(*one)
for one in ((3000, -.3, 2600, 190, 60, 1, 1), (1200, -.55, 900, 60, 34, .9, 2), (1900, .25, 1100, 50, 18, .8, 3), (6800, .1, 5200, 330, 230, .7, 5),
            (700, .95, 300, 24, 12, .7, 4)):
    mist(*one)

# The sky: gold at the water, blue above, with three rings of glow round the sun's disc.
world = scene.world = data.worlds.new("Sky")
world.use_nodes = True
g = Graph(world)
way = g.add("TexCoord").outputs["Generated"]
colour = g.ramp(g.add("SeparateXYZ", {0: way}).outputs["Z"], (
    (0, (1, .56, .3)), (.05, (1, .6, .4)), (.13, (.8, .62, .6)), (.27, (.24, .52, .74)), (.5, (.05, .28, .58)), (1, (.02, .12, .34))))
near = g.math("MAXIMUM", g.add("VectorMath", {0: g.add("VectorMath", {0: way}, operation="NORMALIZE").outputs[0], 1: SUN}, operation="DOT_PRODUCT").outputs["Value"])
for tight, tone, strength in ((9, (1, .3, .05), .6), (90, (1, .5, .1), 1), (900, (1, .78, .45), 1.6)):
    colour = g.add("MixRGB", {0: g.math("POWER", near, tight), 1: colour, 2: (*[c * strength for c in tone], 1)}, blend_type="ADD").outputs[0]
disc = g.math("GREATER_THAN", near, math.cos(math.radians(1.35)))
colour = g.add("MixRGB", {0: disc, 1: colour, 2: (9, 6.6, 3.6, 1)}).outputs[0]
g.links.new(colour, world.node_tree.nodes["Background"].inputs[0])
world.node_tree.nodes["Background"].inputs[1].default_value = .95


def sun(toward, colour, power, wide):
    """A distant light. toward: the way to it. wide: its size in the sky, radians."""
    lamp = data.lights.new("Sun", "SUN")
    lamp.color, lamp.energy, lamp.angle = colour, power, wide
    piece = link(data.objects.new("Sun", lamp))
    piece.rotation_mode, piece.rotation_quaternion = "QUATERNION", (-Vector(toward)).to_track_quat("-Z", "Y")


sun(SUN, (1, .56, .24), 8.5, .03)
sun((-.75, -.8, .55), (1, .8, .62), 1.7, .2)    # soft light from behind the viewer

eye = scene.camera = link(data.objects.new("Eye", data.cameras.new("Eye")))
eye.location, eye.rotation_euler = (0, 0, EYE), (math.pi / 2, 0, 0)     # level, so the picture is an upright sheet
eye.data.clip_end, eye.data.lens = 60000, 18 / SPAN
eye.data.shift_y = (FOOT / SPAN + TALL / WIDE) / 2
r = scene.render
r.engine, r.resolution_x, r.resolution_y, r.image_settings.file_format = "CYCLES", WIDE, TALL, "PNG"
scene.cycles.use_denoising, scene.cycles.max_bounces, scene.cycles.sample_clamp_indirect = True, 4, 4
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "AgX", "AgX - Punchy", .28


def shoot(samples):
    """Renders the view and returns its pixels, top row last."""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    scene.cycles.samples, r.filepath = samples, str(OUT)
    bpy.ops.render.render(write_still=True)
    picture = data.images.load(str(OUT), check_existing=False)
    picture.colorspace_settings.name = "Non-Color"
    pixels = np.empty(WIDE * TALL * 4, np.float32)
    picture.pixels.foreach_get(pixels)
    data.images.remove(picture)
    return pixels.reshape(TALL, WIDE, 4)


def blur(pixels, radius):
    """A soft copy: three passes of a running mean, about a bell curve. radius: pixels."""
    size = max(1, int(radius))
    for axis in (0, 1) * 3:
        padded = np.pad(pixels, [(size + 1, size) if a == axis else (0, 0) for a in range(3)], "edge").cumsum(axis, dtype=np.float64)
        n = pixels.shape[axis]
        pixels = (np.take(padded, range(2 * size + 1, 2 * size + 1 + n), axis) - np.take(padded, range(n), axis)) / (2 * size + 1)
    return pixels


# The finish: a glow round bright parts, richer colours, warm lights and cool darks.
view = shoot(SAMPLES)[..., :3].astype(np.float64)
bright = np.clip((view.min(2, keepdims=True) / 2 + view.max(2, keepdims=True) / 2 - .8) / .2, 0, 1) * view
glow = sum(blur(bright, size) * strength for size, strength in ((9, .35), (36, .45), (114, .55)))
view = 1 - (1 - view) * (1 - glow * (1, .8, .58))
grey = view.mean(2, keepdims=True)
view = np.clip(grey + (view - grey) * 1.62, 0, 1)
view = np.clip(view * (1 + (view.mean(2, keepdims=True) - .45) * (.2, .02, -.26)), 0, 1)
view = np.clip(view + .16 * (view - .5) * (1 - np.abs(2 * view - 1)), 0, 1)

# The cut-out: only the land, down to the waterline.
for piece in scene.objects:
    piece.hide_render = piece not in land and piece.type == "MESH"
bpy.ops.mesh.primitive_plane_add(size=9000, location=(0, 4400, 0))
bpy.context.object.is_holdout = True
r.film_transparent, r.image_settings.color_mode = True, "RGBA"
view = np.concatenate([view, shoot(16)[..., 3:]], 2)

view[..., :3] += (np.random.default_rng(1).random((TALL, WIDE, 3)) - .5) / 255     # hides the steps in the sky
sheet_ = data.images.new("Backdrop", WIDE, TALL, alpha=True)
sheet_.colorspace_settings.name, sheet_.alpha_mode = "Non-Color", "CHANNEL_PACKED"
sheet_.pixels.foreach_set(np.clip(view, 0, 1).astype(np.float32).ravel())
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "Raw", "None", 0
r.image_settings.compression = 90
sheet_.save_render(str(OUT), scene=scene)
print("Backdrop:", OUT, OUT.stat().st_size, "bytes")
