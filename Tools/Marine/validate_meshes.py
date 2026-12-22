from pathlib import Path
from PIL import Image
import numpy as np
import struct
src=Path('../../Assets/Minnow/Marine/Art')
for f in sorted(src.glob('*.bytes')):
 with open(f,'rb') as stream:
  n,m=struct.unpack('<ii',stream.read(8))
  b=np.fromfile(stream,'<f4',42).reshape(14,3)
  v=np.fromfile(stream,'<f4',n*9).reshape(n,9)
  t=np.fromfile(stream,'<i4',m*4).reshape(m,4)
  assert not stream.read()
 assert np.isfinite(v).all() and np.isfinite(b).all()
 assert t[:,:3].min()>=0 and t[:,:3].max()<n and set(t[:,3])<=set(range(3))
 assert (v[:,8]>=-1).all() and (v[:,8]<14).all()
 assert (v[:,6:8]>=0).all() and (v[:,6:8]<=1).all()
 assert abs(np.ptp(v[:,0])-1)<.012
 assert np.min(np.linalg.norm(v[:,3:6],axis=1))>.95, f
 if not ('Shoal' in f.name or 'Tray' in f.name): # lighter versions share the detailed fish's skin
  assert Image.open(f.with_suffix('.png')).size==(1536,1024)
 print(f.stem, n, 'vertices',m,'triangles', 'length %.4f'%np.ptp(v[:,0]))
