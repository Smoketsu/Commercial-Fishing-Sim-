"""Ask OpenAI's Astra for a 3D model and save it where the Unity project can use it.

    python Tools/Astra/astra.py LobsterTrap "Weathered wooden lobster trap, 0.9 m long" --tris 6000
    python Tools/Astra/astra.py LobsterTrap --change "Make the netting green"

Astra cannot output a mesh. It writes a Blender script, build.py runs that script and takes
pictures, and Astra then looks at the pictures and corrects its own work. See README.md.

Requests use the ChatGPT plan signed in to Codex. Add --via api to use a billed OpenAI API key.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent            # Tools/Astra
REPO = HERE.parent.parent                         # repository root
ART = REPO / "Assets/Minnow/Art/Astra"            # finished models that Unity imports
SAVED = HERE / "Models"                           # per model: Astra's script, a picture and the request record
API = "https://api.openai.com/v1/responses"       # OpenAI Responses endpoint
MODEL = "gpt-6.3-astra"                           # Astra version, override with --model
BUILD_LIMIT = 1800                                # seconds one Blender build may take
REPLY_LIMIT = 1800                                # seconds to wait for one Astra reply

# The rules Astra must follow so every model arrives at the right size, facing and format.
# {tris} is the triangle budget for the whole model.
RULES = """You make game props for a realistic commercial fishing simulator set in cold Atlantic waters
(Unity 6 HDRP, first person, props are seen from about 1 m).
Art direction: weathered industrial realism. Working gear with wear, wet steel, salt staining and
scuffed paint, never toy-like.
Never model lettering, numbers, logos, labels, signs, stickers or gauge faces, not raised, cut in or as separate
pieces. Leave a clean, flat place for them, because the game lays flat decals there. Painted stripes and bands
belong in the material, never in the shape.
Write one complete Blender 5.3 Python script that builds the requested object.

Hard rules:
- Reply with exactly one ```python code block holding the whole script, never a fragment.
- The scene starts empty. Only create objects, meshes, curves, modifiers and materials.
- Import only bpy, bmesh, mathutils, math and random. No files, network, rendering, export,
  lights or cameras. Seed random.
- Metres at true real-world size, Z up. The front faces -Y. The base rests on z=0, centred on x=0, y=0.
- At most {tris} triangles in total after modifiers. Spend them on silhouette.
- Every surface must have correct outward normals. Give thin sheets real thickness.
- Every mesh needs a material whose surface is a single Principled BSDF. Only Base Color,
  Metallic, Roughness and Normal are kept: they are baked to textures. Procedural nodes are
  welcome for wear, grain, rust and salt. No transparency, emission, displacement or mix shaders.
- Do not unwrap UVs. All objects but moving parts are joined into one mesh with one texture set after your script runs.
- Only when the request asks for a moving part: name that one object Move_<Part>, for example
  Move_Lid, with its object origin on the hinge. It stays a separate child on the same texture.
  Overlap it with the body so no gap opens when it turns.
- Prefer bmesh and bpy.data over bpy.ops where practical. The script runs without a window.
"""

REVIEW = """The build worked. Measurements: {stats}
The picture shows the finished game model: front-left, back-right, side and top views.
Compare it with the request like a strict art lead: proportions, missing or floating parts,
holes, wrong scale, flat or noisy materials. If it is ready to ship, reply with only the word DONE.
Otherwise reply with the whole corrected script."""


def call(url, body=None):
    """Send one OpenAI request and return its JSON. body: dict to POST, or None to GET."""
    # The cloud environment swaps in the real key, so a placeholder is enough there.
    key = os.environ.get("OPENAI_API_KEY", "sk-placeholder")
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as error:
        sys.exit(f"OpenAI refused the request ({error.code}): {error.read().decode(errors='replace')[:600]}")


def codex_env():
    """Return the environment for Codex without API keys, so it can only use the saved sign-in."""
    return {k: v for k, v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY", "CODEX_API_KEY")}


def find_codex():
    """Return the path of the Codex program, which is needed to isolate Blender on either route."""
    codex = shutil.which("codex")                 # finds codex.cmd on Windows too
    if not codex:
        sys.exit("Codex is not installed. Run: npm install -g @openai/codex")
    return codex


def require_plan(codex):
    """Stop unless Codex is signed in with ChatGPT. codex: path of the Codex program."""
    status = subprocess.run([codex, "login", "status"], env=codex_env(), capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if "ChatGPT" not in status.stdout + status.stderr:
        # An API key saved in Codex would be billed, so do not use it silently.
        sys.exit("Codex is not signed in with ChatGPT. Run: codex login")


def ask_plan(content, previous, args, usage):
    """Same job as ask_api, through Codex and the ChatGPT plan. previous: Codex session id or None."""
    with tempfile.TemporaryDirectory() as desk:   # empty working folder, so Codex sees no project files
        answer = Path(desk) / "answer.txt"        # Codex writes its last message here
        command = [args.codex, "exec"] + (["resume", previous] if previous else []) + [
            "--json", "--skip-git-repo-check", "--ignore-user-config", "--disable", "shell_tool",
            "-m", args.model, "-c", f'model_reasoning_effort="{args.effort}"', "-c", 'sandbox_mode="read-only"']
        words = [] if previous else [RULES.format(tris=args.tris),
                                     "Answer in your reply only. Do not run commands or write files."]
        for number, part in enumerate(content):   # number keeps the picture file names apart
            if part["type"] == "input_text":
                words.append(part["text"])
            else:
                kind, data = part["image_url"].split(",", 1)  # "data:image/png;base64" and the picture itself
                picture = Path(desk) / f"picture{number}.{kind[11:].split(';')[0]}"
                picture.write_bytes(base64.b64decode(data))
                command += ["-i", str(picture)]
        command += ["-o", str(answer), "-"]       # "-" reads the message from standard input
        try:
            run = subprocess.run(command, input="\n\n".join(words), cwd=desk, env=codex_env(), capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=REPLY_LIMIT)
        except subprocess.TimeoutExpired:
            sys.exit(f"Astra did not answer within {REPLY_LIMIT} s.")
        events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
        done = next((e for e in events if e["type"] == "turn.completed"), None)  # present only on success
        if run.returncode or not done or not answer.exists():
            problems = [str(e.get("message") or e.get("error")) for e in events if e["type"] in ("error", "turn.failed")]
            sys.exit("Codex stopped: " + ("\n".join(problems[-2:]) or run.stderr[-600:]))
        usage["input"] += done["usage"]["input_tokens"]
        usage["output"] += done["usage"]["output_tokens"]
        session = next((e["thread_id"] for e in events if e["type"] == "thread.started"), previous)
        return session, answer.read_text(encoding="utf-8")


def ask_api(content, previous, args, usage):
    """Send Astra one message through the billed API and wait for the answer.

    content: list of Responses API input parts (text and images)
    previous: id of the earlier reply this continues, or None for a new conversation
    args: command line options
    usage: running {"input": n, "output": n} token totals, updated here
    Returns (reply id, reply text).
    """
    reply = call(API, {
        "model": args.model, "instructions": RULES.format(tris=args.tris),
        "input": [{"role": "user", "content": content}], "previous_response_id": previous,
        "reasoning": {"effort": args.effort}, "max_output_tokens": 60000,
        "background": True})  # background: long answers would outlive a single connection
    deadline = time.time() + REPLY_LIMIT          # clock time at which we give up
    while reply["status"] in ("queued", "in_progress"):
        if time.time() > deadline:
            sys.exit(f"Astra did not answer within {REPLY_LIMIT} s (response {reply['id']}).")
        time.sleep(5)
        try:
            reply = call(f"{API}/{reply['id']}")
        except (urllib.error.URLError, TimeoutError) as error:
            print("  connection dropped, checking again:", error)
    spent = reply.get("usage") or {}              # tokens billed for this reply
    usage["input"] += spent.get("input_tokens", 0)
    usage["output"] += spent.get("output_tokens", 0)
    if reply["status"] != "completed":
        sys.exit(f"Astra stopped early: {reply.get('error') or reply.get('incomplete_details')}")
    return reply["id"], "".join(part.get("text", "") for item in reply["output"]
                                if item["type"] == "message" for part in item["content"])


def script_in(answer):
    """Return the Python script inside Astra's answer, or None when there is none."""
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", answer, re.S)
    return max(blocks, key=len) if blocks else None


def isolated(codex, folder, command):
    """Wrap command so Codex's sandbox runs it without network or access to personal files.

    codex: path of the Codex program; folder: the only folder the command may write; command: argument list
    """
    program = Path(codex)
    # npm keeps Codex's own files beside codex.cmd on Windows and behind the codex link elsewhere.
    package = (program.parent / "node_modules/@openai" if os.name == "nt" else program.resolve().parents[2])
    # Readable: build.py, this Python with bpy, and the sandbox program. Everything else is refused.
    rules = {":minimal": "read", str(folder): "write"}
    for path in (HERE / "build.py", sys.prefix, sys.base_prefix, package):
        rules.setdefault(str(Path(path).resolve()), "read")
    table = ", ".join(f"{json.dumps(path)} = {json.dumps(access)}" for path, access in rules.items())
    return [codex, "sandbox", "-c", f"permissions.astra.filesystem={{ {table} }}",
            "-c", "permissions.astra.network={ enabled = false }", "-P", "astra", "-C", str(folder), "--", *command]


def build(script, name, folder, args):
    """Run one Astra script through Blender, cut off from personal files and the network.

    script: Astra's Python source; name: model name; folder: empty folder for the output
    Returns (stats dict, None) on success or (None, error text) on failure.
    """
    source = folder / f"{name}.py"                # script file handed to build.py
    source.write_text(script, encoding="utf-8")
    # Model-written code gets no API key: only the variables a program needs to start.
    safe = {k: v for k, v in os.environ.items() if k.upper() in (
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP", "HOME", "LANG",
        "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "CODEX_HOME")}
    # A private file in the home folder. build.py refuses to run the script if it can open this.
    handle, canary = tempfile.mkstemp(prefix=".astra-canary-", dir=Path.home())
    os.close(handle)
    try:
        run = subprocess.run(isolated(args.codex, folder, [
                                 sys.executable, str(HERE / "build.py"), str(source), str(folder), name,
                                 str(args.tris), str(args.size), canary]),
                             cwd=folder, env=safe, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=BUILD_LIMIT)
    except subprocess.TimeoutExpired:
        return None, f"The build took longer than {BUILD_LIMIT} s. Simplify it."
    finally:
        os.unlink(canary)
    if "ISOLATED" not in run.stdout:              # printed by build.py once its own checks pass
        sys.exit("Blender could not be isolated, so Astra's script was not run.\n" + (run.stderr or run.stdout)[-1500:])
    if any(path.is_symlink() for path in folder.iterdir()):
        sys.exit("Astra's script made a link to another file. Nothing was saved.")
    stats = folder / "stats.json"                 # written last by build.py, so it marks success
    if run.returncode or not stats.exists():
        return None, (run.stderr or run.stdout)[-3000:]
    return json.loads(stats.read_text()), None


def text(words):
    """Wrap words as a Responses API text part."""
    return {"type": "input_text", "text": words}


def image(path):
    """Wrap a picture file as a Responses API image part. path: a .png, .jpg or .jpeg file."""
    kind = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg"}.get(path.suffix.lower())
    if not kind:
        sys.exit(f"{path} is not a .png or .jpg picture.")
    return {"type": "input_image", "image_url": f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()}


def main():
    cli = argparse.ArgumentParser(description="Ask Astra for a 3D model.")
    cli.add_argument("name", help="model name, letters and digits, e.g. LobsterTrap")
    cli.add_argument("request", nargs="?", help="what to make, with real dimensions")
    cli.add_argument("--change", help="change an existing model instead of starting again")
    cli.add_argument("--picture", type=Path, action="append", default=[], metavar="FILE",
                     help="reference picture to show Astra, .png or .jpg, may be repeated")
    cli.add_argument("--tris", type=int, help="triangle budget (default 8000, or the saved one)")
    cli.add_argument("--size", type=int, default=1024, help="texture width in pixels")
    cli.add_argument("--rounds", type=int, default=2, help="how many times Astra may review its pictures")
    cli.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    cli.add_argument("--model", default=MODEL)
    cli.add_argument("--via", default="plan", choices=["plan", "api"],
                     help="plan: your ChatGPT plan through Codex. api: a billed OpenAI API key")
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", args.name):
        cli.error("name must be letters and digits only")
    if bool(args.request) == bool(args.change):
        cli.error("give either a request or --change")

    record_file = SAVED / f"{args.name}.json"     # request record from the last successful run
    old = json.loads(record_file.read_text(encoding="utf-8")) if record_file.exists() else None
    if args.request and old:
        cli.error(f"{args.name} already exists. Use --change or another name.")
    if args.change and not old:
        cli.error(f"{args.name} does not exist yet.")
    args.tris = args.tris or (old["tris"] if old else 8000)

    args.codex = find_codex()                     # path of the Codex program
    ask = ask_api                                 # function that talks to Astra
    if args.via == "plan":
        require_plan(args.codex)
        ask = ask_plan
    history = old["requests"] if old else []      # every request made for this model, oldest first
    history = history + [args.change or args.request]
    usage = {"input": 0, "output": 0}
    message = [text(f"Make this object, named {args.name}: {args.request}")]
    if args.change:
        saved_script = (SAVED / f"{args.name}.py").read_text(encoding="utf-8")
        message = [text(f"This script builds {args.name}. Requests so far: {history[:-1]}\n"
                        f"```python\n{saved_script}\n```\nChange it as follows and keep the rest: {args.change}")]

    if args.picture:
        message += [text("These pictures are references for style, materials and wear. Follow the request for what to build.")]
        message += [image(path) for path in args.picture]

    previous = None                               # last Astra reply id, keeps the conversation going
    best = None                                   # (script, stats, folder) of the newest build that worked
    reviews = fixes = 0                           # picture reviews and failed builds so far
    with tempfile.TemporaryDirectory() as temp:
        while True:
            print("Asking Astra...", flush=True)
            try:
                previous, answer = ask(message, previous, args, usage)
            except (SystemExit, OSError) as error:    # refused, timed out, over the limit or offline
                if not best:
                    raise
                print("Astra could not be reached again, keeping the last version that worked:", error)
                break
            script = script_in(answer)
            if not script and best:
                print("Astra is satisfied." if answer.strip().strip(".") == "DONE" else "Astra sent no script: " + answer[:300])
                break
            folder = Path(temp).resolve() / str(reviews + fixes)
            folder.mkdir()
            print("Building in Blender...", flush=True)
            stats, error = build(script, args.name, folder, args) if script else (None, "No python code block.")
            if error:
                fixes += 1
                print("Build failed:", error.strip().splitlines()[-1], flush=True)
                if fixes > 3:
                    if best:
                        break                     # keep the last version that worked
                    sys.exit("Astra could not produce a working script after 4 tries.")
                message = [text("The build failed. Reply with the whole corrected script.\n" + error)]
                continue
            best = (script, stats, folder)
            print("Built:", stats, flush=True)
            if reviews >= args.rounds:
                break
            reviews += 1
            message = [text(REVIEW.format(stats=stats)), image(folder / "preview.png")]

        script, stats, folder = best
        target = ART / args.name                  # this model's folder inside the Unity project
        target.mkdir(parents=True, exist_ok=True)
        SAVED.mkdir(exist_ok=True)
        for suffix in (".fbx", "-Colour.png", "-Normal.png", "-Mask.png"):
            (target / (args.name + suffix)).write_bytes((folder / (args.name + suffix)).read_bytes())
        (SAVED / f"{args.name}.png").write_bytes((folder / "preview.png").read_bytes())
        (SAVED / f"{args.name}.py").write_text(script, encoding="utf-8")
        record_file.write_text(json.dumps({"requests": history, "tris": args.tris, "stats": stats},
                                          indent=2) + "\n", encoding="utf-8")
    print(f"Saved {target.relative_to(REPO)}. Tokens: {usage['input']} in, {usage['output']} out.")


if __name__ == "__main__":
    main()
