"""Make the simple crab pot shown from far away, from the finished detailed one. Free: Astra is not asked.

    python Tools/Astra/far_crab_pot.py folder      (needs `pip install bpy`)

folder holds CrabPot.fbx and defaults to Assets/Minnow/Art/Astra/CrabPot. Beyond a few metres the 5 mm twine is
thinner than a pixel and shimmers. Here flat see-through panels replace the twine. The bars stay, simplified,
and use the detailed pot's own textures. Writes CrabPot-Far.fbx (objects Frame and Net) and CrabPot-Net.png.
"""
import math
import sys
from pathlib import Path

import bpy                    # first: bmesh only exists once bpy is loaded
import bmesh
import numpy as np

FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else
              Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra/CrabPot").resolve()
MESH = .1                     # metres between twines along a panel edge, matched by eye to the detailed pot
TWINE = .005                  # twine thickness in metres
SIDE = 256                    # net picture width in pixels, covering one MESH square
BUDGET = 2500                 # most triangles in the far frame
OUT, IN = 1.02, .62           # metres from the centre to a side net, and to a funnel's inner ring
LOW, HIGH = .02, .825         # heights of the bottom and top nets in metres

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FOLDER / "CrabPot.fbx"))
frame = bpy.context.selected_objects[0]
frame.data.transform(frame.matrix_world)
frame.matrix_world.identity()
frame.name = frame.data.name = "Frame"

shape = bmesh.new()                                          # the detailed pot, thinned out below
shape.from_mesh(frame.data)
bmesh.ops.remove_doubles(shape, verts=shape.verts, dist=1e-6)
seen, thin = set(), []                                       # faces already visited, faces to delete
for start in shape.faces:
    if start in seen:
        continue
    part, edge = [start], 0                                  # one loose part, and how far it has been explored
    seen.add(start)
    while edge < len(part):
        for side in part[edge].edges:
            for face in side.link_faces:
                if face not in seen:
                    seen.add(face)
                    part.append(face)
        edge += 1
    spots = np.array([v.co[:] for f in part for v in f.verts])
    length = np.linalg.norm(np.ptp(spots, axis=0))           # longest reach of the part in metres
    width = sum(f.calc_area() for f in part) / (math.pi * max(length, 1e-6))    # diameter if it were a rod
    if width < .012 or length < .1:                          # twine, lacing, knots, bolts, weed and barnacles
        thin += part
bmesh.ops.delete(shape, geom=thin, context="FACES")
shape.to_mesh(frame.data)
frame.data.calc_loop_triangles()
bpy.context.view_layer.objects.active = frame
if len(frame.data.loop_triangles) > BUDGET:
    simple = frame.modifiers.new("Simple", "DECIMATE")
    simple.ratio = BUDGET / len(frame.data.loop_triangles)
    bpy.ops.object.modifier_apply(modifier="Simple")

corners, faces, picture = [], [], []                         # net points, panels, and picture position of each panel corner


def panel(*points):
    """Add one flat net panel. points: four corners in order, in metres."""
    a, b, d = (np.array(points[i], float) for i in (0, 1, 3))
    across = (b - a) / np.linalg.norm(b - a)                 # picture directions along the panel
    up = (d - a) - across * ((d - a) @ across)
    up /= np.linalg.norm(up)
    faces.append(range(len(corners), len(corners) + 4))
    for point in points:
        corners.append(point)
        picture.append(((np.array(point) - a) @ across / MESH, (np.array(point) - a) @ up / MESH))


for z in (LOW, HIGH):
    panel((-OUT, -OUT, z), (OUT, -OUT, z), (OUT, OUT, z), (-OUT, OUT, z))
for s in (-1, 1):                                            # the two opposite sides: front and back, then left and right
    panel((-OUT, OUT * s, LOW), (OUT, OUT * s, LOW), (OUT, OUT * s, HIGH), (-OUT, OUT * s, HIGH))
    x = OUT * s
    for y0, y1, z0, z1 in ((-OUT, -.45, LOW, HIGH), (.45, OUT, LOW, HIGH), (-.45, .45, LOW, .29), (-.45, .45, .55, HIGH)):
        panel((x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1))            # side net around the entrance
    outer = ((x, -.45, .29), (x, .45, .29), (x, .45, .55), (x, -.45, .55))   # entrance ring
    inner = ((IN * s, -.26, .43), (IN * s, .26, .43), (IN * s, .26, .58), (IN * s, -.26, .58))
    for i in range(4):
        j = (i + 1) % 4
        panel(outer[i], outer[j], inner[j], inner[i])
data = bpy.data.meshes.new("Net")
data.from_pydata(corners, [], [list(f) for f in faces])
layer = data.uv_layers.new(name="UVMap")
for loop in data.loops:
    layer.data[loop.index].uv = picture[loop.vertex_index]
net = bpy.data.objects.new("Net", data)
bpy.context.scene.collection.objects.link(net)

# One square holding both diagonals. Alpha is how much of each pixel the twine covers.
place = (np.arange(SIDE) + .5) / SIDE
u, v = np.meshgrid(place, place)
gap = np.minimum(abs((u - v + .5) % 1 - .5), abs((u + v + .5) % 1 - .5)) * MESH / math.sqrt(2)     # metres to the nearest twine
pixels = np.empty((SIDE, SIDE, 4), np.float32)
pixels[..., :3] = (.075, .1, .085)                           # tarred green-black twine
pixels[..., 3] = np.clip((TWINE / 2 - gap) * SIDE / MESH + .5, 0, 1)
image = bpy.data.images.new("Net", SIDE, SIDE, alpha=True)
image.pixels.foreach_set(pixels.ravel())
image.filepath_raw, image.file_format = str(FOLDER / "CrabPot-Net.png"), "PNG"
image.save()
cover = pixels[..., 3].mean()                                # share of the panel the twine hides
assert abs(cover - 2 * TWINE * math.sqrt(2) / MESH) < .02, cover

frame.data.calc_loop_triangles()
count = len(frame.data.loop_triangles)
low = np.min([v.co[:] for v in frame.data.vertices], axis=0)
high = np.max([v.co[:] for v in frame.data.vertices], axis=0)
assert 200 < count <= BUDGET and np.allclose(high - low, (2.1, 2.1, .87), atol=.07), (count, low, high)
bpy.ops.object.select_all(action="DESELECT")
frame.select_set(True)
net.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(FOLDER / "CrabPot-Far.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=False)
print("Far crab pot:", count, "frame triangles,", len(faces) * 2, "net triangles, twine covers", round(float(cover), 3))
