"""Builds the main menu's bell buoy, its seal rock and its shark, and bakes their textures. Run: python Tools/Menu/buoy.py (needs the bpy package, 5.x).

Writes MenuBuoy.fbx and its three HDRP maps to Assets/Minnow/Art/Astra/MenuBuoy, in the layout AstraModels.cs imports.
The boards carry no words. Runtime/MenuBuoy.cs finds them as "Board 0" to "Board 6" and "Board Quit", tilts and rocks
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
RED = paint("Red", (.62, .055, .03), .42, 0, .3, RUST, 5)
CREAM = paint("Cream", (.85, .74, .5), .5, 0, .2, (.25, .1, .04))
IRON = paint("Iron", (.05, .075, .085), .45, .6, .4, (.2, .08, .03), 7)
BRASS = paint("Brass", (.85, .48, .12), .24, 1, .35, (.12, .3, .22), 4, .08)
WEED = paint("Weed", (.05, .12, .04), .75, 0, .5, None, 16, .8)
GLASS = paint("Lamp glass", (1, .62, .22), .2, 0, .02)
WHITE = paint("Feathers", (.9, .9, .86), .6, 0, .05)
GREY = paint("Wing", (.32, .36, .4), .6, 0, .1)
BEAK = paint("Beak", (1, .5, .05), .4, 0, .05)
EYE = paint("Eye", (.01, .01, .01), .1, 0, 0)
BARE = (.2, .11, .055)                      # wood under chipped paint
GREEN, ORANGE, BLUE, PLANK, CRIMSON = (paint(name, c, .6, 0, .28, BARE, 3, .35, True) for name, c in (
    ("Green board", (.03, .16, .14)), ("Orange board", (.85, .27, .03)), ("Blue board", (.04, .14, .26)),
    ("Plank", (.7, .55, .34)), ("Red board", (.5, .05, .03))))
STONE = paint("Stone", (.2, .17, .15), .85, 0, .3, None, 3, .5)
SKIN = paint("Shark skin", (.085, .115, .15), .4, 0, .12, None, 4, .05)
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
# The bell hangs from its bar at 5.86 m and swings about it, so MenuBuoy.cs turns it about that point.
lathe([(0, 5.74), (.13, 5.73), (.24, 5.66), (.29, 5.5), (.32, 5.25), (.38, 5), (.52, 4.82), (.56, 4.76), (.53, 4.73),
       (.46, 4.8), (0, 5.4)], BRASS, "Bell")
ring(.355, .022, (0, 0, 5.08), BRASS, "Bell")
ring(.305, .018, (0, 0, 5.48), BRASS, "Bell")
bar((0, 0, 5.7), (0, 0, 5.86), .05, IRON, "Bell")
bar((0, 0, 5.4), (0, 0, 4.74), .025, IRON, "Clapper")
ball((0, 0, 4.7), .1, IRON, "Clapper")
ring(.34, .095, (1.75, -.75, .98), ORANGE, turn=(math.pi / 2 - .45, 0, .35))  # a lifebuoy hung on the side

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


# Material, border, arrow and sideways place of each board, top to bottom. The first is what most players want.
SIGNS = [(ORANGE, DARK_TRIM, 1, .08, 3.15), (GREEN, TRIM, 0, -.05, 3.1), (BLUE, TRIM, -1, 0, 3.05), (GREEN, TRIM, 1, .05, 3.1),
         (BLUE, TRIM, 0, -.1, 2.75), (GREEN, TRIM, -1, .02, 3.15), (CRIMSON, TRIM, 1, .05, 2.7)]
for i, (colour, trim, point, x, wide) in enumerate(SIGNS):
    board(str(i), (x, -1.17 - .02 * (i % 2), 4.05 - .485 * i), wide, .44, colour, trim, point)
board("Quit", (-.98, -1.55, .7), 1, .34, PLANK, DARK_TRIM)

# The seal rock: a ball with slices taken off, and a flat top to lie on. It stands apart so the buoy bakes no shadow on it.
ROCK_AT = Vector((12, 0, 0))                # where it is built, moved back to nought at the end
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=ROCK_AT)
rock = bpy.context.object
points = np.array([v.co for v in rock.data.vertices])
cuts = np.random.default_rng(3)             # the same slices on every run
for _ in range(9):
    out = cuts.normal(size=3)               # direction a slice faces
    out /= np.linalg.norm(out)
    points -= np.maximum(points @ out - cuts.uniform(.6, .8), 0)[:, None] * out
points[:, 2] = np.minimum(points[:, 2], .62)
points *= (2.3, 1.43, 1.35)                 # half width, half depth and height, metres. The top is .84 m up.
for v, co in zip(rock.data.vertices, points):
    v.co = co
keep(rock, STONE, "Rock", 0, False)

# The shark swims along +x with its back .16 m under the water, so only the two fins show.
SHARK_AT = Vector((20, 0, 0))               # where it is built, moved back to nought at the end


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
PIVOTS = {"Bell": (0, 0, 5.86), "Clapper": (0, 0, 5.4), "Gull": (0, 0, 7), "Rock": ROCK_AT, "Shark": SHARK_AT}
for whole in finished:
    at = Vector(PIVOTS.get(whole.name, (0, 0, 0)))
    if whole.name.startswith("Board"):
        low, high = (Vector(f(c[k] for c in whole.bound_box) for k in range(3)) for f in (min, max))
        at = (low + high) / 2
    whole.data.transform(whole.matrix_world.Translation(-at))
    whole.location = (0, 0, 0) if whole.name in ("Rock", "Shark") else at
bpy.ops.export_scene.fbx(filepath=str(FOLDER / "MenuBuoy.fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Z",
                         axis_up="Y", bake_space_transform=True, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
print("Menu buoy:", sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in finished), "faces,", [o.name for o in finished])
