"""Make the light copy of a finished bird for the distance. Free: Astra is not asked.

    python Tools/Astra/far_bird.py Puffin-folder PuffinFar-folder      (needs `pip install bpy`)
    python Tools/Astra/far_bird.py LongTailedDuck LongTailedDuckFar .0018            thin tail kept

Works for every bird with the parts LeftWing and RightWing, with or without Sitting. Loose feathers
at the wing's end (an eagle's fingers) stay apart. Each part is closed into one skin,
simplified by itself, and the detailed bird's look is baked onto one small texture. Names and pivots stay.
"""
import sys
from pathlib import Path

import bpy                    # first: bmesh and mathutils only exist once bpy is loaded
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from build import MOVING, detach, finish, photograph, save, unwrap

SOURCE, OUT = (Path(a).resolve() for a in sys.argv[1:3])
NAME, SIZE = OUT.name, 256
FINE = float(sys.argv[3]) if len(sys.argv) > 3 else None    # optional: step of the skin in bird lengths; smaller saves a thin tail
KEEP = {"": 160, "Sitting": 200}                           # triangles for these parts; each wing gets 70
STATIONS = (0, .10, .24, .38, .52, .65, .77, .87, .95)     # cuts along the wing, from its root
FINGERED = (0, .15, .40, .66, .88, .985)                   # the same for a wing with loose feathers at its end


def light_wing(data):
    """The wing as one closed skin; feathers that stand apart at its end get one each."""
    work = bmesh.new()
    work.from_mesh(data)
    bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-6)
    far, left, fingers, arm = max(abs(v.co.x) for v in work.verts), set(work.verts), [], []
    while left:
        shell, todo = set(), [left.pop()]
        while todo:
            v = todo.pop()
            shell.add(v)
            near = [e.other_vert(v) for e in v.link_edges]
            todo += [w for w in near if w in left]
            left.difference_update(near)
        (fingers if min(abs(v.co.x) for v in shell) > .6 * far else arm).append(shell)
    if not fingers:
        return light_skin(data, STATIONS)
    whole = bpy.data.meshes.new("Wing")
    joined_up = bmesh.new()
    for shells, cuts in [(arm, FINGERED)] + [([f], (0, .74)) for f in fingers]:
        piece, mesh = bmesh.new(), bpy.data.meshes.new("Piece")
        new = {v: piece.verts.new(v.co) for shell in shells for v in shell}
        for f in work.faces:
            if f.verts[0] in new:
                piece.faces.new([new[v] for v in f.verts])
        piece.to_mesh(mesh)
        joined_up.from_mesh(light_skin(mesh, cuts))
    joined_up.to_mesh(whole)
    return whole


def light_skin(data, stations):
    """Closed wing with four corners per cut and a pointed tip, measured on the detailed one, so it cannot have holes."""
    tree = BVHTree.FromPolygons([v.co for v in data.vertices], [tuple(p.vertices) for p in data.polygons])
    xs = [v.co.x for v in data.vertices]
    side = 1 if sum(xs) > 0 else -1
    root, tip = min(abs(x) for x in xs), max(abs(x) for x in xs)
    back, front = min(v.co.y for v in data.vertices), max(v.co.y for v in data.vertices)

    def faces_at(x, y):
        hits = [tree.ray_cast(Vector((x, y, z)), Vector((0, 0, -z)), 2)[0] for z in (1, -1)]
        return None if None in hits else (hits[0].z, hits[1].z)

    points, faces = [], []
    for t in stations:
        edges = []
        for near in (-.02, -.01, 0, .01, .02):              # average over a feather's width
            x = side * (root + (tip - root) * min(max(t + near, .012), .985))
            solid = [y for y in np.linspace(back, front, 240) if faces_at(x, y)]
            edges.append((solid[0], solid[-1]))
        lead, trail = np.mean(edges, 0)
        x = side * (root + (tip - root) * max(t, .012))
        thick = lead + (trail - lead) * .32
        inside = [y for y in np.linspace(back, front, 240) if faces_at(x, y)]      # near the end the average may miss the skin
        top, bottom = faces_at(x, min(inside, key=lambda y: abs(y - thick)))
        for y in (lead, trail):
            points.append((x, y, float(np.mean(faces_at(x, y + (thick - y) * .06) or (top, bottom)))))
        points.insert(-1, (x, thick, top))
        points.append((x, thick, bottom))
    end = max((v.co for v in data.vertices), key=lambda c: abs(c.x))
    points.append(tuple(end))
    for k in range(len(stations) - 1):
        for c in range(4):
            a, b = k * 4 + c, k * 4 + (c + 1) % 4
            faces.append((a, b, b + 4, a + 4))
    last = len(points) - 5
    faces += [(0, 1, 2, 3)] + [(last + c, last + (c + 1) % 4, last + 4) for c in range(4)]
    mesh = bpy.data.meshes.new("Wing")
    mesh.from_pydata(points, [], faces)
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(work, faces=work.faces)
    bmesh.ops.triangulate(work, faces=work.faces)
    work.to_mesh(mesh)
    shade_apart(mesh)
    return mesh


def drop_crumbs(mesh):
    """A thin tail can break up at its end; loose bits under 2 % of the skin go."""
    work = bmesh.new()
    work.from_mesh(mesh)
    whole, left, crumbs = sum(f.calc_area() for f in work.faces), set(work.faces), []
    while left:
        shell, todo = set(), [left.pop()]
        while todo:
            f = todo.pop()
            shell.add(f)
            near = {g for v in f.verts for g in v.link_faces} & left
            todo += near
            left -= near
        if sum(f.calc_area() for f in shell) < .02 * whole:
            crumbs += shell
    bmesh.ops.delete(work, geom=crumbs, context="FACES")
    work.to_mesh(mesh)


def shade_apart(mesh):
    """Top and bottom of thin edges are shaded apart, or rays there slant and read the wrong side."""
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.split_edges(work, edges=[e for e in work.edges if e.calc_face_angle(0) > 1.2])
    work.to_mesh(mesh)



bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
scene = bpy.context.scene
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
root = next(o for o in meshes if o.parent not in meshes)
long = max(root.dimensions)                                # the bird's length in metres
aside = {"Sitting": Vector((0, 0, -1.2 * long)), "LeftWing": Vector((long, 0, 0)), "RightWing": Vector((-long, 0, 0))}      # parts stand apart while their look is read
places = {o: o.matrix_world.copy() for o in meshes}
pivots, lows = {}, []
if not any(o.name == "Sitting" for o in meshes):
    KEEP[""] = 210                                          # no second bird to pay for
for o in meshes:
    part = "" if o == root else o.name
    place = places[o]
    if part:
        place = Matrix.Translation(aside[part]) @ place
        pivots[part] = place.translation.copy()
    o.parent = None
    o.matrix_world.identity()
    o.data.transform(place)
    if "Wing" in part:
        o.data.transform(Matrix.Translation(-aside[part]))
        mesh = light_wing(o.data)
        for data in (mesh, o.data):
            data.transform(Matrix.Translation(aside[part]))
        mesh.attributes.new(MOVING + part, "BOOLEAN", "FACE").data.foreach_set("value", [True] * len(mesh.polygons))
        lows.append(bpy.data.objects.new(part, mesh))
        continue
    low = bpy.data.objects.new("Low", o.data.copy())
    scene.collection.objects.link(low)
    skin = low.modifiers.new("Skin", "REMESH")             # one closed skin instead of many pieces
    skin.mode, skin.voxel_size = "VOXEL", long * (FINE or (.004 if any(q.name == "Sitting" for q in places) else .0022))    # fine enough for a thin tail
    less = low.modifiers.new("Less", "DECIMATE")
    bpy.context.view_layer.update()
    less.show_viewport = False
    full = len(low.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) * 2
    less.show_viewport, less.ratio = True, KEEP[part] / full
    mesh = bpy.data.meshes.new_from_object(low.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(low)
    drop_crumbs(mesh)
    shade_apart(mesh)
    mesh.materials.clear()
    if part:
        mesh.attributes.new(MOVING + part, "BOOLEAN", "FACE").data.foreach_set("value", [True] * len(mesh.polygons))
    lows.append(bpy.data.objects.new(part or NAME, mesh))


def joined(objects):
    """Join objects into the first one and leave only that one selected."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    return objects[0]


high = joined(meshes)
for o in lows:
    scene.collection.objects.link(o)
bird = joined(lows)
bird.name, mesh = NAME, bird.data
for p in mesh.polygons:
    p.use_smooth = True
tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
assert tris <= 510, tris
used = unwrap(bird, SIZE)

# Read the detailed bird's pictures along rays from the light bird's surface.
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
mesh.materials.clear()
mesh.materials.append(blank)
target = blank.node_tree.nodes.new("ShaderNodeTexImage")
blank.node_tree.nodes.active = target
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 16
high.select_set(True)
maps = {}
for name, source, alpha in (("Hit", None, False), ("Colour", "Colour", False), ("Mask", "Mask", False), ("Smooth", "Mask", True), ("Normal", "Normal", False)):
    if source:
        image = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{source}.png"), check_existing=False)
        image.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
        image.alpha_mode = "CHANNEL_PACKED"
        picture.image = image
    if name == "Normal":
        tree.links.new(picture.outputs["Color"], bend.inputs["Color"])
        tree.links.new(bend.outputs[0], shader.inputs["Normal"])
        tree.links.new(shader.outputs[0], output.inputs["Surface"])
    else:
        if source:
            tree.links.new(picture.outputs["Alpha" if alpha else "Color"], glow.inputs["Color"])
        tree.links.new(glow.outputs[0], output.inputs["Surface"])
    baked = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    baked.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
    target.image = baked
    bpy.ops.object.bake(type="NORMAL" if name == "Normal" else "EMIT", use_selected_to_active=True,
                        cage_extrusion=long * .03, max_ray_distance=long * .08, margin=0)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    baked.pixels.foreach_get(pixels)
    maps[name] = pixels.reshape(SIZE, SIZE, 4)
hit = (maps.pop("Hit")[..., 0] > .99) & (maps["Colour"][..., :3].sum(2) > .15)      # white glow: a ray found the bird; black: the picture's empty part
hit &= maps["Normal"][..., 2] > .6                         # a lower blue: the ray came through from behind
print("Far: rays that found the bird", round(hit.mean() / used, 2))
for _ in range(SIZE):                                      # fill the rest from beside
    count = sum(np.roll(hit, st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
    fill = ~hit & (count > 0)
    if not fill.any():
        break
    for a in maps.values():
        a[fill] = (sum(np.roll(a * hit[..., None], st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[fill] / count[fill][:, None])
    hit |= fill
mask = np.dstack([maps["Mask"][..., 0], maps["Mask"][..., 1], np.zeros((SIZE, SIZE), np.float32), maps["Smooth"][..., 0]])
bpy.data.objects.remove(high)
OUT.mkdir(parents=True, exist_ok=True)
finish(bird, save(maps["Colour"], OUT / f"{NAME}-Colour.png", False), save(maps["Normal"], OUT / f"{NAME}-Normal.png", True),
       save(mask, OUT / f"{NAME}-Mask.png", True))
detach(bird, pivots)
for o in bird.children:
    o.location -= aside[o.name]                            # back to where they belong
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{NAME}.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
print("Far:", tris, "triangles", {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in [bird, *bird.children]},
      "texture", round(used, 2))
for o in bird.children:
    if o.name == "Sitting":
        o.location += aside["Sitting"]
photograph(Vector((-long, -long / 2, -1.3 * long)), Vector((long, long / 2, .3 * long)), OUT)
