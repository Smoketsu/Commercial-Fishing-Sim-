# Last call at Bell Quay

An optional, local Tin Minnow night return on `design/1.5-bell-bank`. The exercise uses Bell Bank's practice receipt and never writes a company save. All later threats remain outside this exercise.

## Watch the approach

The 54-second film uses an offline 3D renderer, the project hull, harbor geometry, a new Bell Point light and the recorded 50 Hz trial. The camera and clock advance in real time within each shot. Cuts skip part of the 410-second journey. The clock and sale badges are specific to the film. Select the second audio track to hear the boat alone. English dialogue captions are optional.

| Film time | Crew cue |
|---|---|
| 00:00 | Check the Split Teeth to starboard in moonlight. Six boxes hold 24 herring. |
| 00:07 | Turn toward 220°. Keep the single bell on the port side. |
| 00:14 | The sweeping light identifies the headland. Look left of the tower for the two bands on the kiln stack. |
| 00:20 | Pick out the red shed next to the lit works. Prepare lines. |
| 00:28 | Bring the bow around toward 270°. Steer between the four berth lights. |
| 00:35 | The final 19 seconds play continuously. Check speed and the lamps before tying. |
| 00:46.76 | Lines on at 1.01 knots, with 6.24 seconds remaining. |
| 00:49.60 | Buyer accepts the catch with 3.40 seconds remaining. |

Open `Bell-Quay-Last-Call.html` locally in a browser supporting H.264 for a timing drill. The recorded approach starts 18 seconds before closing. You control the lines and bell only. The video pauses on your tie and the clock continues. If you wait past the recorded tie, the vessel remains at its filmed stop. The browser uses sampled positions and speeds and a 50 Hz countdown. It does not run Unity physics.

## Integrate in an isolated worktree

Base commit is `05fe55d31171bd6c98248ffcceae936dc3eee359`. The bundle includes the prior offshore and fog changes plus the night return. From a clean repository with that base, inspect the branch without changing your current checkout.

```sh
git bundle verify /path/to/Bell-Quay-Night.bundle
git fetch /path/to/Bell-Quay-Night.bundle refs/heads/design/1.5-bell-bank
git diff --stat 05fe55d FETCH_HEAD
git worktree add --detach ../bell-night-review FETCH_HEAD
```

Alternatively, copy the Overlay directory contents into a clean checkout of the base. Use only one method. No generated scenes are distributed. Generate Sea Trial first, then choose **Minnow → Practice → Build Bell Bank from Sea Trial**. The builder uses a unique name. BellSmoke expects the clean output path `Assets/MinnowGenerated/BellBank.unity`.

1. In Bell Bank at the pier, press **P** to start the loaded night exercise. It uses seed 83, two staged hauls and six latched boxes, with 6:50 on the buyer clock. The trial starts offshore at E1675 N1000. The route bends through E1100 N730, E520 N570 and E285 N300 to E225 N300.
2. Steer with **WASD**, neutral with **Space**, look with the arrow keys and lean with left Ctrl. **Y** replots the return including the square approach. The East and North coordinates are local game metres.
3. Hold **N** for the navigator chart. Tap **Q** to send the next course and depth, release **N**, then tap **Q** at the helm to acknowledge. **V** switches the local chart operator. The report expires after ten seconds and never steers for the captain.
4. Inside the four lights below 2 knots, release chart controls, tap **M** to tie and hold **H** for 43 consecutive fixed steps to sell. Tying alone leaves the deadline running. **F8** returns to the pier and restores the previous route and weather selection.

### Seeing at night and in fog

The night was black in play because the camera kept its daylight setting while the sky and moon were more than ten times dimmer. The boat's deck flood also stayed off. Now:

| Name | Where | Meaning |
|---|---|---|
| `BellNight.SkyEV` | BellNight.cs | Brightness of the night sky and fog, in stops. Raise it for a brighter fog and water |
| `BellNight.Moon` | BellNight.cs | Moonlight in lux |
| `BellNight.Stops` | BellNight.cs | How far the camera opens past daylight. Raise it to brighten everything |
| `Ocean.OpenLens` | Ocean.cs | Sets the camera from its daylight setting, so repeated calls never add up |
| `BellPractice.HelmLevel` | BellWatch.cs | Keeps the wheel's lamp and the gauges as bright as before while the lens is open |
| `BellPractice.lanterns` | BellWatch.cs | Lit only at night: a lamp on each bell buoy, then the mast flood over the aft deck |

The first fix was seen in the game on 23 December and was still too dark: the deck is painted dark, and the deck flood is weak. The sky and camera now go further, and a mast flood lights the deck.

The deck flood is on for the whole night return. Pictures from Unity on 23 December show the deck, the sea and the buoys clearly.

The same pictures showed the practice's day darker than its night, so `BellAir.SkyEV` and `BellAir.Stops` do the same job for the day and its fog. The day has not been seen in Unity since. `BellTests.NightAndFogStayBrightEnoughToSee` checks the sums. Contracts at Bell Bank have no night and are unchanged.

## Evidence and remaining checks

The portable Bell Bank suite passed both return cases. The on-time receipt was $900 with $900 quota credit. Withholding the bell through closing gave $450 and zero credit. The closest sampled reference-point clearances were 14.48 m on the chart, 43.13 m beyond the reef exclusion and 10.86 m to the nearer entrance lamp. These measurements do not establish full-hull clearance. The general checks log contains 208 PASS entries.

The trial uses scripted control inputs and the reduced ocean model with six 5.4 kg slot forces. It holds horizontal position after tying while the sea continues to move. This is a repeatable approach for comparison. No additional drag penalty, pricing adjustment, inventory migration or network messages were introduced. The two crew voices and timed effects in the film are for review. Unity uses the local practice controls, its own HUD and scene audio.

- **Unity still required** — Compile C# and the HDRP shader. Run BellTests and BellSmoke. Test from the pier with fog previously enabled, reset twice and verify the original sky, lighting, route, clock and empty hold. Check generated meshes and memory after scene changes.
- **Ocean and vessel** — Confirm a single active HDRP WaterSurface, inspect the reflection edges and berth posts in motion, check for shimmer or z-fighting and verify that the beam stays behind the window frames. Compare the loaded approach, stopping distance, line forces and hold interruption at different frame rates.
- **Environment and navigation** — Check the 12-second beam rotation, tower base, night exposure, kiln bands, red shed visibility and single-bell direction from the actual helm. Verify wrong turns, expired readbacks, retrace, late recovery and duplicate confirmation. The film's exact lighting and sound mix require comparison with an editor capture.
- **Other teams** — Dynamic Fishing Grounds supplies the practice population. Net and processing use existing rehearsal actions. Blue Heron clearance, production hauling and processing, electrical loads, shared commercial settlement and live multiplayer remain untested here.

## Rebuild the screening

Use .NET 8, Blender 4.3, Python with NumPy, SciPy, Pillow and ModernGL/EGL, FFmpeg with libass and Lato, plus Node and Playwright for the browser test. Start at the project root. Use a fresh path without spaces and at least 5 GB of temporary disk space. Copy the supplied lines directory into the output directory before encoding.

```sh
mkdir -p ../night-preview
out="$(cd ../night-preview && pwd)"
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Loft -- "$out/hull.json"
dotnet run -c Release --project Tools/BellBank -- --port "$out/port.json"
dotnet run -c Release --project Tools/BellBank -- --surfaces "$out"
dotnet run -c Release --project Tools/BellBank -- --shift "$out/shift"
dotnet run -c Release --project Tools/BellBank -- --air "$out"
dotnet run -c Release --project Tools/BellBank -- --beacon "$out"
dotnet run -c Release --project Tools/BellBank -- --night "$out"
blender -b -P Tools/BellBank/harbor.py -- "$out/hull.json" "$out/" 640 "$out/port.json" --viewer
python3 Tools/BellBank/night_film.py "$out" 1152
bash Tools/BellBank/encode-night.sh "$out"
python3 Tools/BellBank/last_call.py "$out"
node Tools/BellBank/check-night.cjs "$out" /path/to/chromium
```

The CSV records the full timely run at 25 Hz. The left and hold columns count 50 Hz ticks. Signed heading wraps through north. Settlement sets remaining ticks to zero, so measure the margin from the simulation start and sale time.

Synthetic dialogue via Piper en_US-libritts-high, speakers 0 and 43. [LibriTTS, Zen et al.](https://openslr.org/60/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Generated takes were trimmed, filtered, spatialized and mixed for this preview.
