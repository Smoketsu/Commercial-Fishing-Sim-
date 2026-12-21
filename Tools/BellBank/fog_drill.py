"""Build a browser-only crew exercise from matching rendered sightlines, instruments and audio."""
import json,sys,base64,subprocess
import numpy as np
from pathlib import Path
from fog_film import cuts
from PIL import Image
from io import BytesIO

out=Path(sys.argv[1])
data=np.loadtxt(out/'fog.csv',skiprows=1,delimiter=',')
def uri(kind,buf):
    return 'data:'+kind+';base64,'+base64.b64encode(buf).decode()
def sound(start,d):
    b=subprocess.check_output(['ffmpeg','-loglevel','error','-ss',str(start),'-i',str(out/'sea.wav'),'-t',str(d),'-af',f'afade=t=in:d=0.06,afade=t=out:st={d-.16}:d=0.16','-f','mp3','-b:a','128k','-'])
    return uri('audio/mpeg',b)
def instrument(t):
    im=Image.frombytes('RGBA',(1200,700),(out/'mate'/f'{int(t*5)}.rgba').read_bytes()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    buf=BytesIO();im.save(buf,'PNG')
    return uri('image/png',buf.getvalue())
shots=[]
for n,s,at,d in [(1,3,5,4),(2,9,17,4),(4,3,26,6),(5,3,32,5),(6,2,38,6),(10,3,60,5)]:
    t=cuts[n][0]+s
    row=data[25*t]
    shots.append(dict(t=t,heading=round(row[3]),speed=round(row[4],1),depth=round(row[5],1),film=sum(c[1] for c in cuts[:n])+s,
        fog=uri('image/jpeg',(out/f'mist{n}.jpg').read_bytes()),clear=uri('image/jpeg',(out/f'clear{n}.jpg').read_bytes()),sound=sound(at,d)))
panel={'shots':shots,'plot':[instrument(t) for t in [144,394,404]]}
html=Path(__file__).with_name('fog_drill.html').read_text()
(out/'Bell-Bank-Fog-Drill.html').write_text(html.replace('/*DATA*/null',json.dumps(panel,separators=(',',':'))))
