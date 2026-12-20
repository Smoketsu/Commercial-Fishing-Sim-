from pathlib import Path
import numpy as np,gzip,struct
m={}
with gzip.open(Path(__file__).resolve().parents[3]/'Assets/Minnow/Art/BlueHeron.bytes') as f:
 assert f.read(4)==b'B3M1'
 while n:=f.read(1)[0]:
  k=f.read(n).decode()
  x,y,z,l=struct.unpack('<fffi',f.read(16))
  d=np.frombuffer(f.read(l*18),'3f,3i1,3u1')
  a=np.c_[d['f0'],d['f1']/127,d['f2']/255].astype('f')
  m[k]=(a,np.array([x,y,z]))
  if __name__=='__main__' and (k[0].isdigit() or 'Plan' in k or k=='liner'):print(k,l,(a[:,:3].min(0)).round(2),(a[:,:3].max(0)).round(2))
 assert f.read(4)==b'UV32'
 image_bytes=f.read(struct.unpack('<I',f.read(4))[0])
 uvs={k:np.frombuffer(f.read(4*len(data)),'<u2').astype('f').reshape(-1,2)/65535 for k,(data,_) in m.items()}
