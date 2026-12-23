"""Builds the main menu's bell buoy, seals on their rock, whale's tail, gulls and shark, and bakes their textures. Run: python Tools/Menu/buoy.py (needs the bpy package, 5.x).

Writes MenuBuoy.fbx and its three HDRP maps to Assets/Minnow/Art/Astra/MenuBuoy, in the layout AstraModels.cs imports.
The boards carry no words. Runtime/MenuScene.cs finds them as "Board 0" to "Board 6" and "Board Quit", tilts and rocks
them, and draws the words on top, so that one board can say different things. Guide: Docs/Main-Menu.md.
Units are metres. Blender's front (-Y) becomes Unity's forward (+Z). Height 0 is just under the waterline.
"""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

FOLDER = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra/MenuBuoy"  # where Unity picks the model up
SIZE = 2048                                 # width and height of the baked maps, pixels
random.seed(4)                              # the same rough edges on every run
bpy.ops.wm.read_factory_settings(use_empty=True)
scene, data = bpy.context.scene, bpy.data


def paint(name, colour, rough=.5, metal=0., mottle=.25, worn=None, scale=6., bump=.15, grain=False):
    """Makes a hand-painted looking material. colour: linear RGB. mottle: how blotchy the paint is, 0 to 1.
    worn: colour where the paint has chipped off, or None. scale: size of the blotches, larger is finer.
    bump: depth of the surface. grain: stretch the blotches along a plank."""
    m = data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    out = nodes["Principled BSDF"]
    out.inputs["Roughness"].default_value, out.inputs["Metallic"].default_value = rough, metal
    where = nodes.new("ShaderNodeTexCoord")                 # position on the object
    stretch = nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (.55, 1, 6) if grain else (1, 1, 1)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 9
    noise.inputs["Roughness"].default_value = .62
    ramp = nodes.new("ShaderNodeValToRGB").color_ramp       # noise to colour
    shades = nodes[-1]
    dark, light = [c * (1 - mottle * 1.6) for c in colour], [min(1, c * (1 + mottle * .6)) for c in colour]
    ramp.elements[0].position, ramp.elements[0].color = .3, dark + [1]
    ramp.elements[1].position, ramp.elements[1].color = .62, light + [1]
    if worn:
        ramp.elements[0].position, ramp.elements[0].color = .27, list(worn) + [1]
        ramp.elements.new(.305).color = [c * (1 - mottle) for c in colour] + [1]
    rough_up = nodes.new("ShaderNodeBump")
    rough_up.inputs["Strength"].default_value, rough_up.inputs["Distance"].default_value = bump, .03
    links.new(where.outputs["Object"], stretch.inputs["Vector"])
    links.new(stretch.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], shades.inputs["Fac"])
    links.new(shades.outputs["Color"], out.inputs["Base Color"])
    links.new(noise.outputs["Fac"], rough_up.inputs["Height"])
    links.new(rough_up.outputs["Normal"], out.inputs["Normal"])
    return m


RUST = (.23, .075, .03)                     # bare metal under chipped paint
RED = paint("Red", (.8, .05, .022), .42, 0, .3, RUST, 5)
CREAM = paint("Cream", (.85, .74, .5), .5, 0, .2, (.25, .1, .04))
IRON = paint("Iron", (.05, .075, .085), .45, .6, .4, (.2, .08, .03), 7)
BRASS = paint("Brass", (.85, .48, .12), .3, .4, .35, (.12, .3, .22), 4, .08)
WEED = paint("Weed", (.05, .12, .04), .75, 0, .5, None, 16, .8)
GLASS = paint("Lamp glass", (1, .62, .22), .2, 0, .02)
WHITE = paint("Feathers", (.9, .9, .86), .6, 0, .05)
GREY = paint("Wing", (.32, .36, .4), .6, 0, .1)
BEAK = paint("Beak", (1, .5, .05), .4, 0, .05)
EYE = paint("Eye", (.01, .01, .01), .1, 0, 0)
BARE = (.2, .11, .055)                      # wood under chipped paint
TEAL, ORANGE, NAVY, PLANK = (paint(name, c, .6, 0, .28, BARE, 3, .35, True) for name, c in (
    ("Teal board", (.016, .19, .19)), ("Orange board", (.9, .26, .02)), ("Navy board", (.016, .075, .23)), ("Plank", (.8, .64, .4))))
STONE = paint("Stone", (.25, .2, .19), .85, 0, .22, None, 1.3, .15)
SEALS = [paint("Light seal", (.42, .32, .24), .5, 0, .24, None, 5, .03), paint("Dark seal", (.27, .22, .2), .5, 0, .26, None, 5, .03)]
MUZZLE = paint("Muzzle", (.62, .52, .42), .6, 0, .05)
WHALE = paint("Whale skin", (.03, .055, .085), .35, 0, .15, None, 2, .05)
WINGTIP = paint("Wing tip", (.08, .09, .12), .6, 0, .05)
SKIN = paint("Shark skin", (.06, .09, .13), .4, 0, .12, None, 4, .05)
TRIM = paint("Trim", (.95, .87, .66), .55, 0, .12, None, 9, .05)        # painted border on dark boards
DARK_TRIM = paint("Dark trim", (.12, .04, .015), .6, 0, .1)             # and on light ones

groups = {}                                 # finished object name: the pieces that make it up


def keep(piece, material, group, bevel=0., smooth=True):
    """Colours a piece, rounds its edges by bevel metres and files it under the object it becomes part of."""
    piece.data.materials.append(material)
    if bevel:
        soft = piece.modifiers.new("Soft edges", "BEVEL")
        soft.width, soft.segments, soft.limit_method = bevel, 2, "ANGLE"
    if smooth:
        for face in piece.data.polygons:
            face.use_smooth = True
    groups.setdefault(group, []).append(piece)
    return piece


def mesh(points, faces):
    """A new object from points and faces."""
    shape = data.meshes.new("Part")
    shape.from_pydata(points, [], faces)
    piece = data.objects.new("Part", shape)
    scene.collection.objects.link(piece)
    return piece


def lathe(outline, material, group="Buoy", sides=48):
    """Spins an outline of (radius, height) pairs round the middle."""
    points = [(r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)
              for r, z in outline for i in range(sides)]
    faces = [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i)
             for j in range(len(outline) - 1) for i in range(sides)]
    return keep(mesh(points, faces), material, group)


def bar(a, b, radius, material, group="Buoy", sides=10):
    """A round bar from a to b."""
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=(b - a).length, location=(a + b) / 2, vertices=sides)
    piece = bpy.context.object
    piece.rotation_mode, piece.rotation_quaternion = "QUATERNION", (b - a).to_track_quat("Z", "Y")
    return keep(piece, material, group)


def box(at, size, material, bevel=.02):
    """A block with its middle at a point."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    piece = bpy.context.object
    piece.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return keep(piece, material, "Buoy", bevel)


def ring(radius, thick, at, material, group="Buoy", turn=(0, 0, 0)):
    """A hoop. thick: radius of its tube."""
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=thick, location=at, rotation=turn,
                                     major_segments=40, minor_segments=10)
    return keep(bpy.context.object, material, group)


def ball(at, size, material, group="Buoy", turn=(0, 0, 0), detail=12):
    """A ball, or an egg when size has three lengths."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=at, rotation=turn, segments=detail, ring_count=detail * 2 // 3)
    piece = bpy.context.object
    piece.scale = (size,) * 3 if isinstance(size, (int, float)) else size
    return keep(piece, material, group)


def tube(path, sizes, material, group, sides=20):
    """A smooth body through the points of path. sizes: half its width and half its height at each point."""
    path = [Vector(p) for p in path]
    points, last = [], len(path) - 1
    for i, p in enumerate(path):
        along = (path[min(last, i + 1)] - path[max(0, i - 1)]).normalized()
        side = along.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > .001 else Vector((0, 1, 0))
        up = side.cross(along)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            points.append(p + side * (math.cos(a) * sizes[i][0]) + up * (math.sin(a) * sizes[i][1]))
    return keep(skin(points, sides), material, group)


def skin(points, sides):
    """Joins rings of points into one closed, rounded shape. sides: points in a ring."""
    rings = len(points) // sides
    faces = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k)
             for i in range(rings - 1) for k in range(sides)]
    piece = mesh(points, faces + [tuple(range(sides - 1, -1, -1)), tuple(range((rings - 1) * sides, rings * sides))])
    piece.modifiers.new("Round", "SUBSURF").levels = 1
    return piece


# The float: fat and toy-like, with a band of weed at the waterline.
lathe([(0, -.9), (1, -.9), (1.5, -.55), (1.72, -.15), (1.74, .12)], RED)
lathe([(1.74, .12), (1.75, .2), (1.75, .42), (1.72, .5)], CREAM)
lathe([(1.72, .5), (1.62, .66), (1.4, .76), (0, .8)], RED)
ring(1.73, .1, (0, 0, 0), WEED)
ring(1.77, .05, (0, 0, .5), IRON)
for i in range(20):
    ball((1.52 * math.cos(math.pi * i / 10), 1.52 * math.sin(math.pi * i / 10), .71), .045, IRON, detail=8)
for turn in (-.55, .55, 2.2, -2.2):         # lifting eyes
    turn -= math.pi / 2
    ring(.13, .035, (1.28 * math.cos(turn), 1.28 * math.sin(turn), .86), IRON, turn=(math.pi / 2, 0, turn))

# The tower, four legs leaning in.
FOOT, TOP = .76, 4.35                       # heights of its two ends
legs = [(x, y) for x in (-1, 1) for y in (-1, 1)]


def reach(z):
    """How far a leg is from the middle at a height."""
    return 1.02 + (.5 - 1.02) * (z - FOOT) / (TOP - FOOT)


for x, y in legs:
    bar((x * reach(FOOT), y * reach(FOOT), FOOT), (x * .5, y * .5, TOP), .07, CREAM)
    box((x * 1.02, y * 1.02, .81), (.34, .34, .07), IRON)
for z in (1.7, 3.3):
    w = reach(z)
    corners = [(-w, -w, z), (w, -w, z), (w, w, z), (-w, w, z)]
    for i in range(4):
        bar(corners[i], corners[(i + 1) % 4], .045, CREAM)
for low, high in ((.8, 1.7), (1.7, 3.3)):   # crossed rods on the sides and the back
    a, b = reach(low), reach(high)
    for s in (-1, 1):
        bar((s * a, -a, low), (s * b, b, high), .03, IRON)
        bar((s * a, a, low), (s * b, -b, high), .03, IRON)
        bar((-s * a, a, low), (s * b, b, high), .03, IRON)

# The bell stage and the lantern.
box((0, 0, 4.38), (1.5, 1.5, .12), RED, .04)
for x, y in legs:
    bar((x * .6, y * .6, 4.4), (x * .47, y * .47, 5.95), .055, CREAM)
box((0, 0, 6), (1.3, 1.3, .12), RED, .04)
bar((-.5, 0, 5.86), (.5, 0, 5.86), .05, IRON)
lathe([(.34, 6.06), (.34, 6.16), (.28, 6.18)], IRON)
lathe([(.24, 6.16), (.27, 6.35), (.24, 6.62), (0, 6.66)], GLASS, "Lamp", 24)
for i in range(6):
    x, y = .28 * math.cos(i * math.pi / 3), .28 * math.sin(i * math.pi / 3)
    bar((x, y, 6.16), (x, y, 6.66), .018, IRON, sides=6)
lathe([(.38, 6.64), (.36, 6.7), (.12, 6.9), (.05, 6.93), (0, 7.02)], RED)
for s in (-1, 1):                           # hammers beside the bell
    bar((s * .62, 0, 5.75), (s * .7, -.05, 5), .03, IRON)
    ball((s * .66, -.02, 4.93), .1, IRON)
# The bell hangs from its bar at 5.86 m and swings about it, so MenuScene.cs turns it about that point.
lathe([(0, 5.74), (.13, 5.73), (.24, 5.66), (.29, 5.5), (.32, 5.25), (.38, 5), (.52, 4.82), (.56, 4.76), (.53, 4.73),
       (.46, 4.8), (0, 5.4)], BRASS, "Bell")
ring(.355, .022, (0, 0, 5.08), BRASS, "Bell")
ring(.305, .018, (0, 0, 5.48), BRASS, "Bell")
bar((0, 0, 5.7), (0, 0, 5.86), .05, IRON, "Bell")
bar((0, 0, 5.4), (0, 0, 4.74), .025, IRON, "Clapper")
ball((0, 0, 4.7), .1, IRON, "Clapper")
lifebuoy = ring(.34, .095, (1.75, -.75, .98), ORANGE, turn=(math.pi / 2 - .45, 0, .35))  # hung on the side
lifebuoy.data.materials.append(WHITE)
for face in lifebuoy.data.polygons:         # four white bands, 36 degrees wide, between the quarters of the hoop
    away = math.degrees(math.atan2(face.center.y, face.center.x)) % 90 - 45  # degrees from the middle of the nearest band
    face.material_index = int(abs(away) < 18)

# A gull on the lantern, turned to look at the boat.
heading = -.75                              # which way it faces, radians


def gull(at, size, material, tip=0.):
    """One rounded piece of the gull. at: from its feet, beak along x. tip: nose up, radians."""
    x, y, z = (1.15 * c for c in at)
    ball((x * math.cos(heading) - y * math.sin(heading), x * math.sin(heading) + y * math.cos(heading), z + 7),
         tuple(1.15 * s for s in size), material, "Gull", (0, tip, heading), 18)


gull((0, 0, .3), (.34, .2, .21), WHITE, -.25)
gull((.25, 0, .62), (.17, .155, .17), WHITE)
gull((.17, 0, .46), (.13, .12, .17), WHITE)
gull((-.42, 0, .24), (.16, .06, .05), GREY, -.2)
gull((.45, 0, .58), (.14, .045, .05), BEAK)
for s in (-1, 1):
    gull((-.08, s * .12, .34), (.3, .09, .15), GREY, -.12)
    gull((.33, s * .11, .68), (.055, .05, .06), WHITE)
    gull((.365, s * .14, .68), (.028, .025, .032), EYE)
    gull((.02, s * .07, .07), (.018, .018, .1), BEAK)


def board(name, at, wide, high, material, trim, point=0):
    """A painted sign, built level. at: its middle. trim: border paint. point: 1 or -1 ends it in an arrow to the right or left."""
    half, tall, thick = wide / 2, high / 2, .11
    corners = [(-half, -tall), (half, -tall)] + [(half + high * .55, 0)] * (point > 0) + [(half, tall), (-half, tall)] + \
        [(-half - high * .55, 0)] * (point < 0)
    corners = [(x + random.uniform(-.025, .025), z + random.uniform(-.018, .018)) for x, z in corners]  # hand-sawn
    count, face = len(corners), -thick / 2  # face: the front of the board
    group = "Board " + name
    shape = mesh([(x, y, z) for y in (face, -face) for x, z in corners],
                 [tuple(range(count)), tuple(range(2 * count - 1, count - 1, -1))] +
                 [(i, i + count, (i + 1) % count + count, (i + 1) % count) for i in range(count)])
    keep(shape, material, group, .025, False)
    line = [(x * (1 - .12 / half) if abs(x) <= half + .05 else x - math.copysign(.17, x), z * (1 - .085 / tall)) for x, z in corners]
    for i in range(count):
        (ax, az), (bx, bz) = line[i], line[(i + 1) % count]
        bar((ax, face - .002, az), (bx, face - .002, bz), .011, trim, group, 6)
    for x in (-1, 1):
        for z in (-1, 1):
            ball((x * (half - .05), face, z * tall * .55), .026, IRON, group, detail=8)
    for piece in groups[group]:
        piece.location += Vector(at)


# Material, arrow, sideways place, height above the sea, width and height of each board, top to bottom.
# The first is what most players want, so it is the largest and the only orange one.
SIGNS = [(ORANGE, 1, .1, 4.04, 3.5, .66), (TEAL, 0, -.08, 3.39, 3.35, .52), (NAVY, -1, .06, 2.82, 3, .52), (TEAL, 1, 0, 2.29, 2.75, .43),
         (NAVY, 0, .05, 1.82, 2.5, .43), (TEAL, -1, -.04, 1.36, 2.35, .41), (NAVY, 0, .08, .91, 2.15, .4)]
for i, (colour, point, x, up, wide, high) in enumerate(SIGNS):
    board(str(i), (x, -1.17 - .03 * (i % 2), up), wide, high, colour, TRIM, point)
board("Quit", (-.62, -1.8, .48), 1.05, .36, PLANK, DARK_TRIM)

# Everything below stands apart, so nothing bakes a shadow on the buoy. Each is moved back to nought at the end.
ROCK_AT = Vector((12, 0, 0))                # the rock and its two small ones, rounded by soft slices
for at, size, seed in (((0, 0, -.12), (2, 1.25, .95), 41), ((1.75, .5, -.2), (1.1, .9, .62), 44), ((-1.9, -.3, -.2), (.55, .5, .42), 47)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1, location=ROCK_AT + Vector(at))
    rock, cuts = bpy.context.object, np.random.default_rng(seed)    # the same slices on every run
    out = cuts.normal(size=(12, 3))         # directions the slices face
    out /= np.linalg.norm(out, axis=1)[:, None]
    points = np.array([v.co for v in rock.data.vertices])
    for way, depth in zip(out, cuts.uniform(.62, .86, 12)):
        points -= np.maximum(points @ way - depth, 0)[:, None] * way * .93
    for v, co in zip(rock.data.vertices, points * size):
        v.co = co
    ease = rock.modifiers.new("Smooth", "SMOOTH")
    ease.factor, ease.iterations = .5, 5
    keep(rock, STONE, "Rock")

# Two seals, nose along +x, each with a head that turns about its neck.
SEAL_AT = [Vector((18, 0, 0)), Vector((18, 4, 0))]
NECK = [Vector((.76, 0, .83)), Vector((.76, 0, .68))]       # where each head turns, from the seal's belly
for i, (at, neck, coat) in enumerate(zip(SEAL_AT, NECK, SEALS)):
    body, rise = f"Seal {i}", (neck.z - .4) / .69           # rise: how far it holds its head up
    tube([at + Vector(p) for p in ((-1.02, 0, .42), (-.85, 0, .3), (-.6, 0, .24), (-.25, 0, .29), (.12, 0, .33), (.42, 0, .4),
                                   (.62, 0, .4 + rise * .35), (.74, 0, .4 + rise * .62), (.8, 0, .4 + rise * .8))],
         [(.05, .05), (.1, .09), (.19, .17), (.29, .27), (.33, .31), (.28, .29), (.24, .25), (.21, .21), (.17, .17)], coat, body)
    for s in (-1, 1):                       # front and back flippers
        tube([at + Vector(p) for p in ((.35, s * .22, .22), (.4, s * .42, .1), (.36, s * .6, .05))], [(.1, .05), (.09, .035), (.03, .015)], coat, body)
        tube([at + Vector(p) for p in ((-.95, s * .03, .4), (-1.15, s * .12, .52), (-1.3, s * .22, .6))], [(.05, .04), (.09, .03), (.05, .015)], coat, body)
    middle, face = at + Vector((.86, 0, .4 + rise * .9)), f"Seal {i} head"
    ball(middle, (.225, .215, .205), coat, face, detail=24)
    ball(middle + Vector((.175, 0, -.05)), (.095, .12, .085), MUZZLE, face, detail=18)
    ball(middle + Vector((.262, 0, -.005)), (.03, .042, .028), EYE, face)
    for s in (-1, 1):
        ball(middle + Vector((.125, s * .125, .055)), .05, EYE, face, detail=16)
        ball(middle + Vector((.165, s * .13, .076)), .01, WHITE, face, detail=8)
        for k in range(3):                  # whiskers
            bar(middle + Vector((.2, s * .06, -.05 - .012 * k)), middle + Vector((.26, s * .24, -.03 - .045 * k)), .0035, MUZZLE, face, 6)

# The tail of a whale going down. Its flukes spread along x.
FLUKE_AT = Vector((26, 0, 0))
tube([FLUKE_AT + Vector(p) for p in ((0, .6, -1.2), (0, .25, -.3), (0, .05, .6), (0, 0, 1.25), (0, 0, 1.75), (0, 0, 2.1))],
     [(.7, .8), (.5, .6), (.3, .4), (.22, .24), (.26, .15), (.12, .07)], WHALE, "Fluke")
edge = []                                   # rings of eight points from the left tip to the right one
for u in np.linspace(-1, 1, 33):
    x = abs(u)
    low = 1.55 + 1.45 * x ** 1.75           # lower and upper edge of the flukes, with a notch in the middle
    high = max(low + .015, 2.28 + .42 * min(1, x * 3) ** .7 * (1 - .15 * x) + .42 * x ** 2.6)
    for k in range(8):
        a = math.pi * k / 4
        edge.append(FLUKE_AT + Vector((2.15 * u, -.22 * x * x + math.cos(a) * (.13 * (1 - x) ** .6 + .012),
                                       (low + high) / 2 + math.sin(a) * (high - low) / 2)))
keep(skin(edge, 8), WHALE, "Fluke")

# A gull on the wing, beak along +x. Each wing turns about its shoulder.
BIRD_AT, SHOULDER = Vector((32, 0, 0)), Vector((.08, .06, .05))
tube([BIRD_AT + Vector(p) for p in ((-.42, 0, .02), (-.3, 0, .02), (0, 0, 0), (.25, 0, .02), (.38, 0, .05))],
     [(.1, .015), (.07, .05), (.115, .1), (.09, .09), (.07, .07)], WHITE, "Bird", 12)
tube([BIRD_AT + Vector(p) for p in ((.38, 0, .05), (.45, 0, .045), (.51, 0, .035))], [(.055, .055), (.03, .03), (.008, .008)], BEAK, "Bird", 10)
for s, name in ((-1, "Bird wing 0"), (1, "Bird wing 1")):
    tube([BIRD_AT + Vector((x, s * y, z)) for x, y, z in ((.08, .06, .05), (.13, .42, .24), (.02, .85, .31), (-.1, 1.1, .295))],
         [(.13, .02), (.12, .02), (.085, .015), (.05, .01)], WHITE, name, 10)
    tube([BIRD_AT + Vector((x, s * y, z)) for x, y, z in ((-.08, 1.05, .302), (-.22, 1.32, .26))], [(.055, .012), (.012, .004)], WINGTIP, name, 8)

# The shark swims along +x with its back .16 m under the water, so only the two fins show.
SHARK_AT = Vector((40, 0, 0))               # where it is built, moved back to nought at the end


def fin(at, high, root, rake, thick):
    """An upright swept fin. at: middle of its base along the back. root: its length there. rake: how far the tip trails."""
    edge = [(root * .55, -.35), (root * .36, high * .35), (root * .08, high * .72), (-rake * .55, high * .96), (-rake, high),
            (-rake * .72, high * .8), (-root * .27, high * .42), (-root * .33, high * .15), (-root * .45, -.35)]
    count = len(edge)
    # Thick in the front third, thin at every edge.
    corners = [(x + at, side * thick * (1 - max(z, 0) / high * .85) * (1 if i in (1, 2) else .15), z)
               for side in (-1, 1) for i, (x, z) in enumerate(edge)]
    piece = mesh(corners, [tuple(range(count)), tuple(range(2 * count - 1, count - 1, -1))] +
                 [(i, i + count, (i + 1) % count + count, (i + 1) % count) for i in range(count)])
    piece.location = SHARK_AT
    return keep(piece, SKIN, "Shark", .02)


fin(0, .76, .84, .5, .07)                   # back fin
fin(-1.4, .34, .36, .27, .03)               # tip of the tail
ball(SHARK_AT + Vector((0, 0, -.42)), (1.5, .27, .25), SKIN, "Shark", detail=24)

# Join each group into one object with the modifiers applied. Boards and the bell keep their own middle to turn about.
finished = []
for name, pieces in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for piece in pieces:
        piece.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    whole = bpy.context.object
    whole.name = whole.data.name = name
    if name == "Fluke":                     # melt the flukes and the stem into one skin
        melt = whole.modifiers.new("Melt", "REMESH")
        melt.mode, melt.voxel_size, melt.use_smooth_shade = "VOXEL", .03, True
        ease = whole.modifiers.new("Ease", "SMOOTH")
        ease.factor, ease.iterations = .5, 6
        whole.modifiers.new("Fewer faces", "DECIMATE").ratio = .15
        for step in ("Melt", "Ease", "Fewer faces"):
            bpy.ops.object.modifier_apply(modifier=step)
        whole.data.shade_smooth()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    finished.append(whole)
bpy.ops.object.select_all(action="DESELECT")
for whole in finished:
    whole.select_set(True)
bpy.context.view_layer.objects.active = finished[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.002)
bpy.ops.object.mode_set(mode="OBJECT")

# Bake. Every material gets the same target image, and all objects share one sheet.
scene.render.engine = "CYCLES"
scene.render.bake.margin = 6
materials = {m for whole in finished for m in whole.data.materials}


def bake(kind, samples=1, **options):
    """Bakes one map over the whole buoy and returns its pixels."""
    image = data.images.new(kind, SIZE, SIZE, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    for m in materials:
        target = m.node_tree.nodes.get("Target") or m.node_tree.nodes.new("ShaderNodeTexImage")
        target.name, target.image = "Target", image
        m.node_tree.nodes.active = target
    scene.cycles.samples = samples
    bpy.ops.object.bake(type=kind, use_clear=True, **options)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(SIZE, SIZE, 4)


def save(name, pixels, colour):
    """Writes a map. colour: RGBA mode for the mask, RGB for the others."""
    sheet = data.images.new(name, SIZE, SIZE, alpha=colour == "RGBA")
    sheet.colorspace_settings.name = "Non-Color"
    sheet.alpha_mode = "CHANNEL_PACKED"
    sheet.pixels.foreach_set(pixels.astype(np.float32).ravel())
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", colour
    scene.render.image_settings.compression = 90
    scene.view_settings.view_transform = "Raw"
    sheet.save_render(str(FOLDER / f"MenuBuoy-{name}.png"), scene=scene)


FOLDER.mkdir(parents=True, exist_ok=True)
save("Normal", bake("NORMAL"), "RGB")
smooth = 1 - bake("ROUGHNESS")[..., 0]
shade = bake("AO", 12)[..., 0]              # soft shadow in the corners
metal = {m: m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value for m in materials}
for m in materials:                         # metal paint has no plain colour of its own to bake
    m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0
colour = bake("DIFFUSE", pass_filter={"COLOR"})
colour[..., :3] = np.where(colour[..., :3] <= .0031308, colour[..., :3] * 12.92, 1.055 * np.clip(colour[..., :3], 0, 1) ** (1 / 2.4) - .055)
save("Colour", colour, "RGB")
for m in materials:                         # show how metallic each paint is as light, and bake that
    b = m.node_tree.nodes["Principled BSDF"]
    for link in list(b.inputs["Base Color"].links):
        m.node_tree.links.remove(link)
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (metal[m],) * 3 + (1,), 1
shine = bake("EMIT")[..., 0]
save("Mask", np.stack([shine, shade, np.zeros_like(shine), smooth], -1), "RGBA")

# Zero each moving part on its own middle, as Unity turns it about that point.
PIVOTS = {"Bell": (0, 0, 5.86), "Clapper": (0, 0, 5.4), "Gull": (0, 0, 7), "Rock": ROCK_AT, "Shark": SHARK_AT, "Fluke": FLUKE_AT, "Bird": BIRD_AT,
          "Seal 0": SEAL_AT[0], "Seal 1": SEAL_AT[1], "Seal 0 head": SEAL_AT[0] + NECK[0], "Seal 1 head": SEAL_AT[1] + NECK[1],
          "Bird wing 0": BIRD_AT + SHOULDER * Vector((1, -1, 1)), "Bird wing 1": BIRD_AT + SHOULDER}
HOME = {"Seal 0 head": NECK[0], "Seal 1 head": NECK[1], "Bird wing 0": SHOULDER * Vector((1, -1, 1)), "Bird wing 1": SHOULDER,
        **{name: (0, 0, 0) for name in ("Rock", "Shark", "Fluke", "Bird", "Seal 0", "Seal 1")}}     # where each stands in the file, if not at its pivot
for whole in finished:
    at = Vector(PIVOTS.get(whole.name, (0, 0, 0)))
    if whole.name.startswith("Board"):
        low, high = (Vector(f(c[k] for c in whole.bound_box) for k in range(3)) for f in (min, max))
        at = (low + high) / 2
    whole.data.transform(whole.matrix_world.Translation(-at))
    whole.location = HOME.get(whole.name, at)
# One material for each part. Unity gives the baked textures to the first one only, and the others would stay plain grey.
for whole in finished:
    whole.data.materials.clear()
    whole.data.materials.append(STONE)
    whole.data.polygons.foreach_set("material_index", [0] * len(whole.data.polygons))
bpy.ops.export_scene.fbx(filepath=str(FOLDER / "MenuBuoy.fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Z",
                         axis_up="Y", bake_space_transform=True, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
print("Menu buoy:", sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in finished), "faces,", [o.name for o in finished])
