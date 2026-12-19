import json,numpy as np,sys
b=json.load(open(sys.argv[1]))
tri=np.array([p for part in b.values() for c,pts in part["faces"].items() if c!='30617B' for p in pts]).reshape(-1,3,3)[:,:,[0,2,1]]
a,b,c=tri.transpose(1,0,2);e=b-a;f=c-a
def hit(o,d):
 q=np.cross(d,f);dd=(e*q).sum(1);inv=1/np.where(abs(dd)>1e-8,dd,np.inf)
 s=o-a;u=(s*q).sum(1)*inv;r=np.cross(s,e);v=(r*d).sum(1)*inv;t=(r*f).sum(1)*inv
 return np.any((u>=0)&(v>=0)&(u+v<=1)&(t>.001)&(t<1))
for x,z,h in [(0,-96,1),(-13,-3,-1),(13,-3,-1),(13,42,-1),(22,13,-1)]:
 print(x,z)
 for px,py,pz in [(-36,14,-47),(30,10,-55),(45,15,-42),(-20,9,-92)]:
  X,Z=(px-x)*h,(pz-z)*h-2.57
  print(round(np.degrees(np.arctan2(X,Z)),1),[sum(not hit([0,y,2.57],[X,py*i/5-.8-y,Z]) for i in range(1,6)) for y in [1.47,1.63,1.81]])
