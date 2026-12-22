"""Photograph the baked game models on the same deck, drawing only outward faces as the game does.
python low.py OUT <view>-<who> [--w --h --samples]. Reads what bake.py left in WORK/g-<who>."""
import os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py")).read().rsplit("\nmain()", 1)[0]; exec(compile(src, "scene", "exec"))


def figure(st, x):
    """Load character st in place of its sculpt."""
    with bpy.data.libraries.load(f"{WORK}/low-{st}.blend") as (a, b): b.objects = [n for n in a.objects if n in ("Fisherman", "Beanpole", "Nugget")]
    o = b.objects[0]; bpy.context.collection.objects.link(o)
    for m in o.data.materials:
        m.use_backface_culling = True
        t = m.node_tree; t.nodes.clear(); p = t.nodes.new("ShaderNodeBsdfPrincipled"); q = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(p.outputs[0], q.inputs[0])
        def tex(k):
            i = t.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(f"{WORK}/g-{st}/{m.name.split('.')[0]}-{k}.png"); i.image.colorspace_settings.name = "sRGB" if k == "Colour" else "Non-Color"; i.image.alpha_mode = "CHANNEL_PACKED"; return i
        t.links.new(tex("Colour").outputs[0], p.inputs["Base Color"])
        k = tex("Mask"); s = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(k.outputs[0], s.inputs[0]); t.links.new(s.outputs[0], p.inputs["Metallic"])
        v = t.nodes.new("ShaderNodeInvert"); t.links.new(k.outputs[1], v.inputs[1]); t.links.new(v.outputs[0], p.inputs["Roughness"])
        nm = t.nodes.new("ShaderNodeNormalMap"); t.links.new(tex("Normal").outputs[0], nm.inputs["Color"]); t.links.new(nm.outputs[0], p.inputs["Normal"])
    return o


main()
