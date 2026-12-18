"""blender -b -P Tools/Loft/Preview.py -- path/to/boat.json output-prefix 1500"""
import bpy, json, sys, math
from mathutils import Vector
from mathutils.noise import noise
source, prefix, width=sys.argv[sys.argv.index('--')+1:]
model=prefix.endswith('.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.sample_clamp_indirect=2
scene.cycles.samples=48 if int(width)>900 else 5
scene.cycles.use_denoising=False
scene.render.resolution_x=int(width)
scene.render.resolution_y=int(int(width)*.625)
scene.render.image_settings.file_format='PNG'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.97
world=scene.world=bpy.data.worlds.new('Morning')
world.use_nodes=True
nodes=world.node_tree.nodes
sky=nodes.new("ShaderNodeTexSky")
sky.sky_type='NISHITA'
sky.sun_elevation=.44
sky.sun_rotation=2.12
sky.air_density=1.35
sky.dust_density=2.4
nodes['Background'].inputs[1].default_value=.34
world.node_tree.links.new(sky.outputs[0],nodes['Background'].inputs[0])
cache={}
def mat(hexcode):
    if hexcode in cache: return cache[hexcode]
    m=cache[hexcode]=bpy.data.materials.new(hexcode)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    metal=hexcode in ('ADBBC0','DBDFDA','819299','526572')
    glass=hexcode=='30617B'
    col=[(v/255)**2.2 for v in bytes.fromhex(hexcode)]+[1.]
    m.diffuse_color=col
    b.inputs['Base Color'].default_value=col
    b.inputs['Roughness'].default_value=.09 if glass else .34 if metal else .48
    b.inputs['Metallic'].default_value=.62 if metal else .08
    if glass:
        transparent=m.node_tree.nodes.new('ShaderNodeBsdfTransparent')
        transparent.inputs[0].default_value=(.91,.96,.99,1.)
        mix=m.node_tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.13
        m.node_tree.links.new(transparent.outputs[0],mix.inputs[1])
        m.node_tree.links.new(b.outputs[0],mix.inputs[2])
        m.node_tree.links.new(mix.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])
        b.inputs['IOR'].default_value=1.46
    if metal:
        tex=m.node_tree.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=78
        tex.inputs['Detail'].default_value=4
        bump=m.node_tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.19
        bump.inputs['Distance'].default_value=.009
        m.node_tree.links.new(tex.outputs[0],bump.inputs['Height'])
        m.node_tree.links.new(bump.outputs[0],b.inputs['Normal'])
    return m

def mesh(name,verts,faces):
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new(name,m)
    scene.collection.objects.link(obj)
    return obj
for name,group in json.load(open(source)).items():
    parts=group['faces']
    verts,faces,indices=[],[],[]
    for i,(paint,vs) in enumerate(parts.items()):
        offset=len(verts)
        verts.extend(vs)
        faces.extend((k,k+2,k+1) for k in range(offset,offset+len(vs),3))
        indices.extend([i]*(len(vs)//3))
    item=mesh(name,verts,faces)
    for paint in parts: item.data.materials.append(mat(paint))
    item.data.polygons.foreach_set('material_index',indices)
    if model:
        import bmesh
        pivot=Vector(group['pivot'])
        bm=bmesh.new()
        bm.from_mesh(item.data)
        for v in bm.verts: v.co-=pivot
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
        bm.to_mesh(item.data)
        bm.free()
        item.location=pivot
if model:
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D': continue
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.region_3d.view_rotation=Vector((-16,-10,-6)).to_track_quat('-Z','Y')
            view.region_3d.view_location=(0,.85,1.85)
            view.region_3d.view_distance=17
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(prefix),compress=True)
    sys.exit(0)

# Preview water is only used in Blender. No modifications to the boat mesh.
n=351
def point(i):
    d=(i-n//2)/(n//2)
    return d*12+d**9*330
verts=[]
for j in range(n):
    y=point(j)
    for i in range(n):
        x=point(i)
        h=.092*noise(Vector((x*.5,y*.78,0)))+.041*noise(Vector((x*1.15,y*2,1)))+.015*noise(Vector((x*3,y*5,6)))
        verts.append((x,y,h-.785))
sea=mesh('Preview sea',verts,[(j*n+i,j*n+i+1,j*n+i+n+1,j*n+i+n) for i in range(n-1) for j in range(n-1)])
for f in sea.data.polygons: f.use_smooth=True
water=mat('104559')
sea.data.materials.append(water)
b=water.node_tree.nodes.get('Principled BSDF')
b.inputs['Roughness'].default_value=.115
b.inputs['IOR'].default_value=1.335
b.inputs['Metallic'].default_value=.26
tex=water.node_tree.nodes.new('ShaderNodeTexNoise')
tex.inputs['Scale'].default_value=4
coords=water.node_tree.nodes.new('ShaderNodeTexCoord')
water.node_tree.links.new(coords.outputs['Object'],tex.inputs[0])
bump=water.node_tree.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value=.25
bump.inputs['Distance'].default_value=.043
water.node_tree.links.new(tex.outputs[0],bump.inputs['Height'])
water.node_tree.links.new(bump.outputs[0],b.inputs['Normal'])
bpy.ops.object.light_add(type='AREA',location=(0,2.68,2.29))
bpy.context.object.data.energy=21
bpy.context.object.data.size=1
bpy.context.object.data.color=(1,.84,.67)
bpy.ops.object.camera_add()
camera=scene.camera=bpy.context.object
camera.data.clip_end=600
camera.data.clip_start=.03
for label,place,target,lens in [
        ('Bow',(17.6,13.4,7.55),(0,.79,1.96),49),
        ('Stern',(-8,-13.4,10.65),(0,-.45,1.09),35),
        ('Bridge',(0,2.57,1.63),(0,4,1.06),14)]:
    sky.sun_rotation=3.95 if label=='Stern' else 2.12
    camera.location=place
    camera.rotation_euler=(Vector(target)-Vector(place)).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
    scene.render.filepath=prefix+label+'.png'
    bpy.ops.render.render(write_still=True)
