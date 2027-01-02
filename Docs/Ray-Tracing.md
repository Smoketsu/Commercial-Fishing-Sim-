# Ray-traced reflections

**Settings → View** shows a switch **Ray-traced reflections** when Graphics is on High and the graphics card can trace rays (NVIDIA RTX, AMD RX 6000 or newer, Intel Arc). It is off until a player turns it on, and each player has their own. Everybody else's game looks and runs as before.

Without it, the sea mirrors only what is in the picture: look down beside the boat and the cabin above the picture's edge is missing from the water. With it, the card follows the mirrored light through the real scene, so the cabin, the quay behind you and the hills show up too. Smooth surfaces such as wet steel do the same.

**Status:** run once in Unity, on January 2, 2027 (commit 02bd6264). It mirrors what the camera does not see, such as the lighthouse beside the picture, for 2.8 to 7.0 ms a frame on an RTX 3060. With a quarter of the rays the sea far off broke into bright squares, so it now uses one ray for each pixel. That costs more and has not been seen or timed in Unity yet. Don't publish it before that.

## What it can't do

- **Gull Inlet's forest** is drawn in a way that Unity leaves out of ray tracing. HDRP therefore looks in the picture first and traces only what it does not find there ("Mixed"). Trees in the picture are mirrored. Trees outside it are not.
- **Water does not show up in reflections** on other things. Unity does not support that.
- **Shadows and the light on shapes** stay as they were. Ray tracing those as well would cost far more, for a difference that is hard to see outdoors.
- It needs Windows with Direct3D 12, which Unity 6 uses by default.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `CanTrace` | `Runtime/SeaTrial.Graphics.cs` | True when the card can trace rays and Sea Trial was generated with it allowed. The switch shows only then |
| `rays`, `RaysPref` | the same | What the player wants, and where it is kept (`minnow.rays`, 0 or 1) |
| `Trace(on)` | the same | Turns the effect on or off |
| `tracer` | the same | The volume that replaces the sea's usual mirrors |
| `RayReach` | the same | Metres a ray flies before it shows the sky, 600 |
| `tracing`, `mode` | the same | `Mixed`: first through the picture, then through the scene. `Performance`: one ray for each pixel it is drawn at |
| `minSmoothness`, `smoothnessFadeStart` | the same | Duller things than 0.78 mirror nothing, smoother ones than 0.88 fully. The same as for the usual mirrors |
| `rayMaxIterationsRT` | the same | Most steps through the picture before the ray is traced, 64 |
| `fullResolution` | the same | `true`: one ray for each pixel. `false` would take a quarter of the rays, but HDRP smooths no mirrors on water, so the sea far off turns into bright squares |
| `supportRayTracing`, `supportedRayTracingMode` in `EnableWater` | `Editor/TrialBuilder.cs` | Let the project trace rays at all, in the quick way only. **Generate Sea Trial again**, and expect a longer first build, because Unity compiles the shaders for it |

## Tests

**In Unity, Play Mode, on a card with ray tracing:** generate Sea Trial, then run `GraphicsSmoke.RaysMirrorWhatTheCameraMisses`. It saves three views twice to `Graphics` in the program's temporary folder, `0` without rays and `1` with them, and logs the milliseconds a frame of both. On other cards it is skipped.
