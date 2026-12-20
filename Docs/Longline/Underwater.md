# Needle Sound • Underwater test

This change is isolated to the Longline module on feature/1.6-longline. It targets 276c6252a100f7d916fa7bd60aea1265f65d40d2. The private drill has no network peer, campaign inventory or economy. The existing host simulation also gets the branch constraint and directional hauler load.

## Review in Unity

Use the existing Unity 6 HDRP project with the original Minnow.Core, Input System, DeckAudio recordings, Netcode, Transport, Collections and Test Framework. The source overlay contains changed files only. Apply it at the repository root on a clean feature branch at the base above, or apply the included Git bundle. Use one method. No other feature branch is required.

1. Run **Minnow → Longline → Generate underwater drill**. Open Assets/MinnowBottomLab/Underwater.unity and enter Play. Regeneration replaces only the lab output in that directory.
2. Observe the mainline touch at roughly 3 seconds of simulation time. Watch 01 lose bait at 6.70 s, 02 take a cod at 11.60 s and 06 take a halibut at 18.20 s. Hold Shift for slow motion. Space pauses and Tab cycles automatic framing, 01, 02 and 06.
3. The simulated operator picks up A and threads the hauler at 22 s. B applies the brake. 1 selects slow, 2 runs and 4 eases. Each switches to manual drive for the rest of that haul. Check that a brake holds paid-out material while the boat and fish keep moving. Ease under load and watch the guide load fall. A resumes automatic drive. R restarts the drill.
4. Inspect the first cod lift around 25 s and the halibut lift around 47 s. Check fin clipping from both camera angles and verify the hook stays at the mouth during roll. In automatic mode the support, unhook and ice actions use the original Set commands. Expect six hooks returned, three fish iced, two stripped and one portion left on 04. One additional cod is caught outside the featured shots.
5. Run Minnow.Longline.Tests in Edit Mode. Regenerate the original Needle Sound scene separately and repeat both-end retrieval, power interruption, snag 07 and reconnection with two, four and six players. Confirm that no new detail about submerged fish appears on clients. Record Unity version, frame time, gauge readings and clips for review. The lab controls and models are intentionally absent from live sessions.

## Implementation and limits

Each hook carries a 0.94 m gangion. The solver integrates the hook point against current, gravity-driven mainline travel and seabed clearance at 50 Hz. It projects excess length out, removes outward velocity and estimates normalized strain from the correction. A stretched mainline carries the positive component of the previous step's branch pull along the guide span. The current branch drives the machine. Adjacent spans lift progressively without summing every fish into the motor. The first air check follows the hook point. The numbers are gameplay tuning. This is a point constraint with a drawn slack curve and a local floor sample, without continuous rope collision, hydrodynamic calibration or a full body contact solver.

The observation drill starts in the last 4.33 m of descent over a flat 9 m sand bed. It prescribes flow, vessel track, approach timing, bait stand-off and fish encounters. The ordinary free set retains its stock search, eligibility and reserve rules. The treatment of slack, current and hooked fish is shared. The appearance of fish approaching a hook is specific to the lab. The practice bank settles each claim once. No packet fields or shared species identifiers changed.

Cod use quick lateral waves and rapid bursts. Halibut use slower dorsoventral waves and bank after leaving the bottom. The bodies and skin atlases come from the project's Minnow 1.8 Bottom Revision, with local asset GUIDs so the drill can be tested alone. The models have 14 controls including the jaw, gills and paired fins. Consolidate shared art at integration if both modules ship. The lab uses a simple HDRP floor, two lights and filtered recordings. The film adds a separate underwater shader, sand, pebbles, vegetation, particulate effects, silt, edited camera moves and an offline sound mix.

## Reproduce the preview

The 39-second film uses an edited clock and staged bites. It is an offline render of the C# trace. The gauge is normalized leader strain, separate from total guide load. The supplied trace covers all six hooks at every step including other catches out of frame.

From the repo root use .NET 8, Python with NumPy, SciPy, Pillow and ModernGL, headless EGL, FFmpeg, and the Inter and Barlow Condensed fonts. Adjust the font root in below.py for the local machine. The original WAVs come from Assets/Minnow/Resources/DeckAudio.

```sh
dotnet run -c Release --project Tools/Longline
dotnet run -c Release --project Tools/Longline -- --bottom
python3 Tools/Longline/below.py check
python3 Tools/Longline/below.py
python3 Tools/Longline/below_audio.py
ffmpeg -i silent0.mp4 -i below.wav -c:v copy -c:a aac -b:a 160k -movflags +faststart Needle-Sound-Below.mp4
```

The portable suite passed 1,542 counted assertions plus comparison and cooperation checks. Offline skin sampling near the floor found minimum vertex clearances of 6.35 cm for the thief, 8.38 cm for cod 02 and 7.87 cm for halibut 06. Recheck with Unity skinning. The Unity editor, scene generation, networking and live gameplay remain unverified.

## Observation references

- [Pacific halibut observations by Kaimmer, Fishery Bulletin](https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/fish-bull/11kaimme.pdf) informed the approach, bait contact and subsequent pull against the leader.
- [Cod and haddock bait response study](https://www.sciencedirect.com/science/article/pii/016578369090047Y) provided comparative Atlantic cod observations. Pacific cod timing and force in this drill are design choices.
