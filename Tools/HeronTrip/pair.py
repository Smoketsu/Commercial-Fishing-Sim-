"""Work one catch aboard the Blue Heron with a scripted host and guest in two game windows, then compare them.

Needs a Windows development build of the Sea Trial scene, generated again after this change. Leave both windows
open and visible. Takes about four minutes.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

SEATS = ("Host", "Guest")


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(host, guest, trawl):
    """Everything that is wrong with a finished run. An empty list is a pass. trawl: the run used the trawl."""
    errors = []

    def need(ok, words):
        if not ok:
            errors.append(words)

    for name, seen in (("Host", host), ("Guest", guest)):
        need(seen.get("result") == "complete", f"{name} ended with: {seen.get('result', 'no report')}")
    for key in ("protocol", "booked", "aboard", "rack", "power"):
        need(key in host and host[key] == guest.get(key), f"{key}: host {host.get(key)}, guest {guest.get(key)}")
    need(int(host.get("captured", 0)) >= 8, f"only {host.get('captured')} fish caught")
    if trawl:
        need(int(host.get("captured", 0)) >= 14, "less than a trawl bag")
        need(1 < float(host.get("tow knots", 0)) < 3.5, f"towed at {host.get('tow knots')} knots")
        return errors
    # The portable stability check gives 1.3 m of freeboard, 10.5 knots and a small heel in a hard turn.
    need(1.1 < float(host.get("float", 0)) < 1.5, f"deck floats {host.get('float')} m above the sea")
    need(8 < float(host.get("knots", 0)) < 13, f"top speed {host.get('knots')} knots")
    need(float(host.get("roll", 99)) < 20, f"heeled {host.get('roll')} degrees")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17925, help="free UDP port on this PC")
    parser.add_argument("--output", type=Path, default=Path("Build/HeronTrip"), help="folder for reports and pictures")
    parser.add_argument("--trawl", action="store_true", help="tow the trawl and push the fish into the hatch, instead of the ring net")
    args = parser.parse_args()
    exe = args.exe.resolve()
    if not exe.is_file():
        parser.error("Build the Windows development player first")
    root = (args.output / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    root.mkdir(parents=True)
    print(root, flush=True)
    players = []
    try:
        for seat in SEATS:
            players.append(subprocess.Popen(
                [str(exe), "-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720",
                 "-logFile", str(root / f"{seat}.log"), "-heronSeat", seat, "-heronTake", str(root),
                 "-heronPort", str(args.port)] + (["-heronGear", "Trawl"] if args.trawl else []), cwd=exe.parent))
            deadline = time.monotonic() + 120  # Seconds for the host to open its port.
            while seat == "Host" and not (root / "Host" / "ready").exists():
                if players[0].poll() is not None or time.monotonic() > deadline:
                    raise SystemExit("Host did not start. See Host.log")
                time.sleep(.2)
        deadline = time.monotonic() + 660  # Seconds. The game gives up by itself after 420, or 600 with the trawl.
        while any(p.poll() is None for p in players) and time.monotonic() < deadline:
            time.sleep(.5)
    finally:
        for player in players:
            if player.poll() is None:
                player.terminate()
    host, guest = report(root / "Host"), report(root / "Guest")
    print("Host ", host)
    print("Guest", guest)
    errors = compare(host, guest, args.trawl)
    for seat in SEATS:
        log = root / f"{seat}.log"
        if log.exists() and "Exception" in log.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"{seat}.log contains an exception")
    print("\n".join("FAIL " + e for e in errors) or "PASS both windows agree")
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
