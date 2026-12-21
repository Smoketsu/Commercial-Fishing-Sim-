"""Single time base for three versions. Each frame contains three full-width views."""
import base64,json,sys
from pathlib import Path
import numpy as np
out=Path(sys.argv[1])
track=np.fromfile(out/'voyage.bin','f').reshape(-1,48)
depth=np.fromfile(out/'beam.f32','f').reshape(25,1440)[12]
angles=(50+30*track[346*25:358*25,0].astype(float))%360
ranges=[[round(a)%360,round(float(depth[round(a*4)%1440]))] for a in angles]
assert len(ranges)==300
html=Path(__file__).with_suffix('.html').read_text()
video=base64.b64encode((out/'atlas.mp4').read_bytes()).decode()
(out/'Bell-Point-Review.html').write_text(html.replace('BEAM_MOVIE',video).replace('BEAM_RANGES',json.dumps(ranges)))
