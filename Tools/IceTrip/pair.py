"""Break ice in Ice Strait with a scripted host and guest in two game windows, on each boat, then compare them.

Needs a Windows development build of the Sea Trial scene, generated again after this change. Leave both windows
open and visible. Takes about a minute for each boat.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

SEATS = ("Host", "Guest")
BOATS = ("TinMinnow", "BlueHeron", "Northbound")  # Names in the game's Boat list.
SKIN = 200  # Grams. Less than this on a patch counts as bare metal. IceField.Skin in the game.


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(host, guest, boat):
    """Everything that is wrong with a finished run. An empty list is a pass."""
    errors = []

    def need(ok, words):
        if not ok:
            errors.append(words)

    for name, seen in (("Host", host), ("Guest", guest)):
        need(seen.get("result") == "complete", f"{name} ended with: {seen.get('result', 'no report')}")
        need(seen.get("boat") == boat, f"{name} sailed {seen.get('boat')}, not {boat}")
        need(seen.get("region") == "IceStrait", f"{name} is in {seen.get('region')}")
    for key in ("protocol", "attached", "loose"):
        need(key in host and host[key] == guest.get(key), f"{key}: host {host.get(key)}, guest {guest.get(key)}")
    need(int(host.get("grown", 0)) > 0, "no ice grew in open water")
    need(int(host.get("loose", 0)) > 0, "no broken ice on deck")
    for name, seen, key in (("Host", host, "rail-left"), ("Host", host, "rail-back"), ("Guest", guest, "rail-back")):
        need(int(seen.get(key, SKIN)) < SKIN, f"{name} {key}: {seen.get(key)} g on the cleared rail")
    for name, seen in (("Host", host), ("Guest", guest)):
        rail = int((seen.get("attached") or str(SKIN)).split()[0])  # The cleared rail is the first patch.
        need(rail < SKIN, f"{name} finished with {rail} g on the cleared rail")
    need(host.get("tool-left") == "False", "the empty seat kept the mallet")
    need(guest.get("tool-back") == "False", "the guest came back holding a mallet")
    need(guest.get("away") == "GullInlet", f"after leaving, the guest saw {guest.get('away')}")
    need(3 <= int(guest.get("strikes", 0)) <= 5, f"{guest.get('strikes')} strikes to clear the rail")
    return errors


def play(exe, root, boat, port):
    """Run one boat in two windows. Returns what is wrong with it."""
    root.mkdir(parents=True)
    players = []
    errors = []
    try:
        for seat in SEATS:
            players.append(subprocess.Popen(
                [str(exe), "-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720",
                 "-logFile", str(root / f"{seat}.log"), "-iceSeat", seat, "-iceTake", str(root),
                 "-icePort", str(port), "-iceBoat", boat], cwd=exe.parent))
            deadline = time.monotonic() + 120  # Seconds for the host to open its port.
            while seat == "Host" and not (root / "Host" / "ready").exists():
                if players[0].poll() is not None or time.monotonic() > deadline:
                    return ["Host did not start. See Host.log"]
                time.sleep(.2)
        deadline = time.monotonic() + 240  # Seconds. The game gives up by itself after 180.
        while any(p.poll() is None for p in players) and time.monotonic() < deadline:
            time.sleep(.5)
        for seat, player in zip(SEATS, players):
            code = player.poll()  # None while the window is still open.
            if code != 0:
                errors.append(f"{seat} ran out of time" if code is None else f"{seat} closed with error {code}")
    finally:
        for player in players:
            if player.poll() is None:
                player.terminate()
        for seat, player in zip(SEATS, players):
            try:
                player.wait(30)  # Seconds. The next boat needs the port and the logs.
            except subprocess.TimeoutExpired:
                player.kill()
                errors.append(f"{seat} would not close")
    host, guest = report(root / "Host"), report(root / "Guest")
    print("Host ", host)
    print("Guest", guest)
    errors += compare(host, guest, boat)
    for seat in SEATS:
        log = root / f"{seat}.log"
        if log.exists() and "Exception" in log.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"{seat}.log contains an exception")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17927, help="free UDP port on this PC")
    parser.add_argument("--output", type=Path, default=Path("Build/IceTrip"), help="folder for reports and pictures")
    parser.add_argument("--boat", choices=BOATS, help="run only this boat")
    args = parser.parse_args()
    exe = args.exe.resolve()
    if not exe.is_file():
        parser.error("Build the Windows development player first")
    root = (args.output / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    print(root, flush=True)
    failed = 0
    for boat in [args.boat] if args.boat else BOATS:
        errors = play(exe, root / boat, boat, args.port)
        failed += bool(errors)
        print("\n".join(f"FAIL {boat}: {e}" for e in errors) or f"PASS {boat}: both windows agree", flush=True)
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
