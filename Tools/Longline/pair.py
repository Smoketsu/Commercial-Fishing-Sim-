"""Launch two windowed Unity players on loopback. No input injection or generated frames."""
import argparse
import csv
from pathlib import Path
import re
import subprocess
import time
from gameview import encoder, pack


def read(log):
    return log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''


def validate_recovery(rows):
    settle = next((i for i, row in enumerate(rows) if row['settled'] == 'True'), None)
    if settle is None:
        raise ValueError('No seabed contact before pickup')
    validate_set(rows[:settle+1])
    expected = iter(['Hooked', 'AtRail', 'Belayed', 'Threaded', 'AtRoller'])
    phase = next(expected)
    lifted = paused = resumed = hauling = False
    for r in rows[settle+1:]:
        if r['recovery'] == phase:
            phase = next(expected, None)
        if r['recovery'] == 'Threaded':
            if float(r['feed']) > 0:
                lifted = True
                resumed |= paused
            elif lifted and r['drive'] == 'Brake':
                paused = True
        if r['stage'] == 'Haul' and float(r['feed']) > 0:
            hauling = True
    if phase or not resumed or not hauling or rows[-1]['drive'] != 'Brake':
        raise ValueError('Missing pickup, brake hold, restart or first powered haul')


def validate_set(rows):
    """Require recorded frames from every phase, independently of the final log."""
    if not rows or rows[-1]['settled'] != 'True' or int(rows[-1]['released']) != 12:
        raise ValueError('Missing full set or seabed contact')
    stages = iter(('HeldA', 'CastA', 'FloatA', 'LeadDown', 'Paying', 'TailDown', 'HeldB', 'CastB', 'Complete'))
    expected = next(stages)
    lifted = pilot = False
    for row in rows:
        if row['phase'] == expected:
            expected = next(stages, None)
        lifted |= row['lifted'] == 'True' and int(row['crossed']) > 0
        pilot |= int(row['pilot']) == 2 and int(row['driver']) == 1
    if expected or not lifted or not pilot:
        raise ValueError(f'Missing deployment evidence (next phase {expected}, lift {lifted}, helm {pilot})')


def rack_pair(host, guest, output, setting=False, recover=False):
    """Keep the originals. Align the review copy at the first second of shared simulation."""
    def anchor(folder):
        with (folder/'frames.csv').open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        if recover:
            validate_recovery(rows)
        elif setting:
            validate_set(rows)
        elif not rows or int(rows[-1]['baited']) != 12 or int(rows[-1]['repairs']) != 0:
            raise ValueError(f'Incomplete rack footage in {folder}')
        if not any(int(r['seat1hook']) and int(r['seat2hook']) for r in rows):
            raise ValueError('No simultaneous rack work recorded')
        mark = min(rows, key=lambda row: abs(int(row['tick'])-50))
        if abs(int(mark['tick']) - 50) > 12:
            raise ValueError('Missing first second of crew capture')
        return float(mark['seconds'])-float(rows[0]['seconds'])
    times = [anchor(host), anchor(guest)]
    cmd = [encoder(), '-hide_banner', '-loglevel', 'error', '-n']
    for folder, t in zip([host, guest], times):
        cmd += ['-ss', str(t-min(times)), '-i', str(folder/'GameView.mp4')]
    cmd += ['-filter_complex', '[0:v][1:v]hstack=inputs=2:shortest=1[v]', '-map', '[v]',
            '-map', '0:a?', '-c:a', 'aac', '-c:v', 'libx264', '-crf', '17', '-fps_mode', 'vfr',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)]
    subprocess.run(cmd, check=True)
    print(f'Paired Game views (host left, guest right, host mix): {output}')


def run(exe, capture, bait=False, setting=False, raw=False, recover=False):
    exe = exe.resolve(strict=True)
    out = exe.parent / time.strftime('Crew-%Y%m%d-%H%M%S')
    out.mkdir()
    print(f'Logs in {out}', flush=True)
    players = {}

    def launch(role):
        log = out / (role + '.log')
        args = [str(exe), '-line' + role, '-screen-fullscreen', '0',
                '-screen-width', '1280', '-screen-height', '720', '-logFile', str(log)]
        if recover:
            args += ['-lineSet', '-lineRecover']
        elif setting:
            args += ['-lineSet']
        elif bait:
            args += ['-lineBait']
        if capture:
            args += ['-lineCapture']
        players[role] = (subprocess.Popen(args, cwd=exe.parent), log)

    try:
        launch('Host')
        host, log = players['Host']
        end = time.monotonic() + 90
        while 'Longline host listening on loopback' not in read(log):
            if time.monotonic() > end or host.poll() is not None:
                raise RuntimeError(f'Host did not start. See {log}')
            time.sleep(.4)
        launch('Join')
        end = time.monotonic() + 195
        while any(p.poll() is None for p, _ in players.values()):
            if time.monotonic() > end:
                raise TimeoutError(f'Crew did not finish. See {out}')
            time.sleep(.5)
    finally:
        for process, _ in players.values():
            if process.poll() is None:
                process.kill()
                process.wait()

    failures = []
    recordings = []
    for role, (process, log) in players.items():
        lines = read(log)
        verdict = re.findall(r'^(?:PASS|FAIL) tick=.*$', lines, re.M)
        print(role, verdict or 'No final verdict')
        expected = (r'PASS tick=\d+ pickedB=True cleat=True weight=True pause=True' if recover else
                    r'PASS tick=\d+ deployed=12 settled=True recovery=True pilot=True' if setting else
                    r'PASS tick=\d+ baited=12 loose=0 repairs=0\b' if bait else
                    r'PASS tick=\d+ returned=6 iced=3 lost=0\b')
        if process.returncode or len(verdict) != 1 or not re.match(expected, verdict[0]):
            failures.append(role + ' simulation')
        if capture:
            paths = re.findall(r'Longline Game view evidence saved at (.+)', lines)
            if len(paths) != 1:
                failures.append(role + ' missing recording')
                continue
            root = Path(paths[0].strip())
            try:
                if raw:
                    from raw_capture import export
                    export(root, out/role, setting, recover)
                    continue
                pack(root)
                recordings.append(root)
            except (OSError, ValueError, subprocess.CalledProcessError, SystemExit) as exc:
                print(f'{exc}\nKeep the full original capture folder at {root}')
                failures.append(role + ' MP4')
    if not failures and recover and capture and not raw:
        rack_pair(*recordings, out/'Recovery-Both-Seats.mp4', recover=True)
    elif not failures and setting and capture and not raw:
        rack_pair(*recordings, out/'Deployment-Both-Seats.mp4', setting=True)
    elif not failures and bait and capture and not raw:
        rack_pair(*recordings, out/'Baiting-Both-Seats.mp4')
    if failures:
        raise SystemExit('Review ' + ', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, default=Path('Builds/Longline/NeedleSound.exe'))
    parser.add_argument('--capture', action='store_true')
    parser.add_argument('--raw', action='store_true', help='Capture and export original frames without FFmpeg')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--recover', action='store_true', help='Continue to B pickup, anchor and first haul')
    mode.add_argument('--set', dest='setting', action='store_true', help='Rack to seabed, deckhand and helm')
    mode.add_argument('--bait', action='store_true', help='Two first-person views at the hook rack')
    args = parser.parse_args()
    run(args.exe, args.capture or args.raw, args.bait, args.setting, args.raw, args.recover)
