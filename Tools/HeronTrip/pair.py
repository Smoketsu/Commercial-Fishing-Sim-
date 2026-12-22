"""Work one catch aboard the Blue Heron or the Northbound with a scripted host and guest in two game windows, then compare them.

Needs a Windows development build of the Sea Trial scene, generated again after this change. Leave both windows
open and visible. Takes about four minutes.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

SEATS = ("Host", "Guest")
# For each boat: prefix of the game's options, figures both windows must agree on, the one that counts the catch and its
# smallest good value, and the lowest and highest good freeboard in metres.
BOATS = {
    "heron": ("heron", ("protocol", "booked", "aboard", "rack", "power"), "captured", 8, 1.1, 1.5),
    "northbound": ("crab", ("protocol", "booked", "crab", "pots", "power"), "crab", 20, .8, 1.3),
}


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(host, guest, boat, trawl):
    """Everything that is wrong with a finished run. An empty list is a pass. boat: a key of BOATS. trawl: the run used the trawl."""
    _, shared, catch, least, low, high = BOATS[boat]
    errors = []

    def need(ok, words):
        if not ok:
            errors.append(words)

    for name, seen in (("Host", host), ("Guest", guest)):
        need(seen.get("result") == "complete", f"{name} ended with: {seen.get('result', 'no report')}")
    for key in shared:
        need(key in host and host[key] == guest.get(key), f"{key}: host {host.get(key)}, guest {guest.get(key)}")
    need(int(host.get(catch, 0)) >= least, f"only {host.get(catch)} caught")
    if trawl:
        need(int(host.get(catch, 0)) >= 14, "less than a trawl bag")
        need(1 < float(host.get("tow knots", 0)) < 3.5, f"towed at {host.get('tow knots')} knots")
        return errors
    # The portable stability checks give the freeboard, about 10 knots and a small heel in a hard turn.
    need(low < float(host.get("float", 0)) < high, f"deck floats {host.get('float')} m above the sea")
    need(8 < float(host.get("knots", 0)) < 13, f"top speed {host.get('knots')} knots")
    need(float(host.get("roll", 99)) < 20, f"heeled {host.get('roll')} degrees")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boat", choices=BOATS, default="heron")
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17925, help="free UDP port on this PC")
    parser.add_argument("--output", type=Path, default=Path("Build/HeronTrip"), help="folder for reports and pictures")
    parser.add_argument("--trawl", action="store_true", help="tow the trawl and push the fish into the hatch, instead of the ring net")
    args = parser.parse_args()
    exe = args.exe.resolve()
    if not exe.is_file():
        parser.error("Build the Windows development player first")
    if args.trawl and args.boat != "heron":
        parser.error("Only the Blue Heron has a trawl")
    option = BOATS[args.boat][0]
    root = (args.output / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    root.mkdir(parents=True)
    print(root, flush=True)
    players = []
    try:
        for seat in SEATS:
            players.append(subprocess.Popen(
                [str(exe), "-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720",
                 "-logFile", str(root / f"{seat}.log"), f"-{option}Seat", seat, f"-{option}Take", str(root),
                 f"-{option}Port", str(args.port)] + (["-heronGear", "Trawl"] if args.trawl else []), cwd=exe.parent))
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
    errors = compare(host, guest, args.boat, args.trawl)
    for seat in SEATS:
        log = root / f"{seat}.log"
        if log.exists() and "Exception" in log.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"{seat}.log contains an exception")
    print("\n".join("FAIL " + e for e in errors) or "PASS both windows agree")
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
