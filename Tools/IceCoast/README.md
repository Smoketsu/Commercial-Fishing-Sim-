# Ice coast viewer and checker

Compiles `Assets/Minnow/Core/IceStrait/IceArt.cs` outside Unity, measures it and draws it.

    bash Tools/IceCoast/check.sh [output folder]

It needs a .NET SDK (8 or newer), Node, and Chrome or Chromium. The output goes to `Tools/IceCoast/out` (ignored by git) unless you name a folder.

Settings, all optional: `CHROME` (path of the browser), `DOTNET` (path of dotnet), `CSC` (path of a `csc.dll`, for a machine with only the .NET runtime), `SHOT_ARGS` (extra browser arguments, such as `--no-sandbox` in a container), `HAZE` (haze distance in metres, 2100 by default), `GREY=1` (draw without textures).

- `Gate.cs` refuses `IceArt.cs` if it uses anything other than maths, lists and the chart.
- `Harness.cs` checks the limits: 200,000 and 120,000 triangles, 18 surfaces, nothing over open water, a complete shore, a clear pier deck, heights, and two identical runs. It writes `mesh.bin`, the textures and `points.json`.
- `view/` draws 14 pictures into `out/pictures` in headless WebGL and looks from 40 points on the water in four directions. The backs of triangles show in magenta. Any magenta makes the check fail.
- `oneview.js` draws other views of a finished check, with positions in chart east, north and height: `node Tools/IceCoast/oneview.js OUT PICTURES "name=300,480,20>110,520,55>60"`.

The pictures are drawings by this viewer, not the game.
