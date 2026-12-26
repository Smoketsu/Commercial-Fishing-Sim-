# Water looks

Each region has water of its own. [SeaLook.cs](../Assets/Minnow/Core/SeaLook.cs) holds the numbers, and `Ocean.Look` shows them when the crew reaches the region. Gull Inlet keeps the water of the `Sailing` settings asset.

**No boat rides differently.** The swell, its direction and its timing are the same in every look. The ripples are only drawn (`cpuEvaluateRipples` is off).

| Region | Look | Why |
| --- | --- | --- |
| Gull Inlet | Blue-green, as before | The sea players start on |
| Bell Bank | Bottle green, bright on the crests | A rich New England fishing bank |
| Needle Sound | Clear, almost black-blue, sharp ripples | Deep, cold water beside black rock |
| Ice Strait | Pale steel blue, few ripples | Water close to freezing should look heavy |
| White Shelf | Dark slate with half again as many whitecaps | Rough every day |
| The Sounding | Milky turquoise | Rock powder from glaciers colors the coast of the [Gulf of Alaska](https://science.nasa.gov/earth/earth-observatory/colorful-swirls-in-the-gulf-of-alaska-152286/) |

Only the turquoise has a source. The other colors are design choices.

## Variables

| In `SeaLook` | What it does | In HDRP |
| --- | --- | --- |
| `Color` | Color of the light that comes back out of the water: red, green, blue, 0 to 1 | `scatteringColor` |
| `Down` | Metres one sees down | `absorptionDistance` |
| `Glow` | How much of the color shows everywhere (X), on high water (Y), on steep crests (Z) | `ambientScattering`, `heightScattering`, `displacementScattering` |
| `Ripple` | Strength of the small ripples, 1 as in Gull Inlet. At most 1.5 with today's settings | `ripplesWindSpeed` |
| `Foam` | Amount of whitecaps, 1 as in Gull Inlet | `simulationFoamAmount` |

In `Ocean`: `look` is the look on show, null for the settings' own. `Look(next)` changes it. `Paint` writes everything but the whitecaps, which follow the weather in `Bands`. In `Paint`, `tuned` is true outside the F1 comparison with stock water, and `own` is the region's look when it counts.

## Not done

- Colors that follow the depth, for the warm region's reefs. HDRP has no sea floor to show here, so that needs a floor or a custom water shader graph.
- Practice scenes for Bell Bank and other gear still show Gull Inlet's water.

## Check in Unity

Not seen in Unity yet. Sail in each region in calm, swell and storm: the color fits the sky, the boat's own foam still matches, and the wake has no edge. Watch the moment a trip starts and ends for a jump in the waves, because new ripples make HDRP work out its waves again.
