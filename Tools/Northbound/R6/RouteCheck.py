import numpy as np,struct,pathlib,json,sys
def read(p):
 b=pathlib.Path(p).read_bytes();n=struct.unpack_from('<I',b,12)[0]
 d=json.loads(b[20:20+n]);ts=[];gs=[]
 def get(i):
  a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
  return np.frombuffer(b,{5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],count=a['count']*(3 if a['type']=='VEC3' else 1),offset=n+28+v['byteOffset']+a.get('byteOffset',0))
 for mesh in d['meshes']:
  for prim in mesh['primitives']:
   points=get(prim['attributes']['POSITION']).reshape(-1,3)
   xyz=(points[get(prim['indices'])] if 'indices' in prim else points).reshape(-1,3,3)
   ts.append(xyz[:,:,[2,0,1]]*np.array([-1.,1.,1.]));gs.extend([mesh['name']]*len(xyz))
 return np.concatenate(ts),np.array(gs)
t,g=read(pathlib.Path(__file__).with_name('Northbound-A2-R6.glb'))
lo=t.min(1);hi=t.max(1)
routes=[
('Port passage',0,[[25.37,-3.38],[11,-3.38],[1.44,-3.38],[.67,-3.34],[.67,-2.0]]),
('Bow to port',0,[[26.05,-1.62],[25.38,-1.62],[25.38,-3.38]]),
('Rack crossing',0,[[10.9,1.86],[10.9,-3.38]]),
('Mess to bunk exit',0,[[10.9,0],[.675,0],[.675,-2]]),
('Rail to intake',0,[[21.79,1.45],[22.24,1.21],[22.78,.82],[23.4,.82]]),
('Runner to intake',0,[[21.71,2.57],[22.38,2.64],[22.68,2.07]]),
('Refused basket',0,[[22.68,2.07],[22.72,3.29],[23.06,3.29]]),
('Sort to wells',-2.85,[[24.01,0],[16.47,0]]),
('Lower passage',-2.85,[[30.10,-1.59],[30.10,0],[11.,0],[10.99,2.82]]),
('Bridge landing',3.15,[[8.85,1.72],[8.85,1.16],[7.38,1.08],[7.31,-.6],[5.79,-.6],[5.79,-1.65]])]
def measure(points,z):
 q=(hi[:,2]>z+.099)&(lo[:,2]<z+1.84)
 # no extrapolation of sloped upper stairs across all levels
 if z==3.15:q&=g!='Crew - Skipper'
 if points[0] in [[21.71,2.57],[22.68,2.07]]:q&=g!='Crew - Runner'
 A=lo[q,:2];B=hi[q,:2];labels=g[q]
 out=[]
 for a,b in zip(points,points[1:]):
  x=np.minimum(a,b)-1.18;y=np.maximum(a,b)+1.18
  ok=np.all((B>x)&(A<y),1);aa=A[ok];bb=B[ok];ll=labels[ok]
  for p in np.linspace(a,b,1+int(np.ceil(np.linalg.norm(np.subtract(b,a))/.025))):
   d=np.maximum(np.maximum(aa-p,p-bb),0);ds=np.sum(d*d,1);j=ds.argmin()
   out.append([np.sqrt(ds[j]),list(p),ll[j]])
 return min(out),[x for x in out if x[0]<.282][::12]
import csv
with open(pathlib.Path(__file__).with_name('Clearance.csv')) as f:
 rows=list(csv.DictReader(f))
for (name,z,points),row in zip(routes,rows,strict=True):
 (d,pos,near),_=measure(points,z)
 assert name==row['route'] and abs(float(row['minimum_radial_gap_m'])-d)<.001
 print(name,round(float(d),3),near)
