"""Reconstruct one or both Northbound review models using only Python's standard library."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parent
MODELS = {
    "full": ("Northbound-A2-R6.glb", 7, 39586760,
             "c43685e48af92d29dff79d581c29326ffe865edcb6aa2c2a4267ff0ad72fe6d0"),
    "exterior": ("Northbound-A2-R6-Exterior.glb", 2, 14415908,
                 "d3add43a6140287a8d958f65b9d24149194674a456139f711975acbb1608d52c"),
}


def unpack(key):
    name, count, size, digest = MODELS[key]
    dst = ROOT / name
    if dst.exists():
        if hashlib.sha256(dst.read_bytes()).hexdigest() != digest:
            raise FileExistsError(f"Different local model at {dst}. Move it before unpacking.")
        print(f"Verified existing {name}")
        return
    parts = [ROOT / "Models" / f"{name}.gz.{i:03d}" for i in range(count)]
    packed = io.BytesIO(b"".join(p.read_bytes() for p in parts))
    with gzip.GzipFile(fileobj=packed, mode="rb") as stream:
        data = stream.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected model bytes for {name}")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        clean = Path(tmp) / name
        clean.write_bytes(data)
        if dst.exists():
            raise FileExistsError(dst)
        clean.rename(dst)
    print(f"Verified {name}  {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=["both", *MODELS], nargs="?", default="both")
    choice = parser.parse_args().model
    for model in MODELS if choice == "both" else [choice]:
        unpack(model)
