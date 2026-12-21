"""One uncut turn of the Bell Point optic from the night trial's helm."""
import sys
sys.argv.append('--night')
import passage as p
from night_film import cuts,gaze

frames=p.root/sys.argv[3]
frames.mkdir(exist_ok=True)
for i in range(300):
    target=frames/f'{i:04d}.jpg'
    if not target.exists():
        p.camera(25*346+i,*gaze(cuts[3],min(i,200))).save(target,quality=96,subsampling=0)
    if i%50==0:print(i,flush=True)
