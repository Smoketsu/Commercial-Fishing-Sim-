"""Cycles look development. Executed by harbor.py in the loaded scene."""
# The Blender +Y axis is west. Render the sampled boat paths and wing joints.
frame=112
raw=(folder/'air.bin').read_bytes()
def sample(k):
    return struct.unpack_from('<fff',raw,12*(frame*(4+7*48)+k))
for boat in range(2):
    e,h,n=sample(2*boat);de,_,dn=sample(2*boat+1)
    for code,vs in json.loads((folder/'tender.json').read_text()).items():
        obj=mesh('Inshore tender',[loc(e+dn*x+de*z,n-de*x+dn*z,h+y) for x,y,z in vs],
                 [(j,j+2,j+1) for j in range(0,len(vs),3)])
        obj.data.materials.append(mat(code if boat==0 or code!='235979' else 'A13B2B'))
pts=[loc(x,z,y) for x,y,z in (sample(k) for k in range(4,4+7*48))]
birds=mesh('Resident gulls',pts,[(j,j+2,j+1) for j in range(0,len(pts),6)])
birds.data.materials.append(mat('EEEEE9'));birds.data.materials.append(mat('262E36'))
for f in birds.data.polygons:f.material_index=1 if f.index%4==2 else 0

# Three banks of low stratus projected across the west ridge, using InletAir samples.
for index,e in enumerate((-115,-288,-456)):
    ob=mesh('Cloud shelf',[loc(e,z+300,h) for z,h in [(-1100,0),(1100,0),(1100,410),(-1100,410)]],[(0,1,2,3)])
    uv=ob.data.uv_layers.new(name='Height')
    for j,p in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[j].uv=p
    m=bpy.data.materials.new('Shelf');m.use_nodes=True;tree=m.node_tree;ob.data.materials.append(m)
    add=tree.nodes.new;link=tree.links.new
    tex=add('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(folder/('Stratus%d.tga'%index)))
    tex.image.alpha_mode='CHANNEL_PACKED'
    clear=add('ShaderNodeBsdfTransparent');lit=add('ShaderNodeEmission');mix=add('ShaderNodeMixShader')
    lit.inputs[1].default_value=1.5
    link(tex.outputs[0],lit.inputs[0]);link(tex.outputs[1],mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1]);link(lit.outputs[0],mix.inputs[2])
    link(mix.outputs[0],tree.nodes['Material Output'].inputs[0])
    ob.visible_shadow=False;ob.visible_diffuse=False

# Cool skylight, arcing cloud base and amber work lamps. No change to the ship's controls.
tree=world.node_tree;add=tree.nodes.new;link=tree.links.new
coords=add('ShaderNodeTexCoord');scale=add('ShaderNodeVectorMath');scale.operation='MULTIPLY'
scale.inputs[1].default_value=(2.7,2.7,6.2);link(coords.outputs['Normal'],scale.inputs[0])
cloud=add('ShaderNodeTexNoise');cloud.inputs['Scale'].default_value=2.3;cloud.inputs['Detail'].default_value=6
link(scale.outputs[0],cloud.inputs['Vector'])
ramp=add('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position=.29;ramp.color_ramp.elements[0].color=(.092,.125,.18,1)
ramp.color_ramp.elements[1].position=.72;ramp.color_ramp.elements[1].color=(1.1,1.21,1.32,1)
link(cloud.outputs['Fac'],ramp.inputs[0]);bg=tree.nodes['Background'];link(ramp.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=1.04
bpy.ops.object.light_add(type='SUN',location=(0,-15,50))
light=bpy.context.object;light.rotation_euler=Vector((.45,.55,-.76)).to_track_quat('-Z','Y').to_euler()
light.data.energy=.76;light.data.angle=.38;light.data.color=(.76,.86,.99)
sea_bs=water.node_tree.nodes.get('Principled BSDF')
sea_bs.inputs['Base Color'].default_value=(.008,.029,.042,1)
sea_bs.inputs['Roughness'].default_value=.104
sea_bs.inputs['Metallic'].default_value=.32
bump.inputs['Strength'].default_value=.19
for ob in scene.objects:
    if ob.type=='LIGHT' and ob.data.type=='POINT':ob.data.energy*=1.15
for e,n in [(217,288),(217,312),(233,288),(233,312)]:
    bpy.ops.object.light_add(type='POINT',location=loc(e,n,1.68))
    lamp=bpy.context.object.data;lamp.color=(1,.24,.065) if e==217 else (.13,1,.52)
    lamp.energy=56;lamp.shadow_soft_size=.15
scene.view_settings.exposure=-.18
