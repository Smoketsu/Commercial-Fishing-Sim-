"""Offline port review. From repo root pass hull.json, output prefix, width, port.json."""
from pathlib import Path
loader=Path('Tools/Loft/Preview.py').read_text().split("if 'Landing' in sys.argv:")[0]
exec(compile(loader,'Tools/Loft/Preview.py','exec'))
bank=json.loads(Path('Docs/BellBank/BellBank.json').read_text())
batches=json.loads(Path(sys.argv[sys.argv.index('--')+4]).read_text())
boat_parts=[o for o in scene.objects if o.type=='MESH' and o!=sea]
# Tin Minnow heading west for the close approach study.
def loc(e,n,h):return (n-300,276-e,h-.785)
def put(name,p,size,color,kind='box'):
    if kind=='box':bpy.ops.mesh.primitive_cube_add(size=1,location=loc(*p))
    else:bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.5,depth=1,location=loc(*p))
    o=bpy.context.object;o.name=name;o.scale=size[1],size[0],size[2]
    o.data.materials.append(mat(color))
folder=Path(sys.argv[sys.argv.index('--')+4]).resolve().parent
def finish(ob,paint):
    key='Patina'
    if paint in ('A13B2B','802E24','547267','594539'):key='Boards'
    if paint in ('607E8C','536979','374044'):key='Iron'
    if paint in ('454A49','555953','566238','595E48','C8D3D3','696D44','343B3E','666B51'):key='Basalt'
    if paint in ('777872','48585E','595D59','55636A'):key='Apron'
    if paint in ('FFD588','203846','FC702B','F9CC52'):return
    ob['recipe']=1+['Boards','Iron','Basalt','Apron','Patina'].index(key)
    m=ob.data.materials[0]
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    link=nt.links.new
    def sampler(channel):
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(folder/(key+channel+'.tga')),check_existing=True)
        tex.image.alpha_mode='CHANNEL_PACKED'
        if channel!='Colour':tex.image.colorspace_settings.name='Non-Color'
        return tex.outputs
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1
    tint.inputs[1].default_value=bs.inputs['Base Color'].default_value[:]
    link(sampler('Colour')[0],tint.inputs[2]);link(tint.outputs[0],bs.inputs['Base Color'])
    mask=sampler('Mask');inv=nt.nodes.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1
    link(mask[1],inv.inputs[1]);link(inv.outputs[0],bs.inputs['Roughness'])
    sep=nt.nodes.new('ShaderNodeSeparateColor');link(mask[0],sep.inputs[0]);link(sep.outputs[0],bs.inputs['Metallic'])
    normal=nt.nodes.new('ShaderNodeNormalMap');link(sampler('Normal')[0],normal.inputs[1]);link(normal.outputs[0],bs.inputs['Normal'])
    tile={'Basalt':13,'Boards':4.08,'Iron':4.08,'Apron':8,'Patina':3}[key]
    data=ob.data;uv=data.uv_layers.new(name='Harbor')
    for face in data.polygons:
        z,x,y=map(abs,face.normal)
        for idx in face.loop_indices:
            vx,vy,vz=data.vertices[data.loops[idx].vertex_index].co
            e,n,h=276-vy,300+vx,.785+vz
            if key=='Basalt' and e<3.01:q=((n+.18*e)/173,(h-.3*e)/141)
            elif y>=max(x,z):q=(e/tile,n/tile)
            else:q=((n if x>z else e)/tile,(h-.65)/tile)
            uv.data[idx].uv=q
for paint,points in batches.items():
    ob=mesh('Bell Quay '+paint,[loc(*v) for v in points],[(i,i+2,i+1) for i in range(0,len(points),3)])
    m=mat(paint).copy()
    bs=m.node_tree.nodes.get('Principled BSDF')
    if paint=='FFD588':
        bs.inputs['Emission Color'].default_value=(1,.43,.09,1)
        bs.inputs['Emission Strength'].default_value=16
    ob.data.materials.append(m);finish(ob,paint)
for i,ring in enumerate(bank['land']):
    if i in (1,2):continue
    height=2.6 if i==0 else .65
    k=len(ring)
    cap=ring[:]
    if i==0:
        for j,(x,z) in enumerate([(-6,0),(-5,-3),(-6,-2),(-4,-3),(-6,-7)],9):
            cap[j]=(cap[j][0]+x,cap[j][1]+z)
    top=mesh('Coast',[loc(*a,height) for a in cap]+[loc(*a,h) for h in (height,-5) for a in ring],
        [tuple(reversed(range(k)))]+([] if i else [(8,k+9,9),(k+13,14,13)])+[(k+j,k+(j+1)%k,(j+1)%k+k*2,j+k*2) for j in range(k) if i or j not in range(9,13)])
    top.data.materials.append(mat('666B51' if i==0 else '777872'))
    top.data.materials.append(mat('464A44' if i==0 else '55636A'))
    top.data.materials[0]=top.data.materials[0].copy()
    finish(top,'666B51' if i==0 else '777872')
    for f in list(top.data.polygons)[1 if i else 3:]:f.material_index=1
# Buyer hardware and ice cart are separate objects in Unity. Stand-ins at authoring coordinates.
put('Buyer',(211,300,.19),(5,34,.96),'48585E')
for i in range(-4,5):put('Rubber',(213.54,300+i*3.65,.28),(.28,.45,1.28),'242628')
for e in (217,233):
    for n in (288,312):
        put('Berth',(e,n,.33),(.77,.77,1.07),'DF432A' if e==217 else '158E6E','post')
        put('Ring',(e,n,.95),(.8,.8,.12),'E7EBDD','post')
        put('Lamp',(e,n,1.38),(.4,.4,.48),'FFD588','post')
import struct
from mathutils import Matrix
parts=json.loads((folder/'shift.json').read_text())
track=(folder/'shift.bin').read_bytes()
def rig(frame):
    for i,part in enumerate(parts):
        index=(frame*len(parts)+i)*48
        c,x,y,z=[struct.unpack_from('<fff',track,index+k*12) for k in range(4)]
        def axis(a):return (a[2],-a[0],a[1])
        if part['Round']:
            bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.5,depth=1)
        else:bpy.ops.mesh.primitive_cube_add(size=1)
        o=bpy.context.object;o.name='Shift '+str(i)
        o.data.materials.append(mat(part['Paint']))
        matrix=Matrix([axis(x),axis(z),axis(y)]).transposed().to_4x4()
        matrix.translation=loc(c[0],c[2],c[1])
        o.matrix_world=matrix
if '--viewer' not in sys.argv:rig(112)
# Pack the same static port surfaces for a standalone orbit inspector, excluding the hull.
if '--viewer' in sys.argv:
    import struct
    bpy.context.view_layer.update()
    with open(prefix+'Port.bin','wb') as buf:
        for ob in scene.objects:
            if ob.type!='MESH' or ob in boat_parts or ob==sea:continue
            data=ob.data
            data.calc_loop_triangles()
            pts=[ob.matrix_world@v.co for v in data.vertices]
            for tri in data.loop_triangles:
                rgb=bytes.fromhex(data.materials[tri.material_index].name[:6])
                a,b,c=[pts[i] for i in tri.vertices]
                normal=(b-a).cross(c-a).normalized()
                if ob.name.startswith("Coast") and abs(normal.z)>.95: normal=Vector((0,0,1))
                recipe=ob.get('recipe',0) if not tri.material_index else 0
                for p in (a,b,c):
                    buf.write(struct.pack('<fffbbbB',*p,*(round(q*127) for q in normal),0)+rgb+bytes([recipe or 255]))
        for x,y in [(-2800,-2800),(2800,-2800),(2800,2800),(-2800,-2800),(2800,2800),(-2800,2800)]:
            buf.write(struct.pack('<fffbbbB',x,y,-.785,0,0,127,0)+bytes(4))
    sys.exit(0)
for n in (285,297,300,314):
    bpy.ops.object.light_add(type='POINT',location=loc(191.1 if n<299 else 187.1,n,6.25))
    light=bpy.context.object.data;light.color=(1,.44,.13);light.energy=290;light.shadow_soft_size=.44
for n in (285,315):
    bpy.ops.object.light_add(type='POINT',location=loc(204,n,6.15))
    light=bpy.context.object.data;light.color=(1,.63,.33);light.energy=240;light.shadow_soft_size=.74
scene.render.resolution_y=int(width)*9//16
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=96
scene.cycles.samples=36 if int(width)>850 else 5
scene.cycles.use_denoising=False
scene.cycles.max_bounces=5
sky.sun_rotation=3.55
sky.sun_size=.35
sky.sun_intensity=.32
sky.sun_elevation=.49
scene.view_settings.exposure=-1.54
camera.data.clip_end=3000
scene.world.mist_settings.use_mist=True
scene.world.mist_settings.falloff='LINEAR'
scene.view_layers[0].use_pass_mist=True
scene.use_nodes=True
tree=scene.node_tree;tree.nodes.clear()
layer=tree.nodes.new('CompositorNodeRLayers')
mix=tree.nodes.new('CompositorNodeMixRGB')
mix.inputs[2].default_value=(1.12,1.43,1.58,1)
output=tree.nodes.new('CompositorNodeComposite')
tree.links.new(layer.outputs['Mist'],mix.inputs[0]);tree.links.new(layer.outputs['Image'],mix.inputs[1]);tree.links.new(mix.outputs[0],output.inputs['Image'])
scene.world.mist_settings.start=55
scene.world.mist_settings.depth=2550
marine='--marine' in sys.argv
if marine:
    mix.inputs[2].default_value=(.53,.635,.755,1)
    scene.world.mist_settings.depth=1880
    exec(compile(Path('Tools/BellBank/marine.py').read_text(),'marine.py','exec'))
for name,place,target,lens in [
    ('Arrival',loc(298,291,6.5),loc(200,296,9),32),
    ('Water',loc(248,266,3.2),loc(184,302,12),31),
    ('Helm',(0,2.57,1.63),(0,4.57,1.53),17.54),
    ('Town',loc(310,386,78),loc(165,304,5),34),
    ('Shift',loc(223,293,3.7),loc(195,303,4.7),25),
    ('Crane',loc(210,293,2.8),loc(203,307,3.3),33),
    ('Traffic',loc(256,335,4),loc(214,439,9),42),
    ('Offshore',(0,-117.43,1.63),(0,-115.43,1.53),17.54)]:
    if not marine and name=='Traffic':continue
    if '--quick' in sys.argv and name not in ['Arrival','Offshore','Traffic','Water']:continue
    if marine and name in ('Crane','Shift'):continue
    if name=="Offshore":
        for o in boat_parts:o.location.y-=120
        sea.location.y-=120
    camera.location=place
    camera.rotation_euler=(Vector(target)-Vector(place)).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
    scene.render.filepath=prefix+name+'.jpg'
    bpy.ops.render.render(write_still=True)
    if marine and name=='Offshore':
        scene.world.mist_settings.start=2
        scene.world.mist_settings.depth=225
        scene.render.filepath=prefix+'Fog.jpg'
        bpy.ops.render.render(write_still=True)
