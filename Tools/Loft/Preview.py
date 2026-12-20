"""blender -b -P Tools/Loft/Preview.py -- path/to/boat.json output-prefix 1500 [Chest Open Bow Stern Bridge Chart Deck Kit Fender Scuppers Cleat Quarter Coast]"""
import bpy, json, sys, math, os
from mathutils import Vector
from mathutils.noise import noise
source, prefix, width=sys.argv[sys.argv.index('--')+1:][:3]
model=prefix.endswith('.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.sample_clamp_indirect=2
scene.cycles.samples=52 if int(width)>1000 else 9
scene.cycles.max_bounces=5
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=3
scene.cycles.adaptive_threshold=.024
scene.cycles.use_denoising=False
scene.render.resolution_x=int(width)
scene.render.resolution_y=int(int(width)*.625)
scene.render.image_settings.file_format='PNG'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-1.16
world=scene.world=bpy.data.worlds.new('Morning')
world.use_nodes=True
nodes=world.node_tree.nodes
sky=nodes.new("ShaderNodeTexSky")
sky.sky_type='NISHITA'
sky.sun_elevation=.36
sky.sun_rotation=2.12
sky.air_density=1.35
sky.dust_density=1.45
nodes['Background'].inputs[1].default_value=.34
world.node_tree.links.new(sky.outputs[0],nodes['Background'].inputs[0])
cache={}
def mat(hexcode,texture=''):
    if hexcode=='Helm':
        m=bpy.data.materials.new('Marine display')
        m.use_nodes=True
        nt=m.node_tree
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(os.path.abspath(source+'-Helm.tga'))
        glow=nt.nodes.new('ShaderNodeEmission')
        glow.inputs[1].default_value=3.6
        nt.links.new(tex.outputs[0],glow.inputs[0])
        nt.links.new(glow.outputs[0],nt.nodes['Material Output'].inputs[0])
        return m
    if texture and texture!='Hardware': hexcode=texture
    if hexcode in cache: return cache[hexcode]
    m=cache[hexcode]=bpy.data.materials.new(hexcode)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    metal=hexcode in ('ADBBC0','DBDFDA','819299','526572')
    glass=hexcode=='30617B'
    col=[(v/255)**2.2 for v in bytes.fromhex(hexcode)]+[1.] if len(hexcode)==6 and all(c in "0123456789abcdefABCDEF" for c in hexcode) else [1.]*4
    m.diffuse_color=col
    b.inputs['Base Color'].default_value=col
    b.inputs['Roughness'].default_value=.09 if glass else .34 if metal else .48
    b.inputs['Metallic'].default_value=.62 if metal else .08
    if glass:
        transparent=m.node_tree.nodes.new('ShaderNodeBsdfTransparent')
        # Cycles sees both pane surfaces. Share the HDRP tint and opacity across them.
        transparent.inputs[0].default_value=(.954,.98,.995,1.)
        mix=m.node_tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=1-math.sqrt(1-.23)
        m.node_tree.links.new(transparent.outputs[0],mix.inputs[1])
        m.node_tree.links.new(b.outputs[0],mix.inputs[2])
        m.node_tree.links.new(mix.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])
        b.inputs['IOR'].default_value=1.46
    if texture in ('Marks','Livery'):
        tex=m.node_tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-420,300)
        atlas=os.path.join(os.path.dirname(__file__),'../../Assets/Minnow/Art/'+texture+'.png')
        tex.image=bpy.data.images.load(os.path.abspath(atlas),check_existing=True)
        m.node_tree.links.new(tex.outputs[0],b.inputs['Base Color'])
        b.inputs['Roughness'].default_value=.72
        b.inputs['Metallic'].default_value=0
        return m
    if texture:
        def node(kind,x,y):
            result=m.node_tree.nodes.new(kind)
            result.location=(x,y)
            return result
        link=m.node_tree.links.new
        def bitmap(channel,y):
            tex=node('ShaderNodeTexImage',-1200,y)
            image=bpy.data.images.load(os.path.abspath(source+'-'+texture+'-'+channel+'.tga'),check_existing=True)
            image.alpha_mode='CHANNEL_PACKED'
            if channel!='Colour': image.colorspace_settings.name='Non-Color'
            tex.image=image
            return tex
        albedo=bitmap('Colour',530)
        mix=node('ShaderNodeMixRGB',-475,510)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        mix.inputs[1].default_value=col
        link(albedo.outputs[0],mix.inputs[2])
        link(mix.outputs[0],b.inputs['Base Color'])
        mask=bitmap('Mask',180)
        sep=node('ShaderNodeSeparateColor',-850,170)
        link(mask.outputs[0],sep.inputs[0])
        scale=node('ShaderNodeMath',-450,200)
        scale.operation='MULTIPLY'
        scale.inputs[1].default_value=.095 if texture=='Hardware' and not metal else 1
        link(sep.outputs[0],scale.inputs[0])
        link(scale.outputs[0],b.inputs['Metallic'])
        inv=node('ShaderNodeMath',-460,-40)
        inv.operation='SUBTRACT'
        inv.inputs[0].default_value=1
        link(mask.outputs[1],inv.inputs[1])
        link(inv.outputs[0],b.inputs['Roughness'])
        normal=node('ShaderNodeNormalMap',-490,-330)
        link(bitmap('Normal',-195).outputs[0],normal.inputs['Color'])
        link(normal.outputs[0],b.inputs['Normal'])
        m.node_tree.nodes.active=albedo
    return m

def mesh(name,verts,faces):
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new(name,m)
    scene.collection.objects.link(obj)
    return obj
for name,group in json.load(open(source)).items():
    parts=group['faces']
    verts,faces,indices,uvs,normals=[],[],[],[],[]
    for i,(paint,vs) in enumerate(parts.items()):
        offset=len(verts)
        verts.extend(vs)
        uvs.extend(group['uv'][paint])
        normals.extend(group['normals'][paint])
        faces.extend((k,k+2,k+1) for k in range(offset,offset+len(vs),3))
        indices.extend([i]*(len(vs)//3))
    if model:
        # Rejoin matching triangle corners while preserving UV islands and sharp normals.
        unique={}
        remap=[]
        coords,texcoords,smooth=[],[],[]
        for pos,uv,n in zip(verts,uvs,normals):
            key=tuple(pos+uv+n)
            if key not in unique:
                unique[key]=len(coords)
                coords.append(pos)
                texcoords.append(uv)
                smooth.append(n)
            remap.append(unique[key])
        faces=[tuple(remap[j] for j in face) for face in faces]
        verts,uvs,normals=coords,texcoords,smooth
    item=mesh(name,verts,faces)
    layer=item.data.uv_layers.new(name='Wear')
    for loop in item.data.loops:
        layer.data[loop.index].uv=uvs[loop.vertex_index]
    for f in item.data.polygons: f.use_smooth=True
    item.data.normals_split_custom_set_from_vertices(normals)
    for paint in parts: item.data.materials.append(mat(paint,group['maps'][paint]))
    item.data.polygons.foreach_set('material_index',indices)
    if model:
        pivot=Vector(group['pivot'])
        for v in item.data.vertices: v.co-=pivot
        item.location=pivot
if model:
    bpy.ops.file.pack_all()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D': continue
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.shading.type='MATERIAL'
            view.region_3d.view_rotation=Vector((-16,-10,-6)).to_track_quat('-Z','Y')
            view.region_3d.view_location=(0,.85,1.85)
            view.region_3d.view_distance=17
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(prefix),compress=True)
    sys.exit(0)

# Preview water is only used in Blender. No modifications to the boat mesh.
n=491
def point(i):
    d=(i-n//2)/(n//2)
    return d*11+d**8*d*430
verts=[]
for j in range(n):
    y=point(j)
    for i in range(n):
        x=point(i)
        h=.119*noise(Vector((x*.5,y*.78,0)))+.054*noise(Vector((x*1.15,y*2,1)))+.015*noise(Vector((x*3,y*5,6)))
        verts.append((x,y,h-.785))
sea=mesh('Preview sea',verts,[(j*n+i,j*n+i+1,j*n+i+n+1,j*n+i+n) for i in range(n-1) for j in range(n-1)])
for f in sea.data.polygons: f.use_smooth=True
water=mat('123943')
sea.data.materials.append(water)
b=water.node_tree.nodes.get('Principled BSDF')
b.inputs['Roughness'].default_value=.16
b.inputs['IOR'].default_value=1.335
b.inputs['Metallic'].default_value=.17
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
bpy.context.object.data.energy=52
bpy.context.object.data.size=1
bpy.context.object.data.color=(1,.84,.67)
# A distant, procedural backdrop for the optional low-angle view. No scenery is exported.
def coast():
    import random
    rng=random.Random(41)
    forward=Vector((-18.6,-9.8,0)).normalized()
    right=Vector((forward.y,-forward.x,0))
    def loc(x,y,z): return right*x+forward*y+Vector((0,0,z))
    for layer,(distance,colour,haze) in enumerate([(172,'213645',.61),(99,'152D2B',.25),(60,'142425',.12)]):
        verts,faces=[],[]
        trees,needles=[],[]
        width=470
        for i in range(width):
            q=i/width-.5
            x=q*distance*1.02
            for j in range(36):
                t=j/35
                depth=distance+t*distance*.29
                r=noise(Vector((x*.049,depth*.05,2.39)))
                steep=noise(Vector((x*.26,depth*.26,12)))
                base=(.12,.069,.038)[layer]+.086*math.sin(9*q+layer*2)+.045*math.cos(q*22+layer*3.8)
                height=(base+.076*r+.042*steep+.012*noise(Vector((x*1.27,depth,8))))*distance*math.sin(t*math.pi)*.62-1.15
                if layer==2: height-=2.55
                if layer==1: height-=1.3
                pt=loc(x,depth,height)
                verts.append(pt)
                if i*j:
                    k=len(verts)-1
                    faces.append((k-37,k-36,k,k-1))
                if layer and height>-.24 and rng.random()<.21:
                    h=rng.uniform(.28,1.32)
                    start=len(trees)
                    for a in range(6):
                        trees.append(pt+loc(.165*h*math.cos(a*1.0472),.165*h*math.sin(a*1.0472),-.36))
                    trees.append(pt+Vector((0,0,h)))
                    for a in range(6):
                        needles.append((start+a,start+(a+1)%6,start+6))
        for name,v,f,tint in [('Headland',verts,faces,colour),('Spruce',trees,needles,'10201D')]:
            if not f: continue
            ob=mesh(name,v,f)
            m=mat(tint).copy()
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Emission Color'].default_value=(.64,.83,1,1)
            bs.inputs['Emission Strength'].default_value=haze
            bs.inputs['Roughness'].default_value=.91
            ob.data.materials.append(m)

bpy.ops.object.camera_add()
camera=scene.camera=bpy.context.object
camera.data.clip_end=600
camera.data.clip_start=.03
if 'Landing' in sys.argv:
    from pathlib import Path
    import runpy
    replay=runpy.run_path(str(Path(__file__).with_name('Landing.py')))
    replay['render'](scene,sky,camera,prefix,*sys.argv[sys.argv.index('Landing')+1:])
    sys.exit(0)
for label,place,target,lens in [
        ('Name',(5.86,5.36,.68),(2.3,3.76,.25),38),
        ('Board',(.53,-2.59,2.91),(0,.86,2.32),57),
        ('Lid',(-.50,-.72,1.46),(-1.63,-.35,.61),40),
        ('Driver',(0,2.57,1.63),(0,4,1.63),12.5),
        ('Orbit',(0,-12.82,7.97),(0,.7,1.95),12.5),
        ('Panel',(-.30,2.81,1.51),(.015,3.35,1.22),22),
        ('Bow',(17.6,13.4,7.55),(0,.79,1.96),49),
        ('Stern',(-8,-13.4,10.65),(0,-.45,1.09),35),
        ('Bridge',(0,2.57,1.63),(0,4,1.06),14),
        ('Chart',(-.48,2.96,1.56),(-.77,3.87,1.15),29),
        ('Deck',(.44,-3.04,1.61),(0,.7,1.15),25),
        ('Chest',(.16,-1.69,1.48),(-1.63,-.35,.40),37),
        ('Open',(.09,-1.26,2.25),(-1.66,-.35,.875),31),
        ('Kit',(-.40,-.78,1.24),(-.99,.76,.66),31),
        ('Fender',(5.66,-.77,.64),(2.36,.39,.098),43),
        ('Scuppers',(1.02,-2.12,1.15),(2.24,-3.28,.24),31),
        ('Cleat',(3.92,4.41,1.65),(2.25,3.04,.58),39),
        ('Quarter',(8.1,1.28,1.52),(2.25,2.75,.36),43),
        ('Coast',(19.7,11.37,2.95),(0,.96,2.05),51)]:
    if len(sys.argv)>sys.argv.index('--')+4 and label not in sys.argv[sys.argv.index('--')+4:]: continue
    sky.sun_rotation=4.17 if label in ('Stern','Deck','Kit') else 1.82
    sky.sun_elevation=.51 if label=='Kit' else .36
    scene.view_settings.exposure=-.83 if label in ('Chart','Bridge') else -1.16
    if label in ('Fender','Scuppers'):
        scene.view_settings.exposure=-1.77 if label=='Fender' else -1.39
        sky.sun_rotation=.85 if label=='Fender' else 4.36
        sky.sun_elevation=.46
    if label in ('Quarter','Cleat'):
        sky.sun_rotation=1.1
        scene.view_settings.exposure=-1.38
    if label=='Coast':
        coast()
        sky.sun_elevation=.263
        sky.sun_rotation=2.25
        sky.dust_density=3.1
        scene.view_settings.exposure=-1.24
    if label in ('Bridge','Chart'):
        sky.sun_rotation=2.12
    if label in ('Chest','Open'):
        sky.sun_rotation=2.1
        sky.sun_elevation=.76
        scene.view_settings.exposure=-1.13
        if label=='Open':
            lid=bpy.data.objects['Ice lid']
            pivot=Vector((-2.045,-.35,.735))
            for v in lid.data.vertices: v.co-=pivot
            lid.location=pivot
            lid.rotation_euler.y=-math.radians(87)
    scene.render.resolution_y=int(width)*9//16 if label in ('Driver','Orbit','Panel') else int(int(width)*.625)
    camera.location=place
    camera.rotation_euler=(Vector(target)-Vector(place)).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
    scene.render.filepath=prefix+label+'.png'
    bpy.ops.render.render(write_still=True)
    if label=='Open':
        lid.rotation_euler.y=0
