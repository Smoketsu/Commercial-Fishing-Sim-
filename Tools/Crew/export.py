"""Bake a crew member's paint and export the rigged model for Unity.

    python Tools/Crew/export.py [LOOK] [--size 2048]

Writes Assets/Minnow/Art/Crew/Fisherman/: Fisherman.fbx (body, ice, handling grips and skeleton), Fisherman-Colour.png,
Fisherman-Frost.png (the same paint under frost), Fisherman-Normal.png and Fisherman-Mask.png
(metallic, occlusion, unused, smoothness). The coat is its own material slot, baked pale, so the game can dye it.
"""
import argparse
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent                       # Tools/Crew
sys.path[:0] = [str(HERE), str(HERE.parent / "Astra")]
import build as astra                                        # unwrap, bake and save are shared with the prop tool
import crew

NAME = "Fisherman"
OUT = HERE.parent.parent / "Assets/Minnow/Art/Crew" / NAME


def paint(body, weather):
    """Give the body its materials for a weather. weather: wet and ice, 0 to 1. The slot order stays the same."""
    crew.WEATHER.update(weather)
    for i, key in enumerate(crew.PAINT):
        body.data.materials[i] = crew.material(key)


def main(key, size):
    """key: look in crew.LOOKS. size: texture width in pixels."""
    crew.PAINT["coat"] = ("d8d4cc", *crew.PAINT["coat"][1:])  # pale, so a dye colour in Unity shows true
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    crew.WEATHER.update(wet=0, ice=0)
    rig, body = crew.build(crew.LOOKS[key], NAME)
    count = len(body.data.polygons)                          # faces of the body, before any ice is added
    import bmesh
    extras = {}                                              # name in Unity -> mesh switched on by the game
    for label in ("Ice", "Grips"):
        spare, extra = crew.build(crew.LOOKS[key], label, label.lower())    # the same body again, with the extra after it
        bm = bmesh.new()
        bm.from_mesh(extra.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=bm.faces[:count], context="FACES")
        bm.to_mesh(extra.data)
        bm.free()
        extra.parent, extra.modifiers["Rig"].object = rig, rig
        extra.hide_render = True                             # keep its shadow out of the baked shading
        bpy.data.objects.remove(spare)
        extras[label] = extra
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)                # Unity and the bump texture then agree on every fold
    bm.to_mesh(body.data)
    bm.free()

    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    for o in scene.objects:
        o.select_set(o == body)
    bpy.context.view_layer.objects.active = body
    used = astra.unwrap(body, size)
    paint(body, dict(wet=0, ice=0))
    maps = astra.bake(body, size)
    OUT.mkdir(parents=True, exist_ok=True)
    file = lambda end: OUT / f"{NAME}-{end}.png"
    astra.save(maps["Colour"], file("Colour"), False)
    astra.save(maps["Normal"], file("Normal"), True)
    astra.save(np.dstack([maps["Metal"][..., 0], maps["AO"][..., 0], np.zeros((size, size), np.float32), 1 - maps["Rough"][..., 0]]),
               file("Mask"), True)
    paint(body, dict(wet=0, ice=1))
    # shortcut: this bakes all five maps to use one. Split astra.bake if exports get slow.
    astra.save(astra.bake(body, size)["Colour"], file("Frost"), False)

    keys = list(crew.PAINT)
    def slots(item, names):
        """Replace the paints of a mesh. names: Unity material slot -> paints it takes, or None for the rest."""
        pick = [next(i for i, wanted in enumerate(names.values()) if wanted is None or keys[f.material_index] in wanted) for f in item.data.polygons]
        item.data.materials.clear()
        for name in names:
            item.data.materials.append(bpy.data.materials.new(name))
        item.data.polygons.foreach_set("material_index", pick)
    slots(body, {"Coat": ("coat",), "Body": None})
    slots(extras["Ice"], {"Ice": None})
    slots(extras["Grips"], {"Band": ("band",), "Grip": None})
    for o in scene.objects:
        o.select_set(True)
    # Blender's front (-Y) becomes Unity forward (+Z). Bones keep their names and get no extra end bones.
    bpy.ops.export_scene.fbx(filepath=str(OUT / f"{NAME}.fbx"), use_selection=True, object_types={"MESH", "ARMATURE"},
                             axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False,
                             bake_anim=False, mesh_smooth_type="FACE", use_tspace=True)
    print("texture used", round(used, 3), "extra faces", [len(e.data.polygons) for e in extras.values()], "bones", len(rig.data.bones))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("look", nargs="?", default="A", choices=crew.LOOKS)
    p.add_argument("--size", type=int, default=2048)
    o = p.parse_args()
    main(o.look, o.size)
