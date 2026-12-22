# The Sounding

The last region, for contract six onward. **Status:** only its map exists. It is not in `Region.All`, so no contract can go there, and no code outside its own check uses it. Its look comes first.

## Real places behind it

| Part | Real place |
| --- | --- |
| Impossible tide, red cliffs, flowerpot rocks, herring weirs | Bay of Fundy, Canada |
| Survey station with a mast and a long lit pier | Seward, Alaska, as in [the atlas](BellBank/Field-References.md) |
| Harbor that moves | Newfoundland families who [floated their houses to new harbors](https://mha.mun.ca/resettlement/moving_house_1.php) |

## Two ideas for the rules

These are plans, not code.

- **Tide.** The sea stays at height 0 and the shore moves down by up to 12 m, so boats, swimmers and gear need no new rules. The station and the houses float, so they stay where they are.
- **Moving harbor.** Station and houses are models of their own. A contract can place them in another bay, and Old Harbor shows what they leave behind.

The kraken is parked. The deep water east of 1450 m is left empty for it.

## Names and values

All in [SoundingWater.cs](../Assets/Minnow/Core/SoundingWater.cs).

| Name | Meaning |
| --- | --- |
| `Width`, `Height` | Size of the chart: 2,000 by 1,500 m |
| `Tide` | 12 m from low water, at height 0, to the high-water mark |
| `P`, `EN` | Chart metres to world point, and back |
| `Land` | Shores, pier, quay and trestle. Boats stop at these lines |
| `Mark.Point`, `Radius`, `Tall` | Middle, widest reach and height of something round in the water |
| `Pots`, `Weirs`, `Houses` | Flowerpot rocks, herring weirs and floating houses |
| `Routes`, `Names` | Clear ways out from the berth, and what they are called |
| `Clearance` | Metres to the nearest of all these, or to the chart's edge |

Check: `dotnet run -c Release --project Tools/Checks -- only Sounding`.
