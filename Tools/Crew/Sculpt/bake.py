"""Turn a sculpted fisherman into a game model: fewer triangles, detail baked into textures.
python bake.py hero|bean|nug OUT-FOLDER [size]"""
import sys, os, math
import numpy as np
STYLE, OUT, SIZE = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2048
NAME = {"bean": "Beanpole", "nug": "Nugget"}.get(STYLE, "Fisherman")
os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py")).read().rsplit("\nmain()", 1)[0]
exec(compile(src, "scene", "exec"))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
high = [o for o in figure(STYLE, 0).children]
# Triangle budget per part. Parts not named get 500.
BUDGET = dict(skin=4600, beard=7000, tache=1600, brows=700, nose=600, eye1=420, eye2=420, mouthin=200, teeth=500, gold=120, tongue=250, bib=3800, hem=1000, patches=300, sweater=1300, collar=500,
              sweaterL=1700, sweaterR=1700, cuffL=500, cuffR=500, gloveL=2400, gloveR=1900, boots=2000, bootband=900, soles=1300, hat=3600, hatband=500, straps=700, beanie=1300, beaniecuff=700, pom=800, scarf=1300, scarftail=1300, neck=400, vest=3200, vestband0=500, vestband1=500, buckle0=200, buckle1=200, flippers=2200, ribs=900, ankle=300, cap=800, goggles=1500, gogglestrap=400, fish=1500, fins=500, fisheye=260, pocket=300, flap=300, buttons=600)
sets = {"Head": [], "Body": []}
for o in high:
    part = o.name.split(" ", 1)[1]
    if "~" in part: continue                                 # thread: baked onto its garment, never triangles
    for m in o.data.materials:                               # shade each part by itself, not by its low copy
        for n in m.node_tree.nodes:
            if n.type == "AMBIENT_OCCLUSION": n.only_local = True
    low = o.copy(); low.data = o.data.copy(); low.name = "low " + part; low.parent = None; bpy.context.collection.objects.link(low); low.data.materials.clear()
    v = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); v = v - v.mean(0)
    o.data.calc_loop_triangles(); t = np.empty(len(o.data.loop_triangles) * 3, int); o.data.loop_triangles.foreach_get("vertices", t); t = t.reshape(-1, 3)
    assert np.einsum("ij,ij->", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])) > 0, part + " is inside out"
    mod = low.modifiers.new("d", "DECIMATE"); mod.ratio = min(1, BUDGET.get(part, 500) / len(o.data.loop_triangles)); mod.use_collapse_triangulate = True
    bpy.ops.object.select_all(action="DESELECT"); low.select_set(True); bpy.context.view_layer.objects.active = low; bpy.ops.object.modifier_apply(modifier="d")
    low.data.polygons.foreach_set("use_smooth", [True] * len(low.data.polygons))
    sets["Head" if part in HEAD else "Body"].append((o, low))
sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.use_denoising = False
b = sc.render.bake; b.use_selected_to_active = True; b.cage_extrusion = .012; b.max_ray_distance = .03; b.margin = 12; b.use_clear = False


def expose(mat, name):
    """Make the material glow with one of its own inputs, so that input can be baked. None puts it back."""
    t = mat.node_tree; p = t.nodes["Principled BSDF"]; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    if name is None: t.links.new(p.outputs[0], out.inputs[0]); return
    e = t.nodes.get("Expose") or t.nodes.new("ShaderNodeEmission"); e.name = "Expose"
    s = p.inputs[name]
    for l in list(e.inputs[0].links): t.links.remove(l)
    if s.links: t.links.new(s.links[0].from_socket, e.inputs[0])
    else:
        v = s.default_value; e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    t.links.new(e.outputs[0], out.inputs[0])


for label, pairs in sets.items():
    bpy.ops.object.select_all(action="DESELECT")
    for _, l in pairs: l.select_set(True)
    bpy.context.view_layer.objects.active = pairs[0][1]
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=.005); bpy.ops.object.mode_set(mode="OBJECT")
    mat = bpy.data.materials.new(label); mat.use_nodes = True; node = mat.node_tree.nodes.new("ShaderNodeTexImage"); mat.node_tree.nodes.active = node
    for _, l in pairs: l.data.materials.append(mat)
    img = {}
    for name, socket in (("Colour", "Base Color"), ("Rough", "Roughness"), ("Metal", "Metallic"), ("Normal", None)):
        im = img[name] = bpy.data.images.new(f"{label}-{name}", SIZE, SIZE, alpha=False, float_buffer=False); im.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
        if name == "Normal": im.generated_color = (.5, .5, 1, 1)
        node.image = im
        for h, l in pairs:
            for o in high:
                if o is h or o.name.startswith(h.name + "~"): expose(o.data.materials[0], socket)
            bpy.ops.object.select_all(action="DESELECT"); h.select_set(True); l.select_set(True); bpy.context.view_layer.objects.active = l
            for o in high: o.hide_render = o is not h and not o.name.startswith(h.name + "~")
            for o in high: o.select_set(not o.hide_render)
            bpy.ops.object.bake(type="NORMAL" if socket is None else "EMIT")
        print(label, name, flush=True)
    px = lambda k: np.array(img[k].pixels[:], np.float32).reshape(-1, 4)
    mask = np.ones((SIZE * SIZE, 4), np.float32); mask[:, 0] = px("Metal")[:, 0]; mask[:, 2] = 0; mask[:, 3] = 1 - px("Rough")[:, 0]
    mk = bpy.data.images.new(f"{label}-Mask", SIZE, SIZE, alpha=True); mk.colorspace_settings.name = "Non-Color"; mk.alpha_mode = "CHANNEL_PACKED"; mk.pixels.foreach_set(mask.ravel()); img["Mask"] = mk
    for k in ("Colour", "Normal", "Mask"):
        img[k].filepath_raw = f"{OUT}/{label}-{k}.png"; img[k].file_format = "PNG"; img[k].save()
bpy.ops.object.select_all(action="DESELECT")
lows = [l for p in sets.values() for _, l in p]
for l in lows: l.select_set(True)
bpy.context.view_layer.objects.active = lows[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = NAME
o.data.calc_loop_triangles(); print("triangles", len(o.data.loop_triangles))
bpy.ops.export_scene.fbx(filepath=f"{OUT}/{NAME}.fbx", use_selection=True, object_types={"MESH"}, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/low-{STYLE}.blend")
