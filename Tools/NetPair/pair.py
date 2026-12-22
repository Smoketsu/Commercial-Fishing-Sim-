"""Launch two Windows development players and package the deckhand view.

Python 3.9+ standard library. Each frame is the Unity game window including HUD.
The AVI fallback stores JPEG frames and stereo PCM without an external encoder.
"""
import argparse
import csv
import math
from pathlib import Path
import shutil
from struct import pack, unpack_from
import subprocess
import time

FPS = 15


def run_pair(exe, root, rescue):
    root.mkdir(parents=True, exist_ok=False)
    processes = []

    def launch(role):
        folder = root / role
        folder.mkdir()
        flags = ['-net111', role, str(folder), '-screen-fullscreen', '0',
                 '-screen-width', '1280', '-screen-height', '720',
                 '-logFile', str(folder / 'unity.log')]
        if rescue:
            flags.append('-net111Rescue')
        if role == 'deck':
            flags.append('-net111Sound')
        processes.append(subprocess.Popen([str(exe), *flags], cwd=exe.parent))

    try:
        launch('pilot')
        limit = time.monotonic() + 90
        while not (root / 'pilot/ready.txt').exists():
            if processes[0].poll() is not None or time.monotonic() > limit:
                raise RuntimeError('No pilot ready signal. Check the Development build and pilot/unity.log.')
            time.sleep(.3)
        launch('deck')
        limit = time.monotonic() + 480
        while any(p.poll() is None for p in processes):
            if time.monotonic() > limit or any(p.poll() not in (None, 0) for p in processes):
                raise RuntimeError('Pair failed or timed out. Keep both logs and partial capture.')
            time.sleep(.5)
        for role in ('pilot', 'deck'):
            result = (root / role / 'result.txt').read_text()
            print(result)
            if not result.startswith('PASS'):
                raise RuntimeError('Incomplete rehearsal')
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()


def records(folder):
    with (folder / 'frames.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 2:
        raise ValueError('Insufficient frames')
    for a, b in zip(rows, rows[1:]):
        if (int(b['frame']) != int(a['frame'])+1 or float(b['seconds']) <= float(a['seconds'])
                or int(b['tick']) < int(a['tick']) or a['epoch'] != b['epoch']):
            raise ValueError('Discontinuous recording or a trial reset')
    return rows


def verify(rows):
    stage = 0
    seats = None
    for r in rows:
        length, drive = float(r['length']), r['drive']
        if drive == 'Cut':
            raise ValueError('Net cut during take')
        if stage == 0 and length == 0 and drive == 'Brake':
            stage = 1
        elif stage == 1 and drive == 'Paying' and 0 < length < 5:
            stage, seats = 2, (int(r['pilot']), int(r['owner']))
            if 0 in seats or seats[0] == seats[1]:
                raise ValueError('Expected separate pilot and winch operator')
        elif stage == 2 and length == 110 and drive == 'Brake' and int(r['count']) == 37:
            stage = 3
        elif stage == 3 and drive == 'Recovering' and 0 < length < 110:
            stage = 4
        elif stage == 4 and length == 0 and drive == 'Brake' and int(r['count']) == 0 and float(r['load']) == 0:
            stage = 5
        if 2 <= stage <= 4 and seats != (int(r['pilot']), int(r['owner'])):
            raise ValueError('Crew changed during set')
    if stage != 5:
        raise ValueError(f'Missing phase after step {stage} of 5')
    print('Confirmed 0 -> 110 -> 0 m, pilot and operator', seats)


def chunk(name, data):
    return name + pack('<I', len(data)) + data + bytes(len(data) % 2)


def group(name, data):
    return chunk(b'LIST', name + data)


def dimensions(jpeg):
    if jpeg[:2] != b'\xff\xd8' or jpeg[-2:] != b'\xff\xd9':
        raise ValueError('Damaged JPEG')
    offset = 2
    while offset+9 < len(jpeg):
        if jpeg[offset+1] in (192, 193, 194):
            h, w = unpack_from('>HH', jpeg, offset+5)
            return w, h
        offset += 2 + unpack_from('>H', jpeg, offset+2)[0]
    raise ValueError('Missing JPEG size')


def stream(kind, codec, scale, rate, length, buffer, sample, fmt, w=0, h=0):
    header = pack('<4s4sIHH8I4h', kind, codec, 0, 0, 0, 0, scale, rate, 0, length,
                  buffer, 0xffffffff, sample, 0, 0, w, h)
    return group(b'strl', chunk(b'strh', header) + chunk(b'strf', fmt))


def export(folder, rows, destination):
    files = [folder / ('%06d.jpg' % int(r['frame'])) for r in rows]
    w, h = dimensions(files[0].read_bytes())
    peak = max(p.stat().st_size for p in files)
    times = [float(r['seconds']) - float(rows[0]['seconds']) for r in rows]
    gap = max(b-a for a, b in zip(times, times[1:]))
    frames = math.ceil(times[-1]*FPS)+1
    print(f'{len(files)} frames at {w}x{h}, {times[-1]:.2f} s, longest gap {gap:.3f} s')
    if gap > .5:
        print('WARNING: capture stalls. Retain evidence and repeat the run.')
    raw = folder / 'game.s16le'
    hz = 0
    if raw.exists() and raw.stat().st_size:
        hz = int((folder / 'rate.txt').read_text(encoding='utf-8-sig'))
        print('Audio length %.2f s' % (raw.stat().st_size / (4*hz)))
    else:
        print('No game audio recorded')
    header = pack('<14I', round(1e6/FPS), peak*FPS + 4*hz, 0, 0x110, frames,
                  0, 1 + bool(hz), peak, w, h, 0, 0, 0, 0)
    bitmap = pack('<IiiHH4sIiiii', 40, w, h, 1, 24, b'MJPG', w*h*3, 0, 0, 0, 0)
    streams = stream(b'vids', b'MJPG', 1, FPS, frames, peak, 0, bitmap, w, h)
    if hz:
        pcm = pack('<HHIIHH', 1, 2, hz, hz*4, 4, 16)
        streams += stream(b'auds', bytes(4), 4, hz*4, frames*hz//FPS, 4*hz, 4, pcm)
    avi = destination.with_suffix('.avi')
    audio = raw.open('rb') if hz else None
    try:
        with avi.open('xb') as out:
            out.write(b'RIFF'+bytes(4)+b'AVI '+group(b'hdrl', chunk(b'avih', header)+streams))
            out.write(b'LIST'+bytes(4))
            start = out.tell()
            out.write(b'movi')
            index = bytearray()

            def append(name, data):
                index.extend(pack('<4sIII', name, 16, out.tell()-start, len(data)))
                out.write(chunk(name, data))

            i = 0
            for n in range(frames):
                while i+1 < len(files) and times[i+1] <= n/FPS:
                    i += 1
                jpeg = files[i].read_bytes()
                if dimensions(jpeg) != (w, h):
                    raise ValueError('Resolution changed during capture')
                append(b'00dc', jpeg)
                if audio:
                    size = 4*(((n+1)*hz//FPS) - n*hz//FPS)
                    append(b'01wb', audio.read(size).ljust(size, b'\0'))
            end = out.tell()
            out.write(chunk(b'idx1', index))
            size = out.tell()
            out.seek(start-4)
            out.write(pack('<I', end-start))
            out.seek(4)
            out.write(pack('<I', size-8))
    finally:
        if audio:
            audio.close()
    print('Ready:', avi)
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', str(avi),
                        '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-movflags', '+faststart', str(destination.with_suffix('.mp4'))], check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('directory', type=Path, help='new run folder, or existing frame folder with --encode')
    p.add_argument('--player', type=Path, default=Path('Build/SeaTrial/Minnow.exe'))
    p.add_argument('--rescue', action='store_true')
    p.add_argument('--encode', action='store_true', help='package an existing recording only')
    a = p.parse_args()
    root = a.directory.resolve()
    if not a.encode:
        run_pair(a.player.resolve(strict=True), root, a.rescue)
        if not a.rescue:
            verify(records(root / 'pilot'))
    deck = root if a.encode else root / 'deck'
    rows = records(deck)
    if not a.rescue:
        verify(rows)
    export(deck, rows, root / ('Net-Rescue' if a.rescue else 'Net-Deckhand'))


if __name__ == '__main__':
    main()
