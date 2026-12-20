from crew import *
import sys,os,moderngl as gl,cairocffi as cr,glsl as sh, math
W,Ht=1280,720
fps=24
def label(t):
 j,v=clock(t)
 surf=cr.ImageSurface(cr.FORMAT_ARGB32,W,Ht);c=cr.Context(surf)
 white=(.98,1.,.97);gold=(1.,.78,.34);mint=(.52,.98,.88)
 def line(x,y,x2,y2,co,w):
  c.set_source_rgb(*co);c.set_line_width(w);c.move_to(x,y);c.line_to(x2,y2);c.stroke()
 def text(x,y,txt,sz,co,font='DM Mono',bold=0,right=False):
  c.select_font_face(font,0,bold);c.set_font_size(sz);c.set_source_rgb(*co);c.move_to(x-(c.text_extents(txt)[4] if right else 0),y);c.show_text(txt)
 line(42,42,67,42,gold,4)
 text(81,48,'TIN MINNOW    /    1.1     +     FIRST LIFT',18,white)
 role='WINCH' if t<1.8 else 'RAIL' if t<5.5 else 'POLE' if t<14.4 else 'TRIP LINE'
 text(1237,48,'DECKHAND    /    '+role,18,mint,right=True)
 stages=[(0,'Brake the drum','LAST WEB'),(1.8,'Take up the rail strap','SLACK'),(3.18,'Draw the pocket alongside','TENSIONING'),(4.55,'Pocket secured','LOCKED'),(5.5,'Guide the hoop down','LOWER'),(8.52,'Sweep under the fish','STEER'),(11.4,'Call for the lift','HOIST'),(14.4,'Keep the load clear','RAIL CLEAR'),(15.45,'Swing inboard','HOLD'),(17.5,'Steady the basket','HOLD'),(18.46,'Hold for the deckhand','HOLD'),(19.94,'Hopper ready','CENTRED'),(20.52,'Pull the orange trip ring','RELEASE'),(21.4,'Let the catch drop','OPEN'),(22.26,'Four aboard, five still in the net','RESET')]
 _,msg,stateLabel=next(data for data in reversed(stages) if t>=data[0])
 text(42,676,msg,34,white,'DM Sans',1)
 count=sum(v>8.55+.13*i for i in range(4))
 text(1238,636,stateLabel,17,gold,right=True)
 detail=('%02d / 09  ABOARD'%count)
 if 1.8<=t<5.5:detail='%d%%  TAKEN UP'%round(100*secure(t))
 elif 15.8<t<20.25:
  h=state(t)[2]
  detail='%02d cm  OFFSET'%round(100*np.linalg.norm((h-H)*a(1,0,1)))
 text(1238,677,detail,23,white,right=True)
 line(42,699,1238,699,(.26,.35,.38),3);line(42,699,42+1196*t/24,699,mint,3)
 return surf
class Render:
 def __init__(self):
  self.ctx=c=gl.create_standalone_context(backend='egl')
  self.deck=deck()
  self.color=c.texture((W,Ht),3)
  self.fb=c.framebuffer([self.color],c.depth_renderbuffer((W,Ht)))
  self.out=c.simple_framebuffer((W,Ht));self.hud=c.texture((W,Ht),4)
  self.shadow=c.depth_texture((1536,1536));self.shadow.repeat_x=False;self.shadow.repeat_y=False
  self.depth=c.framebuffer(depth_attachment=self.shadow)
  self.va={}
  self.buf=c.buffer(reserve=12000000,dynamic=True)
  self.web=c.buffer(reserve=1200000,dynamic=True)
  for k,vs,fs in [('sky',sh.screen,sh.sky),('sea',sh.screen,sh.sea),('net',sh.vs,sh.net),('lit',sh.vs,sh.lit),('shadow',sh.depth,sh.empty),('post',sh.screen,sh.post)]:
   p=c.program(vertex_shader=vs,fragment_shader=fs)
   content=[]
   if k=='shadow':content=[(self.buf,'3f 24x','pos')]
   if k=='lit':content=[(self.buf,'3f 3f 3f','pos','norm','tint')]
   if k=='net':content=[(self.web,'3f 3f 12x','pos','norm')]
   self.va[k]=p,c.vertex_array(p,content)
  c.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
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
 def frame(self,t):
  c=self.ctx;s=Build();eye,fw,rt,up,fov=camera(t)
  lever=machine(s,t);cen,r,ratchet=pocket(s,t);h=scoop(s,t);catch(s,t,cen,r,h);spray(s,t,cen,r,h)
  if t<1.8 or t>=14.4:person(s,t,h)
  controls(s,t,lever,eye,ratchet,h)
  obj=np.vstack([self.deck,s.end()]);mesh=np.vstack(s.web)
  self.buf.write(obj);self.web.write(mesh)
  scale=math.tan(fov*pi/360)
  axes=np.array([rt/scale*Ht/W,up/scale,fw*1.0002,fw])
  mat=np.column_stack([axes,-axes@eye]);mat[2,3]-=.066
  sun=unit(a(.46,.795,-.67))
  light=np.eye(4);light[:3,:3]=basis(-sun)/a(4.1,4.1,8)[:,None];light[:3,3]=-light[:3,:3]@a(-1.88,.74,-4.26)
  def show(name,n=3):
   p,vao=self.va[name]
   for k,value in dict(eye=tuple(eye),fw=tuple(fw),rt=tuple(rt),up=tuple(up),scale=scale,aspect=W/Ht,time=t,rip=0,frame=1,ui=2,sun=tuple(sun),shadow=3,center=(cen[0],cen[2]),radius=r).items():
    if k in p:p[k].value=value
   for k,m in [('mvp',mat),('light',light)]:
    if k in p:p[k].write(m.T.astype('f').tobytes())
   vao.render(vertices=n)
  self.noise.use(0)
  c.enable_only(gl.DEPTH_TEST);self.depth.use();self.depth.clear();show('shadow',len(obj))
  self.shadow.use(3);self.fb.use();self.fb.clear()
  c.enable_only(0);show('sky')
  c.enable_only(gl.DEPTH_TEST);show('lit',len(obj))
  c.enable(gl.BLEND);show('sea')
  self.fb.depth_mask=False;show('net',len(mesh));self.fb.depth_mask=True
  c.enable_only(0);self.out.use();self.color.use(1)
  overlay=label(t);self.hud.write(overlay.get_data());self.hud.use(2);show('post')
  return self.out.read(components=3)
if __name__=='__main__':
 r=Render()
 if sys.argv[1]=='sample':
  for t in sys.argv[2:]:open('test'+t+'.rgb','wb').write(r.frame(float(t)))
 else:
  for n in range(int(sys.argv[1]),int(sys.argv[2])):
   sys.stdout.buffer.write(r.frame(n/fps))
   if n%48==0:print(n,file=sys.stderr,flush=True)
