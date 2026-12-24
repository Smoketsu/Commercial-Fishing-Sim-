"""Play company trips with a scripted host and guest in two game windows, then compare what they saw.

Needs a Windows development build. Each case starts two new windows and a new company save, and takes
two to four minutes. The campaign case takes two to three hours and only runs when it is named. Leave the windows
alone while they play. Docs/CrewTests.md explains the cases.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

CASES = {
    "overboard": "guest falls in and is left there: back on deck after 35 seconds, the day goes on",
    "hold": "guest drops while holding a fish: one fish, iced once",
    "sale": "fish sold, guest away on payday: paid once, both windows agree",
    "harbor": "both walk the quay and see each other, the boat changes, then the host leaves: everyone is aboard",
    "campaign": "an ordinary company from contract one through every region, boat and kind of job",
}
LONG = {"campaign": 5 * 3600}  # Cases that only run when named, and the most seconds each may take.
SEATS = ("Host", "Guest")
SWIM = 35  # Seconds in the water before the game puts a player back on deck. Danger.Exposure in the game.
WALK_ERROR = .1  # Metres a guest may be put right by while walking the quay.
SLACK = 2  # Seconds of tolerance on that wait.


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(case, host, guest, extra=False):
    """Everything that is wrong with a finished run. An empty list is a pass. extra: this guest stays the whole time."""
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

    if case == "overboard":
        for who, seen in (("host", host), ("guest", guest)):
            same(who, seen, stage="Sailing", loss="None", living="2")
            if abs(int(seen.get("swam", "0")) - SWIM) > SLACK:
                errors.append(f"{who} saw the guest in the water for {seen.get('swam')} s, expected {SWIM}")
        same("host", host, left="0", ended="0")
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
    elif case == "campaign":
        same("host", host, same_books="True", stage="Cleared")
        same("guest", guest, stage="Cleared", **({} if extra else {"rejoined": "Sailing"}))
        if not host.get("reopened") or host["reopened"] != guest.get("reopened"):
            errors.append(f"reopened company differs: host {host.get('reopened')}, guest {guest.get('reopened')}")
        days = {name for seen in (host, guest) for name in seen if name.startswith("day-")}  # Paydays either window saw.
        if not days:
            errors.append("no day was paid")
        for name in sorted(days):
            if host.get(name) != guest.get(name):
                errors.append(f"{name} differs: host {host.get(name)}, guest {guest.get(name)}")
        for name, value in host.items():  # What went wrong without ending the run.
            if name.startswith("trouble-") or "FAILED" in value or value.startswith("LOST") or name.startswith("filled-") and value != "True":
                errors.append(f"{name}: {value}")
    return errors


def summary(host):
    """What a campaign run worked, for the person who reads it. host: the host's figures."""
    lines = [f"{name}: {host[name]}" for name in ("regions", "boats", "jobs") if name in host]
    lines += [f"{name}: {value}" for name, value in host.items() if name.startswith(("sail-", "fished-"))]
    if host.get("everything") == "False":
        lines.append("This company was not offered every region, boat and kind of job. Run it again for the rest.")
    return lines


def play(exe, root, case, port, guest_port, crew=2):
    """Run one case, one window for each player. crew: players, 2 to 6. Returns what is wrong with it."""
    seats = SEATS + tuple(f"Guest{n}" for n in range(2, crew))
    root.mkdir(parents=True)
    players = []
    try:
        for seat in seats:
            players.append(subprocess.Popen(
                [str(exe), "-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540",
                 "-logFile", str(root / f"{seat}.log"), "-crewSeat", seat, "-crewTake", str(root),
                 "-crewPort", str(port if seat == "Host" else guest_port), "-crewCase", case, "-crewSize", str(crew)], cwd=exe.parent))
            deadline = time.monotonic() + 120
            while not (root / seat / "ready").exists():  # One at a time, so the host is there and the first guest gets the second place.
                if players[-1].poll() is not None or time.monotonic() > deadline:
                    return [f"{seat} did not start, see {seat}.log"]
                time.sleep(.2)
        deadline = time.monotonic() + LONG.get(case, 900)  # Seconds. Each wait inside the game has its own shorter limit.
        while any(p.poll() is None for p in players) and time.monotonic() < deadline:
            time.sleep(.5)
    finally:
        for player in players:  # Only the windows started above.
            if player.poll() is None:
                player.terminate()
    host = report(root / "Host")
    errors = []
    for guest in seats[1:]:
        errors += [f"{guest}: {error}" if crew > 2 else error for error in compare(case, host, report(root / guest), guest != "Guest")]
    for seat in seats:
        if "Exception" in (root / f"{seat}.log").read_text(encoding="utf-8", errors="replace"):
            errors.append(f"{seat}.log contains an exception")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="case", help="any of: " + ", ".join(CASES) + ". Default all but " + ", ".join(LONG))
    parser.add_argument("--crew", type=int, default=2, choices=range(2, 7), help="players in the campaign case, each in a window of its own. Default 2")
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17893, help="free UDP port on this PC")
    parser.add_argument("--guest-port", type=int, help="port the guest joins, when a delay program such as Tools/lag.py sits between the two. Default the same as --port")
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
    for case in args.cases or [name for name in CASES if name not in LONG]:
        errors = play(exe, root / case, case, args.port, args.guest_port or args.port, args.crew if case == "campaign" else 2)
        failed += bool(errors)
        print("FAIL" if errors else "PASS", f"{case}: {CASES[case]}", flush=True)
        for error in errors:
            print("     " + error, flush=True)
        if case == "campaign":
            for line in summary(report(root / case / "Host")):
                print("     " + line, flush=True)
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
