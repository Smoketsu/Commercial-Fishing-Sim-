"""Windows Unity player harness. Python 3.9+, FFmpeg for film only. Does not build the games."""
import argparse
import csv
import json
import math
from pathlib import Path
import shutil
import statistics
import subprocess
import time

ROLES = ("Skipper", "Mate", "Engineer", "Winch", "Processor", "Packer")

def summary(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    times = sorted(float(r["elapsed_ms"]) for r in rows)
    if not times or sum(times) < 59990 or min(times) <= 0:
        raise ValueError(f"Incomplete or invalid frame intervals in {path}")
    def percentile(p):
        return times[math.ceil(len(times)*p/100)-1]
    def median(key):
        values = [float(row[key]) for row in rows if float(row[key]) > 0]
        return statistics.median(values) if values else None
    return dict(frames=len(times), elapsed_s=sum(times)/1000, fps=1000/statistics.mean(times),
                p50_ms=percentile(50), p95_ms=percentile(95), p99_ms=percentile(99),
                over_50_ms=sum(t > 50 for t in times), first_tick=int(rows[0]["tick"]),
                last_tick=int(rows[-1]["tick"]), max_boxes=max(int(r["boxes"]) for r in rows),
                medians={k:median(k) for k in ("cpu_ms","main_ms","wait_ms","render_ms","gpu_ms","draw_calls","setpass","triangles","texture_bytes")})

def log(path):
    return path.read_text(encoding="utf-8",errors="replace") if path.is_file() else ""

def wait_for(processes, logs, test, seconds):
    end = time.monotonic()+seconds
    while time.monotonic() < end:
        for proc, path in zip(processes,logs):
            if proc.poll() is not None:
                raise RuntimeError(f"Player exited. Check {path}")
        content = [log(p) for p in logs]
        if any("VESSEL ABORT" in t or "B31 INCOMPLETE" in t or "Exception:" in t for t in content):
            raise RuntimeError(f"Run failed. Inspect {logs[0].parent}")
        if test(content):
            return
        time.sleep(.5)
    raise TimeoutError(f"Player timeout. Inspect {logs[0].parent}")

def play(player, out, film, count, heron, without=""):
    # without: comma-separated scene parts for the player to switch off, such as "sea,shadows".
    if not player.is_file() or not player.with_name(player.stem+"_Data").is_dir():
        raise ValueError(f"Supply a built Unity player and data folder for {player}")
    roles = ROLES[:count] if heron else ["Minnow"+str(i+1) for i in range(count)]
    mode = "film" if film else "profile"
    width, height = (800,450) if film else (1920,1080)
    processes, logs = [], []
    try:
        for i,name in enumerate(roles):
            logs.append(out/(name+".log"))
            cmd=[str(player),"-screen-fullscreen","0","-screen-width",str(width),
                 "-screen-height",str(height),"-logFile",str(logs[-1]),
                 "-vesselRun",mode,str(count),str(i),str(out/name)]
            if without:
                cmd += ["-vesselWithout", without]
            processes.append(subprocess.Popen(cmd,cwd=str(player.parent)))
            wait_for(processes,logs,lambda t: f"VESSEL READY {i}" in t[-1],150)
            if heron and f"B31 ready {name}" not in log(logs[-1]):
                raise RuntimeError("Seat order mismatch. See "+str(logs[-1]))
            print(name,"ready",flush=True)
        if heron and count==6:
            wait_for(processes,logs,lambda t:"B31 PASS tick" in t[0],300)
            print(next(x for x in log(logs[0]).splitlines() if "B31 PASS tick" in x))
        if film:
            time.sleep(2)
        else:
            wait_for(processes,logs,lambda t:all("VESSEL PROFILE COMPLETE" in x for x in t),240)
            data={r:summary(out/r/"frames.csv") for r in roles}
            (out/"summary.json").write_text(json.dumps(data,indent=2),encoding="utf8")
            print(json.dumps(data,indent=2))
    finally:
        # Request a clean exit only from players launched here. Keep all logs and raw images.
        for role in reversed(roles[:len(processes)]):
            folder=out/role
            if folder.is_dir():
                (folder/"stop").touch()
        deadline=time.monotonic()+12
        for proc in reversed(processes):
            try:
                proc.wait(timeout=max(.1,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.terminate()

def assemble(out):
    # One file per real rendered sample, named by host drill tick. Trim to the
    # common interval and hold the last image between samples. No interpolation.
    sources=[sorted((out/r).glob("*.jpg")) for r in ROLES]
    if any(len(files)<2 for files in sources):
        raise ValueError("Need all six seat folders with captured Unity frames")
    ticks=[[int(f.stem) for f in frames] for frames in sources]
    first=max(t[0] for t in ticks)
    last=min(t[-1] for t in ticks)
    if last<=first:
        raise ValueError("The six seats do not overlap")
    report={"first_tick":first,"last_tick":last,"seats":{}}
    ff=["ffmpeg","-loglevel","error","-y"]
    videos=[]
    for role,files,ts in zip(ROLES,sources,ticks):
        report["seats"][role]={"frames":len(files),"largest_gap_ticks":max(b-a for a,b in zip(ts,ts[1:]))}
        video=out/(role+".mp4")
        videos.extend(["-i",str(video)])
        enc=ff+["-f","image2pipe","-framerate","12","-vcodec","mjpeg","-i","-",
                "-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","17","-movflags","+faststart",str(video)]
        with subprocess.Popen(enc,stdin=subprocess.PIPE) as process:
            idx=0
            for frame in range(1+(last-first)*12//50):
                tick=first+frame*50/12
                while idx+1<len(ts) and ts[idx+1]<=tick:
                    idx+=1
                process.stdin.write(files[idx].read_bytes())
            process.stdin.close()
            if process.wait():
                raise RuntimeError("FFmpeg encode failed for "+role)
    grid="".join(f"[{i}:v]scale=640:360,setsar=1[v{i}];" for i in range(6))
    grid+="[v0][v1][v2][v3][v4][v5]xstack=inputs=6:layout=0_0|640_0|1280_0|0_360|640_360|1280_360:shortest=1[v]"
    subprocess.run(ff+videos+["-filter_complex",grid,"-map","[v]","-c:v","libx264","-crf","18",
                   "-pix_fmt","yuv420p","-movflags","+faststart",str(out/"Six-Seats.mp4")],check=True)
    (out/"capture.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["film","profile","assemble"])
    p.add_argument("output",type=Path)
    p.add_argument("--build",type=Path,default=Path("Build"))
    p.add_argument("--seats",type=int,choices=[1,6],default=6)
    p.add_argument("--boat",choices=["both","heron","minnow"],default="both")
    p.add_argument("--without",default="",help="Blue Heron parts to switch off: sea,shadows,lamps,glass,hull,hud")
    args=p.parse_args()
    if args.without and (args.mode!="profile" or args.boat!="heron"):
        p.error("--without needs profile and --boat heron")
    root=args.output.resolve()
    build=args.build.resolve()
    if args.mode in ("film","assemble") and not shutil.which("ffmpeg"):
        p.error("Install FFmpeg with libx264 on PATH")
    if args.mode!="assemble":
        root.mkdir(parents=True,exist_ok=False)
    if args.mode=="profile":
        for boat,exe in [("minnow","SeaTrial/Minnow.exe"),("heron","BlueHeron/BlueHeron.exe")]:
            if args.boat in ("both",boat):
                (root/boat).mkdir()
                play(build/exe,root/boat,False,args.seats,boat=="heron",args.without)
    else:
        if args.mode=="film":
            play(build/"BlueHeron/BlueHeron.exe",root,True,6,True)
        assemble(root)
