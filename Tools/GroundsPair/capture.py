"""Run two actual Sea Trial development players, or re-encode an existing take."""
import argparse
import bisect
import csv
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import time

ROLES = ("Captain", "Navigator")
FPS = 20
CLOCK = 10_000_000  # UTC DateTime ticks per second on the same machine


def launch(exe, root, port, width):
    processes = []
    try:
        for role in ROLES:
            args = [str(exe), "-screen-fullscreen", "0", "-screen-width", str(width),
                    "-screen-height", str(width * 9 // 16), "-logFile", str(root / (role + ".log")),
                    "-groundsTake", str(root), "-groundsSeat", role, "-groundsPort", str(port)]
            proc = subprocess.Popen(args, cwd=exe.parent)
            processes.append(proc)
            if role == "Captain":
                deadline = time.monotonic() + 120
                while not (root / role / "ready").exists():
                    if proc.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Captain did not start a practice host. Check Captain.log")
                    time.sleep(.15)
        deadline = time.monotonic() + 220
        while any(p.poll() is None for p in processes):
            if time.monotonic() > deadline:
                raise RuntimeError("Take timed out. Keep both windows rendering on the desktop.")
            time.sleep(.25)
        if any(p.returncode for p in processes):
            print("Capture ended early. Checking the partial take.")
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)


def read_frames(folder):
    with (folder / "frames.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    if len(rows) < 2 or any(a["utcTicks"] >= b["utcTicks"] for a, b in zip(rows, rows[1:])):
        raise ValueError(f"Missing or non-monotonic timestamps in {folder}")
    return rows


def inspect(rows):
    errors = []
    for role, frames in rows.items():
        if not any(r["helm"] and r["nav"] == 2 for r in frames):
            errors.append(role + " did not see both stations occupied")
        if not any(r["nav"] == 0 and r["mark"] and r["helm"] for r in frames):
            errors.append(role + " did not see the retained mark after release")
    nav = rows["Navigator"]
    tests = [
        ("prompt", lambda r: r["prompt"] and not r["open"]),
        ("chart", lambda r: r["open"] and r["nav"] == 2),
        ("resolved", lambda r: r["open"] and r["confidence"] == 100),
        ("fix", lambda r: r["open"] and r["mark"]),
        ("second observation", lambda r: r["open"] and r["passes"] >= 2),
        ("intercept", lambda r: r["open"] and r["route"]),
        ("release", lambda r: r["released"] and not r["open"] and not r["nav"]),
    ]
    pos = 0
    for name, check in tests:
        pos = next((i for i in range(pos, len(nav)) if check(nav[i])), -1)
        if pos < 0:
            errors.append("Navigator did not show " + name)
            break
        print(name, "at Navigator frame", nav[pos]["frame"])
    def routes(frames):
        return {(r["mark"], r["revision"], r["routeXcm"], r["routeZcm"])
                for r in frames if r["mark"] and r["route"] and r["helm"]}
    if not routes(nav).intersection(routes(rows["Captain"])):
        errors.append("No matching mark, revision and waypoint on both screens")
    return errors


def movie(folder, rows, start, count, output):
    # Preserve actual wall time, including network delay. Hold the last
    # displayed frame across gaps. Never interpolate or manufacture a viewpoint.
    stamps = [r["utcTicks"] for r in rows]
    args = ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
            "-vcodec", "mjpeg", "-i", "-", "-an", "-c:v", "libx264", "-crf", "16",
            "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for i in range(count):
            index = bisect.bisect_right(stamps, start + i * CLOCK // FPS) - 1
            path = folder / f"{rows[index]['frame']:05d}.jpg"
            proc.stdin.write(path.read_bytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Encoding failed for " + folder.name)


def encode(root):
    rows = {role: read_frames(root / role) for role in ROLES}
    start = max(items[0]["utcTicks"] for items in rows.values())
    end = min(items[-1]["utcTicks"] for items in rows.values())
    count = (end - start) * FPS // CLOCK + 1
    if count < 2:
        raise RuntimeError("Players did not record overlapping gameplay")
    errors = inspect({role: [r for r in items if start <= r["utcTicks"] <= end]
                      for role, items in rows.items()})
    for role, items in rows.items():
        result = root / role / "result.txt"
        if not result.exists() or result.read_text(encoding="utf-8-sig") != "complete":
            errors.append(role + " did not finish cleanly")
        gap = max(b["utcTicks"] - a["utcTicks"] for a, b in zip(items, items[1:])) / CLOCK
        print(f"{role} captured {len(items)} frames, longest readback gap {gap:.3f}s")
        if gap > .5:
            errors.append(role + " has a capture gap over 500 ms")
    prefix = "Partial-" if errors else ""
    movies = [root / (prefix + role + ".mp4") for role in ROLES]
    for role, output in zip(ROLES, movies):
        movie(root / role, rows[role], start, count, output)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(movies[0]), "-i", str(movies[1]),
                    "-filter_complex", "hstack=inputs=2", "-c:v", "libx264", "-crf", "17",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(root / (prefix + "Captain-Navigator.mp4"))], check=True)
    if errors:
        raise RuntimeError("Partial videos saved. " + " / ".join(errors))
    print("Matched take. Review both videos visually before signing off.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"))
    parser.add_argument("--port", type=int, default=17883)
    parser.add_argument("--width", type=int, choices=(1280, 1600, 1920), default=1600)
    parser.add_argument("--encode", type=Path, help="Re-encode an existing take without starting Unity")
    args = parser.parse_args()
    if args.encode and not shutil.which("ffmpeg"):
        parser.error("Install ffmpeg with libx264 or use the raw recording instructions")
    if args.encode:
        return encode(args.encode.resolve())
    if not args.exe.is_file() or not 1024 <= args.port <= 65535:
        parser.error("Specify a built Sea Trial development player and a valid UDP port")
    root = Path("Build/GroundsPair", datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    root.mkdir(parents=True)
    print(root, flush=True)
    launch(args.exe.resolve(), root, args.port, args.width)
    if not shutil.which("ffmpeg"):
        print("Raw take saved. Re-run with --encode and FFmpeg on PATH.")
        errors = inspect({role: read_frames(root / role) for role in ROLES})
        if errors:
            raise RuntimeError(" / ".join(errors))
        return
    encode(root)


if __name__ == "__main__":
    main()
