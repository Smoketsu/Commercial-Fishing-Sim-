"""Make the simple versions of the boats' fittings, from the finished detailed ones. Free: Astra is not asked.

    python Tools/Quay/far_minnow.py [name ...]      (all without names; needs `pip install bpy`)

The game draws <Name>-Far.fbx from farther away, and near by it uses the same shape for the shadow. It keeps the detailed
model's textures, so it looks the same. AstraModels.Share says at which size on the screen the two change places.
"""
import sys
from pathlib import Path

import bpy                    # first: bmesh only exists once bpy is loaded
import bmesh
import numpy as np

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra"        # where Unity reads the models
# Name: (length in metres under which a loose piece is left out, most triangles that stay)
FAR = {"HeronHelm": (.03, 4000), "NorthboundCabins": (.06, 12000), "HeronHull": (.08, 7000), "HeronWheelhouse": (.08, 7000),
       "HeronGantry": (.08, 6000), "HeronNetGear": (.05, 3500), "HeronRails": (.06, 8000), "HeronMast": (.06, 4000), "HeronWinchPower": (.05, 3000),
       "HeronRescue": (.04, 3000), "HeronHold": (.08, 7000), "HeronEngine": (.08, 10000), "NorthboundHull": (.08, 7000), "NorthboundHouse": (.08, 7000), "NorthboundForedeck": (.08, 7000), "NorthboundDeck": (.08, 7000), "NorthboundRails": (.06, 5000),
       "NorthboundMast": (.06, 4500), "NorthboundFloors": (.06, 500), "NorthboundEngine": (.08, 10000), "NorthboundStairs": (.06, 4000), "NorthboundWells": (.06, 4000), "NorthboundColdHold": (.08, 7000),
       "MinnowMast": (.06, 7000), "MinnowWindlass": (.045, 3500), "MinnowRing": (.02, 1400)}
# Name: middle, half width and half height in metres of the flat faces (looking along +y) that the game's own screens lie 5 mm in front of.
# Their points stay where they are: a simplified frame would bulge through the screens.
FLAT = {"HeronHelm": [((x, -14.915, 2.21), .285, .185) for x in (-1.25, -.57)] + [((-.84, -14.94, 1.69), .435, .15)]
        + [((x, -14.95, 1.79), .155, .08) for x in (.41, .78, 1.13)] + [((x, -14.98, 3.09), .11, .04) for x in (.34, .78, 1.22)]}


def simplify(name, small, budget):
    """Write one far model. small, budget: see FAR."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ART / name / f"{name}.fbx"))
    thing = next(o for o in bpy.data.objects if o.type == "MESH")
    thing.data.transform(thing.matrix_world)                                 # into metres, z up
    thing.matrix_world.identity()
    shape = bmesh.new()
    shape.from_mesh(thing.data)
    seen, thin = set(), []                                                   # faces already visited, faces to delete
    for start in shape.faces:
        if start in seen:
            continue
        part, edge = [start], 0                                              # one loose piece, and how far it has been explored
        seen.add(start)
        while edge < len(part):
            for corner in part[edge].verts:
                for face in corner.link_faces:
                    if face not in seen:
                        seen.add(face)
                        part.append(face)
            edge += 1
        spots = np.array([v.co[:] for f in part for v in f.verts])
        if np.linalg.norm(np.ptp(spots, axis=0)) < small:
            thin += part
    bmesh.ops.delete(shape, geom=thin, context="FACES")
    shape.to_mesh(thing.data)
    thing.data.calc_loop_triangles()
    left = len(thing.data.loop_triangles)
    bpy.context.view_layer.objects.active = thing
    thing.select_set(True)
    if left > budget:
        simple = thing.modifiers.new("Simple", "DECIMATE")
        simple.ratio = budget / left
        if name in FLAT:
            free = thing.vertex_groups.new(name="Free")                      # points that may be merged
            free.add([v.index for v in thing.data.vertices if not any(
                abs(v.co.x - m[0]) < wide + .03 and abs(v.co.y - m[1]) < .03 and abs(v.co.z - m[2]) < high + .03 for m, wide, high in FLAT[name])], 1, "REPLACE")
            simple.vertex_group = "Free"
        bpy.ops.object.modifier_apply(modifier="Simple")
    thing.data.calc_loop_triangles()
    thing.name = thing.data.name = name + "-Far"
    bpy.ops.export_scene.fbx(filepath=str(ART / name / f"{name}-Far.fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=False)
    print("FAR", name, "small gone:", left, "written:", len(thing.data.loop_triangles))


if __name__ == "__main__":
    for name, (small, budget) in ((n, FAR[n]) for n in sys.argv[1:] or FAR):
        simplify(name, small, budget)
