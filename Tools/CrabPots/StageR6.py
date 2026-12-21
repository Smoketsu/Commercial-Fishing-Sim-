"""Convert the pinned Northbound R6 working deck for the disposable LAN scene."""
import hashlib, json, struct, sys
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parent
source=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'Northbound/R6/Northbound-A2-R6.glb'
out=Path(sys.argv[2]) if len(sys.argv)>2 else root/'Northbound.deck.bytes'
blob=source.read_bytes()
if hashlib.sha256(blob).hexdigest()!='c43685e48af92d29dff79d581c29326ffe865edcb6aa2c2a4267ff0ad72fe6d0':
    raise ValueError('Expected the full Northbound-A2-R6.glb from the Northbound R6 unpacker')
size=struct.unpack_from('<I',blob,12)[0]
doc=json.loads(blob[20:20+size])
def data(index):
    view=doc['bufferViews'][index]
    start=28+size+view.get('byteOffset',0)
    assert 'byteStride' not in view
    return memoryview(blob)[start:start+view['byteLength']]
def read(i):
    a=doc['accessors'][i]
    dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
    return np.frombuffer(data(a['bufferView']),dtype,offset=a.get('byteOffset',0)).reshape(a['count'],-1)
def pack(fmt,*x):
    return struct.pack('<'+fmt,*x)
# Keep the deck, the outer house, gear outside the sweep, and one template for each station.
include={'Bridge','Bridge outfit','Crew - Brake','Crew - Hook','Control','Deck','Deck - recovery fittings',
         'Deck - washdown','Deck fittings','Forecastle','Glass - bridge','House','House - exterior trim',
         'House - portholes and vents','Hull - formed plates','Hull - strakes','Main deck','Mast - signal gear',
         'Rack','Rack - lashings and floats','Rail','Receiver - lid hinges','Receiving hatch','Sorting',
         'Sorting - splash guards','Table','Outfit - lifebuoy'}
items={}
for mesh in doc['meshes']:
    name=mesh['name']
    if name not in include: continue
    for part in mesh['primitives']:
        attr={a:read(i) for a,i in part['attributes'].items()}
        xyz=attr['POSITION']*[1,1,-1]
        norm=attr['NORMAL']*[1,1,-1]
        uv=attr.get('TEXCOORD_0',np.zeros((len(xyz),2)))*[1,-1]+[0,1]
        tri=read(part['indices']).reshape(-1,3)[:,[0,2,1]]
        mat=doc['materials'][part['material']]['pbrMetallicRoughness']
        tex=mat.get('baseColorTexture',{}).get('index',-1)
        tex=doc['textures'][tex]['source'] if tex>=0 else -1
        rgba=attr.get('COLOR_0')
        rgb=rgba[:,:3]/255. if rgba is not None else np.ones((len(xyz),3))
        rgb=rgb*np.asarray(mat.get('baseColorFactor',[1,1,1,1]))[:3]
        # Quantized diffuse lighting for the HDRP unlit review material.
        diffuse=.53+.26*norm[:,1]+.42*np.maximum(0,norm@[-.51,.72,-.47])
        color=np.clip(rgb*diffuse[:,None],0,1)
        code=np.round(color[tri].mean(axis=1)**.4545*12).astype(int)
        if name.startswith('Crew'): code=np.round(rgb[tri].mean(axis=1)**.4545*12).astype(int)
        group={'Crew - Brake':1,'Crew - Hook':2}.get(name,0)
        unique,ids=np.unique(code,axis=0,return_inverse=True)
        vertices=np.hstack([xyz,uv]).astype('<f4')
        for index,c in enumerate(unique):
            key=(group,tex,*c.tolist())
            items.setdefault(key,[]).append(vertices[tri[ids.ravel()==index].ravel()])
images=sorted(set(k[1] for k in items if k[1]>=0))
total=0
with out.open('wb') as f:
    f.write(b'NB06'+pack('i',len(images)))
    for i in images:
        image=data(doc['images'][i]['bufferView'])
        f.write(pack('ii',i,len(image))); f.write(image)
    f.write(pack('i',len(items)))
    for key,arrays in sorted(items.items()):
        v=np.concatenate(arrays)
        assert len(v)%3==0 and np.isfinite(v).all()
        f.write(pack('6i',*key,len(v))); f.write(v.tobytes())
        total+=len(v)//3
print(out, total, 'triangles,',len(items),'groups,',len(images),'textures')
