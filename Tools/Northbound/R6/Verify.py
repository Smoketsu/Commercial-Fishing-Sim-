"""Run with Python 3.10+ and NumPy from the unpacked ship folder."""
import csv
import hashlib
import json
from pathlib import Path
import struct
import numpy as np

root = Path(__file__).resolve().parent
metrics = json.loads((root/'metrics.json').read_text())

def verify(model, suffix):
    path = root/('Northbound-A2-R6'+suffix+'.glb')
    data = path.read_bytes()
    magic, version, size, header_size = struct.unpack_from('<4sIII', data)
    assert magic == b'glTF' and version == 2 and size == len(data)
    doc = json.loads(data[20:20+header_size])
    def read_buffer(idx):
        view = doc['bufferViews'][idx]
        start = 28+header_size+view.get('byteOffset',0)
        return memoryview(data)[start:start+view['byteLength']]
    def attr(idx):
        a = doc['accessors'][idx]
        t = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        return np.frombuffer(read_buffer(a['bufferView']), dtype=t).reshape(a['count'],-1)
    imgs = [read_buffer(im['bufferView']) for im in doc['images']]
    for file in ['Surface-Color.png','Surface-Normal.png','Markings.png']:
        assert (root/file).read_bytes() in imgs, file
    with (root/('Geometry'+suffix+'.csv')).open() as f:
        expected = {r['mesh']:int(r['R6 triangles']) for r in csv.DictReader(f)}
    counts = dict(bytes=size,meshes=len(doc['meshes']),primitives=0,vertices=0,triangles=0)
    relief = 0
    for mesh in doc['meshes']:
        total = 0
        for p in mesh['primitives']:
            a = {k:attr(i) for k,i in p['attributes'].items()}
            v = a['POSITION']
            ix = attr(p['indices']).reshape(-1,3)
            assert all(len(x)==len(v) and np.isfinite(x).all() for x in a.values())
            assert ix.max()<len(v)
            counts['primitives'] += 1
            counts['vertices'] += len(v)
            total += len(ix)
            if doc['materials'][p['material']]['name']=='Northbound | Grates and relief':
                relief += len(ix)//2
                uv = a['TEXCOORD_0']
                assert uv.min()>0 and uv.max()<1
                assert np.max(abs((a['NORMAL']*a['TANGENT'][:,:3]).sum(1)))<1e-6
            if mesh['name']=='Outfit - rubber_boots':
                assert v[:,0].min()>.65 and v[:,0].max()<.96
                assert v[:,1].min()>=0 and v[:,1].min()<.001
                assert v[:,2].max()<-4.31 and v[:,2].min()>-4.65
        counts['triangles'] += total
        assert expected.pop(mesh['name'])==total
    assert not expected and counts==metrics[model]['R6']
    assert relief==(60 if suffix else 124)
    print(path.name, counts, relief, 'mapped panels')
    print('SHA-256',hashlib.sha256(data).hexdigest())

if __name__=='__main__':
    verify('full','')
    verify('exterior','-Exterior')
