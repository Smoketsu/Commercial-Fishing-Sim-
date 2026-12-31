# Water looks

Each region has water of its own. [SeaLook.cs](../Assets/Minnow/Core/SeaLook.cs) holds the numbers, and `SeaTrial` hands the region's look to `Ocean.Look` every frame. Practice scenes show Gull Inlet's. The main menu keeps the darker water of the `Sailing` settings asset, which its painted sunrise was matched to. Its water still gets the calm streaks and, on High, the reflections.

**No boat rides differently.** The swell, its direction and its timing are the same in every look. The ripples are only drawn (`cpuEvaluateRipples` is off).

| Region | Look | How far you see down | Why |
| --- | --- | --- | --- |
| Gull Inlet | Blue-green, with light in it | About 5 m | The sea players start on |
| Bell Bank | Bottle green, bright on the crests | About 3 m | A rich herring bank off north Iceland |
| Needle Sound | Clear and dark blue, sharp ripples | Past 5 m | Deep, cold water beside black rock |
| Ice Strait | Pale steel blue, few ripples | 2 to 3 m | Water close to freezing should look heavy |
| White Shelf | Dark slate with half again as many whitecaps | About 2 m | Rough every day |
| Noio Bay | Clear. Turquoise over sand, dark over coral, deep blue off the reef | The floor at the berth, 6 m down | Warm water with little growing in it |
| The Sounding | Milky turquoise | About 1 m | Rock powder from glaciers colors the coast of the [Gulf of Alaska](https://science.nasa.gov/earth/earth-observatory/colorful-swirls-in-the-gulf-of-alaska-152286/) |

Only the turquoise has a source. The other colors are design choices. The depths were read off the [preview page](https://claude.ai/artifact/3yPaha7ptwEqBESNc7jQro) in calm weather.

## Variables

| In `SeaLook` | What it does | In HDRP |
| --- | --- | --- |
| `Color` | Color of the light that comes back out of the water: red, green, blue. May pass 1, because `Glow` lets only a part of it show | `scatteringColor` |
| `Through` | Color that hulls, ropes and fish take on under water, 0 to 1 | `refractionColor` |
| `Down` | Metres until a channel at 0 in `Through` has 2% left | `absorptionDistance` |
| `Glow` | How much of the color shows everywhere (X), on high water (Y), on steep crests (Z), 0 to 1 | `ambientScattering`, `heightScattering`, `displacementScattering` |
| `Ripple` | Strength of the small ripples, 1 as in the settings. At most 1.5 with today's settings | `ripplesWindSpeed` |
| `Foam` | Amount of whitecaps, 1 as in the settings | `simulationFoamAmount` |

`SeaLook.Overcast` is what `Color` is multiplied by under full storm cloud: red, green, blue. In `Ocean.Tint`, which applies it, `cloud` is the share of blue light, 0 under a clear sun to 1 under storm cloud, and `color` is the result. `ClearTint` and `StormTint` are the sunlight's own colors in both.

In `Ocean`: `look` is the look on show, null for the settings' own. `Look(next)` changes it and does nothing when `next` is already on show. `Paint` writes everything but the color and the whitecaps, which follow the weather in `Tint` and `Bands`. In `Paint`, `tuned` is true outside the F1 comparison with stock water, and `own` is the region's look when it counts.

## How HDRP makes water see-through

For each color channel, `k = 3.912 / Down * max(1 - Through, .01)`. An object `s` metres behind the surface keeps `exp(-k*s)` of its color **twice**, once for the light going down and once coming back. The water adds `Color * (1 - exp(-k*s))` times a quarter of the glow. Two things follow:

- Without `Through`, everything under water turned HDRP's own blue in every region, whatever the water's color.
- `Down` is not the depth one sees to. Things are gone in less than half of it.

Source: `WaterUtilities.hlsl`, `Water.hlsl` and `WaterSurface.cs` in [Unity's Graphics repository](https://github.com/Unity-Technologies/Graphics/tree/master/Packages/com.unity.render-pipelines.high-definition/Runtime). That is the newest version, which may differ slightly from the one in the game.

## Rock under water

The sea has no floor, so a rock drawn down to a fixed depth ends in a clear edge. In Needle Sound, whose water is the clearest, that edge showed 6 m down as a pale band under every cliff. `NeedleArt.Bed` now ends the rock 40 m down, and the water there takes a little more light away (`Through` 0 .50 .60 and `Down` 24, before 0 .55 .72 and 30). From 25 m off, the step at the old edge kept half of the blue and the step at the new one keeps about 5%.

From 25 m off the deep sides of a needle then showed as a dark column with ruler-straight edges. `NeedleArt.Needle` now draws each one in as it goes down: 13% of its radius is gone 3 m down, 40% at 9 m and 88% at 40 m, uneven all round (`inward`, `rough`, `cut`). The view reaches the rock through more water the deeper it looks, so the edges fade. At the waterline nothing moved, and neither did the walls.

The other regions had the same edge once their water became clearer. Before version 31 the sea was too dark to show it. Each coast now ends deeper than the light reaches, and nothing above the water moved:

| Region | Constant | Rock ended, m | Ends now, m |
| --- | --- | --- | --- |
| Gull Inlet | `InletArt.Deep` | 3 to 9 | 24 |
| Bell Bank | `BellArt.Bottom` | 6 | 20 |
| Ice Strait's coast | `IceArt.Bed` | 1.85 | 14 |
| White Shelf | `WhiteShelfArt.Bed` | 6.05 | 14 |

Islands, stacks and loose rocks draw in to 40% to 60% of their width at that depth, for the same reason as the needles. White Shelf's shingle slopes on down to `spitFoot` in place of a wall. The Sounding's milky water hides its rock already.

The icebergs hung over the water: their waterline row stood .4 m up and leaned back below it, so a dark gap showed, and the surf lay on the charted circle, up to 15% farther out. `IceStrait.BergShape` now gives them a belly 3% wider than the waterline 4 m down, drawn in to 35% at 20 m. `Surf` asks `IceStrait.BergReach` where the ice really is. Charted circles, collision and everything above the waterline are the same.

At night `Overcast` is left out. The moon is as blue as the storm's light, but beside the boat the yellow deck lamp counts, and it turned the water olive green.

## Bent light

Two effects, the same in every region and set in `Ocean.Set`. HDRP already had both on, but too weak to notice.

| Setting | Now | HDRP's own | What it does |
| --- | --- | --- | --- |
| `maxRefractionDistance` | .6 m | 1 m | Ropes, nets, fish and the hull waver when seen through ripples. HDRP moves the view by the slope of the surface times the metres of water behind it, up to this many |
| `causticsBand` | 2, ripples | 1, short swell | Which waves gather the sunlight into moving bright lines on things under water |
| `virtualPlaneDistance` | 10 m | 5 m | Depth at which those lines are in focus |
| `causticsTilingFactor` | 2 | 1 | Size of the pattern. HDRP lays it down at half its true size, and 2 undoes that |
| `causticsIntensity` | 1 in clear sun, 0 under storm cloud and at night | .5 | Strength of those lines. `Ocean.Tint` sets it |

**Why .6 m.** The first Unity pictures had 3.5 m. A pot two metres down fell apart into loops, and HDRP's own 1 m already broke its edges. The view folds over itself where the metres of bending times the curvature of the ripples pass 1. In a copy of HDRP's wave formula with the game's ripples, that curvature is .8 per metre at half of all places and above 1.5 at one in twenty. So nearly nothing folds up to about .65 m. Ripples then shift a rope by 2 to 3 cm, and the short swell sways it a little further.

**Why 10 m.** The lines didn't show in two rounds of Unity pictures. HDRP smooths the ripples over 2 by 2 of their 128 by 128 points before it works out the pattern (`EvaluateNormalMipOffset`), which leaves them gentler, so they focus deeper. At 3 m the light differs from its average by about 31% without clear lines, at 10 m by 93%, in a sharp net with cells of about .7 m. The pattern is the same at every depth, so 10 m only sets its focus. It shows on what has a surface: the hull, floats, fish and ropes. Open water has no floor to show it on.

**Cost.** Both were already drawn every frame, so no step is added. Low, Medium and High show the same, because Low only draws fewer pixels and coarser triangles. In the first Unity pictures the time per frame was the same as before within .2 ms on Low and High.

**Limits.** HDRP bends the finished picture, so something hidden behind the hull can't appear, and a straight rope has no kink where it enters the water. The preview page draws that kink. Light patterns also show in the boat's shade; `causticsDirectionalShadow` would fix that for some extra time per frame.

## Matching the game to the preview

Nate chose the looks on the preview page. The first Unity pictures of 3b74a002 showed them too bright and too yellow, because the preview has white light and the game has a yellow sun and film-like colors (ACES tone mapping). So `Color` in the game is no longer the number on the page. It is worked out so that the finished picture has the page's color:

1. Read the water's color off the Unity pictures of the first six regions, at noon, over the rail and to the horizon.
2. Fit one light for all of them: picture = ACES(`Color` * light). That came to .61 red, .46 green and .29 blue, and gives the darker seas back within 6 steps of 255 and the bright ones within 15.
3. Solve for the `Color` that gives the page's color in calm weather, and for the `Overcast` that comes nearest to the page's storms.

| Region | On the page, calm | In the first Unity pictures | Expected now |
| --- | --- | --- | --- |
| Gull Inlet | 60 100 106 | 76 150 125 | 60 100 106 |
| Bell Bank | 61 97 81 | 74 137 66 | 61 97 81 |
| Needle Sound | 46 70 93 | 4 71 90 | 46 70 93 |
| Ice Strait | 84 116 125 | 143 176 153 | 84 116 125 |
| White Shelf | 54 67 75 | 46 64 54 | 54 67 75 |
| The Sounding | 95 148 149 | 191 220 200 | 95 148 149 |

Red, green and blue from 0 to 255. The storm factor rests on two pictures only, Gull Inlet and White Shelf, so it is less certain. In Gull Inlet's storm the water was 14 87 110 and should come to about 49 71 75.

## Not done

- A sea floor in the first six regions. Only hulls, ropes, nets and fish show through their water. [Noio Bay](Noio-Bay.md) has one, and its look was chosen for it.

## Check in Unity

The numbers above have not been seen in Unity yet. In each region, in calm, swell and storm, by day and by night:

- Look down over the rail at the hull and at a rope or net in the water. It should fade as in the table.
- Ropes and the hull below the waterline waver, without holes or flicker along the hull. In the clear regions bright lines move over them by day and not at night.
- Time per frame on Low, looking down over the rail, with and without this change.
- The color fits the sky and does not glow at night. The boat's own foam still matches, and the wake has no edge.
- Watch the moment a trip starts and ends for a jump in the waves, because new ripples make HDRP work out its waves again.
- The main menu looks as before.
