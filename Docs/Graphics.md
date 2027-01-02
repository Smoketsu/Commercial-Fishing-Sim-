# Graphics levels

**Settings → View** has **Graphics** (Low, Medium, High) and **Motion blur**. They work in the main menu and during a trip, and count from the next frame. Each player has their own, and the waves, fog and mist are the same for everyone, so nobody sees a swimmer sooner on Low.

**Status:** the rules, the picture and the sizes are tested in Unity. On an RTX 3060 in the Unity editor, a brisk turn took 11.6 ms a frame on Low, 12.4 on Medium, 13.1 on High and 13.8 on High with blur. On Low the card itself worked 5.9 ms of that and the main thread 8.0 ms, so on that PC the card is not the limit. A card built into a processor is many times slower, so there it most likely is. It has not been measured on a computer without a graphics card.

Unity's HDRP smears a moving picture by default, and the game never turned that off. At a low frame rate the smear gets long. It is now off unless the player turns it on. Practice scenes with their own camera, such as Blue Heron, have it off without a switch.

## What each level does

| | Low | Medium | High |
| --- | --- | --- | --- |
| 3D picture, share of the screen's width and height. Text stays sharp | 60% | 80% | 100% |
| Pixels across each layer of the sun's shadow | 1024 | 1024 | 2048 |
| Shadow layers and reach | 2, 120 m | 4, 250 m | 4, 500 m |
| Soft corner shade, contact shadows, mirrored objects | off | off | the project's own |
| [Light in the fog](Light-In-Fog.md), and shadows from the boat's deck lamps | off | off | on |
| Glow around bright lights, and sharpened edges when the picture is enlarged | off | on | on |
| Extra sea triangles near the eye | off | on | on |
| Full trees and small quay details at Gull Inlet | off | on | on |
| [Ray-traced reflections](Ray-Tracing.md), off until the player turns them on. Needs a card with ray tracing | no | no | a switch |
| [Textured land](Land-Materials.md) at Gull Inlet instead of plain paint | off | on | on |
| Pictures on models, share of their width and height. Signs, papers and menus stay sharp | 50% | 100% | 100% |

High is the picture the game had before, without the blur and with longer sun shadows. They used to end 150 m from the eye, the project's own setting, which is nearer than on Medium. Beyond that the low sun shone through the hills at dusk and drew thin bright stripes on Needle Sound's shaded rock columns. `cascadeShadowSplit0` to `2` put the ends of the first three layers at 8, 25 and 100 m on High (before: 7.5, 22.5 and 45 m), so that near shadows stay about as sharp. The longer reach has not been seen or timed in Unity yet. Medium and Low still end sooner, to save the graphics card, so there such stripes can show beyond 250 and 120 m.

Low enlarges its picture with a plain filter (Catmull-Rom), which looks a little softer than the sharpening one (FSR 1) on Medium. Lamps keep their light on Low and lose only the glow around them. What the two save on a computer without a graphics card has not been measured.

The pictures on boats, fish, gear and houses were the same size on every level until version 26, where they took about 1,980 MB at 1920x1080 on an RTX 3060. Nothing in the game had ever asked Unity for smaller ones. Low now loads them at half their width and height, which takes about a quarter of the memory for each. In the Unity editor on December 25, 2026, 1920 pixels wide on an RTX 3060, `GraphicsSmoke` counted 580 MB of pictures on Low against 1,727 MB on Medium and High, and 1,775 MB on the card in all against 2,933 and 2,954 MB. In its pictures from the deck the boat's name stays sharp. The dials in the cabin are too small to read from there on Low; from the wheel they have not been looked at yet. The size is set before Unity's splash screen, to keep the full pictures off a small card at the start. Whether the card still holds them for a moment has not been measured. Changing to or from Low loads them all again, which can stop the game for a moment. Three things keep their full size:

- Lettering and everything the menus draw. Their import setting **Ignore Mipmap Limit** is on. Turn it on for every new picture with words on it. `AstraModels` does so for models named `...Signs` or `QuaySign...`, and for those in its list `Words`. Add a new model with words or dials to that list.
- Pictures the game makes while it runs, such as dials and charts. Unity leaves those alone.
- Pictures without smaller copies (mipmaps).

Until a player picks a level, the game picks one from the graphics card: Low for one built into the processor or with less than 3.5 GB, Medium below 7 GB, High from there.

## Where the graphics card's time goes

Milliseconds a frame on an RTX 3060, in the Unity editor, lying still. The PC was busy with a download, so take them as rough. The list has only the largest steps.

| Step | Low | High |
| --- | --- | --- |
| Whole frame on the card | 9.0 | 10.1 |
| Lighting the picture | 0.76 | 1.16 |
| "Deferred Lighting", the step around it | 3.31 | 3.46 |
| Lighting the water | 0.47 | 0.65 |
| Drawing the water | 0.32 | 0.77 |
| Enlarging with sharpening, now a plain filter on Low | 0.47 | none |
| Glow, now off on Low | 0.19 | 0.20 |

About 2.5 ms of "Deferred Lighting" is the same on both levels and belongs to no named step. That is probably the card waiting for the processor, because the processor took longer than the card in this run. It has not been proven.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `GraphicsLevel` | `Core/GraphicsChoice.cs` | Low, Medium, High. Saved as 0, 1, 2 |
| `Scale`, `ShadowPixels`, `ShadowLayers`, `ShadowReach`, `Extras`, `FineWater`, `FineShore`, `Polish`, `Halved` | `Core/GraphicsChoice.cs` | The rows of the table above |
| `Of(level)` | `Core/GraphicsChoice.cs` | The values of a level. Change them here |
| `Suggest(card, memory)` | `Core/GraphicsChoice.cs` | The first level, from the card's name and its memory in MB |
| `UseGraphics(level, smear, trace)` | `Runtime/SeaTrial.Graphics.cs` | Applies a level, the blur if `smear` is true, and ray-traced reflections if `trace` is true |
| `pictureScale` | `Runtime/SeaTrial.Graphics.cs` | Percent of the screen's size drawn now. HDRP reads it every frame |
| `FirstLevel()`, `FirstPictures()` | `Runtime/SeaTrial.Graphics.cs` | The level a game starts with, and the size of its pictures, set before Unity's splash screen |
| `SizePictures(halved)` | `Runtime/SeaTrial.Graphics.cs` | Halves the pictures on models that many times. 0 is full size |
| `extras` | `Runtime/SeaTrial.Graphics.cs` | The parts of the picture `Extras` stands for |
| `shadowRules` | `Runtime/SeaTrial.Graphics.cs` | Holds the shadow layers and reach |
| `maxQueuedFrames` | `Runtime/SeaTrial.Graphics.cs` | Finished frames that may wait for the card. 1, so the mouse shows sooner. On an RTX 3060 it costs nothing against Unity's own 2: 0.3 ms more or less on every boat |
| `size` in `EnableWater` | `Editor/TrialBuilder.cs` | Lets the project draw a smaller picture, between 50% and 100%. **Generate Sea Trial again**, or a build stops with a message |

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks -- only Graphics`.
- **In Unity, Play Mode:** generate Sea Trial, then run `GraphicsSmoke`. It turns the view on a practice trip at each level, logs the frame times and saves a picture of each to `Graphics` in the program's temporary folder. `WhereTheTimeGoes` in the same file logs which steps take the time, for the processor on Low and for the graphics card on Low and High.
