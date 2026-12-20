"""Portable comparison. Pass the new review folder, with previous JPGs under old/."""
import base64,json,sys
from pathlib import Path
folder=Path(sys.argv[1])
def pack(name):return base64.b64encode((folder/name).read_bytes()).decode()
views=('Arrival','Offshore','Helm','Water','Town','Traffic','Fog')
photos={k:pack('Bell-Quay-'+k+'.jpg') for k in views}
for key in views[:5]:
    old=folder/'old'/('Bell-Quay-'+key+'.jpg')
    if old.exists():photos['old'+key]=pack(old.relative_to(folder))
page=Path(__file__).with_suffix('.html').read_text()
tokens={'AIR':pack('air.bin'),'NOISE':pack('air.r8'),'BOATS':(folder/'tender.json').read_text(),'SURFACE':pack('surface.bin'),'PHOTOS':json.dumps(photos),'MESH':pack('Port.bin'),'POSES':pack('shift.bin'),'PARTS':(folder/'shift.json').read_text()}
for key,value in tokens.items():page=page.replace('__'+key+'__',value)
(folder/'Bell-Quay-Air.html').write_text(page)
