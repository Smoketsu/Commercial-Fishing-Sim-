"""Portable, skinned glTF review copies. Run from Tools/Marine with an output directory."""
import sys,json,struct,math
import numpy as np
from pathlib import Path
src=Path('../../Assets/Minnow/Marine/Art');dest=Path(sys.argv[1]);dest.mkdir(parents=True,exist_ok=True)
for variant,length,hz in [('Mackerel',.34,2.7),('Herring',.222,3.4),('Pollock',.51,1.8),('Cod',.66,1.45),('Halibut',1.07,.83),
 ('AtlanticMackerel',.37,2.42),('AtlanticHerring',.26,3.08),('AtlanticPollock',.61,1.52),
 ('AtlanticCod',.72,1.21),('AtlanticHalibut',1.155,.68)]:
 name=variant.removeprefix('Atlantic')
 with open(src/(variant+'.bytes'),'rb') as stream:
  n,m=struct.unpack('<ii',stream.read(8))
  b=np.fromfile(stream,'<f4',42).reshape(14,3)
  v=np.fromfile(stream,'<f4',n*9).reshape(n,9)
  tri=np.fromfile(stream,'<i4',m*4).reshape(m,4)
 blob=bytearray();views=[];acc=[];nodes=[];animations=[]
 def view(data):
  while len(blob)%4:blob.append(0)
  views.append(dict(buffer=0,byteLength=len(data),byteOffset=len(blob)));blob.extend(data);return len(views)-1
 def accessor(ar,kind,integer=False):
  a=np.ascontiguousarray(ar,dtype='<u2' if integer else '<f4')
  item=dict(bufferView=view(a.tobytes()),componentType=5123 if integer else 5126,count=len(a),type=kind)
  if not integer and kind in ('SCALAR','VEC3'):
   item.update(min=np.atleast_1d(a.min(axis=0)).tolist(),max=np.atleast_1d(a.max(axis=0)).tolist())
  acc.append(item);return len(acc)-1
 nodes.append(dict(name=variant,mesh=0,skin=0))
 labels='Collar Spine1 Spine2 Spine3 Spine4 Spine5 Peduncle Fork Jaw GillR GillL FinR FinL Barbel'.split()
 jw=np.zeros((n,4));weights=np.zeros((n,4))
 for i,x in enumerate(v[:,0]):
  ix=int(v[i,8])
  if ix>=0:jw[i,0]=ix;weights[i,0]=1;continue
  j=np.clip(np.searchsorted(b[:8,0],x)-1,0,6)
  f=np.clip((x-b[j,0])/(b[j+1,0]-b[j,0]),0,1)
  jw[i,:2]=[j,j+1];weights[i,:2]=[1-f,f]
 v[:,0]-=.5;b[:,0]-=.5;v[:,7]=1-v[:,7]
 b*=length;v[:,:3]*=length
 for i,p in enumerate(b):
  parent=0 if i>=8 else i-1
  node=dict(name=labels[i],translation=(p-b[parent] if i else p).tolist())
  if i:nodes[parent+1].setdefault('children',[]).append(i+1)
  nodes.append(node)
 for index,x,title in [(8,.005,'Hook'),(3,.48,'Midbody'),(1,.28,'Cradle A'),(5,.72,'Cradle B'),(7,.921,'Tail')]:
  nodes[index+1].setdefault('children',[]).append(len(nodes))
  nodes.append(dict(name=title,translation=([length*(x-.5),0,0]-b[index]).tolist()))
 inv=np.tile(np.eye(4),(14,1,1));inv[:,3,:3]=-b
 skin=dict(joints=list(range(1,15)),inverseBindMatrices=accessor(inv,'MAT4'),skeleton=1)
 mat=[dict(name=title,doubleSided=True,alphaMode='BLEND' if i==1 else 'OPAQUE',
  pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),baseColorFactor=[1,1,1,.85 if i==1 else 1],roughnessFactor=rough,metallicFactor=.045)) for i,(title,rough) in enumerate([('Skin',.32),('Fin membrane',.51),('Eye',.06)])]
 attrs=dict(POSITION=accessor(v[:,:3],'VEC3'),NORMAL=accessor(v[:,3:6],'VEC3'),TEXCOORD_0=accessor(v[:,6:8],'VEC2'),JOINTS_0=accessor(jw,'VEC4',True),WEIGHTS_0=accessor(weights,'VEC4'))
 mesh=dict(name=variant,primitives=[dict(attributes=attrs,indices=accessor(tri[tri[:,3]==i,:3].flatten(),'SCALAR',True),material=i) for i in range(3)])
 for action,pace,amp,steer in [('Cruise',1,.78,0),('Bank',1,.85,4),('Startle',1.4,1.55,-5),('Burst',1.5,1.48,0),('Tire',.72,.48,0),('Recover',.71,.72,0),('Land',1.22,1.36,0),('Carry',.84,.41,0),('Settle',.81,1.1,0)]:
  ani=dict(name=action,samplers=[],channels=[]);animations.append(ani)
  u=np.linspace(0,1,61);phase=u*4*np.pi;times=accessor(u*2/(hz*pace),'SCALAR')
  env=1-u if action in ('Settle','Tire','Land') else (.25+.75*u if action=='Recover' else 1)
  for j in range(14):
   axis=1
   if j<8:
    axis=2 if name=='Halibut' else 1
    a=amp*env*(.35+.19*j+.12*j*j)*np.sin(phase-j*.78)+steer*np.sin(np.pi*u)**2
    if name in ('Cod','Halibut'):
     r=max(0,j-1);flat=name=='Halibut'
     angle=.07+.16*r+.14*r*r if flat else .16+.32*r+.26*r*r
     a=amp*env*angle*np.sin(phase-j*(.68 if flat else .76))
     if not flat:a+=steer*j*.16*np.sin(np.pi*u)**2
   elif j==8:a=1.8*env*(1+np.sin(phase*.5));axis=2
   elif j<=10:a=(-1 if j==9 else 1)*env*(1+np.sin(phase*.5))*2.5
   elif j<13:a=(-1 if j==11 else 1)*env*(6+6*np.cos(phase*.5))*amp;axis=2 if name=='Halibut' else 1
   else:a=env*6*np.sin(phase*.5);axis=0
   if name in ('Cod','Halibut') and j in (11,12):a*=.46
   if name=='Halibut' and j==12:a*=.08
   qr=np.zeros((len(u),4));qr[:,axis]=np.sin(np.deg2rad(a)/2);qr[:,3]=np.cos(np.deg2rad(a)/2)
   ani['samplers'].append(dict(input=times,output=accessor(qr,'VEC4')))
   ani['channels'].append(dict(sampler=j,target=dict(node=j+1,path='rotation')))
 tex=view((src/(variant+'.png')).read_bytes())
 gltf=dict(asset=dict(version='2.0',generator='Minnow 1.8'),scene=0,scenes=[dict(nodes=[0,1])],nodes=nodes,meshes=[mesh],skins=[skin],materials=mat,
  images=[dict(bufferView=tex,mimeType='image/png')],textures=[dict(source=0)],animations=animations,
  accessors=acc,bufferViews=views,buffers=[dict(byteLength=len(blob))])
 doc=json.dumps(gltf,separators=(',',':')).encode()
 doc+=b' '*(-len(doc)%4);blob.extend(b'\0'*(-len(blob)%4))
 (dest/(variant+'.glb')).write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(doc)+len(blob),len(doc),b'JSON')+doc+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
