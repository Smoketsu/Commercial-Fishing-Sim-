"""Render the C# recovery capture with the packed Yard model. 20 fps, 6 seconds of editorial lead-in."""
import bpy,sys,json,math,numpy as np,os
from math import sin,cos,pi
from mathutils import Vector,Quaternion
source,out,*frames=sys.argv[sys.argv.index('--')+1:]
data=json.load(open(source))
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.render.use_persistent_data=True
sc.cycles.samples=int(os.getenv("SPP",2))
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=0
sc.cycles.glossy_bounces=1
sc.cycles.sample_clamp_indirect=3
sc.cycles.use_denoising=False
sc.render.image_settings.file_format='PNG'
sc.render.resolution_percentage=100
sc.render.resolution_x=int(os.getenv('WIDTH',960))
sc.render.resolution_y=int(sc.render.resolution_x*9/16)
sc.view_settings.exposure=-.4
sc.view_settings.look='AgX - Medium High Contrast'
def obj(name,geo=None):
 ob=bpy.data.objects.new(name,geo)
 sc.collection.objects.link(ob)
 return ob
boat=obj('Tin Minnow')
for ob in list(sc.objects):
 if ob.type=='MESH': ob.parent=boat
boat.rotation_mode='QUATERNION'
def material(paint):
 m=bpy.data.materials.get(paint)
 if m:return m
 m=bpy.data.materials.new(paint);m.use_nodes=True
 p=m.node_tree.nodes['Principled BSDF']
 if paint=='Livery':
  tex=m.node_tree.nodes.new('ShaderNodeTexImage')
  atlas=os.path.join(os.path.dirname(__file__),'../../Assets/Minnow/Art/Livery.png')
  tex.image=bpy.data.images.load(os.path.abspath(atlas),check_existing=True)
  m.node_tree.links.new(tex.outputs[0],p.inputs['Base Color'])
 else:
  p.inputs['Base Color'].default_value=[(v/255)**2.2 for v in bytes.fromhex(paint)]+[1]
 p.inputs['Roughness'].default_value=.18 if paint=='173947' else .41
 return m
def mesh(name,verts,faces):
 m=bpy.data.meshes.new(name)
 m.from_pydata(verts,[],faces);m.update()
 return obj(name,m)
vv=[];nn=[];ff=[];ids=[]
for i,(paint,v) in enumerate(data['mesh'].items()):
 start=len(vv)
 vv+=v;nn+=data['normals'][paint]
 ff.extend((k,k+2,k+1) for k in range(start,len(vv),3));ids.extend([i]*(len(v)//3))
tug=mesh('Pier 07',vv,ff)
if 'ink' in data:
 coords=[uv for paint,points in data['mesh'].items() for uv in (data['ink'] if paint=='Livery' else [(0,0)]*len(points))]
 layer=tug.data.uv_layers.new()
 for loop in tug.data.loops:layer.data[loop.index].uv=coords[loop.vertex_index]
for paint in data['mesh']:tug.data.materials.append(material(paint))
tug.data.polygons.foreach_set('material_index',ids)
for f in tug.data.polygons:f.use_smooth=True
tug.data.normals_split_custom_set_from_vertices(nn)
tug.rotation_mode='QUATERNION'
def line(name,n,r,paint):
 geo=bpy.data.curves.new(name,'CURVE');geo.dimensions='3D';geo.bevel_depth=r;geo.bevel_resolution=2
 geo.materials.append(material(paint));geo.splines.new('POLY').points.add(n-1)
 return obj(name,geo)
rope=line('Hawser',17,.06,'E9B764')
def lamp(parent,local,color,w):
 a=bpy.data.lights.new('Worklight','POINT');a.color=color;a.energy=w;a.shadow_soft_size=.18
 ob=obj('Searchlight',a);ob.parent=parent;ob.location=local;return a
amber=lamp(tug,(0,.71,7.84),(1,.31,.02),180)
lamp(tug,(1.9,1.4,5),(1,.62,.21),170)
lamp(tug,(0,-2.48,4.4),(1,.68,.41),270)
lamp(boat,(1,-.04,2.75),(1,.57,.17),205)
lamp(boat,(-.4,-3,1.55),(1,.20,.042),95)
sun=bpy.data.lights.new('Break in cloud','SUN')
sun.angle=.23
light=obj('Dawn',sun);light.rotation_euler=(.68,.81,.07)
cam=sc.camera=obj('Director',bpy.data.cameras.new('Director'))
cam.data.clip_end=2000
# Panorama with layered storm cloud bands.
world=sc.world; world.use_nodes=True
n=world.node_tree.nodes;n.clear();link=world.node_tree.links.new
def node(t):return n.new('ShaderNode'+t)
def ramp(sock,points):
 c=node('ValToRGB');r=c.color_ramp
 r.elements.remove(r.elements[1])
 for i,(p,v) in enumerate(points):
  e=r.elements.new(p) if i else r.elements[0];e.position=p;e.color=(*v,1)
 link(sock,c.inputs[0]);return c.outputs[0]
bg=node('Background');link(bg.outputs[0],node('OutputWorld').inputs[0])
coord=node('TexCoord')
sep=node('SeparateXYZ');link(coord.outputs['Generated'],sep.inputs[0])
h=node('Math');h.operation='MULTIPLY_ADD';h.inputs[1].default_value=1.7;h.inputs[2].default_value=.22
link(sep.outputs[2],h.inputs[0])
col=ramp(h.outputs[0],[(0,(.24,.38,.54)),(.19,(.69,.87,1)),(.23,(1.7,1.86,1.95)),(.31,(.53,.72,.88)),(.7,(.115,.19,.31))])
mul=node('VectorMath');mul.operation='MULTIPLY';link(coord.outputs['Generated'],mul.inputs[0]);mul.inputs[1].default_value=(5,5,25)
noise=node('TexNoise');noise.inputs['Scale'].default_value=1.4;noise.inputs['Detail'].default_value=6
link(mul.outputs[0],noise.inputs[0])
cloud=ramp(noise.outputs[0],[(.29,(.08,.11,.14)),(.53,(.53,.60,.66)),(.68,(1,1,1))])
mix=node('MixRGB');mix.blend_type='MULTIPLY';link(col,mix.inputs[1]);link(cloud,mix.inputs[2]);link(mix.outputs[0],bg.inputs[0])
# A moving, nonuniform ocean grid with procedurally shaded breaking crests.
N=301
grid=np.linspace(-1,1,N,dtype='f')
axis=grid*26+grid**11*460
x,y=np.meshgrid(axis,axis)
x=x.ravel();y=y.ravel()
o=mesh('North Atlantic',list(zip(x,y,np.zeros_like(x))),[(k,k+1,k+N+1,k+N) for k in range(N*N-N) if k%N!=N-1])
for f in o.data.polygons:f.use_smooth=True
attr=o.data.attributes.new(name='froth',type='FLOAT',domain='POINT')
mat=material('071D2C');o.data.materials.append(mat)
n=mat.node_tree.nodes;link=mat.node_tree.links.new
base=node('Emission');base.inputs[0].default_value=(.018,.075,.101,1)
ref=node('BsdfAnisotropic');ref.inputs['Roughness'].default_value=.076
fr=node('Fresnel');fr.inputs[0].default_value=1.45
bump=node('Bump');bump.inputs['Strength'].default_value=.31;bump.inputs['Distance'].default_value=.041
a=node('TexNoise');a.inputs['Scale'].default_value=2.9;a.inputs['Detail'].default_value=3
pos=node('NewGeometry');link(pos.outputs['Position'],a.inputs[0])
link(a.outputs[0],bump.inputs['Height']);link(bump.outputs[0],ref.inputs['Normal']);link(bump.outputs[0],fr.inputs['Normal'])
water=node('MixShader');link(fr.outputs[0],water.inputs[0]);link(base.outputs[0],water.inputs[1]);link(ref.outputs[0],water.inputs[2])
foam=node('Emission');foam.inputs[0].default_value=(.64,.85,.915,1)
v=node('Attribute');v.attribute_name='froth'
mix2=node('MixShader');link(v.outputs['Fac'],mix2.inputs[0]);link(water.outputs[0],mix2.inputs[1]);link(foam.outputs[0],mix2.inputs[2])
link(mix2.outputs[0],n['Material Output'].inputs[0])
rng=np.random.default_rng(816)
# Distant rocky inlet silhouettes.
for j in range(2):
 v=[];faces=[]
 for i in range(481):
  a0=i*2*pi/480;rad=95+j*65
  height=rad*(.038+.014*j+.02*sin(11*a0+j)+.012*sin(16*a0)+.009*sin(35*a0-j)+.004*sin(69*a0)+rng.uniform(-.005,.005))
  for d,z in [(rad,-2),(rad+10,height)]:v.append((d*cos(a0),d*sin(a0),z))
  if i:faces.append((2*i-2,2*i-1,2*i+1,2*i))
 ridge=mesh('Breakwater',v,faces);m=material(['273F4A','455B6C'][j]);ridge.data.materials.append(m)
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Emission Color'].default_value=(.14,.2,.26,1);p.inputs['Emission Strength'].default_value=.55+j*.56
# Spray and leaking seam.
spray=material('A9D8E4')
spray.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(.2,.35,.41,1)
spray.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.7
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1)
proto=bpy.context.object;proto.data.materials.append(spray);proto.hide_render=True
drops=[(obj('Spindrift',proto.data),*rng.random(4)) for _ in range(250)]
for i,(drop,*_) in enumerate(drops):
 if i<80:drop.parent=boat
jets=[line("Bilge",13,.009+j*.002,"8AB6C7") for j in range(4)]
for jet in jets:jet.parent=boat
def sea(t,after,wake,wash,boatY,tugY):
 xx=x; yy=y+boatY
 strength=.44 if after else 1
 z=(.29*np.sin(xx*.67+yy*.28-t*2.35)+.19*np.sin(xx*.25-yy*.73+t*2.73)+.083*np.cos(xx*1.89+yy*.96-t*3.6)+.056*np.sin(yy*3.2-xx*1.7+t*5)+.037*np.sin(xx*4.17+yy*2.53-t*5.5))
 z=z*strength
 crest=np.exp(-((xx-(t+3.35)*8+.23*np.sin(yy*2))**2)/2.4) if t<0 else 0
 z+=crest*1.05
 white=np.maximum(0,(z-.37)*2)
 grit=(.6+.18*np.sin(xx*21+yy*14)+.19*np.sin(xx*8-yy*13+t*3)+.14*np.cos(yy*19+t*6))
 if wash:
  p=((xx+.54)**2/6.7+(yy-boatY-.3)**2/31)
  white+=wash*(.55+.41*np.sin(17*p-t*9))*np.exp(-p*.55)
 if after:
  for leader in [boatY,tugY]:
   aft=leader-yy
   white+=np.exp(-((abs(xx)-(2.3+np.maximum(aft,0)*.18))**2)/.57)*np.exp(-abs(aft)/10)*wake*1.52
   white+=np.exp(-((abs(xx)-1.6)**2)/1.8-(aft+3.7)**2/4)*wake
   white+=np.exp(-xx**2/3-(aft-6)**2/6)*wake*1.2
 co=np.column_stack((xx,yy,z)).astype('f').ravel()
 o.data.vertices.foreach_set('co',co)
 attr.data.foreach_set('value',np.clip(white*grit,0,.95).astype('f'))
 o.data.update()
for frame in (list(map(int,frames)) if frames else range(480)):
 sc.frame_set(frame)
 t=frame/20-6;after=t>=8
 tag=data['shots'][max(0,frame-120)]
 if t<0:
  wave=math.exp(-((t+3.25)/.48)**2)
  boat.location=(0,0,.72+sin(t*3)*.14+wave*.36-.23*(t+6)/6)
  boat.rotation_quaternion=Quaternion((0,1,0),-.11*sin(t*2.6)+.26*wave-.12)*Quaternion((1,0,0),.033*sin(t*2.17))
  if t<-2.6:
   eye=Vector((15+t*.48,-8+t*.55,4.8));focus=Vector((0,.3,1.46));cam.data.lens=31
  else:
   eye=boat.location+boat.rotation_quaternion@Vector((-.24,-3.42+.26*(t+2.6),1.42))
   focus=boat.location+boat.rotation_quaternion@Vector((-1.77,-1.64,.24));cam.data.lens=29
 else:
  boat.location=tag['boat'];boat.rotation_quaternion=tag['turn']
  eye=Vector(tag['eye']);focus=Vector(tag['focus']);cam.data.lens=32 if not after else (28 if t<11.6 else 31)
 cam.location=eye;cam.rotation_euler=(focus-eye).to_track_quat('-Z','Y').to_euler()
 tug.hide_render=rope.hide_render=not after
 tug.location=tag['tug'] if after else (0,500,-90);tug.rotation_quaternion=tag['yaw']
 amber.energy=45+390*max(0,sin(t*8))**4
 for p,pos in zip(rope.data.splines[0].points,tag['rope']):p.co=(*pos,1)
 for j,jet in enumerate(jets):
  jet.hide_render=not (-3.3<t<2)
  for h,p in enumerate(jet.data.splines[0].points):
   a0=h/12;w=sin(j*5+a0*7-t*17)
   p.co=(-2.11+a0*(.72+.07*j+.035*w),-1.66+j*.011+.037*w*a0,.64-.55*a0*a0+.024*w*a0,1)
   p.radius=max(.12,1-a0*.93+.25*w)
 for j,(drop,u,k,l,m) in enumerate(drops):
  if j<80:
   drop.hide_render=not (-3.3<t<2)
   a0=(u+t*(2.1+k))%1
   drop.location=(-2.11+a0*(.53+l*.56),-1.67+.05*m+a0*.42*(k-.5),.074+(1-a0)*(.52+.13*m)+a0*(1-a0)*.65)
   drop.scale=(.012+l*.009,.008,.015+a0*.014)
  else:
   power=tag['wash'] if t>=0 else math.exp(-((t+3.25)/.48)**2)
   drop.hide_render=power<.08
   a0=(u+t*(1.1+m*.37))%1
   drop.location=((l-.5)*7,boat.location.y+(k-.5)*11,(-.12+4*a0*(1-a0)*(.32+m*.76))*power)
   drop.scale=(.028,.036,.073*power)
 sea(t,after,tag['wake'],tag['wash'],boat.location.y,tug.location.y)
 mix.inputs[0].default_value=.42 if after else .94
 bg.inputs[1].default_value=1.12 if after else .75
 sun.energy=3.1 if after else 1.45
 sun.color=(1,.79,.54) if after else (.72,.84,1)
 sc.render.filepath=os.path.join(out,'%04d.png'%frame)
 bpy.ops.render.render(write_still=True)
