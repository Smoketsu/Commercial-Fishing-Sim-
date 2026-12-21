"""Encode actual Unity captures. Preserve wall-clock gaps, including network stalls."""
import argparse, csv, re, subprocess, tempfile
from pathlib import Path
def encode(folder, dest):
    folder=folder.resolve()
    with (folder/'frames.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    if len(rows)<2: raise ValueError('Need at least two logged frames')
    print(folder,len(rows),'frames',rows[0]['mode'],'ticks',rows[0]['tick'],'to',rows[-1]['tick'])
    expected=int(rows[-1].get('endTick','1000'))
    if int(rows[0]['tick'])>5 or int(rows[-1]['tick'])!=expected:
        raise ValueError('Incomplete run. Wait for the terminal frame.')
    if rows[0]['mode']=='SetScript':
        phases={r['phase'] for r in rows}
        if expected!=3114 or not {'Tilting','Sinking','Set','Recovering','Hauling','Landing','Secured'}<=phases:
            raise ValueError('Missing a full set-and-retrieve capture')
    if any(int(b['tick'])<=int(a['tick']) for a,b in zip(rows,rows[1:])):
        raise ValueError('Unordered captures')
    lines=['ffconcat version 1.0']
    for i,row in enumerate(rows):
        path=row['image']
        if not re.fullmatch(r'game-\d{4}\.png',path) or not (folder/path).is_file():
            raise ValueError(f'Missing capture {path}. Wait for Unity to flush.')
        lines += [f'file {path}', 'option framerate 1000']
        if i+1<len(rows):
            delta=float(rows[i+1]['elapsed'])-float(row['elapsed'])
            if delta<=0: raise ValueError('Invalid timeline')
            lines.append(f'duration {delta:.6f}')
    with tempfile.NamedTemporaryFile('w',suffix='.ffconcat',dir=folder,delete=False,encoding='ascii') as f:
        f.write('\n'.join(lines)+'\n')
    try:
        subprocess.run(['ffmpeg','-v','error','-n','-f','concat','-safe','0','-i',f.name,
                        '-vf','fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2,tpad=stop_mode=clone:stop_duration=1',
                        '-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],check=True)
    finally: Path(f.name).unlink(missing_ok=True)
    return rows[0]['station'],rows[0]['mode'],float(rows[-1]['elapsed']),rows[-1].get('run'),expected
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('host',type=Path);parser.add_argument('client',type=Path)
    args=parser.parse_args()
    a=encode(args.host,'NB20-host.mp4')
    b=encode(args.client,'NB20-client.mp4')
    if a[0]==b[0] or a[1]!=b[1] or a[3:]!=b[3:]: raise ValueError('Use opposite stations in the same run')
    subprocess.run(['ffmpeg','-n','-v','error','-i','NB20-host.mp4','-i','NB20-client.mp4',
                    '-filter_complex','[0:v]scale=960:540[l];[1:v]scale=960:540[r];[l][r]hstack=inputs=2',
                    '-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart','NB20-pair.mp4'],check=True)
    print('Elapsed seconds',a[2],b[2],'Views aligned at the start of each capture. Compare CSV ticks for exact contact timing.')
