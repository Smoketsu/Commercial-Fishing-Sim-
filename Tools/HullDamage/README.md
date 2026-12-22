# Hull damage prototype

Dents in the Northbound's hull from one general hit. The game does not use this yet. `Assets/Minnow/Core/HullDamage.cs` is the code the game would run, and this folder draws it without Unity.

## How it works

1. The host makes a `HullHit`: place, direction, and energy in joules. `HullHit.From` works the energy out from speed and mass. Any threat can send one.
2. Each player's game makes a `HullDent` from the hit. It finds the nearest plate, cuts the plating near it into small triangles, and bends them. Frames every 0.6 m hold the plates up, so they show through.
3. `Scar` and `Scrape` make the scraped paint: a thin skin over the dent, with its own picture. From 30 cm deep the picture shows a split with the frames behind it. The plating there is pushed in and painted dark. It is not a real hole.

Collision shapes and leaks do not read any of this.

## Values to tune

All are at the top of `HullDent`, and all are trial values.

| Name | Value | Meaning |
| --- | --- | --- |
| `Crush` | 2.5 MJ per cubic metre | How hard the hull is to bend. Higher gives smaller dents |
| `Spread` | 2.8 | Half width of a dent against its depth |
| `Deepest` | 0.5 m | Deepest main hollow. The cabins begin 0.8 m inside the plates |
| `Tears` | 0.3 m | Depth at which plating splits |
| `Frame` | 0.6 m | Distance between frames |

## Draw it

Needs .NET 8, NumPy and Blender's Python package (`pip install bpy`).

    python Tools/Northbound/R6/Unpack.py
    python Tools/HullDamage/picture.py export Tools/Northbound/R6/Northbound-A2-R6.glb SKINS
    dotnet run -c Release --project Tools/HullDamage -- SKINS DENTS 3 6 10
    python Tools/HullDamage/picture.py draw Tools/Northbound/R6/Northbound-A2-R6.glb SKINS DENTS/10 near ten-knots.png

Views are `wide`, `near`, `low`, `deck` and `along`. Check the rules with `dotnet run -c Release --project Tools/Checks -- only Hull`.
