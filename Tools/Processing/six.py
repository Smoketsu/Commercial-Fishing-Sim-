"""Launch six independent Heron Windows development players on loopback. No pip packages."""
import argparse
import csv
from pathlib import Path
import subprocess
import time

from take import check
from movie import assemble

ROUTES = ("manual", "powered", "recovery")


def verify(root, route, capture):
    expected = 116000 if route == "recovery" else 120000
    host = root / "P1.log"
    check(host, 2, route)
    trace = host.read_text(encoding="utf-8", errors="replace")
    fault = "True" if route == "recovery" else "False"
    if f"jam={fault} powerHold={fault}" not in trace:
        raise RuntimeError("Missing or incorrect fault summary")
    if route == "recovery":
        for event in ("NoPower", "Jam"):
            if f"[ProcSix] {event} tick=" not in trace:
                raise RuntimeError(f"Missing {event} evidence")
    for seat in range(1, 7):
        directory = root / f"P{seat}"
        report = (directory / "result.txt").read_text(encoding="utf-8-sig")
        if not report.startswith(f"PASS {route} P{seat} ") or f"boxes=6 cents={expected} " not in report:
            raise RuntimeError(report)
        if seat not in capture:
            continue
        with (directory / "frames.csv").open(encoding="utf-8-sig", newline="") as stream:
            frames = list(csv.DictReader(stream))
        if len(frames) < 10 or f"frames={len(frames)} " not in report:
            raise RuntimeError(f"P{seat} short or incomplete recording")
        if int(frames[0]["tick"]) > 160 or int(frames[-1]["cents"]) != expected:
            raise RuntimeError(f"P{seat} missing start or final manifest")
        last = -1
        for i, row in enumerate(frames):
            tick = int(row["tick"])
            jpg = directory / f"{i:06}.jpg"
            if tick < last or int(row["frame"]) != i or jpg.stat().st_size < 500:
                raise RuntimeError(f"P{seat} frame problem at {i}")
            last = tick
        if route == "recovery" and not {"Jam", "NoPower"}.issubset({r["cutter"] for r in frames}):
            raise RuntimeError(f"P{seat} missed a recovery event")
        print(f"P{seat} {len(frames)} frames through tick {last}")


def launch(exe, root, route, capture, fps, width, timeout):
    root.mkdir()
    players = []

    def wait_for(condition, duration):
        deadline = time.monotonic() + duration
        while not condition():
            for seat, proc in enumerate(players, 1):
                if proc.poll() is not None:
                    raise RuntimeError(f"P{seat} exited early, see {root / ('P%d.log' % seat)}")
            if time.monotonic() > deadline:
                raise TimeoutError(f"Inspect the six logs in {root}")
            time.sleep(.25)

    try:
        for seat in range(1, 7):
            folder = root / f"P{seat}"
            size = width if seat in capture else 640
            args = [str(exe), "-procSix", route, "-procRoot", str(root),
                    "-procSeat", str(seat), "-procFps", str(fps if seat in capture else 0),
                    "-screen-fullscreen", "0", "-screen-width", str(size),
                    "-screen-height", str(size * 9 // 16), "-logFile", str(root / f"P{seat}.log")]
            players.append(subprocess.Popen(args, cwd=exe.parent))
            wait_for(lambda: (folder / "ready").is_file(), 150)
            print(f"{route} P{seat} ready", flush=True)
        (root / "go").touch()
        wait_for(lambda: all((root / f"P{s}" / "result.txt").is_file() for s in range(1, 7)), timeout)
        (root / "release").touch()
        for proc in players:
            if proc.wait(timeout=40) != 0:
                raise RuntimeError("Trial failed, keep logs and first failure")
        verify(root, route, capture)
        print(f"PASS {route} six players - {root}", flush=True)
    finally:
        # Never terminate an existing Editor or an unrelated Trial.exe.
        for proc in players:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path, help="Build/Processing/Heron/Trial.exe")
    parser.add_argument("output", type=Path, help="new directory on a local drive")
    parser.add_argument("--route", choices=ROUTES + ("all",), default="all")
    parser.add_argument("--capture", default="1,3,6", help="comma-separated seats, or none")
    parser.add_argument("--fps", type=int, choices=range(1, 31), default=8)
    parser.add_argument("--width", type=int, choices=(800, 960, 1280, 1920), default=960)
    parser.add_argument("--timeout", type=int, default=900)
    a = parser.parse_args()
    exe = a.player.resolve(strict=True)
    if exe.name.lower() != "trial.exe" or not (exe.parent / "Trial_Data").is_dir():
        parser.error("Select the generated Heron development build")
    capture = set() if a.capture == "none" else {int(i) for i in a.capture.split(",")}
    if not capture.issubset(range(1, 7)):
        parser.error("Camera seats must be in 1..6")
    root = a.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for route in ROUTES if a.route == "all" else (a.route,):
        launch(exe, root / route, route, capture, a.fps, a.width, a.timeout)
        for seat in sorted(capture):
            assemble(root / route / f"P{seat}")


if __name__ == "__main__":
    main()
