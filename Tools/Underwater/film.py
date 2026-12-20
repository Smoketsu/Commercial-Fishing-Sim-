from models import *
import os,sys,time,math
import moderngl as gl,cairocffi as cr
import shaders as sh
from math import sin,cos
W,H=1280,720
FPS=24
end=34
def read(name):return np.fromfile(name+'.bin',np.float32).reshape(-1,1658)
runs=[read('set'),read('lead')]
def shot(s):
 # start, length, first and last sim second, tracked swimmer, set, title, caption
 seq=[
 (0,6.5,.7,4.68,9,0,'The school splits','Some turn along the mesh. Watch #10 take the gap.'),
 (6.5,6.5,4.68,8.32,11,0,'Under the leadline','The ends meet at 5.5 s. Watch #12 slip under the new panel.'),
 (13,6.5,7.7,11.72,11,1,'Give the net a head start','The net sinks farther before #12 arrives. Set B holds 12 of 16.'),
 (19.5,5,9.5,19.5,-1,0,'Drawing the purse','The lower rings pull in. The floats follow as the web tightens.'),
 (24.5,6,19.5,28.5,-1,0,'The bottom closes','The last opening shrinks beneath the school.'),
 (30.5,3.5,28.5,29.26,-1,0,'Nine fish held','Four cleared the gap. Three passed under the weighted edge.')]
 for i,item in reversed(list(enumerate(seq))):
  if s>=item[0]:break
 start,length,b,e,idx,trial,title,note=item
 u=(s-start)/length;t=b+(e-b)*u
 r=runs[trial]
 f=t*50; k=int(f);v=f-k
 data=r[k]*(1-v)+r[min(k+1,len(r)-1)]*v
 school=data[1546:].reshape(16,7)
 p=school[idx,:3]; top,foot=data[2:4]
 def a(*n):return np.array(n)
 if i==0:
  eye=a(10.5+3.45*u,-2.12+.47*u,4.92-.68*u)
  aim=a(12.3+4.55*u,-1.4,-.33)
  fov=44
 elif i==1:
  eye=a(13.45+1.35*u,-2.05,-4.9+.65*u)
  aim=a(15.38+2.51*u,-1.43,-.56)
  fov=43
 elif i==2:
  eye=a(13.32+1.12*u,-2.14,-4.12+.8*u)
  aim=a(14.18+2.8*u,-1.43,-.59+1.46*u*u)
  fov=39
 elif i==3:
  group=school[school[:,-1]==0,:3].mean(0)
  radial=unit(group*a(1,0,1));tangent=np.cross(radial,a(0,1,0))
  eye=group-radial*(4.0+2.85*u)-tangent*(1.8-3*u)-a(0,.7+1.15*u,0)
  aim=group-a(0,.24+.29*u,0);fov=43
 elif i==4:
  ang=.48+.68*u
  eye=a(cos(ang)*(foot*.94+3.1),-12.8+6.55*u,sin(ang)*(foot*.94+3.1))
  aim=a(-.22,-2.94,.62-.91*u)
  fov=58
 else:
  theta=-.79+.71*u;ax=a(cos(theta),0,sin(theta)); eye=a(0,-1.51,0)-1.83*ax
  aim=a(0,-1.44,0)+ax*1.61
  fov=54
 return i,t,idx,trial,title,note,eye,aim,fov,data,school,u
def overlay(s,scene,project):
 i,t,idx,trial,title,note,eye,aim,fov,data,school,u=scene
 surface=cr.ImageSurface(cr.FORMAT_ARGB32,W,H);ctx=cr.Context(surface)
 white=(.95,1,.98);teal=(.45,.93,.86);gold=(1,.76,.32)
 def line(pts,col,w,alpha=1):
  ctx.set_source_rgba(*col,alpha);ctx.set_line_width(w);ctx.move_to(*pts[0])
  for p in pts[1:]:ctx.line_to(*p)
  ctx.stroke()
 def label(x,y,text,sz,col=white,font='DM Mono',bold=False,right=False):
  ctx.select_font_face(font,0,1 if bold else 0);ctx.set_font_size(sz)
  if right:x-=ctx.text_extents(text)[4]
  ctx.move_to(x,y);ctx.set_source_rgb(*col);ctx.show_text(text)
 line([(46,41),(75,41)],gold,4)
 label(88,47,'TIN MINNOW   /   1.1     +     UNDERWATER TRIAL',17)
 label(1233,47,('B   /   5.4 m FARTHER OUT' if trial else 'A   /   ORIGINAL SET')+'     %05.2f s'%t,18,teal,right=True)
 if idx>=0:
  p=project(school[idx,:3])
  # tagged path on the inside of the frame
  past=runs[trial][max(0,int(t*50)-60):int(t*50):2,1546+idx*7:1549+idx*7]
  pts=[project(pp) for pp in past]
  for k in range(1,len(pts)-4):
   line(pts[k-1:k+1],gold,2.5,k/len(pts)*.88)
  x,y=p
  line([(x-7,y-31),(x,y-24),(x+7,y-31)],gold,3)
  label(x-17,y-43,'#%02d'%(idx+1),18,gold)
  status='TRACK  %02d'%(idx+1)
  if school[idx,-1]>=.9:status='THROUGH THE GAP' if i==0 else 'BELOW THE LINE'
  elif trial and t>=10.56:status='TURNED'
  metric='GAP  %4.1f m'%(data[1]*17) if i==0 else 'FISH DEPTH  %.1f m'%(-school[idx,1])
 else:
  if i==4:
   for j in np.where(school[:,-1]==0)[0]:
    trail=[project(q) for q in runs[0][int(50*t)-31:int(50*t)+1:3,1546+j*7:1549+j*7]]
    for a in range(1,len(trail)):line(trail[a-1:a+1],gold,2,a/len(trail)*.9)
    x,y=project(school[j,:3]);ctx.arc(x,y,2.7,0,2*pi);ctx.set_source_rgb(*gold);ctx.fill()
  status='PURSE LINE'
  metric='OPENING  %.1f m'%(data[3]*2) if data[3]>.05 else ('CLOSED' if data[3]==0 else 'CLOSING')
  if i==5: status='SET A';metric='09 / 16  HELD'
 label(46,588,'0%d   /   06      %.2f×'%(i+1,[3.98/6.5,3.64/6.5,4.02/6.5,2,1.5,.76/3.5][i]),16,teal)
 label(44,637,title,45,white,'DM Sans',True)
 label(46,675,note,22,white,'DM Sans')
 label(1234,632,status,17,gold,right=True)
 label(1234,673,metric,24,white,right=True)
 for j in range(6):
  x=46+j*199
  line([(x,702),(x+190,702)],white,3,.2)
  if j<=i:line([(x,702),(x+190*(u if j==i else 1),702)],teal,3)
 return surface
class Renderer:
 def __init__(self):
  self.ctx=c=gl.create_standalone_context(backend='egl')
  self.color=c.texture((W,H),3)
  self.fb=c.framebuffer([self.color],c.depth_renderbuffer((W,H)))
  self.final=c.simple_framebuffer((W,H))
  self.ui=c.texture((W,H),4)
  rng=np.random.default_rng(2512)
  fields=[]
  for j in range(3):
   x=np.zeros((512,512))
   for a in [8,16,32,64,128]:
    z=rng.standard_normal((a,a));q=np.arange(512)*a/512
    for _ in range(2):
     v=q%1;v=v*v*(3-2*v);k=q.astype(int)
     z=(z[:,k]*(1-v)+z[:,(k+1)%a]*v).T
    x+=z*(a/8)**(-.45)
   fields.append(np.clip(x/x.std()*46+128,0,255))
  self.noise=c.texture((512,512),3,np.stack(fields,2).astype('u1').tobytes());self.noise.build_mipmaps()
  self.va={}
  for label,vs,fs in [('bg',sh.screen,sh.water),('lit',sh.world,sh.lit),('web',sh.world,sh.web),('dots',sh.dots,sh.spark),('grade',sh.screen,sh.grade)]:
   p=c.program(vertex_shader=vs,fragment_shader=fs)
   buf=None
   if label in ['lit','web']:
    buf=c.buffer(reserve=9000000,dynamic=True)
    content=[(buf,'3f 3f 3f','pos','norm','tint')]
   elif label=='dots':
    buf=c.buffer(rng.uniform(-10,10,(3700,3)).astype('f').tobytes())
    content=[(buf,'3f','pos')]
   else:content=[]
   self.va[label]=p,c.vertex_array(p,content),buf
  c.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
 def draw(self,s):
  c=self.ctx;scene=shot(s)
  i,t,idx,trial,title,note,eye,aim,fov,data,school,u=scene
  fw=unit(aim-eye);rt=unit(np.cross(fw,[0.,1.,0.]));up=np.cross(rt,fw)
  scale=math.tan(fov*pi/360)
  basis=np.array([rt/scale*H/W,up/scale,fw*1.001,fw])
  mat=np.column_stack([basis,-basis@eye]);mat[2,3]-=.083
  def project(p):
   a=basis@(p-eye)
   return ((1+a[0]/a[3])*W*.5,(1-a[1]/a[3])*H*.5)
  def show(name,obj=None):
   p,vao,buf=self.va[name]
   for k,val in dict(eye=tuple(eye),fw=tuple(fw),rt=tuple(rt),up=tuple(up),scale=scale,aspect=W/H,time=t,rip=0,frame=1,ui=2).items():
    if k in p:p[k].value=val
   if 'mvp' in p:p['mvp'].write(mat.T.astype('f').tobytes())
   if obj is not None:
    buf.write(obj.astype('f').tobytes());vao.render(vertices=len(obj))
   elif name=='dots':vao.render(mode=gl.POINTS)
   else:vao.render(vertices=3)
  self.fb.use();self.fb.clear()
  self.noise.use(0)
  c.enable_only(0);show('bg')
  c.enable_only(gl.DEPTH_TEST)
  mesh,ropes=web(data[4:1546].reshape(257,2,3),17*(2*pi-data[1]),data[3])
  show('lit',np.vstack([ropes,swimmers(school,t,eye)]))
  c.enable(gl.BLEND|gl.PROGRAM_POINT_SIZE)
  self.fb.depth_mask=False;show('web',mesh);show('dots');self.fb.depth_mask=True
  c.enable_only(0)
  self.final.use();self.color.use(1)
  layer=overlay(s,scene,project)
  self.ui.write(layer.get_data());self.ui.use(2)
  show('grade')
  return self.final.read(components=3)
if __name__=='__main__':
 render=Renderer()
 if sys.argv[1]=='sample':
  for s in sys.argv[2:]:open(s+'.rgb','wb').write(render.draw(float(s)))
 else:
  for i in range(int(sys.argv[1]),int(sys.argv[2])):sys.stdout.buffer.write(render.draw(i/FPS))
