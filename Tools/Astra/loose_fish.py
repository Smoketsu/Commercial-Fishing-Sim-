"""Make a very light fish, for dozens loose on deck, from a finished detailed one. Free: Astra is not asked.

    python Tools/Astra/loose_fish.py source-folder output-folder length      (needs `pip install bpy`)

source-folder holds e.g. PackingMackerel.fbx and its maps: a fish lying on its side, head toward -Y. length is the
new fish's length in metres. Writes output-folder's name .fbx and its Colour, Normal and Mask maps, about 300
triangles and 512 pixels, with the origin in the middle of the body.
"""
import math
import sys
from pathlib import Path

import bpy                    # first: mathutils only exists once bpy is loaded
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from build import finish, photograph, save

SOURCE, OUT, LENGTH = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), float(sys.argv[3])
SIZE, SIDES, RINGS, BUDGET = 512, 10, 14, 320                # texture pixels, corners per ring, rings, most triangles
BODY = .84                                                   # share of the picture's height for the body, the rest is tail

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
fish = next(o for o in bpy.data.objects if o.type == "MESH")
fish.data.transform(fish.matrix_world)
fish.matrix_world.identity()
spots = np.array([v.co[:] for v in fish.data.vertices])
low, high = spots.min(0), spots.max(0)
scale = LENGTH / (high[1] - low[1])
fish.data.transform(fish.matrix_world.Translation(-(low + high) / 2 * scale) @ fish.matrix_world.Scale(scale, 4))
spots = np.array([v.co[:] for v in fish.data.vertices])
tree = BVHTree.FromPolygons([v.co for v in fish.data.vertices], [p.vertices for p in fish.data.polygons])


def reach(centre, way):
    """First surface met from inside the body, so fins outside it do not count."""
    hit = tree.ray_cast(centre, way)
    return hit[0] if hit[0] else centre


def middle(y):
    """Centre of the body at y, followed there from the thickest part in small steps, so it cannot stray into a fin."""
    near = spots[abs(spots[:, 1]) < LENGTH / 40]
    centre = Vector((np.median(near[:, 0]), 0, (near[:, 2].min() + near[:, 2].max()) / 2))
    for step in np.linspace(0, y, 2 + int(abs(y) / LENGTH * 100)):
        centre.y = step
        for _ in range(4):
            for axis in (Vector((1, 0, 0)), Vector((0, 0, 1))):
                centre = (reach(centre, axis) + reach(centre, -axis)) / 2
    return centre


def width(y, way=(1, 0, 0)):
    centre, way = middle(y), Vector(way)
    return (reach(centre, way) - reach(centre, -way)).length


front, back = -LENGTH / 2, LENGTH / 2
# The narrowest place before the tail fin. The fin itself has no thickness, so it does not count.
stalk = min((y for y in (front + LENGTH * f / 100 for f in range(78, 89)) if width(y, (0, 0, 1)) > LENGTH * .012), key=width)
print("Loose fish: tail starts", round((stalk - front) / LENGTH, 2), "along, width", round(width(stalk), 4))
corners, faces, picture = [], [], []                         # points, faces, and a picture position per face corner
nose = spots[spots[:, 1].argmin()]
ends = [Vector(nose), middle(stalk) + Vector((0, LENGTH * .012, 0))]
places = [front + (stalk - front) * (.018 + .982 * (i / (RINGS - 1)) ** 1.25) for i in range(RINGS)]     # closer rings at the head
for y in places:
    centre = middle(y)
    for j in range(SIDES):
        a = math.tau * j / SIDES - math.pi / 2               # starts underneath, where the seam hides
        corners.append(reach(centre, Vector((math.cos(a), 0, math.sin(a)))))
corners += ends
spot = lambda y, j: ((y - front) / LENGTH * .98 + .01, (.01 + .98 * j / SIDES) * BODY)
for j in range(SIDES):
    k = (j + 1) % SIDES
    for i in range(RINGS - 1):
        faces.append((i * SIDES + k, i * SIDES + j, (i + 1) * SIDES + j, (i + 1) * SIDES + k))
        picture += [spot(places[i], j + 1), spot(places[i], j), spot(places[i + 1], j), spot(places[i + 1], j + 1)]
    faces.append((j, k, RINGS * SIDES))
    picture += [spot(places[0], j), spot(places[0], j + 1), spot(front, j + .5)]
    last = (RINGS - 1) * SIDES
    faces.append((last + k, last + j, RINGS * SIDES + 1))
    picture += [spot(places[-1], j + 1), spot(places[-1], j), spot(ends[1].y, j + .5)]

# Tail fin: one flat forked shape, seen from above and from below.
tail = spots[spots[:, 1] > stalk + LENGTH * .015]
left, right = tail[tail[:, 0].argmin()], tail[tail[:, 0].argmax()]
base = middle(stalk)
inside = tail[abs(tail[:, 0] - (left[0] + right[0]) / 2) < LENGTH * .008]
fork = Vector(inside[inside[:, 1].argmax()])
half = width(stalk) * .5


def edges(tip):
    """Front and rear edge points halfway out along one lobe of the tail."""
    x = (fork.x + tip[0]) / 2
    lobe = tail[abs(tail[:, 0] - x) < LENGTH * .008]
    return Vector(lobe[lobe[:, 1].argmin()]), Vector(lobe[lobe[:, 1].argmax()])


(front_l, rear_l), (front_r, rear_r) = edges(left), edges(right)
flat = [Vector((base.x - half, stalk, base.z)), front_l, Vector(left), rear_l, fork,
        rear_r, Vector(right), front_r, Vector((base.x + half, stalk, base.z))]
box = [min(p[k] for p in flat) for k in (0, 1)] + [max(p[k] for p in flat) for k in (0, 1)]
for side, start in ((1, .02), (-1, .52)):                    # upper face, lower face
    first = len(corners)
    corners += [p + Vector((0, 0, side * .0004)) for p in flat]
    for face in ((0, 3, 1), (1, 3, 2), (0, 4, 3), (0, 8, 4), (8, 7, 5), (7, 6, 5), (8, 5, 4)):
        face = face if side > 0 else face[::-1]
        faces.append(tuple(first + n for n in face))
        picture += [(start + .46 * (flat[n].x - box[0]) / (box[2] - box[0]),
                     BODY + .02 + (.97 - BODY) * (flat[n].y - box[1]) / (box[3] - box[1])) for n in face]

mesh = bpy.data.meshes.new(OUT.name)
mesh.from_pydata(corners, [], faces)
layer = mesh.uv_layers.new(name="UVMap")
layer.data.foreach_set("uv", np.array(picture, np.float32).ravel())
light = bpy.data.objects.new(OUT.name, mesh)
bpy.context.scene.collection.objects.link(light)
for face in mesh.polygons:
    face.use_smooth = True
mesh.calc_loop_triangles()
count = len(mesh.loop_triangles)
assert 200 < count <= BUDGET, count
volume = sum(t.normal.dot(Vector(t.center)) * t.area for t in mesh.loop_triangles) / 3
assert volume > 0, "the fish is inside out"

# Bake what the detailed fish shows onto the light one.
maps = {}
for part, colour in (("Colour", "sRGB"), ("Mask", "Non-Color"), ("Normal", "Non-Color")):
    maps[part] = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{part}.png"))
    maps[part].colorspace_settings.name = colour
maps["Mask"].alpha_mode = "CHANNEL_PACKED"
finish(fish, maps["Colour"], maps["Normal"], maps["Mask"])
nodes = fish.data.materials[0].node_tree
out = next(n for n in nodes.nodes if n.type == "OUTPUT_MATERIAL")
glow = nodes.nodes.new("ShaderNodeEmission")
target = bpy.data.materials.new("Target")
target.use_nodes = True
mesh.materials.append(target)
slot = target.node_tree.nodes.new("ShaderNodeTexImage")
target.node_tree.nodes.active = slot
scene = bpy.context.scene
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 4
bpy.ops.object.select_all(action="DESELECT")
fish.select_set(True)
light.select_set(True)
bpy.context.view_layer.objects.active = light
baked = {}
for key, kind in (("Normal", "NORMAL"), ("Colour", "EMIT"), ("Mask", "EMIT"), ("Smooth", "EMIT")):
    if kind == "EMIT":
        picked = next(n for n in nodes.nodes if n.type == "TEX_IMAGE" and n.image == maps["Mask" if key == "Smooth" else key])
        nodes.links.new(picked.outputs["Alpha" if key == "Smooth" else "Color"], glow.inputs[0])
        nodes.links.new(glow.outputs[0], out.inputs[0])
    slot.image = bpy.data.images.new(key, SIZE, SIZE, alpha=True, float_buffer=True)
    slot.image.colorspace_settings.name = "Non-Color"
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=LENGTH * .03, max_ray_distance=LENGTH * .08, margin=8)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    slot.image.pixels.foreach_get(pixels)
    baked[key] = pixels.reshape(SIZE, SIZE, 4)
missed = [baked["Smooth"][int(v * SIZE), int(u * SIZE), 0] < .02 for u, v in np.array(picture).reshape(-1, 2)[:len(places) * SIDES * 4].clip(0, .999)]
print("Loose fish: corners without a picture", sum(missed))
colour = baked["Colour"]                                     # light values, written as the brightness curve PNGs use
colour[..., :3] = np.where(colour[..., :3] <= .0031308, colour[..., :3] * 12.92, 1.055 * np.clip(colour[..., :3], 0, None) ** (1 / 2.4) - .055)
for key in ("Colour", "Normal"):
    baked[key][..., 3] = 1
mask = baked["Mask"]
mask[..., 3] = baked["Smooth"][..., 0]
OUT.mkdir(parents=True, exist_ok=True)
finish(light, *(save(baked[key], OUT / f"{OUT.name}-{key}.png", key != "Colour") for key in ("Colour", "Normal", "Mask")))
bpy.data.objects.remove(fish)
bpy.ops.object.select_all(action="DESELECT")
light.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{OUT.name}.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
points = np.array([v.co[:] for v in mesh.vertices])
print("Loose fish:", count, "triangles, low", points.min(0).round(4), "high", points.max(0).round(4))
photograph(Vector(points.min(0)), Vector(points.max(0)), OUT)
