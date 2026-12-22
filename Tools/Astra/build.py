"""Turn one Astra script into a game model. Started by astra.py, needs `pip install bpy`.

    python build.py script.py output-folder Name triangle-budget texture-size canary-file

astra.py starts this inside Codex's sandbox. It stops if it finds that it is not isolated.
Writes Name.fbx, three HDRP textures, preview.png and stats.json to the output folder.
"""
import ast
import json
import math
import os
import socket
import sys
from pathlib import Path

ALLOWED = {"bpy", "bmesh", "mathutils", "math", "random"}    # modules an Astra script may import
BLOCKED = {"open", "exec", "eval", "compile", "__import__"}  # built-ins an Astra script may not name


def check(source):
    """Reject scripts that reach outside modelling. This catches mistakes; the sandbox is the real barrier."""
    for node in ast.walk(ast.parse(source)):
        names = []                                           # modules this statement imports
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "."]
        for name in names:
            if name.split(".")[0] not in ALLOWED:
                raise ValueError(f"import of {name} is not allowed")
        if isinstance(node, ast.Name) and node.id in BLOCKED:
            raise ValueError(f"{node.id} is not allowed")


def require_isolation(canary):
    """Stop unless personal files and the network are out of reach. canary: file that must not open."""
    for mode in ("r", "a"):
        try:
            open(canary, mode).close()
        except OSError:
            continue
        sys.exit("not isolated: files in the home folder can be opened")
    try:
        socket.create_connection(("api.openai.com", 443), 3).close()
    except OSError:
        print("ISOLATED", flush=True)
        return
    sys.exit("not isolated: the network can be reached")


def principled(material):
    """Return (Principled node, output node) of a material, or raise when it breaks the rules."""
    nodes = material.node_tree.nodes if material.node_tree else []
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    links = output.inputs["Surface"].links if output else ()
    if not links or links[0].from_node.type != "BSDF_PRINCIPLED":
        raise ValueError(f"material {material.name}: the surface must be one Principled BSDF")
    return links[0].from_node, output


def bake(body, size):
    """Bake the materials of body to pixel arrays of shape (size, size, 4), keyed by map name."""
    import bpy
    import numpy as np
    scene = bpy.context.scene
    materials = [s.material for s in body.material_slots]    # every material on the joined mesh
    maps = {}
    # Each entry: map name -> Principled input to read, or None for Blender's own bake pass.
    for name, socket in {"Colour": "Base Color", "Metal": "Metallic", "Rough": "Roughness",
                         "Normal": None, "AO": None}.items():
        image = bpy.data.images.new(name, size, size, alpha=False)
        image.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
        undo = []                                            # (tree, temporary node, original link ends)
        for material in materials:
            tree = material.node_tree
            shader, output = principled(material)
            target = tree.nodes.new("ShaderNodeTexImage")    # Blender bakes into the active image node
            target.image = image
            tree.nodes.active = target
            glow = None                                      # shows one input as plain light, so metal keeps its colour
            if socket:
                glow = tree.nodes.new("ShaderNodeEmission")
                source = shader.inputs[socket]
                if source.links:
                    tree.links.new(source.links[0].from_socket, glow.inputs["Color"])
                else:
                    value = source.default_value
                    glow.inputs["Color"].default_value = tuple(value) if socket == "Base Color" else (value,) * 3 + (1,)
                tree.links.new(glow.outputs[0], output.inputs["Surface"])
            undo.append((tree, shader, output, target, glow))
        scene.cycles.samples = 32 if name == "AO" else 4
        bpy.ops.object.bake(type="EMIT" if socket else name.upper(), margin=8)
        pixels = np.empty(size * size * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        maps[name] = pixels.reshape(size, size, 4).copy()
        for tree, shader, output, target, glow in undo:
            tree.links.new(shader.outputs[0], output.inputs["Surface"])
            tree.nodes.remove(target)
            if glow:
                tree.nodes.remove(glow)
    return maps


def save(pixels, path, data):
    """Save a pixel array as PNG. data: True for non-colour maps. Returns the Blender image."""
    import bpy
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(path.stem, width, height, alpha=True)
    image.colorspace_settings.name = "Non-Color" if data else "sRGB"
    image.alpha_mode = "CHANNEL_PACKED"                      # alpha is smoothness, not transparency
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    return image


def finish(body, colour, normal, mask):
    """Replace all materials on body with one that uses the baked images, as Unity will."""
    import bpy
    material = bpy.data.materials.new(body.name)
    material.use_nodes = True
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    pictures = {}                                            # image node per map
    for key, image in (("colour", colour), ("normal", normal), ("mask", mask)):
        pictures[key] = tree.nodes.new("ShaderNodeTexImage")
        pictures[key].image = image
    split = tree.nodes.new("ShaderNodeSeparateColor")        # mask red = metallic
    flip = tree.nodes.new("ShaderNodeMath")                  # roughness = 1 - smoothness
    flip.operation, flip.inputs[0].default_value = "SUBTRACT", 1
    bump = tree.nodes.new("ShaderNodeNormalMap")
    for start, end in ((pictures["colour"].outputs["Color"], shader.inputs["Base Color"]),
                       (pictures["mask"].outputs["Color"], split.inputs[0]),
                       (split.outputs[0], shader.inputs["Metallic"]),
                       (pictures["mask"].outputs["Alpha"], flip.inputs[1]),
                       (flip.outputs[0], shader.inputs["Roughness"]),
                       (pictures["normal"].outputs["Color"], bump.inputs["Color"]),
                       (bump.outputs[0], shader.inputs["Normal"])):
        tree.links.new(start, end)
    body.data.materials.clear()
    body.data.materials.append(material)
    body.data.polygons.foreach_set("material_index", [0] * len(body.data.polygons))


def photograph(low, high, folder):
    """Render four views into one 2 x 2 preview.png. low, high: corners of the model's bounds."""
    import bpy
    import numpy as np
    from mathutils import Vector
    scene = bpy.context.scene
    centre, reach = (low + high) / 2, (high - low).length    # aim point and overall diagonal in metres
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .7, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = .7
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3, .1, (.8, .15, -.6)
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.lens, camera.data.clip_start = 60, reach / 100
    camera.data.clip_end = reach * 20
    scene.collection.objects.link(camera)
    scene.camera, scene.cycles.samples, scene.cycles.use_denoising = camera, 48, False
    side = 640                                               # pixels per view
    scene.render.resolution_x = scene.render.resolution_y = side
    scene.view_settings.view_transform = "Standard"
    views = []
    for toward in ((-1, -1.3, .7), (1, 1.3, .6), (1, 0, .12), (0, -.25, 1)):
        direction = Vector(toward).normalized()              # from the model to the camera
        camera.location = centre + direction * reach * 1.75
        camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        shot = folder / "view.png"                           # reused for each view
        scene.render.filepath = str(shot)
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(shot), check_existing=False)
        pixels = np.empty(side * side * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        views.append(pixels.reshape(side, side, 4).copy())
        shot.unlink()
    # Blender stores rows bottom first, so the first pair goes last.
    save(np.vstack([np.hstack(views[2:]), np.hstack(views[:2])]), folder / "preview.png", False)


def main(script, folder, name, budget, size):
    """script: Astra's file; folder: output; name: model name; budget: triangles; size: texture pixels."""
    import bpy
    import numpy as np
    from mathutils import Vector
    source = script.read_text(encoding="utf-8")
    check(source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    exec(compile(source, script.name, "exec"), {"__name__": "__main__"})

    scene = bpy.context.scene
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()            # scene with modifiers applied
    parts = []                                               # plain mesh copies in world space
    for item in list(scene.objects):
        if item.type not in {"MESH", "CURVE", "SURFACE", "FONT"} or item.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(item.evaluated_get(graph), depsgraph=graph)
        if not mesh.polygons:
            continue
        mesh.transform(item.matrix_world)
        if item.matrix_world.determinant() < 0:
            mesh.flip_normals()                              # mirrored objects turn inside out
        if not mesh.materials or not all(mesh.materials):
            raise ValueError(f"object {item.name} has no material")
        parts.append(bpy.data.objects.new(item.name, mesh))
    if not parts:
        raise ValueError("the script made no visible geometry")
    for item in list(scene.objects):
        bpy.data.objects.remove(item)
    for part in parts:
        scene.collection.objects.link(part)
        part.select_set(True)
    body = bpy.context.view_layer.objects.active = parts[0]  # the joined model
    # shortcut: one mesh per model, split moving parts into their own request until models need hinges
    if len(parts) > 1:
        bpy.ops.object.join()
    body.name = body.data.name = name

    body.data.calc_loop_triangles()
    tris = len(body.data.loop_triangles)
    if tris > budget:
        raise ValueError(f"{tris} triangles is over the budget of {budget}")
    points = np.empty(len(body.data.vertices) * 3, dtype=np.float32)
    body.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    low, high = Vector(points.min(0).tolist()), Vector(points.max(0).tolist())  # bounds in metres
    if not all(map(math.isfinite, (*low, *high))) or (high - low).length < .001:
        raise ValueError("the geometry has no usable size")

    while body.data.uv_layers:
        body.data.uv_layers.remove(body.data.uv_layers[0])
    body.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
    bpy.ops.object.mode_set(mode="OBJECT")

    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    maps = bake(body, size)
    # HDRP mask layout: red metallic, green ambient occlusion, blue unused, alpha smoothness.
    mask = np.dstack([maps["Metal"][..., 0], maps["AO"][..., 0], np.zeros((size, size), np.float32),
                      1 - maps["Rough"][..., 0]])
    finish(body, save(maps["Colour"], folder / f"{name}-Colour.png", False),
           save(maps["Normal"], folder / f"{name}-Normal.png", True),
           save(mask, folder / f"{name}-Mask.png", True))
    # These axes bring Blender's front (-Y) into Unity as forward (+Z), at scale 1 with no rotation.
    bpy.ops.export_scene.fbx(filepath=str(folder / f"{name}.fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
    photograph(low, high, folder)
    size_m = high - low                                      # width, depth and height in metres
    (folder / "stats.json").write_text(json.dumps({
        "triangles": tris, "width_m": round(size_m.x, 3), "depth_m": round(size_m.y, 3),
        "height_m": round(size_m.z, 3), "base_z_m": round(low.z, 3)}))


if __name__ == "__main__":
    require_isolation(sys.argv[6])
    # Blender keeps its settings and scratch files in the output folder, the only place it may write.
    os.environ.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "BLENDER_USER_RESOURCES"), sys.argv[2]))
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
