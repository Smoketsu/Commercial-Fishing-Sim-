"""Self-contained chart of the full recorded voyage. No hidden school coordinates."""
import sys,json,base64
from pathlib import Path
import numpy as np
from offshore import cuts
root=Path(sys.argv[1])
src=np.fromfile(root/'voyage.bin','f').reshape(-1,48)
track=src[:,[3,5,19,15,18]].astype(float)
np.savetxt(root/'Passage.csv',np.column_stack([np.arange(len(src))/25,track]),delimiter=',',fmt='%.3f',header='seconds,east_m,north_m,heading_deg,speed_kn,depth_m',comments='')
bank=json.loads(Path('Docs/BellBank/BellBank.json').read_text())
data={k:bank[k] for k in ['land','reef','low','pair','ReefRadius','depth10m','habitat']}
data['route']=bank['routes'][1]
data['track']=track[::5].round(2).tolist()
if (len(track)-1)%5: data['track'].append(track[-1].round(2).tolist())
data['shots']=[]
offset=0
for (t,d,*_),snap in zip(cuts,[1,3,4,4,4,3,2,5]):
    frame=root/'frames'/f'{(offset+snap)*25:04}.jpg'
    data['shots'].append([t+snap,offset+snap,base64.b64encode(frame.read_bytes()).decode()])
    offset+=d
html=Path(__file__).with_name('track.html').read_text()
(root/'Outer-Rib.html').write_text(html.replace('/*EXPORT*/null',json.dumps(data,separators=(',',':'))))
