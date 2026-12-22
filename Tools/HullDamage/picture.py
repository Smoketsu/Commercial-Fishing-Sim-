"""Draws the Northbound beside an iceberg with the dents that Program.cs made. Needs Blender's Python package (bpy) and NumPy.
usage: python picture.py export MODEL MESHES             hull meshes for Program.cs. MODEL: Northbound-A2-R6.glb
       python picture.py draw MODEL MESHES DENTS VIEW OUT.png [WIDTH SAMPLES]
       DENTS: one folder from Program.cs, or "none" for the undamaged ship
"""
import math
import pathlib
import sys

import bpy
import mathutils
import numpy as np

MID = 17                          # metres from the transom to the middle of the deck, NorthboundHull.Mid
SEA = -1.06                       # height of flat water, deck metres, NorthboundHull.Float
SOFT = ("Hull - ", "Main deck", "Rail", "Forecastle", "Deck", "Lower passage")  # start of the names of meshes that can dent
# View: eye, target (model metres: starboard, forward, up) and lens in mm
VIEWS = {
    "wide": ((13.5, 41, 2.6), (2.6, 28.5, .6), 32),
    "near": ((8.6, 35.6, .7), (3.3, 30.6, -.15), 35),
    "stern": ((6.5, -8.5, 1.2), (1.0, .5, -.6), 32),
    "under": ((4.5, 33, -7.5), (0, 25, -3.4), 28),
    "side": ((10.5, 25.5, .9), (4, 19.8, -.4), 32),
    "along": ((3.0, 37, .45), (3.55, 30.9, -.2), 38),
    "low": ((5.2, 35.4, -.35), (3.4, 30.7, -.1), 32),
    "deck": ((5.7, 27.2, 1.5), (3.6, 31, -.4), 24),
}
TURN = mathutils.Matrix(((1, 0, 0), (0, 0, 1), (0, 1, 0)))  # game axes (x, up, forward) to Blender's (x, forward, up), and back


def soft(o):
    return o.type == "MESH" and o.name.startswith(SOFT)


def load(model):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=model)
    for o in [o for o in bpy.data.objects if o.name.startswith("Crew - ")]:  # standing figures, hidden in the game too
        bpy.data.objects.remove(o)
    bpy.context.view_layer.update()


def export(model, out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    load(model)
    for o in [o for o in bpy.data.objects if soft(o)]:
        m = o.data
        m.calc_loop_triangles()
        tri = m.loop_triangles
        loops = np.array([t.loops[:] for t in tri])                        # face corners, three a triangle
        slot = np.array([t.material_index for t in tri])                   # material of each triangle
        vert = np.empty(len(m.loops), np.int32)
        m.loops.foreach_get("vertex_index", vert)
        co = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get("co", co)
        nor = np.empty(len(m.loops) * 3, np.float32)
        m.corner_normals.foreach_get("vector", nor)
        uv = np.empty(len(m.loops) * 2, np.float32)
        m.uv_layers[0].data.foreach_get("uv", uv)
        paint = m.color_attributes[0]                                      # the model's colours are painted on its corners
        rgb = np.empty(len(paint.data) * 4, np.float32)
        paint.data.foreach_get("color", rgb)
        rgb = rgb.reshape(-1, 4)[loops if paint.domain == "CORNER" else vert[loops]].mean(1)
        key = np.hstack([slot[:, None], (rgb[:, :3] * 255).round()])       # material and colour of each triangle
        kinds, part = np.unique(key, axis=0, return_inverse=True)          # one part for each pair, as in NorthboundWalkBuilder
        world = np.array(o.matrix_world)
        p = co.reshape(-1, 3)[vert] @ world[:3, :3].T + world[:3, 3]
        n = nor.reshape(-1, 3) @ world[:3, :3].T
        row = np.hstack([p[:, [0, 2, 1]] - [0, 0, MID], n[:, [0, 2, 1]], uv.reshape(-1, 2)]).astype("<f4")
        used, back = np.unique(row, axis=0, return_inverse=True)           # equal corners become one
        loops = back.reshape(-1)[loops]
        with open(out / (o.name + ".skin"), "wb") as f:
            f.write(np.int32(len(used)).tobytes() + used.tobytes() + np.int32(len(kinds)).tobytes())
            for k in range(len(kinds)):
                # Swapping two axes turns every triangle over. Reversing its corners turns it back, as Unity's importer does.
                ids = loops[part.reshape(-1) == k][:, ::-1].reshape(-1).astype("<i4")
                f.write(np.int32(len(ids)).tobytes() + ids.tobytes())
        np.save(out / (o.name + ".npy"), kinds)


def read(file):
    data = file.read_bytes()
    count = int(np.frombuffer(data, "<i4", 1)[0])
    rows = np.frombuffer(data, "<f4", count * 8, 4).reshape(-1, 8)
    at = 4 + count * 32                                                    # bytes read so far
    parts = []
    for _ in range(int(np.frombuffer(data, "<i4", 1, at)[0])):
        size = int(np.frombuffer(data, "<i4", 1, at + 4)[0])
        parts.append(np.frombuffer(data, "<i4", size, at + 8).reshape(-1, 3))
        at += 4 + size * 4
    return rows, parts


def mesh(name, file):
    rows, parts = read(file)
    p = rows[:, [0, 2, 1]] + [0, MID, 0]
    ids = np.concatenate(parts)[:, ::-1]                                   # back to Blender's order, see export
    m = bpy.data.meshes.new(name)
    m.from_pydata(p.tolist(), [], ids.tolist())
    m.polygons.foreach_set("material_index", np.concatenate([np.full(len(x), k, np.int32) for k, x in enumerate(parts)]))
    m.polygons.foreach_set("use_smooth", np.ones(len(ids), bool))
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", rows[ids.reshape(-1), 6:8].reshape(-1))
    m.normals_split_custom_set(rows[ids.reshape(-1)][:, [3, 5, 4]].tolist())
    return m


def picture(file, size=(512, 256), plain=False):
    image = bpy.data.images.new(file.name, *size, alpha=True)
    if plain:
        image.colorspace_settings.name = "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    image.pixels.foreach_set((np.frombuffer(file.read_bytes(), np.uint8) / np.float32(255)).astype(np.float32))
    image.update()
    return image


def surface(name, colour, rough, **more):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    for key, value in more.items():
        b.inputs[key].default_value = value
    return m, m.node_tree.nodes, m.node_tree.links, b


def rough_bump(nodes, links, b, scale, strength, distance):
    noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    links.new(noise.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], b.inputs["Normal"])


def damage(folder, skins):
    """Swaps in the dented meshes. skins: the folder that export wrote, for the paint colours."""
    for o in [o for o in bpy.data.objects if soft(o)]:
        old, new = o.data, mesh(o.name + " dented", folder / (o.name + ".skin"))
        for k in old.materials:
            new.materials.append(k)
        kinds = np.load(skins / (o.name + ".npy"))                         # material and colour of each part
        part = np.empty(len(new.polygons), np.int32)
        new.polygons.foreach_get("material_index", part)
        new.polygons.foreach_set("material_index", kinds[part, 0].astype(np.int32))
        colour = np.ones((len(new.loops), 4), np.float32)
        colour[:, :3] = np.repeat(kinds[part, 1:] / 255, 3, axis=0)
        paint = new.color_attributes.new(name=old.color_attributes[0].name, type="FLOAT_COLOR", domain="CORNER")
        paint.data.foreach_set("color", colour.reshape(-1))
        new.color_attributes.active_color = paint
        o.data = new
        o.parent = None
        o.matrix_world = mathutils.Matrix()
    scar = bpy.data.objects.new("Scar", mesh("Scar", folder / "scar.skin"))
    bpy.context.scene.collection.objects.link(scar)
    m, nodes, links, b = surface("Scar", (1, 1, 1), .5)
    colour, mask = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeTexImage")
    colour.image, mask.image = picture(folder / "scar-colour.rgba"), picture(folder / "scar-mask.rgba", plain=True)
    split, less = nodes.new("ShaderNodeSeparateColor"), nodes.new("ShaderNodeMath")
    less.operation = "SUBTRACT"
    less.inputs[0].default_value = 1
    links.new(colour.outputs[0], b.inputs["Base Color"])
    links.new(colour.outputs[1], b.inputs["Alpha"])
    links.new(mask.outputs[0], split.inputs[0])
    links.new(split.outputs[0], b.inputs["Metallic"])
    links.new(mask.outputs[1], less.inputs[1])
    links.new(less.outputs[0], b.inputs["Roughness"])
    scar.data.materials.append(m)


def scene(under):
    s = bpy.context.scene
    world = bpy.data.worlds.new("Sky")
    s.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.50, .60, .70, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = .9
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 4.5, .03, (1, .93, .84)
    sun.rotation_euler = mathutils.Vector((-.6, .35, -.72)).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(sun)
    if under:                                                              # below the water, without the surface in the way
        return
    # Sea
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, MID, SEA))
    m, nodes, links, b = surface("Sea", (.012, .035, .045), .08)
    rough_bump(nodes, links, b, 1.1, .5, .25)
    bpy.context.object.data.materials.append(m)
    # Iceberg astern of the hit, where she slid past it
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1, location=(27, 12, SEA - 1))
    berg = bpy.context.object
    berg.data.transform(mathutils.Matrix.Diagonal((12, 17, 9, 1)))
    for scale, strength in ((9, 6), (2.5, 1.2), (.6, .15)):
        t = bpy.data.textures.new("Ice", "VORONOI")
        t.noise_scale = scale
        d = berg.modifiers.new("Ice", "DISPLACE")
        d.texture, d.strength, d.texture_coords = t, strength, "GLOBAL"
    m, nodes, links, b = surface("Ice", (.70, .86, .93), .35)
    rough_bump(nodes, links, b, 4, .3, .1)
    berg.data.materials.append(m)


def draw(model, skins, dents, view, out, wide=1280, samples=40):
    load(model)
    if dents != "none":
        damage(pathlib.Path(dents), pathlib.Path(skins))
    scene(view == "under")
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = int(samples), True
    s.cycles.max_bounces, s.render.threads_mode = 4, "AUTO"
    s.render.resolution_x, s.render.resolution_y = int(wide), int(wide) * 9 // 16
    s.view_settings.view_transform, s.view_settings.exposure = "AgX", .45
    eye, target, lens = VIEWS[view]
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.location, camera.data.lens = eye, lens
    camera.rotation_euler = (mathutils.Vector(target) - mathutils.Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(camera)
    s.camera = camera
    s.render.filepath = str(pathlib.Path(out).resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    {"export": export, "draw": draw}[sys.argv[1]](*sys.argv[2:])
