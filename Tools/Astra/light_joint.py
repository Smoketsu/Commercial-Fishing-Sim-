"""Lighten the hidden surfaces of a moving joint, which otherwise show as a black gap once the joint turns.

    python Tools/Astra/light_joint.py HarbourSeal Head      (needs `pip install bpy pillow`)

The ambient occlusion in the Mask texture is baked in the rest pose. There the ball of a neck lies inside the other part, so it comes
out fully black. This sets the occlusion of those surfaces to 1, fully lit. Colour, bumps, shine and the mesh stay as they are.
Run it again after build.py has baked such a model again.
"""
import sys
from pathlib import Path

import bpy                    # first: mathutils only exists once bpy is loaded
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra"        # one folder per model
CLOSE = .005                  # metres: a point this near the other part counts as hidden, because the baked shadow spreads
MARGIN = 9                    # pixels painted around each hidden triangle, as build.py bakes 8 around every texture island


def hidden(point, other):
    """Whether point lies inside the closed surface other, or just off it. Both in world metres."""
    spot, normal, _, distance = other.find_nearest(point)
    return distance < CLOSE or (point - spot).dot(normal) < 0


def main():
    name, joint = sys.argv[1:3]                              # model, and the child object that the game turns
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ART / name / f"{name}.fbx"))
    bpy.context.view_layer.update()
    parts = [bpy.data.objects[name], bpy.data.objects[joint]]
    spots = [[o.matrix_world @ v.co for v in o.data.vertices] for o in parts]                    # corners, world metres
    trees = [BVHTree.FromPolygons(s, [p.vertices for p in o.data.polygons]) for o, s in zip(parts, spots)]
    path = ART / name / f"{name}-Mask.png"
    mask = Image.open(path)
    metal, shade, unused, shine = mask.split()               # shade: the occlusion, black where no light comes
    pen, count = ImageDraw.Draw(shade), 0
    for part, points, other in zip(parts, spots, trees[::-1]):
        inside = [hidden(p, other) for p in points]
        layout = part.data.uv_layers[0].data                 # texture place of every corner
        for face in part.data.polygons:
            if not any(inside[v] for v in face.vertices):
                continue
            corners = [(layout[i].uv[0] * mask.width, (1 - layout[i].uv[1]) * mask.height) for i in face.loop_indices]
            pen.polygon(corners, fill=255)
            pen.line(corners + corners[:2], fill=255, width=2 * MARGIN, joint="curve")
            count += 1
    Image.merge("RGBA", (metal, shade, unused, shine)).save(path, optimize=True)
    print(f"{name}: lit {count} hidden triangles")


if __name__ == "__main__":
    main()
