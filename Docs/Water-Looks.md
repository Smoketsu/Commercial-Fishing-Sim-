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

## Bent light

Two effects, the same in every region and set in `Ocean.Set`. HDRP already had both on, but too weak to notice.

| Setting | Now | HDRP's own | What it does |
| --- | --- | --- | --- |
| `maxRefractionDistance` | 3.5 m, its most | 1 m | Ropes, nets, fish and the hull waver when seen through ripples. HDRP moves the view by the slope of the surface times the metres of water behind it, up to this many |
| `causticsBand` | 2, ripples | 1, short swell | Which waves gather the sunlight into moving bright lines on things under water |
| `virtualPlaneDistance` | 3 m | 5 m | Depth at which those lines are sharpest |

Worked out from a copy of HDRP's wave formula with the game's ripples: their slope is about .04, so 1 m of bending shifts a rope by 4 cm and 3.5 m by 15 cm. Light patterns from the short swell differ from their average by 12% in calm weather, those from the ripples by 95%.

**Cost.** Both were already drawn every frame, so no step is added. Low, Medium and High show the same, because Low only draws fewer pixels and coarser triangles. Not measured yet.

**Limits.** HDRP bends the finished picture, so something hidden behind the hull can't appear, and a straight rope has no kink where it enters the water. The preview page draws that kink. Light patterns also show in the boat's shade; `causticsDirectionalShadow` would fix that for some extra time per frame.

## Not done

- A sea floor. Only hulls, ropes, nets and fish show through the water until there is one. The warm region's reefs need it.
- The brightness of `Color` was set by eye against two daylight pictures of the game. It can be off by a factor of two or more.

## Check in Unity

Not seen in Unity yet. In each region, in calm, swell and storm, by day and by night:

- Look down over the rail at the hull and at a rope or net in the water. It should fade as in the table.
- Ropes and the hull below the waterline waver, without holes or flicker along the hull. In the clear regions bright lines move over them by day and not at night.
- Time per frame on Low, looking down over the rail, with and without this change.
- The color fits the sky and does not glow at night. The boat's own foam still matches, and the wake has no edge.
- Watch the moment a trip starts and ends for a jump in the waves, because new ripples make HDRP work out its waves again.
- The main menu looks as before.
