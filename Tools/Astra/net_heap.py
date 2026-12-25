"""Write the loose, see-through netting that lies on the net heap. Free: Astra is not asked.

    python Tools/Astra/net_heap.py folder      (needs `pip install bpy`, takes about two minutes)

folder is where the finished NetHeap.fbx is and defaults to Assets/Minnow/Art/Astra/NetHeap. Models/NetHeap.py lets the
sheets fall on the heap and leaves them as the hidden object Net, the same each time. Writes NetHeap-Net.fbx with that
object and NetHeap-Net.png, one repeating tile of knotted diamond netting whose alpha is how much the twine covers.
"""
import runpy
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[1] / "Assets/Minnow/Art/Astra/NetHeap").resolve()
SIDE, MESHES, TWINE = 1024, 8, 13.   # tile width in pixels, diamonds across it, and twine thickness in pixels
COLOUR = np.array([84, 128, 106.]) / 255     # weathered green nylon
rng = np.random.default_rng(4)       # same sags and grain every time

y, x = np.mgrid[0:SIDE, 0:SIDE].astype(float)


def sag(size):
    """A slight waviness of the twine, size in pixels, that still repeats at the tile's edges."""
    total = 0
    for turns in (1, 2, 3, 5):
        across, along = rng.integers(1, 3), rng.integers(0, 3)      # whole waves in both directions
        total = total + size / turns * np.sin(2 * np.pi * turns * (x * across + y * along) / SIDE + rng.uniform(0, 6))
    return total


u, v = (x + sag(5)) / SIDE * MESHES, (y + sag(5)) / SIDE * MESHES     # place on the tile, counted in diamonds


def strand(place, along):
    """One family of twines. Returns the distance in pixels to the nearest, its roundness and the shading of its lay."""
    gap = ((place + .5) % 1 - .5) * SIDE / MESHES / 2 ** .5
    return gap, np.clip(1 - (gap / (TWINE / 2)) ** 2, 0, 1) ** .5, .75 + .25 * np.sin(2 * np.pi * (along * 9 + gap / TWINE * 1.2))


one, round_one, lay_one = strand(u + v, u - v)
two, round_two, lay_two = strand(u - v, u + v)
knot = np.hypot(one, two)            # distance to the nearest knot
bulge = np.clip(1 - (knot / (TWINE * .95)) ** 2, 0, 1) ** .5
height = np.maximum(np.maximum(round_one, round_two), bulge)
shade = np.where(round_one > round_two, lay_one, lay_two) * (.45 + .55 * height)
fade = .5 + .5 * np.sin(2 * np.pi * (x + y) / SIDE) * np.sin(2 * np.pi * (x - 2 * y) / SIDE)     # bleached patches
colour = COLOUR * (.80 + .25 * fade[..., None]) * shade[..., None] * 1.25 + rng.normal(0, .024, (SIDE, SIDE, 1))
cover = np.clip(np.maximum(np.maximum(TWINE / 2 - abs(one), TWINE / 2 - abs(two)), TWINE * .95 - knot) + .5, 0, 1)
pixels = np.dstack([np.clip(np.where(cover[..., None] > 0, colour, COLOUR * .6), 0, 1), cover]).astype(np.float32)
assert .2 < cover.mean() < .35, cover.mean()

bpy.ops.wm.read_factory_settings(use_empty=True)
runpy.run_path(str(HERE / "Models/NetHeap.py"))
net = bpy.data.objects["Net"]
image = bpy.data.images.new("NetTile", SIDE, SIDE, alpha=True)
image.pixels.foreach_set(pixels[::-1].ravel())                      # Blender counts rows from the bottom
image.filepath_raw, image.file_format = str(FOLDER / "NetHeap-Net.png"), "PNG"
image.save()
net.data.calc_loop_triangles()
count = len(net.data.loop_triangles)
assert 5000 < count < 15000 and net.dimensions.x < 5.6 and net.dimensions.y < 4.4, (count, net.dimensions[:])
bpy.ops.object.select_all(action="DESELECT")
net.select_set(True)
bpy.context.view_layer.objects.active = net
bpy.ops.export_scene.fbx(filepath=str(FOLDER / "NetHeap-Net.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=False)
print("Loose netting:", count, "triangles,", [round(d, 2) for d in net.dimensions])
