"""Make the light king crab or squid for full baskets from the finished detailed one. Free: Astra is not asked.

    python Tools/Astra/far_king_crab.py KingCrab-folder KingCrabFar-folder      (needs `pip install bpy`)
    python Tools/Astra/far_king_crab.py Squid-folder SquidFar-folder

Every piece (shell, leg, claw ...) is simplified by itself, the biggest thorns come back as three-sided points,
tiny pieces are left out, and the detailed animal's look is baked onto one small texture.
"""
import sys
from pathlib import Path

import bpy                    # first: bmesh and mathutils only exist once bpy is loaded
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from build import finish, photograph, save, unwrap

SOURCE, OUT = (Path(a).resolve() for a in sys.argv[1:3])
NAME = OUT.name
SQUID = NAME == "SquidFar"
SIZE, BUDGET = (512, 400) if SQUID else (1024, 1500)
# Triangles a piece may keep, by its triangles in the detailed crab: (at least this many, keep). Smaller pieces go,
SHARE = ((2000, 300), (600, 112), (500, 92), (90, 20), (84, 14), (70, 12), (50, 10), (40, 0), (31, 8))
if SQUID:
    SHARE = ((600, 204), (210, 16), (150, 16), (110, 22))
LOW, WIDE = (-1, 0) if SQUID else (.047, .050)        # and so do the belly plates: pieces lower and wider than this, in metres

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
high = next(o for o in bpy.data.objects if o.type == "MESH")
high.data.transform(high.matrix_world)
high.matrix_world.identity()
work = bmesh.new()
work.from_mesh(high.data)
bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-6)
bmesh.ops.triangulate(work, faces=work.faces)

pieces, seen = [], set()
for v in work.verts:
    if v in seen:
        continue
    todo, piece = [v], []
    seen.add(v)
    while todo:
        x = todo.pop()
        piece.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y not in seen:
                seen.add(y)
                todo.append(y)
    pieces.append(piece)
print("Far: pieces", sorted((len({f for v in p for f in v.link_faces}) for p in pieces), reverse=True)[:24])

scene, parts, thorns = bpy.context.scene, [], []
for piece in pieces:
    faces = {f for v in piece for f in v.link_faces}
    keep = next((k for least, k in SHARE if len(faces) >= least), 0)
    p = np.array([v.co for v in piece])
    if not keep or (p[:, 2].max() < LOW and np.ptp(p[:, 0]) > WIDE):
        continue
    place = {v: v.co.copy() for v in piece}
    if len(faces) > 500 and not SQUID:                                     # shell, legs and arms: note each thorn, then press it flat
        for v in piece:
            near = {e.other_vert(v) for e in v.link_edges}
            foot = {e.other_vert(n) for n in near for e in n.link_edges} - near - {v}
            middle = sum((n.co for n in foot), Vector()) / len(foot)
            out = v.co - middle
            tall = out.length
            out.normalize()
            # A tip: everything next to it lies behind it, inside a narrow cone. Feet are not thorns.
            if .003 < tall < .016 and v.co.z > .012 and all((v.co - n.co).normalized().dot(out) > .55 for n in near):
                thorns.append((tall, v.co.copy(), out, tall * (1.6 if len(faces) > 2000 else 1)))
                for n in near | {v}:
                    place[n] = middle
    index = {v: i for i, v in enumerate(piece)}
    data = bpy.data.meshes.new("Part")
    data.from_pydata([place[v] for v in piece], [], [[index[v] for v in f.verts] for f in faces])
    clean = bmesh.new()                                      # pressed thorns leave points on top of each other
    clean.from_mesh(data)
    bmesh.ops.remove_doubles(clean, verts=clean.verts, dist=1e-5)
    bmesh.ops.triangulate(clean, faces=clean.faces)
    clean.to_mesh(data)
    part = bpy.data.objects.new("Part", data)
    scene.collection.objects.link(part)
    less = part.modifiers.new("Less", "DECIMATE")
    less.ratio = min(1, keep / len(data.polygons))
    parts.append(part)

graph = bpy.context.evaluated_depsgraph_get()
low = bmesh.new()
for part in parts:
    low.from_mesh(part.evaluated_get(graph).to_mesh())
bmesh.ops.triangulate(low, faces=low.faces)
body = len(low.faces)
thorns.sort(key=lambda t: -t[3])                          # the shell's thorns first: they make the outline
fit = (BUDGET - body) // 3
print("Far: body", body, "triangles, thorns", len(thorns), "kept", min(fit, len(thorns)))
for size, tip, out, _ in thorns[:fit]:
    side = out.orthogonal().normalized()
    other = out.cross(side)
    root = tip - out * (size + .0015)                        # starts a little under the skin
    foot = [low.verts.new(root + (side * np.cos(a) + other * np.sin(a)) * size * .42) for a in (0, 2.0944, 4.1888)]
    top = low.verts.new(tip)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        low.faces.new((foot[a], foot[b], top))
if not SQUID:
    for v in low.verts:
        v.co.z = max(v.co.z, 0)
for f in low.faces:
    f.smooth = True
if SQUID:                                                  # thin fins and the free collar: no shading across their folds
    low.normal_update()
    for e in low.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < 1.0
mesh = bpy.data.meshes.new(NAME)
low.to_mesh(mesh)
crab = bpy.data.objects.new(NAME, mesh)
scene.collection.objects.link(crab)
for part in parts:
    bpy.data.objects.remove(part)
tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
assert tris <= BUDGET, tris

bpy.ops.object.select_all(action="DESELECT")
crab.select_set(True)
bpy.context.view_layer.objects.active = crab
used = unwrap(crab, SIZE)

# Read the detailed crab's pictures along rays from the light crab's surface.
skin = bpy.data.materials.new("Skin")
skin.use_nodes = True
high.data.materials.clear()
high.data.materials.append(skin)
for p in high.data.polygons:
    p.material_index = 0
tree = skin.node_tree
shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
glow, picture, bend = (tree.nodes.new("ShaderNode" + k) for k in ("Emission", "TexImage", "NormalMap"))
blank = bpy.data.materials.new("Blank")
blank.use_nodes = True
mesh.materials.append(blank)
target = blank.node_tree.nodes.new("ShaderNodeTexImage")
blank.node_tree.nodes.active = target
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 4
high.select_set(True)
maps = {}
for name, source, alpha in (("Colour", "Colour", False), ("Mask", "Mask", False), ("Smooth", "Mask", True), ("Normal", "Normal", False)):
    image = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{source}.png"), check_existing=False)
    image.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    picture.image = image
    if name == "Normal":
        tree.links.new(picture.outputs["Color"], bend.inputs["Color"])
        tree.links.new(bend.outputs[0], shader.inputs["Normal"])
        tree.links.new(shader.outputs[0], output.inputs["Surface"])
    else:
        tree.links.new(picture.outputs["Alpha" if alpha else "Color"], glow.inputs["Color"])
        tree.links.new(glow.outputs[0], output.inputs["Surface"])
    baked = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    baked.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
    target.image = baked
    bpy.ops.object.bake(type="NORMAL" if name == "Normal" else "EMIT", use_selected_to_active=True,
                        cage_extrusion=.0035 if SQUID else .005, max_ray_distance=.009 if SQUID else .014, margin=8)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    baked.pixels.foreach_get(pixels)
    maps[name] = pixels.reshape(SIZE, SIZE, 4)
hit = (maps["Smooth"][..., 0] > .23) & ((not SQUID) | (maps["Colour"][..., :3].sum(2) > .06))                            # where pieces meet, some rays find nothing: fill from beside
for _ in range(80):
    count = sum(np.roll(hit, st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
    fill = ~hit & (count > 0)
    for a in maps.values():
        a[fill] = (sum(np.roll(a * hit[..., None], st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[fill] / count[fill][:, None])
    hit |= fill
mask = np.dstack([maps["Mask"][..., 0], maps["Mask"][..., 1], np.zeros((SIZE, SIZE), np.float32), maps["Smooth"][..., 0]])
bpy.data.objects.remove(high)
OUT.mkdir(parents=True, exist_ok=True)
finish(crab, save(maps["Colour"], OUT / f"{NAME}-Colour.png", False), save(maps["Normal"], OUT / f"{NAME}-Normal.png", True),
       save(mask, OUT / f"{NAME}-Mask.png", True))
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{NAME}.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
p = np.array([v.co for v in mesh.vertices])
print("Far:", tris, "triangles, size", np.ptp(p, 0).round(3), "base", p[:, 2].min().round(4), "texture", round(used, 2))
photograph(Vector(p.min(0)), Vector(p.max(0)), OUT)
