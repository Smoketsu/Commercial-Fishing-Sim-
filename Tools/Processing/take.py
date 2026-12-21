"""Optional window-only video capture and host log checks for the 24-cod practice takes."""
import argparse
import collections
import os
from pathlib import Path
import subprocess


def record(title, output, seconds):
    if os.name != "nt":
        raise SystemExit("Window capture requires Windows and FFmpeg with gdigrab.")
    if not title.strip() or output.suffix.lower() != ".mp4" or not 1 <= seconds <= 900:
        raise SystemExit("Provide a trial window title, new .mp4 path and 1–900 seconds.")
    # Require a specific game window. Never fall back to the entire display.
    subprocess.run(["ffmpeg", "-n", "-f", "gdigrab", "-framerate", "60",
                    "-draw_mouse", "0", "-i", "title=" + title, "-t", str(seconds),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(output)], check=True)


def check(path, epoch, route):
    counts = collections.Counter()
    seats = collections.Counter()
    rejected = collections.Counter()
    seen = set()
    marker = "[Processing121] "
    last = {}
    with path.open(encoding="utf-8", errors="replace") as stream:
        for raw in stream:
            if marker not in raw:
                continue
            row = dict(pair.split("=", 1) for pair in raw.split(marker, 1)[1].split() if "=" in pair)
            if row.get("run") != str(epoch):
                continue
            if row["result"] != "OK":
                rejected[row["result"]] += 1
                continue
            key = (row["seat"], row["seq"])
            if key in seen or int(row["crew"]) != 6 or int(row["lost"]) != 0:
                raise SystemExit("Repeated input, missing crew or lost cargo. Inspect the original run.")
            seen.add(key)
            seats[int(row["seat"])] += 1
            counts[row["action"]] += 1
            last = row
    print("Accepted per seat", sorted(seats.items()), "rejections", dict(rejected))
    print("Actions", dict(counts))
    if set(seats) != set(range(1, 7)) or counts["Stow"] != 6:
        raise SystemExit("Need all six active seats and six stows in the selected epoch.")
    if route == "manual" and (counts["Stroke"] != 24 or counts["Feed"]):
        raise SystemExit("Manual take requires 24 strokes and no machine feeds.")
    if route == "powered" and (counts["Feed"] != 6 or counts["Stroke"] or counts["Lay"] or counts["Divert"]):
        raise SystemExit("Powered take requires six full feeds without hand processing.")
    if route == "recovery" and (counts["Feed"] != 6 or counts["Divert"] != 1 or
                                counts["Pump"] != 2 or counts["Clear"] != 1 or
                                counts["Run"] != 2 or counts["Stroke"] or last.get("cents") != "116000"):
        raise SystemExit("Recovery needs a protected whole batch, pump trip, cutter service and two restarts.")
    if last["delivered"] != "24" or last["slots"] != "6":
        raise SystemExit("Final manifest mismatch.")
    print("Host action checks passed. Secured cents", last["cents"])
    print("Still verify grade, identities, visible actions and timing against both recordings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="task", required=True)
    rec = commands.add_parser("record")
    rec.add_argument("title")
    rec.add_argument("output", type=Path)
    rec.add_argument("--seconds", type=int, default=180)
    test = commands.add_parser("check")
    test.add_argument("log", type=Path)
    test.add_argument("epoch", type=int)
    test.add_argument("route", choices=["manual", "powered", "recovery"])
    args = parser.parse_args()
    if args.task == "record":
        record(args.title, args.output, args.seconds)
    else:
        check(args.log, args.epoch, args.route)
