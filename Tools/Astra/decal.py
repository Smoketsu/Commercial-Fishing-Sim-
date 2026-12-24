"""Paint flat lettering and scales into a finished model's colour picture. Free: Astra is not asked.

    python Tools/Astra/decal.py MODEL-FOLDER DECALS.py      (needs `pip install bpy`)

DECALS.py holds a list called DECALS. Each decal is flat art laid on the surface, never geometry:
  at, right, up   middle of the decal and its two directions, in the model script's axes (front -Y, up +Z)
  size            (width, height) in metres;  depth: how far from its plane it still paints
  round           radius, for a label that goes round a can that stands on Z (then `at` is the axis, facing `up` angle 0 at -Y)
  art             list of ("text", words, x, y, height, colour), ("box", x, y, w, h, colour), ("disc", x, y, radius, colour),
                  ("line", x1, y1, x2, y2, width, colour), ("shape", [(x, y), ...], colour); metres from the decal's middle
  wear            0 fresh to 1 nearly gone
"""
import runpy
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

FOLDER, LIST = Path(sys.argv[1]).resolve(), sys.argv[2]
NAME = FOLDER.name
decals = runpy.run_path(LIST)["DECALS"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FOLDER / f"{NAME}.fbx"))
scene = bpy.context.scene
parts = [o for o in bpy.data.objects if o.type == "MESH"]
for o in parts:
    place = o.matrix_world.copy()
    o.parent = None
    o.data.transform(place)
    o.matrix_world = Matrix()
bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
if len(parts) > 1:
    bpy.ops.object.join()
model = parts[0]
picture = bpy.data.images.load(str(FOLDER / f"{NAME}-Colour.png"))
size = picture.size[0]
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 1

# Where in space does each pixel of the texture lie, and which way does it face?
skin = bpy.data.materials.new("Where")
skin.use_nodes = True
model.data.materials.clear()
model.data.materials.append(skin)
for p in model.data.polygons:
    p.material_index = 0
tree = skin.node_tree
tree.nodes.clear()
place, glow, out, target = (tree.nodes.new("ShaderNode" + k) for k in ("NewGeometry", "Emission", "OutputMaterial", "TexImage"))
half, shift = tree.nodes.new("ShaderNodeVectorMath"), tree.nodes.new("ShaderNodeVectorMath")
half.operation, shift.operation = "SCALE", "ADD"
half.inputs["Scale"].default_value, shift.inputs[1].default_value = .1, (.5, .5, .5)      # emission cannot be negative; good to 5 m
tree.links.new(half.outputs[0], shift.inputs[0])
tree.links.new(shift.outputs[0], glow.inputs["Color"])
tree.links.new(glow.outputs[0], out.inputs["Surface"])
tree.nodes.active = target


def bake(socket):
    for link in list(half.inputs[0].links):
        tree.links.remove(link)
    tree.links.new(place.outputs[socket], half.inputs[0])
    image = bpy.data.images.new(socket, size, size, alpha=False, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    target.image = image
    bpy.ops.object.bake(type="EMIT", margin=6)
    data = np.empty(size * size * 4, np.float32)
    image.pixels.foreach_get(data)
    data = data.reshape(-1, 4)[:, :3]
    return (data - .5) * 10, data.sum(1) > 0


where, solid = bake("Position")
facing, _ = bake("Normal")
bpy.data.objects.remove(model)
colour = np.empty(size * size * 4, np.float32)
picture.pixels.foreach_get(colour)
colour = colour.reshape(-1, 4)


def flat(c):
    """A material that shows one colour, 0 to 255 each."""
    m = bpy.data.materials.new("Ink")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    e, o = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e.inputs["Color"].default_value = [(v / 255 / 12.92 if v < 10.3 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c] + [1]
    m.node_tree.links.new(e.outputs[0], o.inputs["Surface"])
    return m


def draw(art, size_m):
    """Render the art straight from above. Returns rows of RGBA, bottom row first."""
    for o in list(scene.objects):
        bpy.data.objects.remove(o)
    for order, item in enumerate(art):
        kind, *a = item
        z = order * .0001
        if kind == "text":
            words, x, y, height, c = a
            font = bpy.data.curves.new("Text", "FONT")
            font.body, font.align_x, font.align_y, font.size = words, "CENTER", "CENTER", height * 1.38   # capitals are about .72 of the size
            font.offset = height * .012
            o = bpy.data.objects.new("Text", font)
            o.location = x, y, z
            font.materials.append(flat(c))
        else:
            if kind == "box":
                x, y, w, h, c = a
                points = [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]
            elif kind == "disc":
                x, y, r, c = a
                points = [(x + r * np.cos(t), y + r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 48, False)]
            elif kind == "line":
                x1, y1, x2, y2, w, c = a
                n = np.array((y1 - y2, x2 - x1)) / np.hypot(x2 - x1, y2 - y1) * w / 2
                points = [(x1 - n[0], y1 - n[1]), (x2 - n[0], y2 - n[1]), (x2 + n[0], y2 + n[1]), (x1 + n[0], y1 + n[1])]
            else:
                points, c = a
            mesh = bpy.data.meshes.new(kind)
            mesh.from_pydata([(float(px), float(py), z) for px, py in points], [], [list(range(len(points)))])
            mesh.materials.append(flat(c))
            o = bpy.data.objects.new(kind, mesh)
        scene.collection.objects.link(o)
    eye = bpy.data.cameras.new("Eye")
    eye.type, eye.ortho_scale = "ORTHO", max(size_m)
    camera = bpy.data.objects.new("Eye", eye)
    camera.location.z = 1
    scene.collection.objects.link(camera)
    scene.camera = camera
    wide = 1400
    scene.render.resolution_x, scene.render.resolution_y = (max(8, round(wide * s / max(size_m))) for s in size_m)
    scene.render.film_transparent, scene.cycles.samples = True, 24
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = str(FOLDER / "decal-art.png")
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(scene.render.filepath, check_existing=False)
    w, h = image.size
    data = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(data)
    Path(scene.render.filepath).unlink()
    return data.reshape(h, w, 4)


rough = np.random.default_rng(7)
for d in decals:
    w, h = d["size"]
    art = draw(d["art"], (w, h))
    away = where - np.array(d["at"])
    if "round" in d:
        u, v = np.arctan2(-away[:, 0], -away[:, 1]) * -d["round"], away[:, 2]
        near = np.abs(np.hypot(away[:, 0], away[:, 1]) - d["round"]) < d.get("depth", .004)
    else:
        right, up = np.array(Vector(d["right"]).normalized()), np.array(Vector(d["up"]).normalized())
        out_of = np.cross(right, up)
        u, v = away @ right, away @ up
        near = (np.abs(away @ out_of) < d.get("depth", .004)) & (facing @ out_of > .5)
    on = near & solid & (np.abs(u) < w / 2) & (np.abs(v) < h / 2)
    x, y = (u[on] / w + .5) * art.shape[1] - .5, (v[on] / h + .5) * art.shape[0] - .5
    # average over one texture pixel, or thin strokes turn into dots
    dense = np.sqrt(max(1, on.sum()) / (w * h))                           # texture pixels a metre
    span = max(1, int(round(art.shape[1] / w / dense)))
    ink = np.zeros((on.sum(), 4))
    for dx in np.linspace(-.5, .5, 5) * span:
        for dy in np.linspace(-.5, .5, 5) * span:
            c = art[np.clip(np.rint(y + dy), 0, art.shape[0] - 1).astype(int), np.clip(np.rint(x + dx), 0, art.shape[1] - 1).astype(int)]
            ink[:, :3] += c[:, :3] * c[:, 3:]
            ink[:, 3] += c[:, 3]
    seen = ink[:, 3:] / 25
    tint = ink[:, :3] / np.maximum(ink[:, 3:], 1e-6)
    if d.get("wear"):                                                     # rubbed off in soft patches and fine specks
        coarse = rough.random((24, 24))
        gx, gy = x / art.shape[1] * 22, y / art.shape[0] * 22
        ix, iy = np.clip(gx.astype(int), 0, 22), np.clip(gy.astype(int), 0, 22)
        fx, fy = np.clip(gx - ix, 0, 1), np.clip(gy - iy, 0, 1)
        patch = (coarse[iy, ix] * (1 - fx) + coarse[iy, ix + 1] * fx) * (1 - fy) + (coarse[iy + 1, ix] * (1 - fx) + coarse[iy + 1, ix + 1] * fx) * fy
        seen *= np.clip((patch * .8 + rough.random(on.sum()) * .2 - d["wear"] * .75) * 6 + .5, .12, 1)[:, None]
    old = colour[on, :3]
    shade = np.clip(old.mean(1, keepdims=True) / max(.05, np.median(old)), .6, 1.15)   # keep dirt and shadows already there
    colour[on, :3] = old * (1 - seen) + np.clip(tint * shade, 0, 1) * seen
    print("DECAL", d.get("name", d["art"][0][1] if d["art"][0][0] == "text" else d["art"][0][0]), int(on.sum()), "pixels", round(dense), "a metre")
picture.pixels.foreach_set(colour.ravel().astype(np.float32))
picture.filepath_raw, picture.file_format = str(FOLDER / f"{NAME}-Colour.png"), "PNG"
picture.save()
