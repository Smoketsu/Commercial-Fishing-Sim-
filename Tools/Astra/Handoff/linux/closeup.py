import bpy, sys
from mathutils import Vector
N=sys.argv[1]; d=f"/home/astra/Astra-Models/Assets/Minnow/Art/Astra/{N}/{N}"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=d+".fbx")
o=next(x for x in bpy.context.scene.objects if x.type=="MESH")
bpy.context.view_layer.update()
vs=[o.matrix_world@v.co for v in o.data.vertices]
lo=[min(v[i] for v in vs) for i in range(3)]; hi=[max(v[i] for v in vs) for i in range(3)]
o.data.calc_loop_triangles(); print("BOUNDS",lo,hi,"TRIS",len(o.data.loop_triangles))
m=bpy.data.materials.new("m"); m.use_nodes=True; t=m.node_tree; s=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
def tex(k,data):
    n=t.nodes.new("ShaderNodeTexImage"); n.image=bpy.data.images.load(d+"-"+k+".png"); n.image.alpha_mode="CHANNEL_PACKED"
    if data: n.image.colorspace_settings.name="Non-Color"
    return n
c,n,k=tex("Colour",0),tex("Normal",1),tex("Mask",1)
sp=t.nodes.new("ShaderNodeSeparateColor"); f=t.nodes.new("ShaderNodeMath"); f.operation="SUBTRACT"; f.inputs[0].default_value=1; b=t.nodes.new("ShaderNodeNormalMap")
for x,y in ((c.outputs[0],s.inputs["Base Color"]),(k.outputs[0],sp.inputs[0]),(sp.outputs[0],s.inputs["Metallic"]),(k.outputs[1],f.inputs[1]),(f.outputs[0],s.inputs["Roughness"]),(n.outputs[0],b.inputs["Color"]),(b.outputs[0],s.inputs["Normal"])): t.links.new(x,y)
for x in bpy.context.scene.objects:
    if x.type=="MESH": x.data.materials.clear(); x.data.materials.append(m)
sc=bpy.context.scene; sc.render.engine="CYCLES"; sc.cycles.samples=24; sc.cycles.use_denoising=False; sc.view_settings.view_transform="Standard"
sc.render.resolution_x,sc.render.resolution_y=1200,800
w=bpy.data.worlds.new("w"); w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.55,.62,.7,1); w.node_tree.nodes["Background"].inputs[1].default_value=.7; sc.world=w
l=bpy.data.objects.new("s",bpy.data.lights.new("s","SUN")); l.data.energy=3; l.rotation_euler=(.8,.15,-.6); sc.collection.objects.link(l)
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); cam.data.lens=35; cam.data.clip_start=.02; sc.collection.objects.link(cam); sc.camera=cam
for shot in sys.argv[2].split(";"):
    name,eye,at=shot.split(":"); eye=tuple(map(float,eye.split(","))); at=tuple(map(float,at.split(",")))
    cam.location=eye; cam.rotation_euler=(Vector(at)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath=f"/home/astra/crabpot-run/close/{N}/{name}.png"; bpy.ops.render.render(write_still=True)
