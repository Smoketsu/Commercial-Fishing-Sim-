"""Export the crew's bodies, clothes and looks for Unity.

    python Tools/Crew/export.py

Writes Assets/Minnow/Art/Crew/: one FBX per body shape, each with the skeleton and every piece of clothing as its own
mesh (body_head, hat_crab, extra_duck ...), and Wardrobe.json with the paints, slots and finished looks.
Every face points at one column of a paint strip. The game fills that strip, so any colour can be changed there.
"""
import json
import sys
from pathlib import Path

import bpy
import bmesh                                                 # only exists once bpy is loaded

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crew

OUT = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Crew"
KEYS = list(crew.PAINT)                                      # paint strip columns, left to right
GLOSS = {"metal", "gold"}                                    # paints that are bare metal


def add(name, piece, rig):
    """Turn one fitted Mesh into a skinned object. name: slot_item. piece: crew.Mesh. rig: the skeleton."""
    data = bpy.data.meshes.new(name)
    data.from_pydata(piece.points, [], piece.faces)
    data.materials.append(bpy.data.materials.get("Crew") or bpy.data.materials.new("Crew"))
    data.polygons.foreach_set("material_index", [0] * len(data.polygons))
    paint = data.uv_layers.new(name="UVMap")
    for face, key in zip(data.polygons, piece.paints):       # the whole face sits on its paint's column
        for corner in face.loop_indices:
            paint.data[corner].uv = ((KEYS.index(key) + .5) / len(KEYS), .5)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    item = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(item)
    groups = {b.name: item.vertex_groups.new(name=b.name) for b in rig.data.bones}
    for i, weights in enumerate(piece.weights):
        total = sum(weights.values())
        for bone, share in weights.items():
            if share > 0:
                groups[bone].add([i], share / total, "REPLACE")
    item.parent = rig
    item.modifiers.new("Rig", "ARMATURE").object = rig
    return len(data.polygons)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for shape in crew.SHAPES:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        plain = next(k for k in crew.LOOKS.values() if k["shape"] == shape)         # any look on this body
        rig, whole = crew.build(plain, shape)
        bpy.data.objects.remove(whole)
        made = {}                                            # piece name -> fitted mesh
        for slot, items in crew.WARDROBE.items():
            for item in items:
                parts = crew.pieces({**plain, slot: item})
                made.update({f"body_{k}": v for k, v in parts.items() if k not in crew.WARDROBE})
                if item != "none":
                    made[f"{slot}_{item}"] = parts[slot]
        # The raincoat's hood is up under a cap or bare head and down under any other hat.
        made["outfit_raincoat"] = crew.pieces({**plain, "outfit": "raincoat", "hat": "cap"})["outfit"]
        made["outfit_raincoat_down"] = crew.pieces({**plain, "outfit": "raincoat", "hat": "beanie"})["outfit"]
        for label, make in (("state_ice", lambda m: crew.icicles(m, plain, crew.base_joints(plain), crew.V())),
                            ("state_grips", lambda m: crew.grips(m, plain, crew.base_joints(plain)))):
            made[label] = crew.Mesh()
            make(made[label])
        tris = 0
        for name, piece in made.items():
            crew.fit(plain, piece)
            tris += add(name, piece, rig)
        for o in bpy.context.scene.objects:
            o.select_set(True)
        # Blender's front (-Y) becomes Unity forward (+Z). Bones keep their names and get no extra end bones.
        bpy.ops.export_scene.fbx(filepath=str(OUT / f"{shape}.fbx"), use_selection=True, object_types={"MESH", "ARMATURE"},
                                 axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False,
                                 bake_anim=False, mesh_smooth_type="FACE")
        print(shape, len(made), "pieces,", tris, "triangles in the whole wardrobe")
    (OUT / "Wardrobe.json").write_text(json.dumps({
        "Paints": [{"Key": k, "Hex": v[0], "Rough": v[1], "Metal": int(k in GLOSS)} for k, v in crew.PAINT.items()],
        "Slots": [{"Key": k, "Items": list(v)} for k, v in crew.WARDROBE.items()],
        "Looks": [{"Name": n, "Shape": v["shape"], "Worn": [v[slot] for slot in crew.WARDROBE],
                   "Dyes": [{"Key": k, "Hex": h} for k, h in v["dye"].items()]} for n, v in crew.LOOKS.items()],
    }, indent=1) + "\n")


if __name__ == "__main__":
    main()
