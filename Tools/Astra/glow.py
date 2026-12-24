"""Paint <Name>-Glow.png for models with lamps: each lamp's glass in the colour of its light, black elsewhere.

    python Tools/Astra/glow.py [name ...]      (all without names; needs `pip install bpy pillow`)

AstraModels lights a model with this picture. Run it again whenever one of these models is baked again, because it follows the texture layout.
Places are in the ship's own axes (x to port, y aft, z up), metres, as in Models/<Name>.py.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from PIL import Image, ImageDraw

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra"        # where Unity reads the models
WARM, WHITE, RED, GREEN = (255, 206, 134), (255, 232, 200), (255, 24, 12), (20, 255, 90)  # colours of the light, sRGB


def pane(x, y, z, wide, deep, high, tint):
    """A flat glass: its middle, its size along x, y and z, and its colour."""
    return tint, lambda p: (abs(p - (x, y, z)) < np.array((wide, deep, high)) / 2 + .001).all()


def disc(x, y, z, radius, low, high, tint):
    """A round glass on an upright axis through x, y: its radius, and how far it reaches below and above z."""
    return tint, lambda p: (np.hypot(p[:, 0] - x, p[:, 1] - y) < radius).all() and (p[:, 2] > z + low).all() and (p[:, 2] < z + high).all()


def lantern(x, y, bottom, height, radius, tint):
    """The glass band of a navigation lantern, given like lantern() in Models/HeronMast.py."""
    return disc(x, y, bottom, radius * .81 + .001, height * .212 - .001, height * .7 + .001, tint)


LAMPS = {
    # long lamps in the passage, then the reading lamps of the bunks
    "NorthboundCabins": [pane(-.01, y, 2.6495, .141, .648, .035, WARM) for y in (-2.1, -3.53, -5.1, -7.5, -9.1)]
    + [disc(x, y, z, .0985, -.0545, -.043, WARM) for x, y in ((1.47, -1.77), (1.47, -3.84), (-1.47, -1.77)) for z in (1.26, 2.37)],
    # three on the mast, the top light, and the side lights
    "HeronMast": [lantern(0, -13.332, z - .102, .226, .091, tint) for z, tint in ((4.38, RED), (4.8, WHITE), (5.22, RED))]
    + [lantern(0, -13.15, 6.965, .25, .1, WHITE), lantern(-1.45, -14, 3.591, .233, .143, GREEN), lantern(1.45, -14, 3.591, .233, .143, RED)],
    # the two long lamps under the deck, which HeronView turns red when the power fails
    "HeronHold": [pane(0, y, -.284, 1.253, .081, .081, WHITE) for y in (-7.17, -10.83)],
    # the lamps under the deck of the engine room, which it turns red too
    "HeronEngine": [pane(0, y, -.335, .503, .132, .03, WHITE) for y in (-2.51, -4.07, -5.96)],
    # the deck lamps aft, where Floodlight.Boat hangs its light. The lamps that face forward stay dark: nothing shines from them in the game.
    "HeronWheelhouse": [pane(x, -12.327, 3.083, .234, .014, .064, WHITE) for x in (.45, -1.72)],
    "HeronGantry": [pane(x, -.58, 3.55, .068, .014, .068, WHITE) for x in (-3.41, -3.33, -3.24, -3.16, -3.08)],
}


def paint(name):
    stem = ART / name / name                            # start of the model's file names
    size = Image.open(f"{stem}-Colour.png").width       # pixels along a side
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f"{stem}.fbx")
    body = next(o for o in bpy.data.objects if o.type == "MESH")
    points = np.array([body.matrix_world @ v.co for v in body.data.vertices])
    corners = body.data.uv_layers[0].data               # place of each face corner on the textures, 0 to 1
    picture = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(picture)
    faces = [0] * len(LAMPS[name])                      # how many were found of each lamp
    for face in body.data.polygons:
        p = points[list(face.vertices)]
        for i, (tint, inside) in enumerate(LAMPS[name]):
            if inside(p):
                faces[i] += 1
                draw.polygon([(corners[c].uv[0] * size, (1 - corners[c].uv[1]) * size) for c in face.loop_indices], fill=tint, outline=tint)
    assert all(faces), f"{name}: faces found of each lamp: {faces}"
    print(name, "faces found of each lamp:", faces)
    picture.save(f"{stem}-Glow.png", optimize=True)


for name in sys.argv[1:] or LAMPS:
    paint(name)
