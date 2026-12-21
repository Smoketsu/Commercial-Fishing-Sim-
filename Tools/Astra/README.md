# Ask Astra for a 3D model

Give a sentence, get a textured model in the Unity project. OpenAI's Astra cannot output a mesh file. It writes a Blender script instead. `build.py` runs that script, bakes the textures and takes pictures. Astra looks at the pictures and corrects its work up to two times.

## Make or change a model

```
python Tools/Astra/astra.py LobsterTrap "Weathered wooden lobster trap, 0.9 m long" --tris 6000
python Tools/Astra/astra.py LobsterTrap --change "Make the netting green"
```

Give real dimensions in the request. Then in Unity choose **Minnow → Import Astra models** and drag the prefab from `Assets/MinnowGenerated/Astra` into a scene.

| Option | Meaning | Default |
| --- | --- | --- |
| `name` | Model name, letters and digits only | required |
| `request` | What to make | required for a new model |
| `--change` | What to change on an existing model | none |
| `--tris` | Triangle budget for the whole model | 8000, or the saved budget |
| `--size` | Texture width and height in pixels | 1024 |
| `--rounds` | How many times Astra reviews its own pictures | 2 |
| `--effort` | How hard Astra thinks: low, medium, high, xhigh, max | medium |
| `--model` | OpenAI model name | gpt-6.3-astra |
| `--via` | `plan` uses your ChatGPT plan through Codex. `api` uses a billed OpenAI API key | plan |

## Files for each model

| File | Contents |
| --- | --- |
| `Assets/Minnow/Art/Astra/<Name>/<Name>.fbx` | The mesh in metres, front facing Unity +Z, base at zero |
| `<Name>-Colour.png`, `-Normal.png`, `-Mask.png` | HDRP maps. Mask is metallic, occlusion, unused, smoothness |
| `Tools/Astra/Models/<Name>.png` | Four-view picture to review before opening Unity |
| `Tools/Astra/Models/<Name>.py` | Astra's Blender script, reused by `--change` |
| `Tools/Astra/Models/<Name>.json` | Every request made, triangle budget and measured size |

## Setup

- Python 3.13 and `pip install bpy==5.3.1` (Blender as a Python package, about 1 GB). Blender itself is not needed.
- To use your ChatGPT plan: `npm install -g @openai/codex`, then `codex login` and sign in with ChatGPT in the browser. Usage counts toward the plan's Codex allowance. The tool stops, rather than billing, if Codex is not signed in with ChatGPT.
- To use the API: add `--via api` and set `OPENAI_API_KEY`. The project's cloud environment already supplies the key. Requests are billed to that OpenAI account.
- The token count is printed at the end either way.
- `python Tools/Astra/test_astra.py` checks the build, textures and FBX direction without contacting OpenAI.

## Limits

- A model is one mesh. Request moving parts, such as a lid, as separate models.
- No transparency, animation, colliders or levels of detail.
- Astra's script may import only modelling modules and never sees the API key. That check catches mistakes. It is not a security sandbox.
