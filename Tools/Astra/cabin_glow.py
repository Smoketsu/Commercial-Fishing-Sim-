"""Paint NorthboundCabins-Glow.png: white on the lamps' glass, black elsewhere. Run it again whenever NorthboundCabins is baked again.

    python Tools/Astra/cabin_glow.py      (needs `pip install bpy pillow`)

AstraModels lights a model where its -Glow.png is white. Places are in the ship's own axes, metres, as in Models/NorthboundCabins.py.
"""
from pathlib import Path

import bpy
import numpy as np
from PIL import Image, ImageDraw

STEM = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra/NorthboundCabins/NorthboundCabins"  # start of the model's file names
SIZE = 2048                                             # pixels along a side, as the colour map
CEILING = (-2.1, -3.53, -5.1, -7.5, -9.1)               # y of the long lamps in the passage
BERTH = [(x, y, z) for x, y in ((1.47, -1.77), (1.47, -3.84), (-1.47, -1.77)) for z in (1.26, 2.37)]  # middles of the reading lamps

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=f"{STEM}.fbx")
body = next(o for o in bpy.data.objects if o.type == "MESH")
points = np.array([body.matrix_world @ v.co for v in body.data.vertices])
corners = body.data.uv_layers[0].data                   # place of each face corner on the textures, 0 to 1
picture = Image.new("L", (SIZE, SIZE))
draw = ImageDraw.Draw(picture)
lit = set()                                             # lamps found
for face in body.data.polygons:
    x, y, z = points[list(face.vertices)].T
    lamps = [m for m in CEILING if (abs(x + .01) < .0705).all() and (abs(y - m) < .325).all() and (z > 2.631).all() and (z < 2.668).all()]
    lamps += [m for m in BERTH if (np.hypot(x - m[0], y - m[1]) < .0985).all() and (z > m[2] - .0545).all() and (z < m[2] - .043).all()]
    if lamps:
        lit.update(lamps)
        draw.polygon([(corners[i].uv[0] * SIZE, (1 - corners[i].uv[1]) * SIZE) for i in face.loop_indices], fill=255, outline=255)
assert len(lit) == len(CEILING) + len(BERTH), f"only found the lamps {lit}"
picture.save(f"{STEM}-Glow.png", optimize=True)
