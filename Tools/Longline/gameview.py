"""Package the Game view frames in a Unity evidence directory. No synthetic imagery or audio."""
from pathlib import Path
import csv, math, shutil, subprocess, sys, wave

def encoder():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
    except ImportError as exc:
        raise SystemExit("Install FFmpeg or run python -m pip install imageio-ffmpeg, then retry.") from exc
    return get_ffmpeg_exe()


def pack(root):
    with (root/'frames.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows)<2:
        raise ValueError("Capture at least two Game view frames")
    ts=[float(row['seconds']) for row in rows]
    intervals=[b-a for a,b in zip(ts,ts[1:])]
    if not all(math.isfinite(t) and 0<=t<=180 for t in ts) or any(v<=0 for v in intervals):
        raise ValueError("Invalid real-time clock in capture")
    if 'white288' in rows[0]:
        bad=sum(max(int(r['white288']),int(r['black288']))>259 for r in rows)
        if bad:
            print(f'Inspect lighting. {bad}/{len(rows)} frames are nearly white or black.')
        print(f"Last frame {rows[-1]['stage']}, {rows[-1]['returned']} returned, {rows[-1]['iced']} iced")
    frames=['ffconcat version 1.0']
    for i,row in enumerate(rows):
        filename=f'{i:05}.jpg'
        if int(row['frame'])!=i or not (root/filename).is_file():
            raise ValueError(f"Missing or reordered image {filename}")
        frames+=[f"file '{filename}'","option framerate 1000"]
        if i<len(intervals):
            frames.append(f"duration {intervals[i]:.6f}")
    (root/'frames.ffconcat').write_text("\n".join(frames)+"\n",encoding='ascii')
    cmd=[encoder(),'-hide_banner','-loglevel','error','-n','-f','concat','-safe','0','-i','frames.ffconcat']
    audio=root/'listener.wav'
    audible=False
    if audio.exists():
        with wave.open(str(audio),'rb') as w:
            seconds=w.getnframes()/w.getframerate()
            audible=any(w.readframes(w.getnframes()))
        if abs(seconds-ts[-1])>.35:
            print(f'Check audio sync. WAV {seconds:.2f} s and frame timestamps {ts[-1]:.2f} s.')
    if audible:
        cmd+=['-ss',str(ts[0]),'-i','listener.wav','-c:a','aac','-b:a','160k']
    else:
        print('NO GAME AUDIO. Verify separately. No replacement audio will be added.')
    cmd+=['-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-fps_mode','vfr','-c:v','libx264','-pix_fmt','yuv420p',
          '-bf','0','-crf','16','-t',str(ts[-1]-ts[0]+.01),'-movflags','+faststart','GameView.mp4']
    subprocess.run(cmd,cwd=root,check=True)
    print(f"{root/'GameView.mp4'} | {len(rows)} source frames | longest gap {max(intervals):.3f} s")

if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('python Tools/Longline/gameview.py "<Unity capture folder>"')
    pack(Path(sys.argv[1]).resolve())
