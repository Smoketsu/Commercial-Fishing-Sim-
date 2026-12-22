"""Quick clay-and-paint contact sheet of sculpted parts, for judging shapes before the slow bake.
python sheet.py PARTS.pkl OUT.png LOOK [LOOK ...] [--w PIXELS] [--turn DEGREES]; LOOK: slot=item,slot=item,skin=HEX,dye=HEX"""
import argparse, math, pickle
import numpy as np
import bpy
from mathutils import Vector as V
from paint import surface, srgb, FLESH, HAIR


def show(parts, at, dyes=None, skin="f0a47c", dye="ece5d6", scale=(1, 1, 1), turn=0.0, body=False):
    """Put sculpted parts in the scene. at: where. dyes: outfit colours. skin, dye: tints. scale: stretch about the head's middle. turn: degrees. body: not a head."""
    hold = bpy.data.objects.new("hold", None); bpy.context.collection.objects.link(hold)
    for part, (v, f, kind, extra) in parts.items():
        if part.startswith("lidU") or part.startswith("grips"): continue
        me = bpy.data.meshes.new(part); me.from_pydata(np.asarray(v).tolist(), [], f if isinstance(f, list) else f.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.attributes.new("place", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(v, np.float32).ravel())
        for k, q in extra.items(): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(q, np.float32))
        me.materials.append(surface(kind, part.split("~")[0].strip(), dyes, skin if kind in FLESH else dye if kind in HAIR else None, body))
        o = bpy.data.objects.new(part, me); bpy.context.collection.objects.link(o); o.parent = hold
    hold.location = at; hold.scale = scale; hold.rotation_euler.z = math.radians(turn); return hold


def shoot(path, w, h, look, wide, samples=12):
    """Render to path. look: point the camera faces. wide: metres across the picture."""
    sc = bpy.context.scene; world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True; world.node_tree.nodes["Background"].inputs[0].default_value = (.42, .52, .62, 1); world.node_tree.nodes["Background"].inputs[1].default_value = .55
    for d, col, power in (((-.7, -.9, .7), (1, .86, .70), 3.2), ((.9, .8, .6), (1, .72, .5), 1.8)):
        l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); l.data.energy, l.data.color, l.data.angle = power, col, .05; l.rotation_euler = (-V(d)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(l)
    c = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); c.data.type = "ORTHO"; c.data.ortho_scale = wide; at = V(look) + V((0, -6, .5)); c.location = at; c.rotation_euler = (V(look) - at).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(c); sc.camera = c
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def main():
    a = argparse.ArgumentParser(); a.add_argument("parts"); a.add_argument("out"); a.add_argument("looks", nargs="+"); a.add_argument("--w", type=int, default=1500); a.add_argument("--turn", type=float, default=0); a = a.parse_args()
    got = pickle.load(open(a.parts, "rb")); bpy.ops.wm.read_factory_settings(use_empty=True); n = len(a.looks); cols = min(6, n); rows = -(-n // cols)
    for i, look in enumerate(a.looks):
        k = dict(q.split("=") for q in look.split(",")); parts = {f"{s} {q}": v for s in ("eyes", "nose", "mouth", "beard", "hair", "hat") if k.get(s, "none") != "none" for q, v in got[(s, k[s])].items()}
        parts = {q.split(" ", 1)[1] + ("" if j < 0 else " " * j): v for j, (q, v) in enumerate(parts.items())}
        show({q: v for q, v in parts.items()}, ((i % cols) * .72, 0, -(i // cols) * .80), None, k.get("skin", "f0a47c"), k.get("dye", "ece5d6"), turn=a.turn)
    shoot(a.out, a.w, int(a.w * rows * .80 / (cols * .72)), ((cols - 1) * .36, 0, -(rows - 1) * .40), max(cols * .72, .1) if cols * .72 >= rows * .8 else rows * .8)


if __name__ == "__main__": main()
