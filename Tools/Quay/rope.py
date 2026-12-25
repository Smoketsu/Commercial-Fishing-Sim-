#!/usr/bin/env python3
"""Make LaidRope: the repeating three-strand rope surface that Runtime/RopeTube.cs wraps round every moving rope, and a short piece to hold it.

    python Tools/Quay/rope.py

Writes Assets/Minnow/Art/Astra/LaidRope/. Needs bpy, numpy and pillow. Afterwards run metas.py LaidRope once.
The pictures repeat both ways. Across them is .28 m along the rope, four turns of a strand. Up them is once round it.
"""
import math
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra/LaidRope"
LONG, ROUND = 1024, 256                                      # pixels along and around
LAYS, LAY, RADIUS = 4, .07, .027                             # turns of a strand in the picture, metres for each, the rope's radius
LIGHT, DARK = (205, 191, 157), (92, 74, 50)                  # colour of clean fibre and of the grooves, 0 to 255


def cloud(along, around, seed):
    """Repeating noise, about 0 +- 1. along, around: size of a patch in pixels."""
    f = np.fft.fft2(np.random.default_rng(seed).standard_normal((ROUND, LONG)))
    y, x = np.fft.fftfreq(ROUND)[:, None], np.fft.fftfreq(LONG)[None]
    n = np.fft.ifft2(f * np.exp(-2 * math.pi ** 2 * ((x * along) ** 2 + (y * around) ** 2))).real
    return n / n.std()


def save(kind, rgb):
    """kind: end of the file name. rgb: rows from the bottom, 0 to 1."""
    Image.fromarray((np.clip(rgb, 0, 1)[::-1] * 255 + .5).astype(np.uint8)).save(OUT / f"LaidRope-{kind}.png", optimize=True)


OUT.mkdir(parents=True, exist_ok=True)
u, v = np.meshgrid((np.arange(LONG) + .5) / LONG, (np.arange(ROUND) + .5) / ROUND)   # 0 to 1 along and around
phase = (3 * (LAYS * u + v)) % 1                             # 0 to 1 across one strand
strand = np.sqrt(np.clip(1 - (2 * phase - 1) ** 2, 0, 1))    # round back of a strand: 1 on top, 0 in the groove
yarn = .5 + .5 * np.cos(2 * math.pi * (24 * v - 4 * u))      # yarns, which lie nearly along the rope
fibre = cloud(9, .7, 1)                                      # single hairs
height = strand * .006 + yarn * .0005 + fibre * .00016       # metres
dirt = np.clip(.5 + .3 * cloud(60, 30, 2), 0, 1)             # wear that differs along the rope
tone = np.clip(strand ** 1.2 * (.80 + .12 * yarn) + .05 * fibre - .16 * dirt, 0, 1)[..., None]
save("Colour", (np.array(DARK) * (1 - tone) + np.array(LIGHT) * tone) / 255)
step = (LAYS * LAY / LONG, 2 * math.pi * RADIUS / ROUND)     # metres for one pixel along and around
slope = [(np.roll(height, -1, a) - np.roll(height, 1, a)) / (2 * s) for a, s in ((1, step[0]), (0, step[1]))]
n = np.stack([-slope[0], -slope[1], np.ones_like(height)], -1)
save("Normal", n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5)
save("Mask", np.dstack([np.zeros_like(u), .45 + .55 * strand, np.zeros_like(u)]))
mask = Image.open(OUT / "LaidRope-Mask.png")
mask.putalpha(Image.new("L", mask.size, 31))                 # smoothness, .12: dry fibre
mask.save(OUT / "LaidRope-Mask.png", optimize=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
N = 12                                                       # sides of the short piece
points = [(RADIUS * math.cos(k * math.tau / N), i * LAYS * LAY, RADIUS * math.sin(k * math.tau / N)) for i in (0, 1) for k in range(N + 1)]
data = bpy.data.meshes.new("LaidRope")
data.from_pydata(points, [], [(k, k + N + 1, k + N + 2, k + 1) for k in range(N)])
data.polygons.foreach_set("use_smooth", [True] * N)
layer = data.uv_layers.new()
for loop in data.loops:
    layer.data[loop.index].uv = (loop.vertex_index // (N + 1), loop.vertex_index % (N + 1) / N)
thing = bpy.data.objects.new("LaidRope", data)
bpy.context.scene.collection.objects.link(thing)
bpy.ops.export_scene.fbx(filepath=str(OUT / "LaidRope.fbx"), bake_space_transform=True, mesh_smooth_type="FACE", bake_anim=False)
