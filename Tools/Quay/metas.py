#!/usr/bin/env python3
"""Give new models in Assets/Minnow/Art/Astra the import settings Unity wrote for an older one, with new ids.

    python Tools/Quay/metas.py Name [Name ...]

Files that already have a .meta are left alone. LineTub is the pattern: one mesh and three textures.
"""
import re
import sys
import uuid
from pathlib import Path

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Astra"        # where Unity reads the models
PATTERN = "LineTub"                                                          # model whose settings Unity wrote itself


def copy(old, new):
    """old, new: asset paths without .meta. Copies the settings with a fresh id."""
    target = Path(f"{new}.meta")
    if not target.exists():
        text = Path(f"{old}.meta").read_text(encoding="utf-8")
        text = re.sub(r"(?m)^guid: \w+", "guid: " + uuid.uuid4().hex, text, count=1)
        target.write_text(text.replace(PATTERN, new.name.split("-")[0].split(".")[0]), encoding="utf-8", newline="\n")


for name in sys.argv[1:]:
    copy(ART / PATTERN, ART / name)
    for end in (".fbx", "-Colour.png", "-Normal.png", "-Mask.png"):
        if not (ART / name / (name + end)).exists():
            sys.exit(f"{name}{end} is missing")
        copy(ART / PATTERN / (PATTERN + end), ART / name / (name + end))
    if (ART / name / (name + "-Far.fbx")).exists():                          # simple version for the distance
        copy(ART / PATTERN / (PATTERN + ".fbx"), ART / name / (name + "-Far.fbx"))
