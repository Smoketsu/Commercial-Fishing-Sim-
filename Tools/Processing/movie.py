"""Mux the original JPEG frames into silent QuickTime movies, preserving capture intervals.

Standard library only. No generated frames, transcoding, sound or desktop capture.
"""
import argparse
import csv
from pathlib import Path
from struct import pack, unpack


def num(*words):
    return pack(">" + "I" * len(words), *words)


def atom(tag, *data):
    return num(8 + sum(map(len, data))) + tag + b"".join(data)


def size(jpeg):
    if jpeg[:2] != b"\xff\xd8" or jpeg[-2:] != b"\xff\xd9":
        raise ValueError("Incomplete JPEG")
    i = 2
    while i + 9 < len(jpeg) and jpeg[i] == 255:
        if jpeg[i + 1] in (192, 193, 194):
            h, w = unpack(">HH", jpeg[i + 5:i + 9])
            return w, h
        length, = unpack(">H", jpeg[i + 2:i + 4])
        if length < 2:
            break
        i += length + 2
    raise ValueError("Missing JPEG dimensions")


def metadata(w, h, durations, lengths, offsets):
    matrix = num(65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30)
    span = sum(durations)
    mvhd = atom(b"mvhd", num(0, 0, 0, 1000, span, 65536), bytes(12), matrix, bytes(24), num(2))
    tkhd = atom(b"tkhd", num(7, 0, 0, 1, 0, span), bytes(16), matrix, num(w << 16, h << 16))
    mdhd = atom(b"mdhd", num(0, 0, 0, 1000, span, 0))
    hdlr = atom(b"hdlr", num(0), b"mhlrvide", bytes(12), b"\x05Video")
    vmhd = atom(b"vmhd", num(1, 0, 0))
    dref = atom(b"dref", num(0, 1), atom(b"url ", num(1)))
    codec = atom(b"jpeg", bytes(6), pack(">H", 1), bytes(16), pack(">HH", w, h),
                 num(72 << 16, 72 << 16, 0), pack(">H", 1), b"\x04JPEG" + bytes(27),
                 pack(">HH", 24, 65535))
    count = len(durations)
    table = atom(b"stbl", atom(b"stsd", num(0, 1), codec),
                 atom(b"stts", num(0, count), b"".join(num(1, d) for d in durations)),
                 atom(b"stsc", num(0, 1, 1, 1, 1)),
                 atom(b"stsz", num(0, 0, count), num(*lengths)),
                 atom(b"stco", num(0, count), num(*offsets)))
    mdia = atom(b"mdia", mdhd, hdlr, atom(b"minf", vmhd, atom(b"dinf", dref), table))
    return atom(b"moov", mvhd, atom(b"trak", tkhd, mdia))


def write_part(folder, path, samples):
    offsets, lengths, durations = [], [], []
    with path.open("xb") as stream:
        stream.write(atom(b"ftyp", b"qt  ", num(0), b"qt  "))
        start = stream.tell()
        stream.write(atom(b"mdat"))
        dims = None
        for frame, duration in samples:
            data = (folder / f"{frame:06}.jpg").read_bytes()
            current = size(data)
            if dims is not None and current != dims:
                raise ValueError("Window changed size during capture")
            dims = current
            offsets.append(stream.tell())
            lengths.append(len(data))
            durations.append(duration)
            stream.write(data)
        end = stream.tell()
        stream.seek(start)
        stream.write(num(end - start))
        stream.seek(end)
        stream.write(metadata(*dims, durations, lengths, offsets))
    print(path.name, len(samples), "frames,", sum(durations) / 1000, "seconds")


def assemble(folder, limit_mb=64):
    with (folder / "frames.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 2:
        raise ValueError("Need at least two frames")
    time = [int(r["realtime_ms"]) for r in rows]
    gaps = [b - a for a, b in zip(time, time[1:])]
    if min(gaps) <= 0:
        raise ValueError("Capture times must increase")
    gaps.append(sorted(gaps)[len(gaps) // 2])
    # Small, matching windows for sharing directly from the Unity PC. Timing comes
    # from the actual host events, not from a prediction of when a machine trips.
    host = folder.parent / "P1.log"
    if host.is_file():
        import re
        events = {"manual": ("Stroke", "Ice"), "powered": ("Feed", "Seal"),
                  "recovery": ("NoPower", "Divert", "Jam")}
        lines = host.read_text(encoding="utf-8", errors="replace").splitlines()
        for action in events.get(folder.parent.name, ()):
            match = next((re.search(r"tick=([0-9]+)", line) for line in lines
                          if f"[ProcSix] {action} tick=" in line or
                          f"action={action} " in line and "result=OK" in line), None)
            if not match:
                continue
            center = int(match[1])
            samples = [(int(row["frame"]), duration) for row, duration in zip(rows, gaps)
                       if center - 200 <= int(row["tick"]) <= center + 350]
            if samples:
                write_part(folder, folder / f"{action}-{folder.name}.mov", samples)
    pending = []
    total = 0
    part = 1
    name = folder.parent.name + "-" + folder.name
    for row, duration in zip(rows, gaps):
        n = int(row["frame"])
        length = (folder / f"{n:06}.jpg").stat().st_size + 16
        if pending and total + length + 4096 > limit_mb * 1000000:
            write_part(folder, folder / f"{name}-{part:02}.mov", pending)
            part += 1
            total = 0
            pending = []
        pending.append((n, duration))
        total += length
    write_part(folder, folder / f"{name}-{part:02}.mov", pending)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--limit-mb", type=int, default=64, choices=range(1, 2001), metavar="MB")
    args = parser.parse_args()
    assemble(args.folder, args.limit_mb)
