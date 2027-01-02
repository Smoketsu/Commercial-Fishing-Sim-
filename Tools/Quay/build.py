#!/usr/bin/env python3
"""Build the Gull Inlet quay's models with the same baking as Tools/Astra, with no Astra request.

    python Tools/Quay/build.py full-size-folder [Name ...]

full-size-folder: where the full-size bakes go, outside git. Name: models to build, or all of them.
Writes Assets/Minnow/Art/Astra/<Name>/ (mesh and game textures). Needs bpy, numpy and pillow, as Tools/Astra/README.md says.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                       # this folder
ASTRA = HERE.parent / "Astra"                                # the shared baking and shrinking tools
sys.path.insert(0, str(ASTRA))


def one(folder, name):
    """Build one model in this process. folder: full-size folder. name: function in models.py, minnow.py or row.py."""
    import build                                             # Tools/Astra/build.py
    os.chdir(HERE)                                           # picture() reads the folder screens
    source = "\n".join((HERE / f).read_text(encoding="utf-8") for f in ("dials.py", "kit.py", "minnow.py", "row.py", "models.py"))
    rules = {}                                               # models.py's table of sizes, read without Blender
    exec(source[source.index("BUDGET = {"):], rules)
    size, budget = rules["BUDGET"][name]
    out = folder / name
    out.mkdir(parents=True, exist_ok=True)
    script = out / "script.py"                               # one file, as build.py expects
    ring = os.environ.get("RING", "TinMinnow")               # whose name MinnowRing gets
    script.write_text(source + f"\nRING = {ring!r}\n{name}()\n", encoding="utf-8")
    build.photograph = lambda *a: None                       # the scene pictures show more than single views
    build.main(script, out, name, budget, size)
    subprocess.run([sys.executable, str(ASTRA / "shrink.py"), str(folder), f"{name}={size}"], check=True)
    (ASTRA.parents[1] / f"Assets/Minnow/Art/Astra/{name}/{name}.fbx").write_bytes((out / f"{name}.fbx").read_bytes())
    print("BUILT", name, json.loads((out / "stats.json").read_text()), flush=True)


if __name__ == "__main__":
    # Next to this file, "build" would import itself, so Tools/Astra goes first on the path above.
    sys.path = [p for p in sys.path if Path(p or ".").resolve() != HERE]
    target = Path(sys.argv[1]).resolve()
    names = sys.argv[2:]
    if len(names) == 1:
        one(target, names[0])
    else:
        text = (HERE / "models.py").read_text(encoding="utf-8")
        table = {}
        exec(text[text.index("BUDGET = {"):], table)
        failed = [n for n in names or table["BUDGET"]        # a fresh process each, because Blender keeps state
                  if subprocess.run([sys.executable, __file__, str(target), n]).returncode]
        sys.exit("failed: " + " ".join(failed) if failed else 0)
