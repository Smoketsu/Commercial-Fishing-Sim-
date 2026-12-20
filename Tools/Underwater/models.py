import numpy as np
from math import pi
def unit(x):
 return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
def grid(p,c,n=None):
 if n is None:n=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
 a=np.arange(p.size//3).reshape(p.shape[:-1])[:-1,:-1].reshape(-1,1)
 b=p.shape[1]
 return np.concatenate((p,n,c+np.zeros_like(p)),-1).reshape(-1,9)[a+[0,1,b,b,1,b+1]].reshape(-1,9)
def ball(center,size,c,m=8):
 a,b=np.meshgrid(np.linspace(0,pi*2,m*2+1),np.linspace(-pi*.495,pi*.495,m+1))
 n=np.stack([np.cos(a)*np.cos(b),np.sin(b),np.sin(a)*np.cos(b)],-1)
 return grid(center+n*size,c,unit(n/size))
def mackerel():
 pieces=[]
 x,a=np.meshgrid(np.linspace(-.34,.49,42),np.linspace(0,pi*2,23))
 y=np.sin(a);z=np.cos(a)
 h=np.interp(x,[-.34,-.28,-.1,.10,.19,.29,.36,.42,.49],[.016,.024,.079,.102,.102,.09,.075,.05,.006])
 p=np.stack([x,y*h,z*h*.76],-1)
 flank=np.array([.72,.89,.90]);dark=np.array([.05,.21,.26])
 bar=np.clip(np.sin(120*x+3*y+np.sin(8*y+22*x))*3+.7,0,1)*(x<.28)
 c=flank+np.zeros_like(p)
 c+=(np.clip((y-.04)*1.32+.26*bar,0,1)[...,None])*(dark-flank)
 c+=.22*np.clip(-y,0,1)[...,None]
 c*=np.where((x>.27)&(x<.29),.55,1.)[...,None]
 c*=np.where((x>.40)&(abs(y+.28)<.115),.16,1.)[...,None]
 pieces.append(grid(p,c))
 for sign in (-1,1):
  for level,sz,co in [(.051,.032,[.98,.84,.38]),(.062,.024,[.009,.018,.025]),(.075,.006,[1,1,1])]:
   pieces.append(ball([.368 if sz>.01 else .379,.014 if sz>.01 else .021,sign*level],[sz,sz,sz*.55],co,5))
 def fin(points,col):
  for j in range(1,len(points)-1):
   p=np.array([points[0],points[j],points[j+1]])
   n=unit(np.cross(p[2]-p[0],p[1]-p[0]))
   pieces.append(np.hstack([p,n+np.zeros((3,3)),np.array(col)*np.array([[1.],[1.4],[.78]])]))
 for side in [1,-1]:
  fin([[-.29,0,0],[-.32,.029*side,0],[-.535,.119*side,0],[-.477,.027*side,0],[-.423,0,0]],[.23,.43,.46])
  fin([[.259,.002,.068*side],[.074,-.064,.102*side],[.214,-.037,.071*side]],[.18,.43,.49])
  fin([[-.08,.07*side,0],[-.195,.095*side,0],[-.181,.042*side,0]],[.16,.38,.4])
  for k in range(4):
   x=-.20-k*.028; y=.049-k*.008
   fin([[x,y*side,0],[x-.043,(y+.011)*side,0],[x-.036,(y-.025)*side,0]],[.34,.54,.51])
 fin([[.19,.08,0],[.034,.17,0],[-.035,.072,0]],[.1,.33,.38])
 return np.vstack(pieces).astype('f')
body=mackerel()
def swimmers(fish,t,eye):
 chunks=[]
 for i,f in enumerate(fish):
  if np.linalg.norm(f[:3]-eye)>20:continue
  forward=unit(f[3:6]);side=unit(np.cross(forward,[0.,1.,0.]));up=np.cross(side,forward)
  phase=19*t+i*1.73
  roll=.17*np.sin(i+t*4)
  mat=np.array([forward,up*np.cos(roll)+side*np.sin(roll),side*np.cos(roll)-up*np.sin(roll)],'f')
  obj=body.copy()
  x=body[:,0];amt=(.42-x)
  obj[:,2]+=.112*amt**2*np.sin(phase+7*x)
  obj[:,3]-=obj[:,5]*.37*amt*np.cos(phase+7*x)
  obj[:,:3]=obj[:,:3]@mat*(.708+.058*np.sin(i*5.3))+f[:3]
  obj[:,3:6]=obj[:,3:6]@mat
  chunks.append(obj)
 return np.vstack(chunks)
def tube(path,radius,col,n=7):
 t=unit(np.gradient(path,axis=0));x=unit(np.cross(t,[0,1,0]));y=np.cross(t,x)
 a=np.linspace(0,2*pi,n+1)[None,:,None]
 norm=x[:,None,:]*np.cos(a)+y[:,None,:]*np.sin(a)
 return grid(path[:,None,:]+radius*norm,col,norm)
def web(edges,length,foot):
 p=edges
 top,bottom=p[:,0],p[:,1]
 radius=np.linalg.norm(top[0,[0,2]])
 # web UVs in material space. Reduce apparent density where bunched to avoid shimmer.
 n=np.zeros_like(p)
 count=length/.215
 n[:,:,0]=np.linspace(0,count,len(p))[:,None]
 n[:,1,1]=np.linalg.norm(top-bottom,axis=1)/.21
 n[:,1,2]=1
 mesh=grid(edges,[count,0,0],n)
 ropes=[tube(top,.032,[.37,.31,.17])]
 if foot>.015:ropes.append(tube(bottom,.026,[.88,.42,.12]))
 for path,col,sz,step in [(top,[1.,.36,.06],[.16,.097,.097],4),(bottom,[.23,.29,.27],[.085,.055,.055],8)]:
  if path is bottom and foot<1:continue
  a=ball([0.,0.,0.],sz,col,4)
  idx=np.arange(0,256,step)
  axis=unit(np.gradient(path,axis=0)[idx]);z=unit(np.cross(axis,[0.,1.,0.]));y=np.cross(z,axis)
  A=np.stack([axis,y,z],1)
  obj=np.broadcast_to(a,(len(A),*a.shape)).copy()
  obj[:,:,:3]=a[:,:3]@A+path[idx,None,:]
  obj[:,:,3:6]=a[:,3:6]@A
  ropes.append(obj.reshape(-1,9))
 if foot>.055:
  a,b=np.meshgrid(np.linspace(0,2*pi,6),np.linspace(0,2*pi,14))
  nr=np.stack([np.sin(a),np.sin(b)*np.cos(a),np.cos(b)*np.cos(a)],-1)
  torus=grid(.012*nr+np.stack([a*0,.102*np.sin(b)-.115,.102*np.cos(b)],-1),[.88,.77,.51],nr)
  for j in range(0,256,12):
   angle=np.arctan2(bottom[j,2],bottom[j,0]);c,s=np.cos(angle),np.sin(angle)
   mat=np.array([[c,0,s],[0,1,0],[-s,0,c]])
   o=torus.copy();o[:,:3]=min(1,foot*1.33)*o[:,:3]@mat+bottom[j];o[:,3:6]=o[:,3:6]@mat;ropes.append(o)
 return mesh,np.vstack(ropes)
