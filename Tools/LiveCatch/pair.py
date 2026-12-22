"""Play the live crab tank as a scripted host and guest on one Windows PC. No pip packages.

  python Tools/LiveCatch/pair.py Build/LiveCatch/LiveCatch.exe C:/TankRuns/one

Needs a new or empty output folder. Takes about three minutes. Saves a result, pictures and an event log for each window.
"""
import argparse
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe", type=Path, help="the built LiveCatch.exe")
    parser.add_argument("out", type=Path, help="new or empty folder for this run")
    args = parser.parse_args()
    exe, out = args.exe.resolve(strict=True), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("the output folder is not empty")

    windows = []  # processes started here: host, then guest
    try:
        for seat in range(2):
            windows.append(subprocess.Popen([
                str(exe), "-tankSeat", str(seat), "-tankOut", str(out),
                "-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720",
                "-logFile", str(out / f"P{seat + 1}.log")], cwd=exe.parent))
            time.sleep(8 if seat == 0 else 0)  # the host needs to be listening first
        deadline = time.monotonic() + 900  # seconds before giving up
        while any(w.poll() is None for w in windows) and time.monotonic() < deadline:
            time.sleep(.5)
    finally:
        for w in windows:  # only ever closes the windows opened above
            if w.poll() is None:
                w.terminate()
    codes = [w.wait(30) for w in windows]  # exit codes: 0 only for a window that finished and closed itself

    results = [(p.read_text() if p.exists() else "").strip() or "FAIL no result" for p in (out / "P1.txt", out / "P2.txt")]
    print("\n".join(results))
    errors = [line for n in (1, 2) if (out / f"P{n}.log").exists()
              for line in (out / f"P{n}.log").read_text(errors="replace").splitlines() if "Exception" in line]
    if errors:
        print("Exceptions in the logs:", *errors[:10], sep="\n  ")
    same = results[0].splitlines()[-1] == results[1].splitlines()[-1]  # both windows end with the same baskets
    if any(codes):
        raise SystemExit(f"FAIL a window crashed, failed or had to be closed (exit codes {codes})")
    if errors or not same or not all(r.startswith("PASS") for r in results):
        raise SystemExit("FAIL" if same else "FAIL the windows disagree about the baskets")
    print("PASS", out)


if __name__ == "__main__":
    main()
