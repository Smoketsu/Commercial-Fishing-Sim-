# Graphics levels

**Settings → View** has **Graphics** (Low, Medium, High) and **Motion blur**. They work in the main menu and during a trip, and count from the next frame. Each player has their own, and the waves, fog and mist are the same for everyone, so nobody sees a swimmer sooner on Low.

**Status:** the rules, the picture and the sizes are tested in Unity. On an RTX 3060 in the Unity editor, a brisk turn took 11.6 ms a frame on Low, 12.4 on Medium, 13.1 on High and 13.8 on High with blur. On Low the card itself worked 5.9 ms of that and the main thread 8.0 ms, so on that PC the card is not the limit. A card built into a processor is many times slower, so there it most likely is. It has not been measured on a computer without a graphics card.

Unity's HDRP smears a moving picture by default, and the game never turned that off. At a low frame rate the smear gets long. It is now off unless the player turns it on. Practice scenes with their own camera, such as Blue Heron, have it off without a switch.

## What each level does

| | Low | Medium | High |
| --- | --- | --- | --- |
| 3D picture, share of the screen's width and height. Text stays sharp | 60% | 80% | 100% |
| Pixels across each layer of the sun's shadow | 1024 | 1024 | 2048 |
| Shadow layers and reach | 2, 120 m | 4, 250 m | the project's own |
| Soft corner shade, contact shadows, light in fog, mirrored objects | off | off | the project's own |
| Finished frames that may wait for the card | 1 | 2 | 2 |
| Extra sea triangles near the eye | off | on | on |
| Full trees and small quay details at Gull Inlet | off | on | on |

High is the picture the game had before, without the blur.

Until a player picks a level, the game picks one from the graphics card: Low for one built into the processor or with less than 3.5 GB, Medium below 7 GB, High from there.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `GraphicsLevel` | `Core/GraphicsChoice.cs` | Low, Medium, High. Saved as 0, 1, 2 |
| `Scale`, `ShadowPixels`, `ShadowLayers`, `ShadowReach`, `Extras`, `FineWater`, `FineShore` | `Core/GraphicsChoice.cs` | The rows of the table above, in that order |
| `Of(level)` | `Core/GraphicsChoice.cs` | The values of a level. Change them here |
| `Suggest(card, memory)` | `Core/GraphicsChoice.cs` | The first level, from the card's name and its memory in MB |
| `UseGraphics(level, smear)` | `Runtime/SeaTrial.Graphics.cs` | Applies a level, and the blur if `smear` is true |
| `pictureScale` | `Runtime/SeaTrial.Graphics.cs` | Percent of the screen's size drawn now. HDRP reads it every frame |
| `extras` | `Runtime/SeaTrial.Graphics.cs` | The parts of the picture `Extras` stands for |
| `shadowRules` | `Runtime/SeaTrial.Graphics.cs` | Holds the shadow layers and reach. Off on High |
| `Waiting` | `Core/GraphicsChoice.cs` | Finished frames that may wait for the card. With 1 the mouse shows a frame sooner, which counts when frames are long. It costs frames: 28.4 ms against 24.2 on an RTX 3060 in the Unity editor. So only Low uses 1, the others keep Unity's 2 |
| `size` in `EnableWater` | `Editor/TrialBuilder.cs` | Lets the project draw a smaller picture, between 50% and 100%. **Generate Sea Trial again**, or a build stops with a message |

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks -- only Graphics`.
- **In Unity, Play Mode:** generate Sea Trial, then run `GraphicsSmoke`. It turns the view on a practice trip at each level, logs the frame times and saves a picture of each to `Graphics` in the program's temporary folder. `WhereTheTimeGoes` in the same file logs which steps take the time, for the processor on Low and for the graphics card on Low and High.
