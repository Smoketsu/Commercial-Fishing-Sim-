from fish import *
from math import sin,cos,sqrt,atan2
from functools import lru_cache
a=lambda *v:np.array(v,dtype='f')
X,Y,Z=np.eye(3,dtype='f')
def vec(v):return np.asarray(v,dtype='f')
def mix(x,y,k):return x+(y-x)*k
def step(t,l,h):
 u=min(1,max(0,(t-l)/(h-l)));return u*u*(3-2*u)
def col(h):return np.array(bytes.fromhex(h).hex() and list(bytes.fromhex(h)),dtype='f')/255
steel=col('7e98a3');chrome=col('c4d8d7');rub=col('14232d');navy=col('1e3949');base=col('345763');paint=col('166275');ivory=col('d5d4b9');dark=col('101b22');brass=col('d39848');orange=col('fa5c18');yellow=col('ffc13b');rope=col('c8ae74');web=col('164747');red=col('bd3023');blue=col('186789');lime=col('8af4a2')
def rot(v,t):
 x,y,z=unit(vec(v));c=cos(t);s=sin(t);g=1-c
 return np.array([[x*x*g+c,x*y*g+z*s,x*z*g-y*s],[y*x*g-z*s,y*y*g+c,y*z*g+x*s],[z*x*g+y*s,z*y*g-x*s,z*z*g+c]],dtype='f')
def basis(dir,ref=Y):
 v=unit(dir)
 if abs(v@ref)>.985:ref=Z
 u=unit(np.cross(ref,v))
 return np.array([u,np.cross(v,u),v],dtype='f')
@lru_cache(None)
def cube():
 out=[]
 for j in range(3):
  n=np.eye(3)[j];b=np.roll(n,1);d=np.roll(n,-1)
  for s in [-1,1]:
   q=np.array([n*s+b*i+d*k for i,k in [(-1,-1),(-1,1),(1,1),(-1,-1),(1,1),(1,-1)]])*.5
   out.append(np.c_[q,q*0+s*n])
 return np.vstack(out).astype('f')
@lru_cache(None)
def pipe(m,k):
 th=np.arange(m+1)*2*pi/m
 cir=np.array([np.cos(th),np.sin(th),0*th]).T
 p=np.array([cir-Z*.5,cir*k+Z*.5]);n=unit(cir+(1-k)*Z)
 face=grid(p,0,np.array([n,n]))[:,:6]
 caps=[]
 for i in (0,1):
  q=np.stack([p[i,:-1],p[i,1:],p[i,1:]*0+Z*(i-.5)],1).reshape(-1,3)
  caps.append(np.c_[q,q*0+(2*i-1)*Z])
 return np.vstack([face]+caps).astype('f')
@lru_cache(None)
def sphere(m):return ball(0,1,0,m)[:,:6].astype('f')
@lru_cache(None)
def ring(R,r,m):
 u,v=np.meshgrid(np.linspace(0,2*pi,8),np.linspace(0,2*pi,m+1))
 n=np.stack([np.cos(u)*np.cos(v),np.cos(u)*np.sin(v),np.sin(u)],-1)
 return grid(R*np.stack([np.cos(v),np.sin(v),u*0],-1)+r*n,0,n)[:,:6].astype('f')
class Build:
 def __init__(self):self.sol=[];self.web=[]
 def obj(self,m,p,size,c,r=None):
  o=np.empty((len(m),9),'f');q=m[:,:3]*size;n=m[:,3:6]/size
  if r is not None:q=q@r;n=n@r
  o[:,:3]=q+p;o[:,3:6]=n;o[:,6:]=c
  self.sol.append(o)
 def box(self,p,size,c,r=None):self.obj(cube(),p,size,c,r)
 def ell(self,p,size,c,r=None,m=6):self.obj(sphere(m),p,size,c,r)
 def cyl(self,p,q,r,c,m=12,k=1):
  p=vec(p);q=vec(q);d=q-p
  if d@d<1e-10:return
  self.obj(pipe(m,k),(p+q)*.5,a(r,r,sqrt(d@d)),c,basis(d))
 def hoop(self,p,dir,R,r,c,m=32):self.obj(ring(R,r,m),p,1,c,basis(dir))
 def tube(self,path,r,c,m=6):
  path=vec(path);v=unit(np.gradient(path,axis=0))
  n=unit(np.cross(v,Z if np.max(abs(v[:,2]))<.95 else Y))
  b=np.cross(n,v)
  u=np.linspace(0,2*pi,m+1)[None,:,None]
  norm=n[:,None]*np.cos(u)+b[:,None]*np.sin(u)
  self.sol.append(grid(path[:,None]+r*norm,c,norm).astype('f'))
 def net(self,p,u,v,hue=0):
  n=np.stack(np.broadcast_arrays(u,v,p[:,:,0]*0+hue),-1)
  self.web.append(grid(p,0,n).astype('f'))
 def fish(self,p,fw,t,i,length,roll=0):
  right=unit(np.cross(fw,Y));up=unit(np.cross(right,fw))
  r=np.array([fw,up,right],'f')@rot(fw,roll)
  o=body.copy();x=body[:,0];phase=t*18+1.3*i
  o[:,2]+=.15*(.41-x)**2*np.sin(phase+7*x)
  o[:,:3]=o[:,:3]@r*length+p;o[:,3:6]=o[:,3:6]@r;o[:,6:]*=1.13
  self.sol.append(o)
 def end(self):return np.vstack(self.sol)
