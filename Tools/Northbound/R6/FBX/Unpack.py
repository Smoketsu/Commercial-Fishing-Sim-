"""Rebuild the R6 FBX archive and verify its contents with standard Python."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / 'Northbound-R6-Unity-FBX.zip'
DIGEST = '023ae788daa59a5116f3a9146003539877ec2d6ea5f4abc2bf528417aad4ddd0'
DEST = ROOT / 'Ready'


def verify(root):
    for version in ('Full', 'Exterior'):
        folder = root / version
        report = json.loads((folder / 'Roundtrip.json').read_text(encoding='utf8'))
        model = folder / Path(report['source']).with_suffix('.fbx')
        if sha256(model.read_bytes()).hexdigest() != report['fbxSHA256']:
            raise ValueError(f'Unexpected model bytes in {model}')
        textures = set()

        def scan(value):
            if isinstance(value, dict):
                if 'path' in value:
                    path = folder / value['path']
                    if not path.is_file():
                        raise FileNotFoundError(path)
                    textures.add(path)
                for v in value.values():
                    scan(v)
            elif isinstance(value, list):
                for v in value:
                    scan(v)

        scan(json.loads((folder / 'Materials.json').read_text(encoding='utf8')))
        if len(textures) != report['textureFiles']:
            raise ValueError(f'Incomplete texture set in {folder}')
        print(f'Verified {model.name} and {len(textures)} texture references')


def main():
    data = b''.join((ROOT / 'Parts' / f'{ARCHIVE.name}.{i:03d}').read_bytes()
                    for i in range(13))
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError('FBX archive checksum mismatch. Check the branch and all 13 parts.')
    if ARCHIVE.exists() and ARCHIVE.read_bytes() != data:
        raise FileExistsError(f'Move the different archive aside first: {ARCHIVE}')
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp) / 'Ready'
        with ZipFile(BytesIO(data)) as z:
            z.extractall(stage)
        verify(stage)
        if DEST.exists():
            for src in stage.rglob('*'):
                dest = DEST / src.relative_to(stage)
                if src.is_file() and (not dest.is_file() or src.read_bytes() != dest.read_bytes()):
                    raise FileExistsError(f'Existing output differs. Move Ready aside first: {dest}')
        else:
            stage.rename(DEST)
        if not ARCHIVE.exists():
            archive = Path(tmp) / ARCHIVE.name
            archive.write_bytes(data)
            archive.rename(ARCHIVE)
    print('Read', DEST / 'README.md')
    print('Unity testing prompt:', ROOT.parents[3] / 'Docs/Northbound/R6/Northbound-R6-Unity-Prompt.md')


if __name__ == '__main__':
    main()
