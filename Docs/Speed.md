# Making the game run faster

What costs time, what was done about it, and how to measure it. The graphics levels are in [Graphics.md](Graphics.md).

## Where the processor's time goes

Per frame on the home PC (RTX 3060), in the Unity editor, Low, measured on December 23, 2026 with `GraphicsSmoke.WhereTheTimeGoes`:

| | Lying still | Under way |
| --- | --- | --- |
| Whole frame | 12.0 ms | 18.8 ms |
| Main thread | 8.0 ms | 11.1 ms |
| The game's drawing scripts (`LateBehaviourUpdate`) | 1.5 ms | 3.6 ms |
| Heights of the sea asked for | 21 | 194 |

The game's own rules are not the cost. Outside Unity, one step of the rules takes about .02 ms with six players, one frame of the wake about .05 ms and the birds of a region about .01 ms, without the sea itself. What remains under way is the search for the sea's height, for the wake, the spray and the hull.

## The faster search

HDRP finds a height with `ProjectPointOnWaterSurface`, which runs as ordinary C#. It also has the same search as a Burst job, `WaterSimulationSearchJob`, which Unity turns into much faster machine code. `WaterSearch` runs that job for one place at a time, so nothing that asks for a height had to change. Exactness and number of steps are the same, so the waves, the boat's ride and the wake stay as they were, apart from rounding.

How much it saves has not been measured in Unity yet.

| Name | Where | Meaning |
| --- | --- | --- |
| `WaterSearch.Find(water,query,out hit)` | `Runtime/WaterSearch.cs` | One search. `water`: the sea. `query`: place and exactness. `hit`: the answer |
| `Slow` | same | Use HDRP's ordinary search |
| `target`, `start` | same | The place asked for, and where the search begins, world metres |
| `found`, `normal` | same | The point on the water, and its slope |
| `candidate`, `direction` | same | The undisturbed point it came from, and the way of the last step |
| `error`, `steps` | same | How far off the answer is in metres, and the steps taken |
| `sea` | in `Find` | The waves of this moment, as HDRP last read them back from the graphics card |
| `searcher` | `Runtime/Ocean.cs` | The one `WaterSearch` in use |
| `SlowSearch` | `Runtime/Ocean.cs` | Switches to the old search, for comparing |

The job does not report a failed search. It leaves the found point at exactly zero then, so `Find` asks HDRP's ordinary search, which does report it.

## Tests

In Unity, Play Mode, with a visible Game view and nothing else running. Generate Sea Trial first.

- `SpeedSmoke.QuickSearchFindsTheSameSea` compares 1,500 heights in calm, swell and storm, and logs the time of each search.
- `SpeedSmoke.SpeedUnderWay` logs frame times under way with the old and the new search in turn. About a minute.
- `SpeedSmoke.WhatIsDrawn` lists the shapes with the most triangles and parts on each boat, and the memory that pictures take. Run it by name.
