"""Play company trips with a scripted host and guest in two game windows, then compare what they saw.

Needs a Windows development build. Each case starts two new windows and a new company save, and takes
two to four minutes. Leave the windows alone while they play. Docs/CrewTests.md explains the cases.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

CASES = {
    "rejoin": "host dies, guest drops and is back in 20 seconds: the day goes on",
    "absent": "host dies, guest drops and stays away too long: crew wipe after 60 seconds",
    "last": "host dies, then the guest dies: crew wipe at once",
    "hold": "guest drops while holding a fish: one fish, iced once",
    "sale": "fish sold, guest away on payday: paid once, both windows agree",
    "harbor": "both walk the quay and see each other, the boat changes, then the host leaves: everyone is aboard",
}
SEATS = ("Host", "Guest")
REJOIN_TICKS = 3000  # How long the game waits for the last living player. Watch.RejoinTicks in the game.
WALK_ERROR = .1  # Metres a guest may be put right by while walking the quay.
SLACK = 10  # Ticks of tolerance on that wait, a fifth of a second.


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(case, host, guest):
    """Everything that is wrong with a finished run. An empty list is a pass."""
    errors = []

    def same(who, seen, **wanted):
        for name, value in wanted.items():
            name = name.replace("_", "-")
            if seen.get(name) != value:
                errors.append(f"{who} {name}: expected {value}, got {seen.get(name)}")

    same("host", host, result="complete")
    same("guest", guest, result="complete")
    if errors:
        return errors
    for name in ("protocol", "stage", "loss", "deposited", "gross", "cash", "wallets"):
        if name not in host or host[name] != guest.get(name):
            errors.append(f"{name} differs: host {host.get(name)}, guest {guest.get(name)}")

    left, back, ended = (int(host[name]) for name in ("left", "back", "ended"))
    if case == "rejoin":
        same("host", host, stage="Sailing", loss="None", living="1", ended="0")
        same("guest", guest, living="1", rejoined="Sailing")
        if not left < back < left + REJOIN_TICKS:
            errors.append(f"guest left at tick {left} and was back at {back}, not within the minute")
    elif case == "absent":
        same("host", host, stage="Settlement", loss="Wipe", back="0")
        if abs(ended - left - REJOIN_TICKS) > SLACK:
            errors.append(f"day ended {(ended - left) / 50:.1f} s after the guest left, expected 60.0")
    elif case == "last":
        same("host", host, stage="Settlement", loss="Wipe", left="0", all_dead="0")
        if int(host["exposed"]) < 1740:
            errors.append(f"day ended with the guest only {int(host['exposed']) / 50:.1f} s in the water")
    elif case == "hold":
        same("host", host, stage="Sailing", held_when_lost="True", fish_aboard="1",
             caught="1", fish_aboard_after="0", iced="1", living="2")
        same("guest", guest, rejoined="Sailing", hands_on_return="-1", iced="1", living="2")
    elif case == "sale":
        # One fresh mackerel is $25. The company opens with $200 and pays out wages of $10 and $15.
        same("host", host, stage="Paid", loss="None", caught="1", deposited="1", gross="25",
             cash="200", wallets="10/15")
        # The host signs as soon as the guest is gone, so the guest must come back to wages already paid.
        same("guest", guest, sold_for="25", rejoined="Paid")
    elif case == "harbor":
        same("host", host, stragglers="True", left="0")
        for who, seen in (("host", host), ("guest", guest)):
            same(who, seen, stage="Sailing", living="2", walking="True", ashore="True", mate_ashore="True", new_boat="True", aboard="True")
        if float(guest.get("correction", "9")) > WALK_ERROR:
            errors.append(f"guest's own feet were corrected by {guest.get('correction')} m while walking")
    return errors


def play(exe, root, case, port):
    """Run one case in two windows. Returns what is wrong with it."""
    root.mkdir(parents=True)
    players = []
    try:
        for seat in SEATS:
            players.append(subprocess.Popen(
                [str(exe), "-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540",
                 "-logFile", str(root / f"{seat}.log"), "-crewSeat", seat, "-crewTake", str(root),
                 "-crewPort", str(port), "-crewCase", case], cwd=exe.parent))
            deadline = time.monotonic() + 120
            while seat == "Host" and not (root / "Host" / "ready").exists():
                if players[0].poll() is not None or time.monotonic() > deadline:
                    return ["host did not start, see Host.log"]
                time.sleep(.2)
        deadline = time.monotonic() + 900  # Seconds. Each wait inside the game has its own shorter limit.
        while any(p.poll() is None for p in players) and time.monotonic() < deadline:
            time.sleep(.5)
    finally:
        for player in players:  # Only the two windows started above.
            if player.poll() is None:
                player.terminate()
    errors = compare(case, *(report(root / seat) for seat in SEATS))
    for seat in SEATS:
        if "Exception" in (root / f"{seat}.log").read_text(encoding="utf-8", errors="replace"):
            errors.append(f"{seat}.log contains an exception")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="case", help="any of: " + ", ".join(CASES) + ". Default all")
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17893, help="free UDP port on this PC")
    parser.add_argument("--output", type=Path, default=Path("Build/CrewTrial"), help="folder for reports and pictures")
    args = parser.parse_args()
    if set(args.cases) - set(CASES):
        parser.error("Unknown case. Choose from " + ", ".join(CASES))
    exe = args.exe.resolve()
    if not exe.is_file():
        parser.error("Build the Windows development player first")
    root = (args.output / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    print(root, flush=True)
    failed = 0
    for case in args.cases or CASES:
        errors = play(exe, root / case, case, args.port)
        failed += bool(errors)
        print("FAIL" if errors else "PASS", f"{case}: {CASES[case]}", flush=True)
        for error in errors:
            print("     " + error, flush=True)
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
