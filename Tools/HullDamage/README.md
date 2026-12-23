# Hull damage pictures

Draws the Northbound's dents without Unity. `Assets/Minnow/Core/HullDamage.cs` is the code the game runs too. The [Northbound guide](../../Docs/Northbound-Working-Boat.md#hull-damage) says how the game uses it.

## How it works

1. The host makes a `HullHit`: place, direction, and energy in joules. `HullHit.From` works the energy out from speed and mass.
2. Each player's game makes a `HullDent` from the hit. It finds the nearest plate, cuts the plating near it into small triangles, and bends them. Frames every 0.6 m hold the plates up, so they show through.
3. `Scar` and `Scrape` make the scraped paint: a thin skin over the dent, with its own picture. From 30 cm deep the picture shows a split with the frames behind it. The plating there is pushed in and painted dark. It is not a real hole.

Collision shapes and leaks do not read any of this.

## Values to tune

All are at the top of `HullDent`, and all are trial values.

| Name | Value | Meaning |
| --- | --- | --- |
| `Crush` | 2.5 MJ per cubic metre | How hard the hull is to bend. Higher gives smaller dents |
| `Spread` | 2.8 | Half width of a dent against its depth |
| `Deepest` | 0.45 m | Deepest main hollow. The rooms begin 0.7 m inside the plates, at the bottom |
| `Tears` | 0.3 m | Depth at which plating splits |
| `Frame` | 0.6 m | Distance between frames |

## Draw it

Needs .NET 8, NumPy and Blender's Python package (`pip install bpy`).

    python Tools/Northbound/R6/Unpack.py
    python Tools/HullDamage/picture.py export Tools/Northbound/R6/Northbound-A2-R6.glb SKINS
    dotnet run -c Release --project Tools/HullDamage -- SKINS DENTS 10 stern keel
    python Tools/HullDamage/picture.py draw Tools/Northbound/R6/Northbound-A2-R6.glb SKINS DENTS/10 near ten-knots.png

A number is a speed in knots into an iceberg at the starboard bow. These words strike another place with 1.5 MJ: `stem`, `port-bow`, `starboard`, `port-aft`, `quarter`, `stern`, `keel`, `bilge`.

To check a weak hit on every part of the hull, run `dotnet run -c Release --project Tools/HullDamage -- SKINS grid`. It names each place where no dent shows, or where it lies more than 0.35 m from the hit.

Views are `wide`, `near`, `low`, `deck` and `along` for the bow, `side` for `starboard`, `stern` for `stern` and `under` for `keel`. Check the rules with `dotnet run -c Release --project Tools/Checks -- only Hull`.
