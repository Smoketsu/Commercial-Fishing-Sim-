"""Launch two windowed Unity players on loopback. No input injection or generated frames."""
import argparse
from pathlib import Path
import re
import subprocess
import time
from gameview import pack


def read(log):
    return log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''


def run(exe, capture):
    exe = exe.resolve(strict=True)
    out = exe.parent / time.strftime('Crew-%Y%m%d-%H%M%S')
    out.mkdir()
    print(f'Logs in {out}', flush=True)
    players = {}

    def launch(role):
        log = out / (role + '.log')
        args = [str(exe), '-line' + role, '-screen-fullscreen', '0',
                '-screen-width', '1280', '-screen-height', '720', '-logFile', str(log)]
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
    for role, (process, log) in players.items():
        lines = read(log)
        verdict = re.findall(r'^(?:PASS|FAIL) tick=.*$', lines, re.M)
        print(role, verdict or 'No final verdict')
        if process.returncode or len(verdict) != 1 or not re.match(
                r'PASS tick=\d+ returned=6 iced=3 lost=0\b', verdict[0]):
            failures.append(role + ' simulation')
        if capture:
            paths = re.findall(r'Longline Game view evidence saved at (.+)', lines)
            if len(paths) != 1:
                failures.append(role + ' missing recording')
                continue
            root = Path(paths[0].strip())
            try:
                pack(root)
            except (OSError, ValueError, subprocess.CalledProcessError, SystemExit) as exc:
                print(f'{exc}\nKeep the full original capture folder at {root}')
                failures.append(role + ' MP4')
    if failures:
        raise SystemExit('Review ' + ', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, default=Path('Builds/Longline/NeedleSound.exe'))
    parser.add_argument('--capture', action='store_true')
    args = parser.parse_args()
    run(args.exe, args.capture)
