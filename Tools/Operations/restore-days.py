"""Join the checked-in segments and verify the original economic run. No build dependencies."""
from pathlib import Path
import hashlib, tempfile
root=Path(__file__).resolve().parents[2]/'Docs'/'Operations'
dest=root/'days.csv.gz'
expected=next(s.split()[0] for s in (root/'Evidence'/'CFY5'/'economy.sha256').read_text().splitlines() if s.endswith(' days.csv.gz'))
def check(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ValueError('Checksum mismatch. Existing output left untouched.')
if dest.exists():
    check(dest)
else:
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
        tmp=Path(f.name)
        try:
            for n in range(17):
                f.write((root/'Days'/f'days.part{n:02d}').read_bytes())
            f.close()
            check(tmp)
            tmp.replace(dest)
        finally:
            if tmp.exists():tmp.unlink()
print('Verified',dest)
