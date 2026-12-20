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
    if key=='Livery':
        tex=m.node_tree.nodes.new('ShaderNodeTexImage')
        atlas=os.path.join(os.path.dirname(__file__),'../../Assets/Minnow/Art/Livery.png')
        tex.image=bpy.data.images.load(os.path.abspath(atlas),check_existing=True)
        m.node_tree.links.new(tex.outputs[0],b.inputs['Base Color'])
    else:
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
scales=[]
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
    if any(g.get('ink') for g in groups):
        coords=[uv for g in groups for uv in (g.get('ink') or [(0,0)]*len(g['points']))]
        layer=ob.data.uv_layers.new()
        for loop in ob.data.loops: layer.data[loop.index].uv=coords[loop.vertex_index]
    for g in groups:
        finish=mat(g['colour'],g['metal'],g['gloss'])
        if name in ('Mackerel','Peduncle','Fork') and data['frames'][0].get('hybrid'):
            finish=finish.copy()
            base=finish.node_tree.nodes['Principled BSDF'].inputs['Base Color']
            scales.append((base,tuple(base.default_value)[:3]))
        ob.data.materials.append(finish)
    for p,idx in zip(ob.data.polygons,mi):
        p.material_index=idx
        p.use_smooth=True
    ob.data.normals_split_custom_set_from_vertices(normals)
for key in ('Gull','WingL','WingR','Jig','Strip','Tray','TrayCap','Flakes'):
    gear[key].hide_render=True
gear['Other']=gear['Sleeve'].copy()
sc.collection.objects.link(gear['Other'])
for name in ["Wash","Wake"]:
    gear[name]=gear["Foam"].copy()
    sc.collection.objects.link(gear[name])
cord=bpy.data.curves.new("Leader","CURVE")
cord.dimensions="3D"
cord.bevel_depth=.00235
cord.resolution_u=2
cord.bevel_resolution=1
curve=cord.splines.new("POLY")
curve.points.add(len(data["frames"][0]["arc"])-1)
line=bpy.data.objects.new("Braid",cord)
leader=mat("D6EDB8",.19,.57).node_tree.nodes["Principled BSDF"]
leader.inputs["Emission Color"].default_value=(.48,.74,.28,1)
leader.inputs["Emission Strength"].default_value=.65
cord.materials.append(mat("D6EDB8",.19,.57))
sc.collection.objects.link(line)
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
        h=.052*noise(Vector((px*.5,depth*.76,3)))+.018*noise(Vector((px*1.6,depth*2.9,3)))
        points.append((px,depth,h-2.43))
        k=len(points)-1
        if i*j:faces.append((k-N-1,k-N,k,k-1))
# A hard turn during a run can reveal the sides of the forward grid.
# Extend the review surface around the sides and behind the angler.
if data['frames'][0].get('hybrid', False):
    edge = (list(range(N)) + list(range(2*N-1,N*N,N))
            + list(range(N*N-2,N*N-N-1,-1)) + list(range(N*N-2*N,0,-N)))
    last=edge
    for distance in (1.3, 2, 4, 10, 40, 160, 400):
        outer=[]
        for k in edge:
            px,py,_=points[k]
            outer.append(len(points))
            points.append((px*distance,py*distance,-2.43))
        # Connect each ring directly to the last.
        for j in range(len(edge)):
            faces.append((last[j-1],outer[j-1],outer[j],last[j]))
        last=outer
sea=mesh('Sea',points,faces)
bpy.ops.mesh.primitive_plane_add(size=1700,location=(0,0,-2.67))
extra=bpy.context.object
for p in sea.data.polygons:p.use_smooth=True
water=mat('10475C',.12,.77)
sea.data.materials.append(water)
extra.data.materials.append(water)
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
if data['frames'][0].get('hybrid',False):
    # Review ocean only. A tinted surface over a deep backing lets the real
    # swimmer mesh show through on approach. Unity retains its HDRP material.
    extra.location.z=-5.5
    extra.data.materials[0]=mat('093340',.05,.25)
    glass=nodes.new('ShaderNodeBsdfTransparent')
    glass.inputs[0].default_value=(.39,.91,.96,1)
    mix=nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.52
    link(nodes['Principled BSDF'].outputs[0],mix.inputs[1])
    link(glass.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nodes['Material Output'].inputs['Surface'])
    sea.visible_shadow=False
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
# The cutaways share the very same positions as the owner camera.
import random
sub=bpy.data.worlds.new('Below the thermocline')
sub.use_nodes=True
nodes=sub.node_tree.nodes
link=sub.node_tree.links.new
bg=nodes['Background']
sep=nodes.new('ShaderNodeSeparateXYZ')
link(nodes.new('ShaderNodeTexCoord').outputs['Normal'],sep.inputs[0])
remap=nodes.new('ShaderNodeMapRange')
remap.inputs['From Min'].default_value=-.75
remap.inputs['From Max'].default_value=.38
link(sep.outputs[2],remap.inputs[0])
grad=nodes.new('ShaderNodeValToRGB')
grad.color_ramp.elements[0].color=(.19,.78,.86,1)
grad.color_ramp.elements[1].color=(.001,.022,.047,1)
grad.color_ramp.elements.new(.63).color=(.007,.139,.205,1)
link(remap.outputs[0],grad.inputs[0])
link(grad.outputs[0],bg.inputs[0])
bg.inputs[1].default_value=1.65
ceiling=mat('126887',.23,.68)
bs=ceiling.node_tree.nodes['Principled BSDF']
bs.inputs['Emission Color'].default_value=(.04,.35,.50,1)
nt=ceiling.node_tree.nodes
tex=nt.new('ShaderNodeTexNoise')
tex.inputs['Scale'].default_value=3.3
tex.inputs['Detail'].default_value=3
link=ceiling.node_tree.links.new
link(nt.new('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
contrast=nt.new('ShaderNodeValToRGB')
contrast.color_ramp.elements[0].position=.11
contrast.color_ramp.elements[1].position=.81
link(tex.outputs[0],contrast.inputs[0])
link(contrast.outputs[0],bs.inputs['Emission Strength'])
rng=random.Random(186)
pts,faces=[],[]
for j in range(3900):
    p=Vector((rng.uniform(-3.8,3.8),rng.uniform(0,14),rng.uniform(-5.4,-2.52)))
    radius=rng.uniform(.00045,.0028)
    k=len(pts)
    pts.extend([p-radius*x,p+radius*x,p+radius*y,p+radius*z])
    faces.extend([(k,k+1,k+2),(k,k+2,k+3),(k+1,k+3,k+2),(k,k+3,k+1)])
dust=mesh('Suspended particles',pts,faces)
light=mat('8CDAEE',.12,.44)
light.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.13,.56,.65,1)
light.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.9
dust.data.materials.append(light)
def show(i):
    f=data['frames'][i]
    t=f['t']
    eye=q(f['eye'])
    sea.location=y*t*.17
    hybrid=f.get("hybrid",False)
    below=not hybrid and (19<=i<44 or 63<=i<83 or 119<=i<136)
    for ob in bpy.data.objects:
        if ob.name.startswith("Headland"): ob.hide_render=below
    dust.hide_render=not below
    extra.hide_render=below
    dust.location=x*(.22*sin(t))+z*(.11*sin(t))
    sea.data.materials[0]=ceiling if below else water
    sc.world=sub if below else w
    sc.view_settings.exposure=-.28 if below else -1.24
    sun.data.color=(.44,.85,1) if below else (1,1,1)
    sea.visible_shadow=not below and not hybrid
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
    point=v(f['mouth'])
    cord.bevel_depth=.002 if below else .0065 if 83<=i<119 else .0035
    for node,pt in zip(curve.points,f['arc']):node.co=(*v(pt),1)
    floating=f['phase'] in ("Dip","Waiting")
    gear["Float"].hide_render=not floating
    pose('Float',point,axis(y,.13*sin(9*t)))
    for socket,rgb in scales:
        socket.default_value=tuple(channel*f['scaleLight'] for channel in rgb)+(1,)
    rf=q(f['body'])
    pose('Mackerel',point,rf)
    a=point-rf@y*data['tail']
    rf=rf@q(f['rear'])
    pose('Peduncle',a,rf)
    pose('Fork',a-rf@y*(data['fin']-data['tail']),rf@q(f['fin']))
    for part in ['Mackerel','Peduncle','Fork']:gear[part].hide_render=floating
    for name in ['Foam','Wash','Spray','Wake']:
        scale=v(f[name.lower()]) if name!='Wake' else Vector((.23,.48,.41))*f['Wake']
        gear[name].hide_render=scale.length<.01
        anchor=v(f['impact']) if name!='Wake' else Vector((point.x,point.y,-2.43))
        pose(name,anchor+z*.035,axis(z,.6*t+(1.4 if name=='Wash' else 0)))
        gear[name].scale=scale
    def track(target,offset,angle):
        cam.location=target+Vector(offset)
        cam.rotation_quaternion=(-Vector(offset)).to_track_quat('-Z','Y')
        cam.data.angle=math.radians(angle)
    if hybrid:
        cam.data.angle=2*math.atan(math.tan(math.radians(f["fov"])/2)*16/9)
        cord.bevel_depth=.005
    elif below:
        centre=point-q(f['body'])@y*.18
        track(centre,(-.75,-.17,-.035) if i<44 else (.8,.08,-.035) if i<83 else (-.72,-.17,-.03),49)
    elif 44<=i<63:
        track(Vector((0,7.2,-2.36)),(1.32,-1.42,.63),57)
    elif 83<=i<119:
        track((point+v(f['tip']))*.5,(4.55,-2.25,2.35),62)
    elif i>=158:
        close=ramp((i-158)/19)
        cam.location=eye@v([-.22*close,-.022*close,.37*close])
        cam.data.angle=math.radians(98-19*close)
    sc.render.filepath=prefix+f'{i:03}.png'
    bpy.ops.render.render(write_still=True)

def inlet():
    # The split-screen frames use the same snapshot twice.
    for item in gear.values():item.hide_render=True
    line.hide_render=True
    def copy(key):
        item=gear[key].copy()
        sc.collection.objects.link(item)
        return item
    members=[[copy(k) for k in ('Mackerel','Peduncle','Fork')] for _ in range(11)]
    flock=[[copy(k) for k in ('Gull','WingL','WingR','Foam','Spray')] for _ in range(3)]
    visitor=[copy(k) for k in ('Mackerel','Peduncle','Fork')]
    def put(item,p,r,visible=True):
        item.hide_render=not visible
        item.location=p
        item.rotation_quaternion=r
    def swim(parts,p,r,rear,fin,visible=True):
        put(parts[0],p,r,visible)
        a=p-r@y*data['tail']
        h=r@q(rear)
        put(parts[1],a,h,visible)
        put(parts[2],a-h@y*(data['fin']-data['tail']),h@q(fin),visible)
    def rodline(key):
        bpy.ops.mesh.primitive_cylinder_add(vertices=7,radius=1,depth=1)
        obj=bpy.context.object
        obj.name=key
        obj.data.materials.append(mat('D6EDB8'))
        obj.rotation_mode='QUATERNION'
        return obj
    dropper=rodline('Leader')
    braid=rodline('Trace')
    def span(ob,a,b,rad,visible):
        put(ob,(a+b)*.5,(b-a).to_track_quat('Z','Y'),visible)
        ob.scale=(rad,rad,(b-a).length)
    def render(i,second):
        f=data['frames'][i]
        t=f['seconds']
        centre=v(f['centre'])
        split=105<=i<149
        below=45<=i<89 or second or i>=149
        cam.data.sensor_fit='HORIZONTAL'
        sc.render.resolution_x=int(size)//2 if split else int(size)
        extra.hide_render=below
        dust.hide_render=not below
        dust.location=x*(.22*sin(t))+z*(.11*sin(t))
        sea.location=y*t*.14
        sea.data.materials[0]=ceiling if below else water
        sc.world=sub if below else w
        sc.view_settings.exposure=-.25 if below else -1.18
        sun.data.color=(.4,.87,1) if below else (1,1,1)
        sea.visible_shadow=not below
        for ob in bpy.data.objects:
            if ob.name.startswith('Headland'):ob.hide_render=below
        for group,mo in zip(members,f['school']):
            swim(group,v(mo['pos']),q(mo['body']),mo['rear'],mo['fin'],i<105)
        for group,mo in zip(flock,f['birds']):
            p,r=v(mo['pos']),q(mo['body'])
            put(group[0],p,r,i<45)
            for side,wing in zip([-1,1],group[1:3]):
                put(wing,p,r@axis(y,-side*mo['wing']),i<45)
            for ob,key in zip(group[3:],['foam','spray']):
                ob.scale=v(mo[key])
                put(ob,v(mo['at'])+z*.025,axis(z,.5*t),ob.scale.length>.01 and i<105)
        bob,hook=v(f['bob']),v(f['hook'])
        fishing=i>=89 and i<149
        put(gear['Float'],bob,axis(y,f['lean']),fishing)
        put(gear['Strip'],hook,axis(x,.21*sin(5*t)),fishing)
        span(dropper,bob,hook,.00125,fishing)
        p=v(f['mouth']) if i>=149 else bob
        span(braid,v(f['tip']),p,.0018,i>=89)
        for name,key in [('Foam','foam'),('Wash','wash'),('Spray','spray')]:
            ob=gear[name]
            ob.scale=v(f[key])
            put(ob,v(f['impact'])+z*.027,axis(z,.5*t),i>=89 and ob.scale.length>.01)
        if i>=149:swim(visitor,p,q(f['body']),f['rear'],f['fin'])
        else:swim(visitor,v(f['probe']),q(f['probeRot']),f['probeRear'],f['probeFin'],f['visitor'])
        def track(target,delta,angle):
            cam.location=target+Vector(delta)
            cam.rotation_quaternion=(-Vector(delta)).to_track_quat('-Z','Y')
            cam.data.angle=math.radians(angle)
        if i<45:
            track(centre+z*.94,(1.8-1.4*t,-6.3,2.13),74)
        elif i<89:
            track(centre-z*.86,(-1.35+.028*(i-45),-2.89,-.18),58)
        elif i<105:
            track(Vector((0,11.49,-2.31)),(1.3,-1.34,.63),48)
        elif split and not second:
            track(Vector((0,11.49,-2.435)),(.86,-.61,.16),34)
        elif split:
            track(Vector((-.04,11.16,-2.90)),(.85,-.12,-.07),56)
        else:
            target=p-q(f['body'])@y*.17
            track(target,(-.89,-.22,-.095),52)
        sc.render.filepath=prefix+('B' if second else 'A' if split else '')+f'{i:03}.png'
        bpy.ops.render.render(write_still=True)
    for i in (map(int,frames) if frames else range(len(data['frames']))):
        render(i,False)
        if 105<=i<149:render(i,True)
if 'school' in data['frames'][0]:inlet()
else:
    for i in (map(int,frames) if frames else range(len(data['frames']))):show(i)
