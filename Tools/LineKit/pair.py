"""Run Tin Minnow's longline kit or net with a scripted host and guest in two game windows, then compare them.

Needs a Windows development build. Add --company for a build made with MINNOW_COMMERCIAL: it also buys the
kit and sells the catch. Leave both windows open and visible. Takes about ten minutes.
"""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import time

SEATS = ("Host", "Guest")
# Per kit: game option that names the window, the two iced catches it reports, and its price in dollars.
KITS = {"line": ("-lineSeat", ("cod", "halibut"), "300"), "net": ("-netSeat", ("mackerel", "herring"), "600")}


def report(folder):
    """One window's figures, as name -> last value written."""
    path = folder / "report.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    return dict(line.split("=", 1) for line in lines if "=" in line)


def compare(host, guest, company, catch, price, sharks):
    """catch: names of the two iced counts. price: what the kit should cost. sharks: they came to the net. Returns everything that is wrong with a finished run. An empty list is a pass."""
    errors = []

    def need(ok, words):
        if not ok:
            errors.append(words)

    for name, seen in (("Host", host), ("Guest", guest)):
        need(seen.get("result") == "complete", f"{name} ended with: {seen.get('result', 'no report')}")
    need(host.get("power") == "braked", "power loss did not set the brake")
    need(host.get("guest-left") == "braked", "guest leaving did not set the brake")
    need("claims-left" in host and host["claims-left"] == host.get("claims-back"), "caught fish changed while the guest was away")
    need("rejoined" in guest, "guest did not rejoin")
    shared = ["protocol", *catch] + (["sold", "gross", "cash"] if company else []) + (["sharks", "lost"] if sharks else [])
    for key in shared:
        need(key in host and host[key] == guest.get(key), f"{key}: host {host.get(key)}, guest {guest.get(key)}")
    if all(kind in host for kind in catch):
        fish = sum(int(host[kind]) for kind in catch)
        need(fish > 0, "no fish were caught, so counting was not tested")
        lost = int(host.get("lost", 0))  # Taken by sharks. One bitten before the ring shut was never landed.
        landed = int(host.get("captured", -1))
        need(fish <= landed <= fish + lost, f"{landed} fish landed but {fish} iced and {lost} lost to sharks")
        if company:
            need(host.get("sold") == str(fish), f"{fish} fish iced but {host.get('sold')} sold")
    if sharks:
        need(host.get("sharks") == "Over", f"sharks ended as {host.get('sharks')}")
    if company:
        need(host.get("price") == price, f"kit cost {host.get('price')}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path("Build/SeaTrial/Minnow.exe"), help="built game")
    parser.add_argument("--port", type=int, default=17891, help="free UDP port on this PC")
    parser.add_argument("--kit", choices=KITS, default="line", help="longline kit or net")
    parser.add_argument("--company", action="store_true", help="buy the kit and sell the catch")
    parser.add_argument("--sharks", action="store_true", help="net only: sharks come during the set")
    parser.add_argument("--output", type=Path, default=Path("Build/LineKit"), help="folder for reports and pictures")
    args = parser.parse_args()
    option, catch, price = KITS[args.kit]
    if args.sharks and args.kit != "net":
        parser.error("Sharks only come to the net")
    exe = args.exe.resolve()
    if not exe.is_file():
        parser.error("Build the Windows development player first")
    root = (args.output / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    root.mkdir(parents=True)
    print(root, flush=True)
    players = []
    try:
        for seat in SEATS:
            command = [str(exe), "-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720",
                       "-logFile", str(root / f"{seat}.log"), option, seat, "-lineTake", str(root),
                       "-linePort", str(args.port)] + (["-lineCompany"] if args.company else []) + (["-netSharks"] if args.sharks else [])
            players.append(subprocess.Popen(command, cwd=exe.parent))
            deadline = time.monotonic() + 120
            while seat == "Host" and not (root / "Host" / "ready").exists():
                if players[0].poll() is not None or time.monotonic() > deadline:
                    raise SystemExit("Host did not start. See Host.log")
                time.sleep(.2)
        deadline = time.monotonic() + 960  # Seconds. The game gives up by itself after 900.
        while any(p.poll() is None for p in players) and time.monotonic() < deadline:
            time.sleep(.5)
    finally:
        for player in players:
            if player.poll() is None:
                player.terminate()
    host, guest = report(root / "Host"), report(root / "Guest")
    print("Host ", host)
    print("Guest", guest)
    for seat in SEATS:
        log = (root / f"{seat}.log").read_text(encoding="utf-8", errors="replace")
        if "Exception" in log:
            print(f"{seat}.log contains an exception")
    errors = compare(host, guest, args.company, catch, price, args.sharks)
    print("\n".join("FAIL " + e for e in errors) or "PASS both windows agree")
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
