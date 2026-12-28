# Water techniques

What makes water look good in games, what this game's sea already had, what was added, and what was left out. The color and clarity of each region are in [Water-Looks.md](Water-Looks.md).

**No boat rides differently.** Everything here is only drawn, on each player's own computer. The swell, its timing and the rules are the same as before.

Read for this: [The Technical Art of Sea of Thieves](https://history.siggraph.org/wp-content/uploads/2022/09/2018-Talks-Ang_The-Technical-Art-of-Sea-of-Thieves.pdf) (SIGGRAPH 2018), Unity on [its water system](https://unity.com/blog/engine-platform/new-hdrp-water-system-in-2022-lts-and-2023-1) and [its settings](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/settings-and-properties-related-to-the-water-system.html), and two write-ups by programmers, [one](https://konstantinkz.github.io/blog/water) and [two](https://j111m.github.io/posts/Ocean). What HDRP 17.0.4 does was checked in [its source](https://github.com/Unity-Technologies/Graphics/tree/6000.0/staging/Packages/com.unity.render-pipelines.high-definition/Runtime/Water).

| Technique | In the game | Low | Medium | High |
| --- | --- | --- | --- | --- |
| Waves summed from a wind spectrum (FFT) | Already there: two swells and ripples | Yes | Yes | Yes |
| Whitecaps on breaking crests, growing with the wind | Already there | Yes | Yes | Yes |
| Wake, bow wave, propeller foam and spray | Already there | Yes | Yes | Yes |
| Water that pushes up at the bow | Already there | Yes | Yes | Yes |
| Color, clarity and glow in the crests for each region | Already there, see [Water-Looks.md](Water-Looks.md) | Yes | Yes | Yes |
| Bent view and moving light lines under water | Already there, made strong enough to see | Yes | Yes | Yes |
| **White water where the sea meets rock** | **Added: surf** | Yes | Yes | Yes |
| **Boats, cliffs and piers mirrored in the sea** | **Added: mirrors** | No | No | Yes |
| **Calm streaks that break up the ripples** | **Added: streaks** | Yes | Yes | Yes |
| **Rain that dulls the sea** | **Added** | Yes | Yes | Yes |
| **The view when a wave goes over your head** | **Added: under water** | Yes | Yes | Yes |

## Surf

[Surf.cs](../Assets/Minnow/Core/Surf.cs) walks along the outlines that hulls already stop at: every region's coasts, the needles and other stacks, the bergs, and Gull Inlet's islands. On Noio Bay's outer reefs it follows `NoioBay.Breakers`, because waves break there far from any shore. It gives a row every 2 m. [SurfView.cs](../Assets/Minnow/Runtime/SurfView.cs) turns the rows into one mesh, and [Surf.shader](../Assets/Minnow/Runtime/Surf.shader) lifts it onto the waves and paints it. In a calm there is a thin wet line. In a storm swells run in, burst up the rock and leave lace behind.

| Name | What it is |
| --- | --- |
| `Row.At`, `Row.Out` | Point on the waterline and the way to open water |
| `Row.Along` | Metres along the coast, so the pattern does not stretch round corners |
| `Row.Strength` | 0 at the end of a strip, 1 on an open coast. Looks three ways for open water at the four distances in `reach` |
| `Step` | Metres between rows, 2 |
| `Harbour`, `Calm` | Within 60 m of the berth the surf has at most 30% of its strength, back in full at 120 m |
| `lanes` in `SurfView` | Lines of corners along the coast: metres off the rock, and height on the sheet that climbs it |
| `work`, `wanted`, `built` | Rows being worked out in the background, the region asked for, and the region the mesh shows |
| `_Sea` | Sea state, 0 calm to 1 storm: half of `Ocean.Severity` |
| `_FoamLight` | Light and fog, the same as the boat's wake |
| `go`, `power` in the shader | 0 as a swell hits and 1 as the next one does, and how large this one is |
| `hit` in the shader | 0 most of the time, and up to 1 while the next swell arrives (`go` above .88). It lets the white grow to full before `go` starts again at 0. Without it the foam had a straight cut across it where one stretch of coast was hit just before its neighbor |
| `which` in the shader | Number of this swell, and the stretch of coast it hits, 250 m each. `power` is blended between stretches and from one swell to the next |
| `size`, `reach`, `Climb` | Strength here and now, metres of white off the rock, and metres the water climbs it |

**Cost.** The graphics card finds the wave heights itself, with HDRP's own functions, so the processor only hands over three values a frame. The largest region has 6,070 rows, 67,000 corners in one draw. Not measured yet.

**Limits.** The surf follows the outlines, not the drawn rock. Where a cliff leans out over its outline the splash is hidden behind it, and where it stands back the splash stands free. The boat's hull gets no surf, because it has its own foam. It draws over the sea by moving its depth up to 8 cm and 3.5% of the distance toward the eye, so a far wave can fail to hide it.

## Mirrors

HDRP can reflect in the sea what the camera already sees (screen space reflection), but the project never switched it on. `TrialBuilder.EnableWater` now does, with `supportSSR`, `supportSSRTransparent` and `supportTransparentDepthPrepass`. The `Trial sky` profile gets the settings:

| Setting | Value | Why |
| --- | --- | --- |
| `screenFadeDistance` | .5 | Share of each half of the picture over which mirrors fade toward its edge, because what lies outside the picture can't be mirrored. HDRP's own .1 left an upright line beside bright snow |
| `minSmoothness` | .78 | HDRP mirrors nothing duller than .9. This sea goes from .95 near the eye to .81 far off, so most of it would have been left out |
| `smoothnessFadeStart` | .88 | Full mirror above this, fading down to the first |
| `quality.levelAndOverride` | (0, true) | `true` makes HDRP use the next number instead of the one of the project's quality tier. The 0 then has no meaning |
| `rayMaxIterations` | 64 | Most steps one mirrored ray may search the picture for something to show. The Medium tier's 32, used until version 39, ran out just short of the hull for many rays. Those showed plain sea, which cut the mirrored planks near the bow into fine stripes |

**How the 64 was found.** HDRP's search was copied line by line into a small program outside Unity, with the Tin Minnow's own hull over a rippled sea at 2560x1440. With 32 steps the stripes appear in the same place as in the game. The share of the water's pixels whose ray ran out of steps fell from 11.9% to 3.9% at 64 and 2.5% at 96, and holes 1 to 3 pixels wide in the mirrored picture from 15,178 pixels to 1,125 and 908. The average ray takes 16.3 steps instead of 14.4, because most end early. It has not been seen or timed in Unity yet, and only the Tin Minnow was tried. **Generate Sea Trial again**, or the old number stays.

Low and Medium leave mirrors out. `SeaTrial.Graphics` now marks both reflection settings on the camera at every level, because the project's own setting for reflections on water is off. **Side effect on High:** wet decks and other shiny things between .78 and .9 mirror their surroundings too. **Limit:** what is off the screen can't be mirrored, so reflections fade near its edge.

## Streaks and rain

The ripples were equally strong everywhere, which looks like wallpaper from the wheelhouse. `SeaLook.Streaks(size,wind)` makes a repeating pattern of calm streaks lying along the wind, and `Ocean` gives it to HDRP as `waterMask`. Red and green, the two swells, stay full. Only blue, the ripples, changes.

| Name | What it is |
| --- | --- |
| `streaks` | The pattern, 128 pixels a side, repeating every 420 m (`waterMaskExtent`) |
| `drift`, `wind` in `Bands` | Metres the streaks have moved, .4 m a second, and their direction, that of the swell |
| `waterMaskRemap` | Ripples left in the calmest streak: 37% in a calm, 75% in a swell, all of them in a storm. HDRP also takes whitecaps away there, so a storm must have no streaks |
| `rain` in `Bands` | How dark the cloud is, 0 to 1 in full rain, so it eases with the light. Takes up to .05 off the smoothness, so the sky mirrors less sharply |

## Under water

`Ocean.Dive(under)` switches HDRP's underwater view on, only while the player on the screen is in the sea (`Danger.Wet`). It costs time even above water. It must stay off aboard, because the Heron's hold lies below sea level and would fill with water on screen.

## Left out, and why

- **Rings from raindrops.** They need a water material of our own, made in Unity's shader graph. The next thing to do if rain still looks flat.
- **A sea floor.** Shallow water would change color by depth. Only the warm region needs it now.
- **More light through the crests** (`directLightTipScattering`, `directLightBodyScattering`). The region looks are not judged in Unity yet, so this waits for those pictures.
- **Taller or steeper waves.** They decide how boats ride.
- **Ray-traced reflections.** Too slow for most players' computers.

## Checked without Unity

`SurfLines` and `RegionWater` test the rows and the streaks. `Surf.shader` compiles with Microsoft's shader compiler against HDRP's own files, and its pattern was drawn in a browser with the game's foam pictures. Nothing here has been seen in Unity yet.

## Check in Unity

Generate the Sea Trial scene again first. The player build stops without it.

- Sail along the cliffs of Needle Sound and past a stack, in calm, swell and storm. The white sticks to the water, reaches the rock, does not flicker, and does not show through rock or boats.
- Look at the quay in Gull Inlet: only a thin line, and none on the planks.
- On High, look at the moored boat and the cliffs mirrored in calm water. On Low and Medium there are none.
- From the wheelhouse in a calm, look for streaks to the horizon, and for a pattern that repeats.
- Fall overboard, by day and at night. When a wave covers the eye the water has the region's color and does not glow. Look at The Sounding first, whose color is the brightest.
- Board the Heron again and look into her hold: no water in it.
- Time per frame on Low and High beside a coast, before and after.
