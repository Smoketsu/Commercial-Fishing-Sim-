"""Export existing Unity Game view JPEGs with original timing. No renderer or encoder."""
import argparse
import csv
import math
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def export(root, output, setting=False, recover=False):
    with (root/'frames.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) < 2:
        raise ValueError('Empty capture')
    if recover:
        from pair import validate_recovery
        validate_recovery(rows)
    elif setting:
        from pair import validate_set
        validate_set(rows)
    last = -1
    with tempfile.TemporaryFile() as data:
        with ZipFile(data, 'w', ZIP_DEFLATED, compresslevel=1) as archive:
            for index, row in enumerate(rows):
                t = float(row['seconds'])
                if not math.isfinite(t) or not 0 <= t <= 180 or t <= last or int(row['frame']) != index:
                    raise ValueError('Invalid frame order or clock')
                name = f'{index:05}.jpg'
                archive.write(root/name, name)
                last = t
            for name in ('frames.csv', 'capture.txt', 'listener.wav'):
                if (root/name).is_file():
                    archive.write(root/name, name)
        data.seek(0)
        with ZipFile(data) as z:
            if z.testzip() is not None:
                raise ValueError('Failed capture integrity check')
        data.seek(0)
        output.mkdir(parents=True, exist_ok=False)
        index = 0
        while chunk := data.read(900000):
            (output/f'capture.zip.{index:05}').write_bytes(chunk)
            index += 1
    print(f'{len(rows)} unmodified frames, {index} parts in {output}. Concatenate in name order to restore capture.zip.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--set', action='store_true')
    args = parser.parse_args()
    export(args.source, args.destination, args.set)
