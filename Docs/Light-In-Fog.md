# Light in the fog

On **High** graphics the haze near the eye catches the light: sunbeams between the rigging, glowing cones under the deck lights and the quay lamps, and brighter air toward the sun. It is HDRP's own volumetric fog. Medium and Low draw the fog as before, in one even color. The fog is equally thick on every level, so nobody sees a swimmer or a boat sooner.

On High the two deck lamps of the boat also throw shadows now: the crew, the mast and the gear cut into the light on deck and into its beam.

**Status:** compiles against Unity 6000.0.58 and HDRP 17. Not yet seen or timed in Unity. All numbers marked trial are worked out from the light in the game, not tuned by eye.

## What lights up the haze

- **The sun**, out to 100 m from the eye. Its beams are strongest in clear weather and nearly gone in full rain, because thick cloud lets no beams through.
- **Every lamp made by `Floodlight.Hang`**: deck lights, quay lamps, squid lamps, rave lamps, Lantern Row's lamps. Also the yard lights on White Shelf.
- **Not** the disco ball, whose dots are too small for the fog's grid, nor the lamp at the helm, which would put a veil in front of the glass.

The main menu is drawn without it, because its picture was matched to an even haze. Practice scenes of their own, such as Bell Bank's night, have no graphics levels and stay as they were.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `haze` | `Runtime/SeaTrial.Graphics.cs` | The volume that turns the effect on. It only adds the light: how thick the fog is stays with `Ocean` |
| `HazeReach` | `Runtime/SeaTrial.Graphics.cs` | Metres from the eye to where the light in the fog ends, 100. Longer makes the beams coarser |
| `anisotropy`, `denoisingMode`, `quality` | `Runtime/SeaTrial.Graphics.cs` | How much more the haze glows toward the light (0.35, trial). How its grain is smoothed. How fine its grid is |
| `SunHaze(intensity)` | `Core/StormLight.cs` | Share of the sunlight that lights the haze: 0.6 when clear, 0.1 in full rain. Trial |
| `LampHaze(sight)` | `Core/StormLight.cs` | How strongly lamps light the haze, 1 as in nature. `sight`: metres until two thirds is lost in haze. 2 in clear air, 0.24 in full rain, so a beam there looks about three times brighter and not twenty-five times. Trial |
| `LampGlow` | `Runtime/LampGlow.cs` | Sits on each lamp and applies the above |
| `LampGlow.Draw(drawn)` | the same | Switches all beams and lamp shadows on or off. `UseGraphics` calls it |
| `LampGlow.Sight(metres)` | the same | `Ocean` tells it how thick the haze is |
| `LampGlow.Cast()`, `casts` | the same | Lets one lamp throw shadows. Each such lamp draws the boat once more every frame |
| `Near`, `Far`, `Beams` | the same | Nearest thing that throws a shadow, 0.4 m, past the lamp's own housing. Distances from the camera at which the shadows (60 m) and the beam (120 m) are no longer drawn |

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks` checks that beams grow with the haze, but far less than the haze does.
- **In Unity, Play Mode:** generate Sea Trial, then run `GraphicsSmoke.LightShowsInTheFog`. It saves each view twice to `Graphics` in the program's temporary folder, `0` without beams and `1` with them, by day and night in three kinds of weather, and logs the milliseconds a frame of both. Quay lamps glow only in a scene generated after this change.
