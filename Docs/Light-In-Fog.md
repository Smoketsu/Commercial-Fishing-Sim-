# Light in the fog

On **High** graphics the haze near the eye catches the light: sunbeams between the rigging, glowing cones under the deck lights and the quay lamps, and brighter air toward the sun. It is HDRP's own volumetric fog. Medium and Low draw the fog as before, in one even color. The fog is equally thick on every level, so nobody sees a swimmer or a boat sooner.

On High the two deck lamps of the boat also throw shadows now: the crew, the mast and the gear cut into the light on deck and into its beam.

**Status:** run once in Unity, on January 2, 2027 (commit 02bd6264). The beams were drawn but far too faint to see, by day and by night. They are now many times stronger, worked out from the brightness that the camera shows as white. That has not been seen in Unity yet. The effect cost 0.4 to 2.6 ms a frame on an RTX 3060, and 5 to 6 ms behind the boat in clear weather, where the cause is still open. The test now times the beams and the lamps' shadows apart.

## What lights up the haze

- **The sun**, out to 100 m from the eye. Its share is largest in clear weather and nearly gone in full rain, because thick cloud lets no beams through. Clear air holds so little haze that the sun's beams stay faint there. They show best under the middle weather, looking toward the sun.
- **Every lamp made by `Floodlight.Hang`**: deck lights, quay lamps, squid lamps, rave lamps, Lantern Row's lamps. Also the yard lights on White Shelf.
- **Not** the lights inside the bar and the casino, where a veil would only dull the picture, nor the disco ball, whose dots are too small for the fog's grid, nor the lamp at the helm, which would put a veil in front of the glass.

The main menu is drawn without it, because its picture was matched to an even haze. Practice scenes of their own, such as Bell Bank's night, have no graphics levels and stay as they were.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `haze` | `Runtime/SeaTrial.Graphics.cs` | The volume that turns the effect on. It only adds the light: how thick the fog is stays with `Ocean` |
| `HazeReach` | `Runtime/SeaTrial.Graphics.cs` | Metres from the eye to where the light in the fog ends, 100. Longer makes the beams coarser |
| `anisotropy`, `denoisingMode`, `quality` | `Runtime/SeaTrial.Graphics.cs` | How much more the haze glows toward the light (0.5, trial). How its grain is smoothed. How fine its grid is |
| `SunHaze(intensity)` | `Core/StormLight.cs` | Share of the sunlight that lights the haze: 1 when clear, 0.31 under the middle weather, 0.05 in full rain. `intensity`: storm strength, 0 to 1. Trial |
| `LampHaze(sight, candela, white)` | `Core/StormLight.cs` | How strongly a lamp lights the haze, 1 as in nature, 16 at most. `sight`: metres until two thirds is lost in haze. `candela`: the lamp's strength. `white`: the brightness that the camera shows as white, nits. Gives every lamp the same beam, whatever its strength and the time of day |
| `beam` | the same | That beam's brightness one metre from the lamp, as a share of white: 0.1 in clear air, 0.29 in full rain. **The one number to change if the beams are too strong or too weak.** Trial |
| `LampGlow` | `Runtime/LampGlow.cs` | Sits on each lamp and applies the above |
| `LampGlow.Draw(drawn, shadows)` | the same | Switches all beams and lamp shadows on or off. `UseGraphics` calls it. `shadows`: false for beams alone, which only the test asks for |
| `LampGlow.Air(metres, ev)` | the same | `Ocean` tells it how thick the haze is, and `ev`, the camera's exposure |
| `LampGlow.Full(candela)`, `full` | the same | The lamp's strength that its beam is worked out from. A lamp keeps the one it was made with. The rave's lamps pulse, so `RaveView` tells their brightest |
| `on`, `shaded`, `sight`, `white`, `bulb` | the same | Whether beams and shadows are drawn now, the last numbers from `Air`, and Unity's own part of the lamp |
| `hazes` | `Runtime/RaveView.cs` | The beams of the rave's four lamps |
| `LampGlow.Cast()`, `casts` | the same | Lets one lamp throw shadows. Each such lamp draws the boat once more every frame |
| `Near`, `Far`, `Beams` | the same | Nearest thing that throws a shadow, 0.4 m, past the lamp's own housing. Distances from the camera at which the shadows (60 m) and the beam (120 m) are no longer drawn |

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks` checks that a deck lamp's beam shows in clear air and grows with the haze, but far less than the haze does, by day and on a squid night.
- **In Unity, Play Mode:** generate Sea Trial, then run `GraphicsSmoke.LightShowsInTheFog`. It saves each view twice to `Graphics` in the program's temporary folder, `0` without beams and `1` with them, by day and night in three kinds of weather, and logs the milliseconds a frame without beams, with them, and with the lamps' shadows too. It also logs how bright the picture is in the nearest lamp's beam, and fails if a deck lamp's beam does not show at night. `Freeze` holds the game still meanwhile, or the boat would sink through the sea. Quay lamps glow only in a scene generated after this change.
