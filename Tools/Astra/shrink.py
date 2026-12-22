#!/usr/bin/env python3
"""Make the game copies of finished models' textures, small enough to keep in git.

    python Tools/Astra/shrink.py full-size-folder Name=size [Name=size ...]

full-size-folder: holds <Name>/<Name>-Colour.png, -Normal.png and -Mask.png as build.py baked them. It is not changed.
Name=size: a model, and the width in pixels of its colour and normal maps. The mask map is never wider than 1024.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra"  # where Unity reads the models


def shrink(image, size, normal=False):
    """Return image at most size pixels wide, by averaging whole blocks. normal: directions, so keep their length at one."""
    if image.width <= size:
        return image
    if image.width % size:
        raise ValueError(f"{image.width} pixels cannot be split evenly into {size}. Use a half or a quarter.")
    step = image.width // size                                          # source pixels per new pixel
    blocks = np.asarray(image, np.float32).reshape(size, step, size, step, -1).mean((1, 3))  # each channel on its own; Pillow would weigh them by smoothness
    if normal:
        lean = blocks / 127.5 - 1                                       # surface directions, from -1 to 1
        lean /= np.maximum(np.linalg.norm(lean, axis=2, keepdims=True), 1e-6)
        blocks = (lean + 1) * 127.5
    return Image.fromarray(np.rint(blocks).astype(np.uint8))


if __name__ == "__main__":
    source = Path(sys.argv[1])
    for pair in sys.argv[2:]:
        name, size = pair.split("=")
        (ART / name).mkdir(parents=True, exist_ok=True)
        for kind in ("Colour", "Normal", "Mask"):
            image = Image.open(source / name / f"{name}-{kind}.png")
            if kind != "Mask":
                image = image.convert("RGB")                            # only the mask uses its fourth channel, for smoothness
            wide = min(int(size), 1024) if kind == "Mask" else int(size)
            shrink(image, wide, kind == "Normal").save(ART / name / f"{name}-{kind}.png", compress_level=9)
