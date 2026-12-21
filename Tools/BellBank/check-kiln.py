"""Exercise the final encoded crossing. The bright beam crosses two clear panes above the roofs."""
import csv,subprocess,sys
from pathlib import Path
import numpy as np

def energy(path,x):
    cmd=['ffmpeg','-loglevel','error','-threads','3','-i',str(path),'-vf',
        f'crop=60:110:{x}:130,format=gray','-fps_mode','passthrough','-f','rawvideo','-']
    data=np.frombuffer(subprocess.check_output(cmd),'u1').reshape(300,110,60)
    band=data[145:175].astype(float)
    # Follow the brightest row per column, subtracting the local sky level.
    return np.median(band.max(axis=1)-np.median(band,axis=1),axis=1)

old,now=map(Path,sys.argv[1:3])
with (now.parent/'Kiln.csv').open('w',newline='') as f:
    csvlog=csv.writer(f)
    csvlog.writerow(['frame','time_seconds','left_x','before_contrast','after_contrast'])
    for x in [68,380]:
        a=energy(old,x);b=energy(now,x)
        change=lambda v:abs(np.diff(v)).max()
        print(f'Columns {x}–{x+59}  |  minimum beam contrast {a.min()} to {b.min()}  |  largest adjacent step {change(a)} to {change(b)}')
        for i,(v,w) in enumerate(zip(a,b),start=145):
            csvlog.writerow([i,i/25,x,v,w])
        assert b.min()>12 and change(b)<change(a)*.35, 'Review crossing'
