# Bell Bank viewer

Draws eight views from a boat's height without Unity, with the game's textures, sun, shadows and haze. All eight take about 8 seconds.

In this folder:

    dotnet build -c Debug               # Astra's coast, from the game's BellArt.cs
    dotnet build -c Debug -p:Art=OLD    # the older coast
    dotnet bin/Debug/net8.0/view.dll OUT [check] [view names]

`check` paints triangles seen from behind magenta. Use Debug: Release draws garbage on .NET 8.0.134.

`Limits.cs` checks Astra's coast against the rules in the request and prints PASS or FAIL for each.

| Name | Meaning |
| --- | --- |
| `Repo`, `Art` | The game checkout, two folders up unless given, and the switch for the older coast |
| `tris`, `paints` | All triangles, and their textures by colour or surface name |
| `shots` | Picture name, eye and target (chart east, north, height, metres), half the horizontal view angle (radians) |
| `sun`, `Fog` | Direction to the sun, and haze length in metres |
| `z`, `id` | Distance and triangle of each pixel |
| `dep`, `S`, `R` | Shadow picture, its width in pixels, and half the width it covers in metres |

## The same views in Unity

`BellLookImage.cs.txt` photographs the eight views by day and the night return in the generated Bell Bank scene. Copy it to `Assets/Minnow/PlayTests/BellLookImage.cs` in a throwaway checkout, set `MINNOW_BELL_OUT` to a picture folder, and run the play test `Minnow.BellLookImage` with a visible Game view.
