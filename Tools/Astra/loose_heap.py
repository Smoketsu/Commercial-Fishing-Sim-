"""Make a very light copy of a heap of shrimp from the finished detailed one. Free: Astra is not asked.

    python Tools/Astra/loose_heap.py source-folder output-folder      (needs `pip install bpy`)

source-folder holds e.g. ShrimpScoop.fbx and its maps. Every shrimp is one large closed piece, with its tail fan, legs
and feelers as small ones. The light copy keeps the bodies, simplified, and one wide fan blade each, in the same places.
Writes output-folder's name .fbx and its Colour, Normal and Mask maps, at most 700 triangles and 512 pixels.
"""
import sys
from pathlib import Path

import bpy                    # first: mathutils only exists once bpy is loaded
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from build import finish, photograph, save

SOURCE, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SIZE, BUDGET, BODY, FAN = 512, 700, 100, 10                  # texture pixels, most triangles, fewest of a body, those of a fan blade

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
heap = next(o for o in bpy.data.objects if o.type == "MESH")
heap.data.transform(heap.matrix_world)
heap.matrix_world.identity()

work = bmesh.new()
work.from_mesh(heap.data)
bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-6)
pieces, seen = [], set()
for start in work.faces:
    if start in seen:
        continue
    piece, queue = [], [start]
    seen.add(start)
    while queue:
        face = queue.pop()
        piece.append(face)
        for near in (f for e in face.edges for f in e.link_faces if f not in seen):
            seen.add(near)
            queue.append(near)
    pieces.append(piece)
spots = lambda piece: np.array(list({v.index: v.co[:] for f in piece for v in f.verts}.values()))
bodies = [p for p in pieces if len(p) > BODY]
area = lambda piece: sum(f.calc_area() for f in piece)
long = lambda p: np.divide(*np.linalg.svd(spots(p) - spots(p).mean(0), compute_uv=False)[:2])  # head spikes are long and thin
fans = sorted((p for p in pieces if len(p) == FAN and long(p) < 9), key=area)[-5 * len(bodies):]      # five blades to a fan
assert len(fans) == 5 * len(bodies), sorted(round(long(p), 1) for p in pieces if len(p) == FAN)
keep = {f for p in bodies for f in p}
blades = []
for body in bodies:                                          # the middle blade of the fan at its tail
    points = spots(body)
    near = sorted(fans, key=lambda b: min(np.linalg.norm(points - q, axis=1).min() for q in spots(b)))[:5]
    fans = [b for b in fans if not any(b is n for n in near)]
    centre = np.mean([spots(b).mean(0) for b in near], 0)
    blades.append(min(near, key=lambda b: np.linalg.norm(spots(b).mean(0) - centre)))
keep |= {f for blade in blades for f in blade}
for blade in blades:                                   # one blade stands for the whole fan
    points = spots(blade)
    axes = np.linalg.svd(points - points.mean(0), full_matrices=False)[2]
    for v in {v for f in blade for v in f.verts}:
        away = np.array(v.co) - points.mean(0)
        v.co += Vector(axes[1] * (away @ axes[1]) * 1.4)
stay = {v.index for blade in blades for f in blade for v in f.verts}
mark = work.verts.layers.deform.verify()
for v in work.verts:
    v[mark][0] = 0 if v.index in stay else 1
bmesh.ops.delete(work, geom=[f for f in work.faces if f not in keep], context="FACES")
mesh = bpy.data.meshes.new(OUT.name)
work.to_mesh(mesh)
light = bpy.data.objects.new(OUT.name, mesh)
bpy.context.scene.collection.objects.link(light)
bpy.context.view_layer.objects.active = light
less = light.modifiers.new("Less", "DECIMATE")
light.vertex_groups.new(name="Bodies")
less.vertex_group = "Bodies"                                 # the blades are already as light as they can be
less.ratio, less.use_collapse_triangulate = (BUDGET - 4) / sum(len(p.vertices) - 2 for p in mesh.polygons), True
bpy.ops.object.modifier_apply(modifier="Less")
for face in mesh.polygons:
    face.use_smooth = True
mesh.materials.clear()
mesh.calc_loop_triangles()
count = len(mesh.loop_triangles)
assert 300 < count <= BUDGET and len(bodies) == len(blades) > 5, (count, len(bodies))
while mesh.uv_layers:
    mesh.uv_layers.remove(mesh.uv_layers[0])
mesh.uv_layers.new(name="UVMap")
bpy.ops.object.select_all(action="DESELECT")
light.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.4, island_margin=.004)
bpy.ops.uv.pack_islands(margin=.004)
bpy.ops.object.mode_set(mode="OBJECT")
uv = np.empty(len(mesh.loops) * 2)
mesh.uv_layers[0].data.foreach_get("uv", uv)
a, b, c = uv.reshape(-1, 3, 2).transpose(1, 0, 2)
used = abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]).sum() / 2
assert used > .3, used
print("Loose heap:", len(bodies), "shrimp, texture used", round(used, 2))

# Bake what the detailed heap shows onto the light one.
maps = {}
for part, colour in (("Colour", "sRGB"), ("Mask", "Non-Color"), ("Normal", "Non-Color")):
    maps[part] = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{part}.png"))
    maps[part].colorspace_settings.name = colour
maps["Mask"].alpha_mode = "CHANNEL_PACKED"
finish(heap, maps["Colour"], maps["Normal"], maps["Mask"])
nodes = heap.data.materials[0].node_tree
out = next(n for n in nodes.nodes if n.type == "OUTPUT_MATERIAL")
glow = nodes.nodes.new("ShaderNodeEmission")
target = bpy.data.materials.new("Target")
target.use_nodes = True
mesh.materials.append(target)
slot = target.node_tree.nodes.new("ShaderNodeTexImage")
target.node_tree.nodes.active = slot
scene = bpy.context.scene
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 4
bpy.ops.object.select_all(action="DESELECT")
heap.select_set(True)
light.select_set(True)
bpy.context.view_layer.objects.active = light
baked = {}
for key, kind in (("Normal", "NORMAL"), ("Colour", "EMIT"), ("Mask", "EMIT"), ("Smooth", "EMIT")):
    if kind == "EMIT":
        picked = next(n for n in nodes.nodes if n.type == "TEX_IMAGE" and n.image == maps["Mask" if key == "Smooth" else key])
        nodes.links.new(picked.outputs["Alpha" if key == "Smooth" else "Color"], glow.inputs[0])
        nodes.links.new(glow.outputs[0], out.inputs[0])
    slot.image = bpy.data.images.new(key, SIZE, SIZE, alpha=True, float_buffer=True)
    slot.image.colorspace_settings.name = "Non-Color"
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=.003, max_ray_distance=.008, margin=8)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    slot.image.pixels.foreach_get(pixels)
    baked[key] = pixels.reshape(SIZE, SIZE, 4)
missed = baked["Smooth"][..., 0] < .02                       # spots that met nothing: spread the nearest picture into them
print("Loose heap: share without a picture", round(float(missed.mean()), 3))
for _ in range(SIZE):
    if not missed.any():
        break
    good = (~missed).astype(np.float32)
    total = sum(np.roll(good, step, axis) for step, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
    fill = missed & (total > 0)
    for pixels in baked.values():
        mean = sum(np.roll(pixels * good[..., None], step, axis) for step, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
        pixels[fill] = mean[fill] / total[fill][:, None]
    missed &= ~fill
colour = baked["Colour"]                                     # light values, written as the brightness curve PNGs use
colour[..., :3] = np.where(colour[..., :3] <= .0031308, colour[..., :3] * 12.92, 1.055 * np.clip(colour[..., :3], 0, None) ** (1 / 2.4) - .055)
for key in ("Colour", "Normal"):
    baked[key][..., 3] = 1
baked["Mask"][..., 3] = baked["Smooth"][..., 0]
OUT.mkdir(parents=True, exist_ok=True)
finish(light, *(save(baked[key], OUT / f"{OUT.name}-{key}.png", key != "Colour") for key in ("Colour", "Normal", "Mask")))
bpy.data.objects.remove(heap)
points = np.array([v.co[:] for v in mesh.vertices])
mesh.transform(light.matrix_world.Translation((0, 0, -points[:, 2].min())))
bpy.ops.object.select_all(action="DESELECT")
light.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{OUT.name}.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
print("Loose heap:", count, "triangles, low", points.min(0).round(4), "high", points.max(0).round(4))
photograph(Vector(points.min(0)), Vector(points.max(0)), OUT)
