"""Build every crew part for the game: sculpt, cut down, rig, paint into textures, export.

    python build.py sculpt [name ...]      sculpt everything, or only the parts and bodies named
    python build.py low                    game models, in WORK/game.blend
    python build.py bake SET [SIZE]        textures of one set (python build.py sets lists them)
    python build.py check                  test the gap filling
    python build.py export                 skeletons, FBX files and Wardrobe.json into Assets/Minnow/Art/Crew

Work files go to the folder named by SCULPT, /tmp/crew-sculpt by default. Bakes of different sets can run side by side."""
import json, math, os, pickle, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import bodies, heads, sculpt

WORK = Path(os.environ.get("SCULPT", "/tmp/crew-sculpt")); WORK.mkdir(parents=True, exist_ok=True)
OUT = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Crew"
SKINS = {"Peach": "f6ab82", "Sunburnt": "f08a68", "Olive": "d0986a", "Tan": "b87848", "Brown": "9a5e3c", "Deep brown": "6e4230"}            # skin tones the game multiplies in
DYES = {"White": "f4ecdc", "Grey": "a8a49c", "Blond": "e8b85c", "Ginger": "d86a24", "Brown": "7a4a2a", "Black": "33261f", "Seaweed": "4f8a4a"}         # hair colours
# Triangles for each part of a game model. Parts not named get 500.
BUDGET = dict(face=3200, lidU=260, eye=420, brow=360, nose=700, lips=600, mouthin=160, teeth=460, gold=140, tongue=420, beard=4600, hair=4600, hat=3400, hatband=400, beanie=1500, beaniecuff=700, pom=700, cap=700, strap=300, goggles=1300,
              glass=300, capband=500, crown=1500, peak=500, badge=700, fish=1500, fins=500, fisheye=240, duck=1100, beak=240, duckeye=300, ice=700, neck=300, grips=300, sweater=1500, collar=600, cuff=420, glove=2100, boots=1300,
              bootband=700, soles=560, bib=3600, hem=900, pocket=260, flap=220, patches=320, straps=700, buttons=500, vest=3000, vestband0=460, vestband1=460, buckle0=220, buckle1=220, flippers=2000, ribs=800, ankle=220,
              sleeve=1300, coat=3600, coathem=500, placket=460, coatcollar=700, coatflaps=260, yoke=600, rearpockets=260, johns=1500, shorts=1500, shirt=2800, short=700)
FLESH, HAIR = ("skin", "nose"), ("beard", "brow")
SIZE = dict(Skin=4096, Gear=4096)                            # pixels across the textures of a set. Sets not named get 2048
CLEAN = ("Heads",)                                           # files whose parts gather no dirt towards the deck
# What the six crew places wear before anyone chooses, one item for each slot. _ stands for a space.
LOOKS = ["Fisherman oilskins Peach wonky bulb grin beard fringe White souwester", "Beanpole oilskins Sunburnt worried droop buck walrus fringe Ginger beanie", "Nugget lifevest Brown wide button beam none none Black goggles",
         "Fisherman holiday Olive sleepy spud blep chops shaggy Brown captain", "Beanpole raincoat Deep_brown fierce hook grump handlebar fringe Black mackerel", "Nugget holiday Peach worried bulb whistle goatee shaggy Blond duck"]
first = lambda: next(iter(bodies.OUTFITS))                   # the outfit whose gloves give a body its finger bones
stem = lambda part: part[:-2] if part[-2:] in (".L", ".R") else part


def jobs():
    """Everything to sculpt: ("head", slot, item) or ("body", body, outfit)."""
    return [("head", s, i) for s, items in heads.SLOTS.items() for i in items] + [("head", "state", "ice")] + [("body", b, o) for b in bodies.BODIES for o in (*bodies.OUTFITS, "neck")]


def carve(job):
    kind, a, b = job; out, bones = {}, {}
    if kind == "head": (heads.ice if a == "state" else heads.SLOTS[a][b])(out)
    elif b == "neck": bodies.neck(bodies.BODIES[a], out)
    else: bodies.OUTFITS[b](bodies.BODIES[a], out, bones)
    sculpt.check(out); return job, (out, bones)


def pieces(got):
    """Every part as (file, piece, part, set, dyes, sculpt, parts). The set is the group of textures it is painted in. parts: everything sculpted along with it."""
    for (kind, a, b), (parts, _) in got.items():
        for part, q in parts.items():
            if "~" in part: continue
            if kind == "head":
                make = "Ice" if a == "state" else "Skin" if q[2] in FLESH else "Hair" if q[2] in HAIR else "Gear"; yield "Heads", f"{a}_{b}", part, make, None, q, parts
            elif b == "neck": yield a, "body_neck", part, "Skin", None, q, parts
            elif part.startswith("grips"):
                if b == first(): yield a, "state_grips", part, "Grips", None, q, parts
            elif q[2] in FLESH:                              # bare arms, the same under every outfit
                if b == first(): yield a, "body_arms", part, "Skin", None, q, parts
            else: yield a, "outfit_" + b, part, f"{a}-{b}", bodies.DYES[(a, b)], q, parts


def load(): return pickle.load(open(WORK / "sculpt.pkl", "rb"))
def sets(got): return list(dict.fromkeys(p[3] for p in pieces(got) if p[3] not in ("Ice", "Grips")))
def joints(name, got): return heads.BONES if name == "Heads" else bodies.skeleton(bodies.BODIES[name], got[("body", name, first())][1])


def do_sculpt(only):
    got = load() if only else {}
    with ProcessPoolExecutor(4) as pool:
        for job, made in pool.map(carve, [j for j in jobs() if not only or set(only) & set(j)]): got[job] = made; print(*job, flush=True)
    pickle.dump(got, open(WORK / "sculpt.pkl", "wb"))


def mesh(name, q):
    """Blender object from a sculpted part."""
    import bpy
    v, f, _, extra = q; me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(v).tolist(), [], f if isinstance(f, list) else f.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.attributes.new("place", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(v, np.float32).ravel())
    for k, x in extra.items(): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(x, np.float32))
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def eye_uv(o, grow=None):
    """Lay eyeball o out as two discs, the seen side in one piece. grow: only make the seen disc that many times larger, and the other one smaller."""
    layer = o.data.uv_layers.active.data; look = np.array(o["gaze"]); look /= np.linalg.norm(look); side = np.cross(look, (0, 0, 1)); side /= np.linalg.norm(side); up = np.cross(side, look)
    for back in (0, 1):                                      # back: the half inside the head
        loops = [i for f in o.data.polygons if ((np.array(f.center) - o["mid"]) @ look < 0) == back for i in f.loop_indices]
        if grow:
            uv = np.array([layer[i].uv for i in loops]); mid = uv.mean(0); uv = mid + (uv - mid) * (.4 if back else grow)
        else:
            d = np.array([o.data.vertices[o.data.loops[i].vertex_index].co for i in loops]) - o["mid"]; far = d @ look * (-1 if back else 1); x, z = d @ side, d @ up
            uv = np.stack([x, z], 1) / np.maximum(np.hypot(x, z), 1e-9)[:, None] * np.arctan2(np.hypot(x, z), far)[:, None] * .1 + (5.0 * back, 0)          # distance from the middle is the angle from the gaze
        for i, q in zip(loops, uv): layer[i].uv = q


def do_low():
    """Cut every part down to game size and lay out its textures."""
    import bpy
    got = load(); bpy.ops.wm.read_factory_settings(use_empty=True)
    for file, piece, part, make, _, q, _ in pieces(got):
        o = mesh(f"{file}|{piece}|{part}|{make}", q); n = len(q[1]); m = o.modifiers.new("d", "DECIMATE"); m.ratio = min(1, BUDGET.get(stem(part), 500) / n); m.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="d"); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        if stem(part) == "eye": v, t = np.asarray(q[0]), q[3]["t"]; mid = v.mean(0); o["gaze"] = (v[np.argmin(t)] - mid).tolist(); o["mid"] = mid.tolist()          # where it looks, and its middle
        for a in [a.name for a in o.data.attributes if a.name in ("place", "t", "u", "cx", "cy")]: o.data.attributes.remove(o.data.attributes[a])
    for make in sets(got):
        bpy.ops.object.select_all(action="DESELECT"); them = [o for o in bpy.data.objects if o.name.endswith("|" + make)]
        for o in them: o.select_set(True)
        bpy.context.view_layer.objects.active = them[0]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=.0025 if make in ("Skin", "Gear") else .004); bpy.ops.object.mode_set(mode="OBJECT")
        if make == "Gear":                                   # no seam may cross a pupil
            for o in them:
                if "gaze" in o: eye_uv(o)
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
            for o in them:
                if "gaze" in o: eye_uv(o, 2.4)
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.pack_islands(margin=.0012, shape_method="AABB"); bpy.ops.object.mode_set(mode="OBJECT")
        print(make, len(them), sum(len(o.data.polygons) for o in them), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "game.blend"))


def do_bake(make, size):
    """Paint the sculpt's colour and detail onto the game models of one set."""
    import bpy
    from PIL import Image, ImageDraw
    from scipy.ndimage import binary_dilation
    from paint import surface
    got = load(); bpy.ops.wm.open_mainfile(filepath=str(WORK / "game.blend"))
    for o in list(bpy.data.objects):
        if not o.name.endswith("|" + make): bpy.data.objects.remove(o)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.use_denoising = False
    b = sc.render.bake; b.use_selected_to_active = True; b.cage_extrusion = .012; b.max_ray_distance = .03; b.margin = 0; b.use_clear = False       # do_bake fills the gaps itself
    mat = bpy.data.materials.new("target"); mat.use_nodes = True; node = mat.node_tree.nodes.new("ShaderNodeTexImage"); mat.node_tree.nodes.active = node
    highs, lows = [], []
    for file, piece, part, m, dyes, q, parts in pieces(got):
        if m != make: continue
        away = (3.0 * len(lows), 0, 0)                       # each part is painted on its own, clear of its neighbours, so one bake does them all
        low = bpy.data.objects[f"{file}|{piece}|{part}|{make}"]; low.data.materials.clear(); low.data.materials.append(mat)
        for k in (part, part + "~thread"):
            if k in parts: o = mesh("high " + k, parts[k]); o.data.materials.append(surface(parts[k][2], stem(k.split("~")[0]), dyes, worn_low=file not in CLEAN)); o.location = away; highs.append(o)
        low.location = away; lows.append(low)
    bpy.ops.object.select_all(action="DESELECT"); img = {}
    for o in lows: o.select_set(True)
    owner = Image.new("I", (size, size)); pen = ImageDraw.Draw(owner)          # which part each pixel belongs to
    for i, o in enumerate(lows, 1):
        uv = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) * (size, -size) + (0, size)
        for f in o.data.polygons: pen.polygon([tuple(uv[k]) for k in f.loop_indices], fill=i)
    ids = np.array(owner)
    low = bpy.context.view_layer.objects.active = lows[0]; bpy.ops.object.join()

    def expose(m, name):
        """Make a material glow with one of its own inputs, so that input can be baked. None puts it back."""
        t = m.node_tree; p = t.nodes["Principled BSDF"]; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        if name is None: t.links.new(p.outputs[0], out.inputs[0]); return
        e = t.nodes.get("Expose") or t.nodes.new("ShaderNodeEmission"); e.name = "Expose"; s = p.inputs[name]
        for l in list(e.inputs[0].links): t.links.remove(l)
        if s.links: t.links.new(s.links[0].from_socket, e.inputs[0])
        else: v = s.default_value; e.inputs[0].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
        t.links.new(e.outputs[0], out.inputs[0])

    for name, socket, n in (("Colour", "Base Color", size), ("Normal", None, size), ("Rough", "Roughness", size // 2), ("Metal", "Metallic", size // 2)):
        im = bpy.data.images.new(name, n, n, alpha=False, float_buffer=False); im.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"; node.image = im; img[name] = im
        if name == "Normal": im.generated_color = (.5, .5, 1, 1)
        for o in highs: o.select_set(True); expose(o.data.materials[0], socket)
        bpy.ops.object.bake(type="NORMAL" if socket is None else "EMIT")
        if name == "Colour":                                 # the shading rays are only needed for colour
            for o in highs:
                p = o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
                for l in list(p.links): o.data.materials[0].node_tree.links.remove(l)
        print(make, name, flush=True)
    px = {k: (np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3] * 255 + .5).astype(np.uint8) for k, im in img.items()}
    y, x = mend(binary_dilation(px["Colour"].max(-1) < 14, iterations=2), ids); OUT.mkdir(parents=True, exist_ok=True)      # never painted: use the nearest good spot
    n = px["Normal"] / 127.5 - 1; n[..., 2] = np.maximum(n[..., 2], .25); px["Normal"] = ((n / np.linalg.norm(n, axis=-1, keepdims=True) + 1) * 127.5 + .5).astype(np.uint8)      # a steep bump may lean over, never face inwards
    for k in ("Colour", "Normal"): Image.fromarray(px[k][y, x]).save(OUT / f"{make}-{k}.jpg", quality=91, subsampling=0)
    r, m = px["Rough"][..., 0], px["Metal"][..., 0]; y, x = mend(r < 5, ids[::2, ::2]); r, m = r[y, x], m[y, x]
    Image.fromarray(np.dstack([m, np.full_like(m, 255), np.zeros_like(m), 255 - r])).save(OUT / f"{make}-Mask.png", optimize=True)      # HDRP: metal, occlusion, unused, smoothness


def mend(bad, ids):
    """Where to copy each pixel from so that no gap shows. bad: pixels the bake missed. ids: which part owns each pixel, 0 for none.
    A gap inside a part is filled from that part alone, so no other colour leaks in. Returns rows and columns."""
    from scipy.ndimage import distance_transform_edt, find_objects
    y, x = distance_transform_edt(bad, return_distances=False, return_indices=True)
    for i, box in enumerate(find_objects(ids), 1):
        if box is None: continue
        mine = ids[box] == i; hole = bad[box] & mine; good = ~bad[box] & mine          # this part's pixels, its gaps and what it can fill them from
        if hole.any() and good.any(): v, u = distance_transform_edt(~good, return_distances=False, return_indices=True); y[box][hole] = v[hole] + box[0].start; x[box][hole] = u[hole] + box[1].start
    return y, x


def rig_up(o, bones):
    """Tie every vertex of game model o to its bones."""
    file, piece, part, _ = o.name.split("|"); v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    w = heads.weights(piece, part, v) if file == "Heads" else bodies.weights(bodies.BODIES[file], bones, piece, part, v)
    total = sum(w.values()); assert np.allclose(total, 1, atol=.02), (piece, part, float(total.min()), float(total.max()))
    order = np.sort(np.stack(list(w.values())), 0)[::-1]; least = order[3] if len(order) > 3 else np.zeros(len(v))      # the game blends four bones at most
    kept = {k: np.where((x >= least) & (x > .01), x, 0) for k, x in w.items()}; total = sum(kept.values()); o.vertex_groups.clear()
    for k, x in kept.items():
        if (x > 0).any():
            assert k in bones, k; g = o.vertex_groups.new(name=k)
            for i in np.nonzero(x > 0)[0]: g.add([int(i)], float(x[i] / total[i]), "REPLACE")


def do_export():
    import bpy
    got = load(); shapes = []; OUT.mkdir(parents=True, exist_ok=True)
    for file in ("Heads", *bodies.BODIES):
        bpy.ops.wm.open_mainfile(filepath=str(WORK / "game.blend"))
        for o in list(bpy.data.objects):
            if not o.name.startswith(file + "|"): bpy.data.objects.remove(o)
        bones = joints(file, got); rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")); bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
        for name, q in bones.items():
            e = rig.data.edit_bones.new(name); a = q[0]; e.head = a.tolist(); e.tail = (q[1] if len(q) == 3 else a + sculpt.A(0, 0, .05)).tolist()
        for name, q in bones.items():
            if q[-1]: rig.data.edit_bones[name].parent = rig.data.edit_bones[q[-1]]
        bpy.ops.object.mode_set(mode="OBJECT"); groups = {}
        for o in [o for o in bpy.data.objects if o.type == "MESH"]: rig_up(o, bones); _, piece, _, make = o.name.split("|"); groups.setdefault(f"{piece}~{make}", []).append(o)
        for name, them in groups.items():                    # one mesh per piece and set of textures
            bpy.ops.object.select_all(action="DESELECT")
            for o in them:
                o.select_set(True); o.data.materials.clear()
                if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
            bpy.context.view_layer.objects.active = them[0]
            if len(them) > 1: bpy.ops.object.join()
            o = bpy.context.view_layer.objects.active; o.name = o.data.name = name; o.parent = rig; o.modifiers.new("Rig", "ARMATURE").object = rig; print(file, name, len(o.data.polygons), flush=True)
        for o in bpy.data.objects: o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=str(OUT / f"{file}.fbx"), use_selection=True, object_types={"MESH", "ARMATURE"}, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, bake_anim=False, mesh_smooth_type="FACE", use_tspace=False)
        if file != "Heads": (x, y, z), (sx, sy, sz) = bodies.BODIES[file].face; shapes.append(dict(Key=file, Face=dict(x=-x, y=z, z=-y), Stretch=dict(x=sx, y=sz, z=sy), Beard=bodies.BODIES[file].swing[0], Mane=bodies.BODIES[file].swing[1]))
    slot = lambda key, title, items: dict(Key=key, Title=title, Items=items)
    none = lambda d: ["none", *d]
    slots = [slot("body", "Body", [s["Key"] for s in shapes]), slot("outfit", "Outfit", list(bodies.OUTFITS)), slot("skin", "Skin", list(SKINS)), slot("eyes", "Eyes", list(heads.EYESETS)), slot("nose", "Nose", list(heads.NOSES)), slot("mouth", "Mouth", list(heads.MOUTHS)),
             slot("beard", "Facial hair", none(heads.BEARDS)), slot("hair", "Hair", none(heads.HAIRS)), slot("dye", "Hair colour", list(DYES)), slot("hat", "Headgear", none(heads.HATS))]
    worn = []                                                # the six crew places before anyone chooses: one index per slot
    for look in LOOKS: w = look.split(); worn.append(dict(Worn=[s["Items"].index(k.replace("_", " ")) for s, k in zip(slots, w)]))
    (OUT / "Wardrobe.json").write_text(json.dumps(dict(Slots=slots, Shapes=shapes, Skins=list(SKINS.values()), Dyes=list(DYES.values()), Looks=worn), indent=1) + "\n")


def main():
    what, *rest = sys.argv[1:]; t = time.time()
    if what == "check":                                      # mend() must fill a gap from its own part, even when another part is nearer
        a, b = np.array([[1, 1, 1, 1, 2, 2]]), np.array([[0, 0, 0, 1, 0, 0]], bool); a[0, 2] = 0; y, x = mend(b | (a == 0), a); assert x[0, 3] == 1 and x[0, 4] == 4, x
    elif what == "sculpt": do_sculpt(rest)
    elif what == "low": do_low()
    elif what == "sets": print(*sets(load()))
    elif what == "bake": do_bake(rest[0], int(rest[1]) if len(rest) > 1 else SIZE.get(rest[0], 2048))
    elif what == "export": do_export()
    print(what, round(time.time() - t), "s", file=sys.stderr)          # not on the line that sets prints


if __name__ == "__main__": main()
