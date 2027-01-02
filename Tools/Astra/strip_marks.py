"""Takes the raised blocks that stood in for painted deck marks out of the Northbound's and the Blue Heron's finished models.

    python strip_marks.py ../../Assets/Minnow/Art/Astra      needs bpy; overwrites the FBX files that still have such blocks

The marks themselves are flat paint now, see northbound_hull_signs.py and heron_hull_signs.py. Running it again changes nothing.
"""
import os, sys
import bpy
import numpy as np
from signs import EXPORT

# Model, then the lowest and highest corner of a box: starboard, up and forward of the transom's middle, metres.
# Every loose piece wholly inside a box goes.
BOXES = [
    ("NorthboundRails", (-2.78, -.01, .3), (-2.72, .035, 26)),       # line along the port walkway
    ("NorthboundRails", (-3.8, -.01, .8), (-3.3, .035, 26.2)),       # its arrows
    ("NorthboundRails", (-.45, -.01, 16.4), (4.25, .035, 20.2)),     # dashes round the pot launcher
    ("NorthboundDeck", (.28, -.01, 21.3), (.34, .04, 23.25)),        # dashes on both sides of the deck wash
    ("NorthboundDeck", (1.22, -.01, 21.3), (1.28, .04, 23.25)),
    ("HeronHull", (1.99, -.01, .6), (2.05, .01, 10.5)),              # two rows of dashes along the starboard walkway
    ("HeronHull", (3.11, -.01, .6), (3.17, .01, 10.5)),
]


def pieces(mesh):
    """Lists of vertex numbers, one per loose piece."""
    parent = list(range(len(mesh.vertices)))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for e in mesh.edges:
        parent[root(e.vertices[0])] = root(e.vertices[1])
    found = {}
    for i in range(len(parent)):
        found.setdefault(root(i), []).append(i)
    return found.values()


def strip(folder, name, file):
    """Removes the pieces of one FBX. folder: where the models are. name: model. file: its full or -Far version."""
    path = f"{folder}/{name}/{file}.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    o = next(o for o in bpy.data.objects if o.type == "MESH")
    spots = np.array([o.matrix_world @ v.co for v in o.data.vertices]) @ np.array([[-1, 0, 0], [0, 0, -1], [0, 1, 0]])   # ship axes
    count, away = 0, []                                       # pieces and vertices that go
    for p in pieces(o.data):
        low, high = spots[p].min(0), spots[p].max(0)
        if any(name == n and (low >= a).all() and (high <= b).all() for n, a, b in BOXES):
            count += 1
            away += p
    print(file, count, "pieces,", len(away), "of", len(spots), "points")
    if not away:
        return
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    marked = np.zeros(len(spots), bool)
    marked[away] = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    o.data.vertices.foreach_set("select", marked)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.transform_apply(rotation=True)             # EXPORT turns the axes itself, as for a new model
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, **EXPORT)


if __name__ == "__main__":
    for model in sorted({b[0] for b in BOXES}):
        for end in ("", "-Far"):
            strip(sys.argv[1], model, model + end)
