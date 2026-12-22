"""Start several icing windows on one Windows PC and let scripts play them. No pip packages.

  python Tools/Icing/crew.py Build/Icing/Icing.exe C:/IcingRuns/drill --people 2 --plan drill

Needs an empty output folder. Saves a result line and pictures for each window and the host's WS-01 trace.
"""
import argparse
from pathlib import Path
import re
import subprocess
import time

PLANS = ("drill", "no-action", "wrong-side", "break-only", "loaded-side", "high-first")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe", type=Path, help="the built Icing.exe")
    parser.add_argument("out", type=Path, help="new or empty folder for this run")
    parser.add_argument("--people", type=int, default=2, choices=range(1, 7), help="windows to open")
    parser.add_argument("--plan", default="drill", choices=PLANS, help="what the scripted crew does")
    parser.add_argument("--seconds", type=int, default=240, help="length of the run")
    parser.add_argument("--fps", type=int, default=4, help="pictures saved per second, 0 for none")
    args = parser.parse_args()
    exe, out = args.exe.resolve(strict=True), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("the output folder is not empty")

    players = []  # processes this script started, in seat order
    try:
        for seat in range(args.people):
            players.append(subprocess.Popen([
                str(exe), "-icePlan", args.plan, "-iceSeat", str(seat), "-icePeople", str(args.people),
                "-iceSeconds", str(args.seconds), "-iceFps", str(args.fps), "-iceOut", str(out),
                "-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540",
                "-logFile", str(out / f"P{seat + 1}.log")], cwd=exe.parent))
            time.sleep(6 if seat == 0 else 1)  # the host needs to be listening first
        deadline = time.monotonic() + args.seconds * 3 + 300  # slow PCs run the drill slower than real time
        while any(p.poll() is None for p in players):
            if time.monotonic() > deadline:
                raise TimeoutError(f"see the logs in {out}")
            time.sleep(.5)
    finally:
        for p in players:  # only ever closes the windows opened above
            if p.poll() is None:
                p.terminate()

    results = [(out / f"P{s + 1}.txt").read_text() if (out / f"P{s + 1}.txt").exists() else "FAIL no result" for s in range(args.people)]
    print("\n".join(results))
    if not all(r.startswith("PASS") for r in results):
        raise SystemExit("FAIL")
    # Windows stop a few ticks apart, so weights may differ by what one moment of play can move.
    gone = [int(re.search(r"removedG=(\d+)", r).group(1)) for r in results]
    if max(gone) - min(gone) > 60000:
        raise SystemExit(f"FAIL windows disagree about the ice removed: {gone}")
    if not list(out.glob("*.csv")):
        raise SystemExit("FAIL no trace")
    print("PASS", out)


if __name__ == "__main__":
    main()
