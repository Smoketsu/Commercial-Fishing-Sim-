"""Checks for the Astra tool. Free to run: nothing here contacts OpenAI.

    python Tools/Astra/test_astra.py
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

import astra
import build

# A painted 1 x 2 x 0.5 m block with a small metal knob on its front (-Y) face.
SAMPLE = """
import bpy
def paint(name, colour, metal, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = colour
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m
for spot, size, m in (((0, 0, .25), (1, 2, .5), paint("Red", (1, 0, 0, 1), 0, .75)),
                      ((0, -1.1, .25), (.2, .2, .2), paint("Steel", (0, 0, 1, 1), 1, .25))):
    bpy.ops.mesh.primitive_cube_add(size=1, location=spot)
    bpy.context.object.scale = size
    bpy.context.object.data.materials.append(m)
"""

# The same block with the knob as a moving part, hinged where it meets the block.
HINGED = SAMPLE + """
bpy.context.object.name = "Move_Knob"
for v in bpy.context.object.data.vertices: v.co.y -= .5
bpy.context.object.location.y += .1
"""

assert astra.script_in("Sure\n```python\nimport bpy\n```\n") == "import bpy\n"
assert astra.script_in("DONE") is None
for bad in ("import os", "from subprocess import run", "open('x')", "__import__('os')"):
    try:
        build.check(bad)
    except ValueError:
        continue
    raise AssertionError("allowed: " + bad)

# Slips past build.check through random's own copy of os, then tries what a hostile script would.
ESCAPE = """
import random
os, tries, home = random._os, [], HOME
def attempt(name, action):
    try: action()
    except OSError: return
    tries.append(name)
attempt("read home", lambda: os.open(os.path.join(home, ".astra-secret"), os.O_RDONLY))
attempt("write home", lambda: os.mkdir(os.path.join(home, ".astra-escape")))
attempt("read tool", lambda: os.open(TOOL, os.O_RDONLY))
attempt("network", lambda: os.sys.modules["socket"].create_connection(("api.openai.com", 443), 3))
raise SystemExit("ESCAPED " + repr(tries))
"""

# A thin 2 m square hoop: laid out whole it would enclose an empty square and use almost none of the texture.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_torus_add(major_segments=4, minor_segments=8, major_radius=1.4, minor_radius=.016)
assert build.unwrap(bpy.context.object, 1024) > .1

# A small plate let into a block, flush with its top: the plate must come up, the block must stay.
bpy.ops.wm.read_factory_settings(use_empty=True)
for size in (1, .2):
    bpy.ops.mesh.primitive_cube_add(size=size, location=(0, 0, -size / 2))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.join()
flush = bpy.context.object
assert build.apart(flush) == 1 and build.apart(flush) == 0
flush.data.transform(flush.matrix_world)
assert np.allclose(sorted({round(v.co.z, 4) for v in flush.data.vertices}), (-1, -.2, 0, .0015), atol=1e-4)

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp).resolve()                             # throwaway output
    options = argparse.Namespace(tris=24, size=256, codex=astra.find_codex())  # two boxes of 12 triangles
    stats, error = astra.build(SAMPLE, "Block", folder, options)
    assert not error, error
    assert stats.pop("texture_used") > .2, stats
    assert stats == {"triangles": 24, "width_m": 1, "depth_m": 2.2, "height_m": .5, "base_z_m": 0}, stats
    (folder / "over").mkdir()
    options.tris = 23                                         # one too few
    assert "over the budget" in astra.build(SAMPLE, "Block", folder / "over", options)[1]

    (folder / "escape").mkdir()
    script = ESCAPE.replace("HOME", json.dumps(str(Path.home())))\
        .replace("TOOL", json.dumps(str(astra.HERE / "README.md")))
    build.check(script)                                       # the word filter misses it, the sandbox must not
    secret = Path.home() / ".astra-secret"                    # stands in for a login file
    secret.write_text("secret")
    try:
        error = astra.build(script, "Block", folder / "escape", options)[1]
    finally:
        secret.unlink()
    assert error.strip().endswith("ESCAPED []"), error

    def pixels(suffix, data):
        """Read a texture. data: True for non-colour maps."""
        image = bpy.data.images.load(str(folder / ("Block" + suffix)))
        image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        image.alpha_mode = "CHANNEL_PACKED"
        return np.array(image.pixels).reshape(-1, 4)
    colour, mask = pixels("-Colour.png", False), pixels("-Mask.png", True)
    red, blue = colour[:, 0] > .9, colour[:, 2] > .9          # texels of the block and the knob
    assert red.any() and blue.any()
    assert np.median(mask[red, 0]) < .02 and abs(np.median(mask[red, 3]) - .25) < .02
    assert np.median(mask[blue, 0]) > .98 and abs(np.median(mask[blue, 3]) - .75) < .02

    # The raw FBX must hold the knob toward +Z with Y up: Unity's forward and up.
    from io_scene_fbx import parse_fbx
    def find(node, key):
        """Yield every FBX element called key below node."""
        for child in node.elems:
            if child.id == key:
                yield child
            yield from find(child, key)
    root = parse_fbx.parse(str(folder / "Block.fbx"))[0]
    points = np.array(next(find(root, b"Vertices")).props[0]).reshape(-1, 3)
    points = points / (points[:, 0].max() * 2)                # back to metres, block is 1 m wide
    assert np.allclose(points.max(0), (.5, .5, 1.2), atol=.01), points.max(0)
    assert np.allclose(points.min(0), (-.5, 0, -1), atol=.01), points.min(0)
    # A moving part must arrive in Unity's axes as a child on its hinge, with the other textures shared.
    (folder / "hinged").mkdir()
    options.tris = 24
    stats, error = astra.build(HINGED, "Block", folder / "hinged", options)
    assert not error, error
    assert stats["triangles"] == 24 and stats["depth_m"] == 2.2, stats
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(folder / "hinged/Block.fbx"))
    knob, block = bpy.data.objects["Knob"], bpy.data.objects["Block"]
    assert knob.parent == block and len(knob.data.polygons) == 6 and len(block.data.polygons) == 6
    assert np.allclose(knob.matrix_world.translation, (0, -1, .25), atol=.001), knob.matrix_world
    reach = np.array([knob.matrix_world @ v.co for v in knob.data.vertices])
    assert np.allclose(reach.min(0), (-.1, -1.2, .15), atol=.001) and np.allclose(reach.max(0), (.1, -1, .35), atol=.001), reach
    root = parse_fbx.parse(str(folder / "hinged/Block.fbx"))[0]
    turns = [p.props[4:7] for p in find(root, b"P") if p.props[0] == b"Lcl Rotation"]
    assert np.allclose(turns, 0, atol=.001), turns            # Unity must not see a tilted hinge
# A request that fails during review must still save the version that worked.
with tempfile.TemporaryDirectory() as temp:
    replies = iter([("first", "```python\nscript\n```")])     # one good answer, then the plan runs out

    sent = []                                                 # content of every message to Astra

    def fake_ask(content, *_):
        """Stand in for Astra."""
        sent.append(content)
        for reply in replies:
            return reply
        sys.exit("limit reached")

    def fake_build(script, name, folder, args):
        """Stand in for Blender: write the files a build leaves behind."""
        for file in (name + ".fbx", name + "-Colour.png", name + "-Normal.png", name + "-Mask.png", "preview.png"):
            (folder / file).write_bytes(b"x")
        return {"triangles": 1}, None

    astra.REPO = Path(temp)                                   # save into the throwaway folder
    astra.ART, astra.SAVED = Path(temp) / "Art", Path(temp) / "Models"
    astra.ask_api, astra.build = fake_ask, fake_build
    sys.argv = ["astra.py", "Bucket", "a bucket", "--via", "api"]
    for file in ("one.png", "two.JPG"):                       # two reference pictures
        (Path(temp) / file).write_bytes(b"x")
        sys.argv += ["--picture", str(Path(temp) / file)]
    astra.main()
    assert (astra.ART / "Bucket/Bucket.fbx").exists() and (astra.SAVED / "Bucket.json").exists()
    kinds = [part["image_url"].split(";")[0] for part in sent[0] if part["type"] == "input_image"]
    assert kinds == ["data:image/png", "data:image/jpeg"], kinds
print("PASS")
