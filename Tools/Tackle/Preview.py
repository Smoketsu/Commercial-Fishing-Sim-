"""Blender preview of the actual gear bake, driven by sampled RodMotion poses."""
import bpy,json,sys,math,os
from mathutils import Quaternion,Vector
from mathutils.noise import noise
from math import sin,cos,pi
src,prefix,size,samples,*frames=sys.argv[sys.argv.index('--')+1:]
data=json.load(open(src))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=int(samples)
sc.cycles.use_denoising=False
sc.cycles.max_bounces=3
sc.cycles.sample_clamp_indirect=2
sc.render.use_persistent_data=True
sc.render.resolution_x=int(size)
sc.render.resolution_y=int(size)*9//16
sc.render.image_settings.color_mode='RGB'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-1.24
w=sc.world=bpy.data.worlds.new('Inlet')
w.use_nodes=True
sky=w.node_tree.nodes.new('ShaderNodeTexSky')
sky.sky_type='NISHITA'
sky.sun_elevation=.53
sky.sun_rotation=2.21
sky.air_density=1.4
sky.sun_disc=False
bpy.ops.object.light_add(type="SUN",location=(4,-2,6))
sun=bpy.context.object
sun.data.energy=4.6
sun.data.angle=.14
sun.rotation_euler=(.48,-.78,-.16)
w.node_tree.nodes['Background'].inputs[1].default_value=.33
w.node_tree.links.new(sky.outputs[0],w.node_tree.nodes['Background'].inputs[0])
def v(p):return Vector((p[0],p[2],p[1]))
def q(r):return Quaternion((r[3],-r[0],-r[2],-r[1]))
def axis(s,a):return Quaternion(Vector(s),a)
x,y,z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
def mat(key,metal=0,gloss=.4):
    if key in bpy.data.materials:return bpy.data.materials[key]
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=[(c/255)**2.2 for c in bytes.fromhex(key)]+[1]
    b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=1-gloss
    return m
def mesh(name,points,faces):
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(points,[],faces)
    geo.update()
    ob=bpy.data.objects.new(name,geo)
    sc.collection.objects.link(ob)
    ob.rotation_mode='QUATERNION'
    return ob
gear={}
for name,groups in data['parts'].items():
    pts,faces,normals,mi=[],[],[],[]
    for j,g in enumerate(groups):
        n=len(pts)
        pts.extend(map(v,g['points']))
        normals.extend(map(v,g['normals']))
        for k in range(n,len(pts),3):
            faces.append((k,k+2,k+1))
            mi.append(j)
    gear[name]=ob=mesh(name,pts,faces)
    for g in groups:ob.data.materials.append(mat(g['colour'],g['metal'],g['gloss']))
    for p,idx in zip(ob.data.polygons,mi):
        p.material_index=idx
        p.use_smooth=True
    ob.data.normals_split_custom_set_from_vertices(normals)
gear['Other']=gear['Sleeve'].copy()
sc.collection.objects.link(gear['Other'])
bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=.0024,depth=1)
line=bpy.context.object
line.data.materials.append(mat('D5EAAF'))
line.rotation_mode='QUATERNION'
bpy.ops.object.camera_add()
cam=sc.camera=bpy.context.object
cam.data.clip_start=.035
cam.rotation_mode='QUATERNION'
# A lightly corrugated expanse for scale. Unity uses the project's HDRP ocean instead.
points,faces=[],[]
N=164
for i in range(N):
    a=i/(N-1)
    depth=-3+19*a+480*a**11
    for j in range(N):
        b=(j/(N-1)-.5)*2
        px=b*(depth+7)*1.9
        h=.106*noise(Vector((px*.5,depth*.76,3)))+.034*noise(Vector((px*1.6,depth*2.9,3)))
        points.append((px,depth,h-2))
        k=len(points)-1
        if i*j:faces.append((k-N-1,k-N,k,k-1))
sea=mesh('Sea',points,faces)
for p in sea.data.polygons:p.use_smooth=True
water=mat('10475C',.12,.77)
sea.data.materials.append(water)
nodes=water.node_tree.nodes
tex=nodes.new('ShaderNodeTexNoise')
tex.inputs['Scale'].default_value=4
tex.inputs['Detail'].default_value=3
bump=nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value=.54
bump.inputs['Distance'].default_value=.07
link=water.node_tree.links.new
link(nodes.new('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
link(tex.outputs['Fac'],bump.inputs['Height'])
link(bump.outputs[0],nodes['Principled BSDF'].inputs['Normal'])
for layer in range(2):
    pts,faces=[],[]
    for j in range(530):
        u=(j-265)/100
        depth=115-38*layer
        h=depth*(.055+.057*sin(5*u+layer*3)+.024*cos(13*u)+.018*noise(Vector((u*16,layer,3)))+.003*sin(151*u))-layer*3.6
        pts.extend([(u*depth,depth,-7),(u*depth,depth,h)])
        k=j*2
        if k:faces.append((k-2,k,k+1,k-1))
    m=mat(['6F8B98','37525B'][layer])
    mesh('Headland',pts,faces).data.materials.append(m)
def pose(key,pt,r):
    ob=gear[key]
    ob.location=pt
    ob.rotation_quaternion=r
def ramp(t):
    a=min(1,max(0,t))
    return a*a*(3-2*a)
def show(i):
    f=data['frames'][i]
    t=f['t']
    age=f['age']
    sea.location=y*t*.17
    eye=axis(x,-.195+.012*sin(2*t))@axis(y,.014*sin(1.4*t))
    cam.location=Vector((0,0,0))
    cam.rotation_quaternion=eye@axis(x,pi/2)
    cam.data.angle=math.radians(98)
    p=eye@v(f['grip'])
    r=eye@q(f['aim'])
    pose('Seat',p,r)
    pose('Right',p,r)
    pose('Crank',p+r@v(data['axle']),r@q(f['crank']))
    pose('Rotor',p+r@v(data['drum']),r@q(f['rotor']))
    left=p+r@v(f['left'])
    pose('Left',left,r)
    for name,wrist,side in [('Sleeve',p+r@v([.047,-.017,-.043]),1),('Other',left+r@v([-.049,-.012,-.025]),-1)]:
        pose(name,wrist,(eye@v([side*.32,-.405,.015])-wrist).to_track_quat('Y','Z'))
    base=p+r@y*data['fore']
    for j,rot in enumerate(f['joints']):
        r=r@q(rot)
        pose('Blank'+str(j),base,r)
        base+=r@y*data['section']
    tip=eye@v(f['tip'])
    phase=f['phase']
    fight=t>=3.05
    linkup=ramp((t-7.2)/.48)
    point=Vector((0,max(1.5,10-max(0,t-3.05)*2.18),-1.9))
    if fight:
        point+=x*f['Side']+z*(.21*f['Surface']-.06)
        point=point.lerp(eye@v([-.205+.04*f['Whip'],.19,1.04]),linkup)
    elif phase=='Dip':point.z-=.22
    elif phase=='Waiting':
        fly=f['Flight']
        point=(tip-z*.28).lerp(point,fly)+z*(2.1*sin(pi*fly))
    line.hide_render=phase=='Ready'
    line.location=(tip+point)*.5
    line.rotation_quaternion=(point-tip).to_track_quat('Z','Y')
    line.scale.z=(point-tip).length
    gear['Float'].hide_render=fight or line.hide_render
    pose('Float',point,axis(y,.13*sin(9*t)))
    rf=(tip-point).to_track_quat('Y','Z')@axis(y,.82+.52*f['Whip'])
    if linkup>0:
        rf=rf.slerp(eye@axis(x,1.22+.15*f['Surface'])@axis(y,1.07+.49*f['Whip']),linkup)
    pose('Mackerel',point,rf)
    a=point-rf@y*data['tail']
    rf=rf@q(f['rear'])
    pose('Peduncle',a,rf)
    pose('Fork',a-rf@y*(data['fin']-data['tail']),rf@q(f['fin']))
    for part in ['Mackerel','Peduncle','Fork']:gear[part].hide_render=not fight
    splash=(age%.78 if fight else age-.94 if phase=='Waiting' else age if phase=='Dip' else -1)
    for part in ['Foam','Spray']:
        gear[part].hide_render=phase=='Alongside' or not 0<=splash<.63
        pose(part,Vector((point.x,point.y,-1.93)),axis(z,t*.54))
        u=max(0,splash/.63)
        gear[part].scale=(1-ramp((u-.65)/.35))*Vector((.12+u,.12+u,.48 if part=='Foam' else sin(pi*u)))
    if i>=183:
        close=ramp((i-183)/22)
        cam.location=eye@v([-.22*close,-.022*close,.37*close])
        cam.data.angle=math.radians(98-19*close)
    sc.render.filepath=prefix+f'{i:03}.png'
    bpy.ops.render.render(write_still=True)
for i in (map(int,frames) if frames else range(216)):show(i)
