"""Build a self-contained timing drill using the recorded night approach."""
import base64,csv,json,sys,subprocess
from pathlib import Path
out=Path(sys.argv[1])
with (out/'buyer.csv').open() as f:
    rows=[r for r in csv.DictReader(f) if 392<=float(r['seconds'])<411]
assert len(rows)==475 and int(rows[0]['left'])==899
track=[[float(r['speed']),round(float(r['east'])-233,2),abs(float(r['north'])-300)<=12] for r in rows]
subprocess.run(['ffmpeg','-y','-loglevel','error','-framerate','25','-start_number','875',
    '-i',str(out/'film'/'%04d.jpg'),'-frames:v','475','-vf','scale=896:504','-c:v','libx264',
    '-threads','4','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'approach.mp4')],check=True)
def embed(p):return base64.b64encode(Path(p).read_bytes()).decode()
html=Path(__file__).with_name('last_call.html').read_text()
(out/'Bell-Quay-Last-Call.html').write_text(html.replace('TRACK_DATA',json.dumps(track))
    .replace('VIDEO_DATA',embed(out/'approach.mp4')).replace('BELL_DATA',embed('Assets/Minnow/Resources/FieldAudio/Bell.wav')))
