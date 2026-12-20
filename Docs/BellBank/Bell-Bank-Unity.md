# Bell Bank • Unity integration handoff
## Unity integration priority • water flicker

Pull `design/1.5-bell-bank` in a separate worktree. Generate Sea Trial, then choose **Minnow → Practice → Build Bell Bank from Sea Trial**. Open the newly created BellBank scene and run the checks below. The bundle instructions further down are an offline alternative.

**Open report** · Nate spotted pronounced water shimmer resembling Z-fighting. [Original opening footage, 3-second excerpt](Review/Water-Report.mp4) keeps the source video stream with audio removed. [Arrival](Review/Bell-Quay-Arrival.jpg) and [foggy helm](Review/Bell-Quay-Fog.jpg) are offline lighting targets. The report comes from WebGL. Unity reproduction and cause are unconfirmed.

1. Capture the default pier view, press C once for waterline, then take the boat out at idle and cruise. Record a gentle turn with the stack and bright reflections in frame. Repeat with F after six seconds. Compare fixed and panning cameras. Save matched clips, camera clip distances, resolution, anti-aliasing mode and GPU.
2. Inspect Frame Debugger for duplicate water draws, coplanar surfaces at the quay and competing depth passes. Check the generated scene has one active ocean surface. Isolate transparent SSR, ordinary SSR, fog and wake overlays one at a time in a disposable copy. Restore defaults after each comparison. Avoid changing hull height, collision geometry or global depth settings based on the movie alone.
3. In the offline exporter, `harbor.py` appends the two water triangles last in Port.bin. Only those two triangles lie fully on the water plane in the reviewed export. The mirror draw in `quay.html` skips the first six vertices instead. Its fragment shader also rejects the water plane. Separately, the unfiltered high-frequency ripples, distorted reflections and 12.5 Hz sampling can shimmer. These are leads for the preview renderer. HDRP has a different render path.
4. Report whether the issue reproduces in Unity, include before/after evidence for any fix, then run BellSmoke.SeparateBank and check Gull Inlet for regressions. [Practice results](Review/Quay-Trial.txt), [portable checks](Review/Quay-Checks.txt) and [browser checks](Review/Viewer.txt) do not test temporal stability.

The branch retains its original base `0080596`. The later ocean wake changes through `6af5af2` on main are separate. Compare against that ocean revision during integration. No merge is included here.

## Bell Quay • under the cloud line

**Build a fresh Bell Bank practice scene** in a disposable project following the import steps below. The bundle includes the regional prototype, working waterfront and atmospheric pass on design/1.5-bell-bank. The builder binds the cloud field, bounds mesh, Bell shader, eight gull recordings and five surface materials from project assets. Old copies lack these bindings. Keep the campaign and shared render settings unchanged.

**Review** · Open Bell-Quay-Air.html offline. Compare Arrival, Far helm, Near helm, Waterline and Overhead with the preceding harbor pass. Switch between Far helm and Fog for the same approach. The stills are Cycles studies with a staged boat, a fixed dashboard, an earlier flight pose and simplified mist. Live 3D uses WebGL, the corrected flight tracks, a mirrored scene texture and simplified lighting. It omits the player vessel. Play, scrub, drag or choose Tender and toggle Fog. The viewer repeats a 24-second excerpt, so traffic and cloud positions reset at the loop. Bell-Quay-Air.mp4 shows that model with a staged stereo mix. The movie closes with a five-second fog transition. The viewer switches immediately. Neither demonstrates Unity performance or in-game audio.

**Practice** · F blends over six seconds between overcast and fog. U mutes local sources. The press of F does not change wave severity. The private volume uses mean free paths of 975 m and 106 m. At 171 m, a simple exponential model retains 84% and 20% contrast respectively. These are math targets. Local vapor, HDRP exposure and background contrast affect actual recognition. Capture the stack, both bands, red gable and low lights with a moving helm before accepting visibility. Record when each cue disappears and compare with the navigator’s chart calls. Check the air layer against windows, deck and gauges, especially in fog. Inspect the two cloud edges near the ends of the coast.

**Reflection check** · BellWeather requests SSR and transparent SSR on the practice camera and volume. Verify the active HDRP asset supports both and transparent depth prepass. Check the apron, lights, hull and reflected stack at grazing angles and when landmarks leave the screen. The browser mirror and offline ray tracing can show reflections that screen-space rendering misses. No shared HDRP asset is modified by BellWeather.

**Traffic and gulls** · Two visual tenders follow 168-second circuits with the ocean height sampled at each hull center. They have no colliders, wakes, avoidance, fishing behavior, chart tracks or right-of-way logic. Leaving a plotted route can take the player through a tender. Seven local gulls flap, bank and climb over the hoist. Their calls use the trial's recordings within 64 m and duck while a bell plays. Only the surface activity tied to feeding schools is a fish cue. All these props run locally, independently of the day clock, quota and fish population. Check occlusion, wing motion, prop clearance, mute, bell audibility and tender roll in play. See Gull-Audio-Credits.md.

**Sampled checks** · The two lanes each passed 4,201 samples over a complete circuit. After an 8.30 m horizontal hull allowance, the minimum chart clearance was 22.30 m and the nearest plotted centerline was 56.86 m away. Each bird passed 601 samples over 24 seconds after a climb was added over the hoist. A one-metre sphere enclosing the wings cleared nearby static triangle bounds and sampled moving equipment boxes by at least 1.38 m. These checks exclude the player vessel, unsampled motion, water displacement and other birds. Run BellSmoke.SeparateBank to check the camera assets, audio, moving tender and original pier flow in Unity.

**Crew drill** · At the pier with comparison closed, C cycles between the original view, waterline, overhead and northern tender lane. Enter departs. F8 resets the view. C retains its existing behavior underway and on the chart. The two helm studies place the boat at E396 N300 and E276 N300 on heading 270°, respectively 171 and 51 metres from berth center. These are independent visibility tests. Follow the plotted return in play. Have the mate recognize the striped stack and call the bend. As the upper stripe disappears behind the cabin roof, the captain picks up the red gable with the herring sign. The mate identifies the low markers and confirms speed. The blue seiner sits on blocks in the repair slip. The ice conveyor and paint lines identify the working landing.

**Environment** · The red salting shed, old piling, patched facing and galvanized services draw on [Siglufjörður’s waterfront](https://www.portofsiglufjordur.is/pictures) and [herring industry history](https://www.portofsiglufjordur.is/the-herring-era-museum1113ada1). The stairstep terrain has been replaced with fluted ridges, a saddle, basalt benches and pockets of snow. The visible land cap recedes along four edges. Original coastline collision, berth, vessel, chart, schools, routes and sale rules are preserved. No supernatural triggers are added.

**Materials and activity** · BellSurfaceBake uses BellFinish to import five 512-pixel tile sets with color, normal and HDRP mask maps into the generated project. Look for corrugation, flaking paint, concrete joints, pooled water and weathered machinery. BellShift drives three workers, a trolley, a sling and a tub on a 24-second local loop. A single dynamic mesh uses one submesh per paint. Updates stop beyond 285 m. This visual rehearsal uses rigid figures and scripted gestures. No buyer transaction, pathfinding, physics pickup, 1.2 intake, power draw, player collision or replicated crew state is triggered. The raised tub lowers to the same pallet. The crane does not transfer production cargo.

**Verified outside Unity** · See Quay-Trial.txt, Quay-Checks.txt and Viewer.txt. The static port has 54,799 triangles in 27 paint batches, excluding the separate shift, terrain caps and inherited buyer. Checks cover finite triangle and UV areas, per-batch limits, repeatable construction, inset cap positions, land vertices, ice lane clearance and the three-height sightline sample. The test covers nine rays per strip at each height. The ladder crosses one or two rays on each band. The rod, trolley and worker bounds and loop closure are sampled 1,201 times over 24 seconds. This is a bounds test, not a full continuous self-collision solver. All 100 regional seeds and the 208 original PASS lines were reproduced. Chromium loaded seven views and five comparisons, played and scrubbed the shift, orbited, zoomed, toggled fog, reset and checked overflow at 384 px. Browser behavior on a real phone remains unverified.

**Pending** · Run BellSmoke.SeparateBank on the first newly generated copy. It now checks the five material references, mesh UVs and tangents, moving vertices and pier timer. Check reflections, shadow bias, distant texture shimmer, shoreline joins, worker grips, boot contact, audio fade, the far cutoff and the low marker contrast from the moving helm. Profile scene generation and dynamic mesh uploads, especially before adopting this method in other ports. The generated materials and repeated house shapes remain prototype art. Unity compilation, HDRP visuals, hardware performance and live multiplayer all require further testing.

### Reproduce the waterfront review

From the repository root with .NET 8, Blender 4.3 and Python 3, use a new empty review directory. To enable comparisons, put the previous five Bell-Quay-*.jpg images under review/old. The ZIP includes the originals and the new views. Unity creates its own material assets. The TGA exports below are for Blender.

```sh
mkdir -p ../review
out="$(cd ../review && pwd)"
dotnet run -c Release --project Tools/Loft -- "$out/hull.json"
dotnet run -c Release --project Tools/BellBank -- --port "$out/port.json"
dotnet run -c Release --project Tools/BellBank -- --surfaces "$out"
dotnet run -c Release --project Tools/BellBank -- --shift "$out/shift"
dotnet run -c Release --project Tools/BellBank -- --air "$out"
blender -b -P Tools/BellBank/harbor.py -- "$out/hull.json" "$out/Bell-Quay-" 1440 "$out/port.json" --marine
blender -b -P Tools/BellBank/harbor.py -- "$out/hull.json" "$out/" 640 "$out/port.json" --viewer
python3 Tools/BellBank/quay.py "$out"
node Tools/BellBank/check-viewer.cjs "$out" /path/to/chromium
node Tools/BellBank/shift-film.cjs "$out" /path/to/chromium
python3 Tools/BellBank/air-film.py "$out"
```

The last three commands require Node with Playwright, a WebGL-capable Chromium installation and FFmpeg. The source animation has 300 unique time samples at 12.5 Hz. Encoding doubles each frame for 25 fps playback.

## Decision

**Advance the west-lip and direct routes to an in-editor crew review. Hold the Q2 campaign switch.** On the direct route four boxes turn the eight-minute plan into a 26-second overrun. The new west-lip option buys 95 seconds relative to the full northern course under the four-box planning assumptions. A two-minute front consumes even that advantage on a three-minute job. Keep the lee available. Avoid tuning day length, price, ship speed or signed quotas from this trial.

**Repository** · Smoketsu/Commercial-Fishing-Sim- · local branch `design/1.5-bell-bank` · based on `0080596559f858ed92df6437159a7cd86fcee56c` (main, 19 December 2026). No separate Unity integration branch or existing 1.5 branch appeared in the inspected refs. The integrated status note covers the earlier 0.9.2–0.9.8 work. Main contains the 0.9.10 population and the 1.1 bench. SeaTrial and TrialBuilder use protocol 17, PortCodec uses CFY4. Neither format changed. The separate processing and engineering notes and Blue Heron deck study were reviewed as interfaces. No branch was merged or published.

## Import into an isolated copy

1. Use a clean clone containing the base above. Extract the review ZIP elsewhere. From that clone, use the following commands with the actual path of the extracted bundle. Fetching from the local file only creates a local branch. Do not overwrite a branch with existing work.

   ```powershell
   git bundle verify C:\Review\Bell-Bank.bundle
   git fetch C:\Review\Bell-Bank.bundle refs/heads/design/1.5-bell-bank:refs/heads/design/1.5-bell-bank
   git switch design/1.5-bell-bank
   git diff --name-status 0080596559f858ed92df6437159a7cd86fcee56c HEAD
   ```

   Alternatively apply the included changed-file overlay to a clean copy of that exact base. Use one method. The overlay omits unchanged files. The root is an importable source repository. Keep Tools and Docs outside Unity Assets.
2. Use the repository README setup for Unity 6.0 LTS HDRP 17, preferably the integration team's 6000.0.58f1. Make a fresh template copy. Run `.\Tools\Install.ps1 -Project 'C:\Unity\BellPractice'` from the checkout. For a prepared integration copy with package dependencies already installed, close Unity and sync the complete Assets/Minnow directory including metadata into that disposable project. Preserve the existing company build, project settings and profiles.
3. Let scripts and packages compile, enable Input System or Both, fix any HDRP Wizard issues, and use **Minnow → 1 Generate and open Sea Trial** in the disposable project. That existing command populates the baseline build list. After it finishes, use **Minnow → Practice → Build Bell Bank from Sea Trial**. This second command copies the generated scene to a unique file under Assets/MinnowGenerated, strips the original bootstrap, network manager and inlet in that copy and retains the hull, camera, water, sky and original buyer berth. It leaves the build list alone. Repeated builds get numbered names. The smoke test targets the first BellBank.unity.
4. Press Play in the copied scene. It starts at an untimed local pier. No account or online lobby is involved. Stop Play, reopen SeaTrial.unity and select its usual practice menu for Gull Inlet. The Bell scene never starts a company. To roll back, switch back to the original clean project.

## Mate's brief

“Check the low bell first. Take the paired bell to starboard and the teeth to port. If you can only hear the bells, follow the plotted bend. A dense return ten metres down will waste the set. Give me three seconds on the group, move twelve metres, then keep it in the fan until we have drift. Before anyone votes for another pass, plot the return and tell me what’s left after docking.”

| Stage | Controls in this local rehearsal |
|---|---|
| Pier | Start on seed 83. C cycles four pier views. G compares round trips. Choose 1 Inside Bells, 2 Outer Rib, 3 North Run or 4 west lip. F toggles visibility. Page Up changes the ground seed. Enter departs. F8 returns to the same seed at the pier. |
| Helm | W/S change throttle, A/D steer, Space selects neutral. C switches camera. Left/right arrows glance in the cabin. The dashboard is physical. The duplicate cluster appears only outside. U mutes the regional sources. The chart and directional captions remain visible without voice. |
| Chart | Hold N while steering continues. G compares, wheel zooms, right drag pans, C centers, click appends, Shift-click inserts, drag revises, Backspace removes, X clears. Five points maximum. Tab cycles returns. Middle click shares a resolved fix. I replaces the route with a safe lead. V switches the simulated operator. A new operator must resolve again. H appends the buyer. Red blocked legs suppress steering cues. Y restores return bends from the initially chosen course, including after an intercept. Keep checking the actual line. |
| Fish | Look for a moving flock and silver water. Slide across the school at up to 5 kn. The 55 m fan spans 64° at low speed and 38° above 5 kn. Depth reach is 12 m. First fix takes 150 ticks. A second needs 450 more ticks and at least 12 m displacement. Release N. Point the bow at shallow fish. R tries one rod dip 12 m ahead. T tests a pocket centered 18 m ahead. Keep within 38 m for eight seconds. A 5 m curtain must retain each eligible moving sample for the last two seconds. |
| Recover | B brakes or rearms. X cuts and releases the claim. Hold J for two seconds at up to 2 kn. K ices and latches up to four fish per press. Repeat for the rest. Six slots total. No mixing species in a tray. Check load and use Y before estimating the run home. The estimate uses measured speed above 0.7 m/s and the existing low-speed fallback otherwise. |
| Return | Release N and H. Approach inside the four lamps, slow below 2 kn, press M, then hold H for 43 simulation ticks. Warnings occur at 2:00 and 0:30. Crossing the entrance does not sell. The in-memory Payday gate must confirm while time remains. Late tow values secured boxes at half cash and zero credit. Only a practice estimate is shown. |

## Implementation boundary

- **Regional data** · BellWater.cs is the source. BellBank.json is a generated export. The chart origin is southwest, north is +Z, world X = east − 225 and Z = north − 396. The berth maps to (0, 0, −96). The area is 2,000 × 1,500 m. Grid spacing is 250 m. Use the analytic field for play. The export samples it at 10 m. Rocky exclusion (870,830) has a 115 m radius. The first bell moved from (407,448) to (435,430), increasing direct-axis spacing from 13.70 to 45.89 m. The second moved from (999,670) to (1010,655), increasing it from 30.98 to 48.37 m. The marks have 2 m radii. The west-lip endpoint is (1460,1030). The original three routes remain intact.
- **Terrain and life** · BellScenery builds stone ledges, berth extension, salting shed, chimney, cart, ice, chute, hauled-out vessel, bells, wash and surface groups. BellRocks supplies the actual triangle stream. Coast walls and the conservative swept 6.3 m hull guard use the region polygons. The guard can stop the hull before contact. It is a practice safeguard, with no damage response or new swimmer solver. Terrain and wildlife are blockouts. The lee is a chart and habitat choice only. Weather is manually paired via F. No second weather simulation, dynamic demand or regional wind model runs here. The local audio sources reuse DeckAudio and two new mono 24 kHz WAVs. Connect the shared mixer and accessibility preferences during integration.
- **Grounds** · Small per-instance hooks in Grounds.cs, Navigation.cs and Plotter.cs select Bell water only for this trial. BellChart renders the same instrument, tracks, chart edits and history. BellTrip owns one Watch.Grounds. It advances four bounded moving groups, including an always shallow coastal opportunity, a strong 10.4 m core and two feeding ribbons. Fixed elliptical movement and noise-driven dives are fixture behavior. No live school coordinates travel to clients. The isolated scene has no clients. PlotState never receives an unobserved target. Ground seeds change phase and travel rate. The original static Gull geometry is untouched.
- **Nets, processing and sale** · Main has no production net or herring inventory path. The trial uses Population.Query, Dip, Reserve and Close with the same school bits. The pocket, rod dip, tray action and J transfer are reduced local substitutes. No full rod fight, crew carry, panel solver, powered machinery or live 1.2 intake runs. Yield uses fresh prices only. A byte in CatchHold holds at most $127.50. A herring box is $150. Use the count-only weight proxy for Vessel.Drive, and keep all herring cents in the isolated receipt preview. The real Payday state machine has two synthetic seats, no-op saving and an empty monetary payload. Its confirmation and late state gate the estimate. No second company ledger, payroll or quota credit is written. Production needs approved species-aware storage, grading, versioned receipt and network changes first.
- **Shared contracts** · Replace the pocket with the 1.1 port-quarter kit and its stopped-haul rearm. Pass one operation per epoch, trip, set and lot into 1.2 Intake.Reserve and Tip with freshness, actual relative speed below 0.3 m/s and outlet over the rim. Retain unaccepted stock. Count load once. Read 1.3 propulsion, redline and flooding through Vessel and Course. No second speed penalty. The 1.4 B study is 18.5 × 6.8 m. It requires fresh swept hull, blind-sector, approach, berth and rescue trials after approval. Keep the Tin Minnow for Q2. The 1.7 harbor team owns walkable shore and purchasing. Bell Quay offers the existing buyer plus visual ice, repair and working slips only. No walkable shop, new license or currency.
- **Progression** · Q1 stays peaceful. The atlas shows a proposed gear-only shark lane and escape water, entirely outside gameplay. Keep pirates, the false lighthouse, tsunami, Lantern, exotic species and kraken in design. Two cues, noncombat exits, a maximum of one major defense a day and at least 90 seconds of recovery apply later. Do not start a defense during a forced maneuver.

## Evidence and reproducibility

The portable bench passed 100 paired seeds across 63,000 ticks each. It checked 1,498,600 fish samples every ten seconds including endpoints. All daily coastal groups were reachable at the sampled times. A changed seed changed the initial group. The original suite emitted 208 PASS lines. The separate 1.1 bench retained its documented two-seat baseline rescue miss at 19/20. Verified and delayed groups each returned 20/20 at two and six seats. See Trial.txt, Sets.csv, Regression.txt and NetTrial.txt.

| Strategy | Empty sets / 100 | Fish reserved across 100 | Two fixes |
|---|---:|---:|---:|
| Blind point in habitat | 86 | 96 | 0 |
| Rounded visual cue | 40 | 431 | 0 |
| Two-pass attempt, visual fallback | 3 | 1,142 | 95 |

Each trial uses one set, 13 seconds of observation, 13 seconds of scripted reposition and an eight-second pocket. The blind point varies along a 60 m radius. The visual cue rounds the initial position to 20 m. The scan extrapolates 19 seconds from the second observed fix. Scripted positioning omits pilot error, walking and handling. Counts are reservations, not landings. The first rehearsal missed the second fix at 11.7 m displacement. The final script moves 13.5 m over nine seconds. No threshold was lowered. Seed 83 separately tests a braked haul, one transfer, duplicate rejection, latching and the last eligible tick. Its three boxes give $450 on time and $225 cash with zero credit on tow.

| Route | Empty planning time one way | Reduced model out / home | Four boxes, eight minutes of work |
|---|---:|---:|---:|
| Inside | 157.2 s | 170.4 / 170.3 s | 6:55 spare |
| Direct | 355.8 s | 364.2 / 364.2 s | 0:26 late |
| North | 471.6 s | 487.5 / 487.7 s | 4:44 late |
| West lip | 428.7 s | 445.9 / 445.9 s | 3:09 late |

The middle column with two measurements uses Tools/Checks/OceanBench.Model at 50 Hz, artificial helm inputs targeting 4.6 m/s, 0.14 wave amplitude, empty out and six occupied slots home, each direction initialized independently. All eight traversals finished. Minimum gap beyond 60 m from the berth was 42.6 m on the direct line. The reduced model traveled 19.3 m from 4.6 m/s with a two-second reaction then astern to below two knots. The separate geometric screen tested 36 m turn fillets, an 8 m allowance for drift and room for a 12 m rescue buffer along straight tracks outside the harbor. A continuous rescue turn remains unproved. The last column uses the handoff's separate planning formula. Neither model establishes a catch rate or an HDRP arrival time.

The synthetic 2/4/6 seat display replay dropped 2/100, 6/300 and 10/500 updates. It rejected a delayed copy per receiver, restored a plot after a reset and expired a contact. It only exercises replaceable 5 Hz baselines. No packets were sent. No latency measurement is implied.

Run from the repository root with .NET 8. Asset regeneration writes only the review files. The chart demonstration jumps between a compressed transit, separate fix drill, blocked shortcut and west-lip return. A fresh drill resets the time. It uses Plotter.Draw pixels, not recorded Unity footage.

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/NetTrial/Bench.csproj
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/BellBank -- chart.rgba
ffmpeg -f rawvideo -pix_fmt rgba -video_size 1200x700 -framerate 10 -i chart.rgba -vf vflip -c:v libx264 -crf 17 -pix_fmt yuv420p Bell-Bank-Sounder.mp4
dotnet run -c Release --project Tools/Loft -- hull.json
blender -b -P Tools/BellBank/sightlines.py -- hull.json "$PWD/Docs/BellBank/" 1120
python Tools/BellBank/assemble.py
```

For Blender, supply an absolute output directory with the trailing slash if running from another location. The atlas generator writes Working-Waters.html one level above the checkout. The HTML includes concept art, the four offline Blender views, chart exports and audio. Field-References.md identifies real sources. The camera renders use a stationary sample dashboard, procedural water and a simplified mist pass. They check sightlines only. The Unity scene uses the actual live instruments.

## Open acceptance tests

1. Unity was unavailable. Compile and run all Edit and Play Mode tests including BellTests and BellSmoke. Save the first run. Check generated-scene isolation, physically visible gauges, keyboard focus, audio, controller release, chart scale at 720p, 1080p and ultrawide, arrow glance and berth speed. Take matching helm and exterior screenshots at E680 N614 heading 075° overcast and foggy. Repeat at sea with sound muted. Test after reloading Gull Inlet.
2. This module rehearses the two roles on one computer. Real station proximity, walking, network ownership, voice and shared pings require the integration owner to bind region ID and epoch to practice selection, one host population and existing Watch.PlotRequest. Isolate fixtures from company saves. Run actual host and guest navigators at 2, 4 and 6 seats, with 100 ms RTT and 2% loss. Swap during a fix, drop a hauling operator, verify braking and fresh rearm, reconnect in fog, rescue at the bank and return to Gull. Require no retained marks, missing swimmer, duplicated lots or duplicate credits.
3. Profile using Docs/Minnow-0.9.9-Performance-Targets.md on matched hardware. Warm for 30 s, capture 60 s per camera and sea, report p95 versus the baseline and flag increases above 10%. Audit runtime prop count, base-map redraw on pan, allocations, foam, alpha and clipping first. No performance sign-off yet.
4. Without labels, ask each player to name the water, identify the cue, explain gear choice, call the turn-home time and propose one improvement. Compare the wide route with west lip on the same seed. Record empty sets and time spent handling the second lift. Require evidence that a small crew can stop early and a large crew can actually bank enough over three days before proposing Q2 release.
