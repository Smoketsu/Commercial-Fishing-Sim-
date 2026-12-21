"""Encode only Unity Game view captures, preserving elapsed time and dropped frames."""
import subprocess, sys, csv, math
from pathlib import Path

def encode(root):
    with (root/'frames.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if len(rows)<2:raise ValueError('Need at least two recorded frames')
    times=[float(row['seconds']) for row in rows]
    if not all(math.isfinite(t) and 0<=t<=60 for t in times):raise ValueError('Invalid time')
    lines=['ffconcat version 1.0']
    for i,row in enumerate(rows):
        name=f'{i:05}.jpg'
        if int(row['frame'])!=i or not (root/name).is_file():raise ValueError(f'Check {name}')
        lines.extend([f"file '{name}'",'option framerate 1000'])
        if i+1<len(rows):
            dt=times[i+1]-times[i]
            if dt<=0:raise ValueError('Non-monotonic clock')
            lines.append(f'duration {dt:.6f}')
    (root/'gameview.ffconcat').write_text('\n'.join(lines)+'\n',encoding='ascii')
    subprocess.run(['ffmpeg','-v','error','-n','-f','concat','-safe','0','-i','gameview.ffconcat',
        '-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-fps_mode','vfr','-c:v','libx264','-crf','17',
        '-pix_fmt','yuv420p','-movflags','+faststart','GameView.mp4'],cwd=root,check=True)
    print(root/'GameView.mp4',len(rows),'frames',round(times[-1]-times[0],2),'seconds')
if __name__=='__main__':encode(Path(sys.argv[1]).resolve())
