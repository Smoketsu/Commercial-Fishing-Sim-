# Water looks

Each region has water of its own. [SeaLook.cs](../Assets/Minnow/Core/SeaLook.cs) holds the numbers, and `SeaTrial` hands the region's look to `Ocean.Look` every frame. Practice scenes show Gull Inlet's. The main menu keeps the darker water of the `Sailing` settings asset, which its painted sunrise was matched to.

**No boat rides differently.** The swell, its direction and its timing are the same in every look. The ripples are only drawn (`cpuEvaluateRipples` is off).

| Region | Look | How far you see down | Why |
| --- | --- | --- | --- |
| Gull Inlet | Blue-green, with light in it | About 5 m | The sea players start on |
| Bell Bank | Bottle green, bright on the crests | About 3 m | A rich New England fishing bank |
| Needle Sound | Clear and dark blue, sharp ripples | Past 5 m | Deep, cold water beside black rock |
| Ice Strait | Pale steel blue, few ripples | 2 to 3 m | Water close to freezing should look heavy |
| White Shelf | Dark slate with half again as many whitecaps | About 2 m | Rough every day |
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

In `Ocean`: `look` is the look on show, null for the settings' own. `Look(next)` changes it and does nothing when `next` is already on show. `Paint` writes everything but the whitecaps, which follow the weather in `Bands`. In `Paint`, `tuned` is true outside the F1 comparison with stock water, and `own` is the region's look when it counts.

## How HDRP makes water see-through

For each color channel, `k = 3.912 / Down * max(1 - Through, .01)`. An object `s` metres behind the surface keeps `exp(-k*s)` of its color **twice**, once for the light going down and once coming back. The water adds `Color * (1 - exp(-k*s))` times a quarter of the glow. Two things follow:

- Without `Through`, everything under water turned HDRP's own blue in every region, whatever the water's color.
- `Down` is not the depth one sees to. Things are gone in less than half of it.

Source: `WaterUtilities.hlsl`, `Water.hlsl` and `WaterSurface.cs` in [Unity's Graphics repository](https://github.com/Unity-Technologies/Graphics/tree/master/Packages/com.unity.render-pipelines.high-definition/Runtime). That is the newest version, which may differ slightly from the one in the game.

## Not done

- A sea floor. Only hulls, ropes, nets and fish show through the water until there is one. The warm region's reefs need it.
- The brightness of `Color` was set by eye against two daylight pictures of the game. It can be off by a factor of two or more.

## Check in Unity

Not seen in Unity yet. In each region, in calm, swell and storm, by day and by night:

- Look down over the rail at the hull and at a rope or net in the water. It should fade as in the table.
- The color fits the sky and does not glow at night. The boat's own foam still matches, and the wake has no edge.
- Watch the moment a trip starts and ends for a jump in the waves, because new ripples make HDRP work out its waves again.
- The main menu looks as before.
