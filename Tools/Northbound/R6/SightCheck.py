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


import numpy as np,csv
rows=[]
for name,file in [('A2 R6',pathlib.Path(__file__).with_name('Northbound-A2-R6.glb'))]:
 t,g=read(file)
 mask=(g!='Glass - bridge')&(g!='Crew - Skipper')&(t[:,:,0].max(1)>8.6)&(t[:,:,2].max(1)>-1.2)
 t=t[mask];g=g[mask]
 a,b,c=t.transpose(1,0,2);ab=b-a;ac=c-a
 def ray(e,dest,labels):
  D=np.array(dest)-e;h=np.cross(D,ac);dot=lambda A,B:np.einsum('ij,ij->i',A,B)
  det=dot(ab,h);I=1/np.where(abs(det)>1e-10,det,1);s=e-a;u=I*dot(s,h);q=np.cross(s,ab);v=I*(q*D).sum(1);r=I*dot(ac,q)
  r=np.where((abs(det)>1e-10)&(u>=0)&(v>=0)&(u+v<=1)&(r>.001)&(r<.999),r,2)
  return 'clear' if min(r)>=1 or g[r.argmin()] in labels else g[r.argmin()]
 for y in [1.95,-1.96]:
  for dz in [1.47,1.63,1.81]:
   e=np.array([8.96,y,3.15+dz])
   row=[name,y,dz]+[ray(e,p,ok) for p,ok in [([20,6.3,-1.19],['Line']),([19.5,5,2.94],['Block','Hauling gear','Hauler - guide and drum']),([19.13,1.98,.946],['Table']),([17.88,1.54,1.646],['Crew - Brake']),([21.55,2,.23],[])]]
   print(row);rows.append(row)
with open(pathlib.Path(__file__).with_name('Sightlines.csv')) as source:
 expected = [row for row in csv.reader(source) if row[0]=='A2 R6']
assert len(rows)==len(expected)==6
assert [[str(x) for x in row] for row in rows]==expected
