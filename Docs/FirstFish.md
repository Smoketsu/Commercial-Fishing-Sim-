# 0.6 First Fish · Gull Inlet

Use `feature/0.6-first-fish` in its own project copy. The [0.5 Unity handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6e73c2baf69c3c94cea37bcc25ac3511d620541c/Docs/Unity-05.md) stays on the 0.5 line. Bring tested integration fixes forward separately.

GDD Revision 3 pages 6, 8, 12–14, 25 and 33 guide this slice. The acceptance targets are a first landing in under five minutes and a two-person handoff without a lost or duplicate fish. Run both with real players.

## Run

Use the [Unity 6000.0 HDRP installation instructions](../README.md#first-launch-on-windows). Rebuild with **Minnow → 1 Generate and open Sea Trial**. This replaces generated scene edits. The title should say **FIRST FISH 0.6**. Both peers must use the same regenerated project and protocol **9**. Run Edit Mode and Play Mode tests, then build one Windows player using **Minnow → 2**. Keep existing protocol 6, 7 and 8 builds and their generated assets separate.

## First trip

1. Host on LAN in calm water, leave the throttle neutral and start a stopwatch on spawn. The trial starts beside two feeding schools. Walk aft of the port ice chest to the first yellow socket. Stand close to its numbered rail, press **R** and turn outward. On port look left when facing the bow. F3 shows the current rail, hook ID and revisions.
2. Look toward the circling gulls. **B** switches from strip bait to a faster flash jig with a shorter bite window. Aim level for roughly 11 m. Looking down shortens the cast. Click **left mouse** to cast, then release. Short taps can tilt the float. Wait for the full dip and click again when **BITE** appears. An early strike misses. Recast for free after a miss or break.
3. Hold **left mouse** to reel. Follow the left or right pull with your aim. During a surge or high tension, release and hold **right mouse** to ease. Release both buttons when slack appears during the run. When the surge ends, reel up the slack and then draw the fish in. Watch the segmented meter and listen to the ratchet. A skipper running away from the fish increases load. Click again at **Lift**. The tub gains one mackerel. Check the first-fish time, estimated value and new school bearing. A first-time human run is the acceptance measure.
4. **G** parks the rod, leaving a live line at its socket. Another player can take it with **R**. **X** cancels the active line and releases any hooked fish. The free rod remains usable. A full tub leaves later fish alongside until space opens. Park those rods, stow a box and reclaim the rods.
5. At the port ice chest press **E** to open. **R** adds ice to the current batch, **R** seals the box, **R** picks it up. Walk to the yellow pad and press **R** to latch it. The colored flush cover marks the used slot. **G** while carrying returns the sealed box to the station. **E** closes the chest when hands are free. **F8** on the host clears the whole trial including catch. **F9** resets only the original cargo tote.

### Reading a school

1. Idle the engine near the gulls. A bird banking down, backs leaving the water and a patch of foam show where mackerel are feeding. Aim near the group. The school can drift clear of a cast before a bite.
2. Watch the float. A fish can take directly, touch the bait twice and pull away, or circle before committing. Light taps keep the high-visibility stem above water. Wait for the pronounced dip and **BITE** prompt. The game never asks for a preliminary click.
3. Right after a miss, the affected school dives and spreads out. Let it settle or try the other rail. Throttle near a school pushes it away. A quiet approach makes it easier to keep a cast on the mark. Successful landings briefly reduce the size and activity of the source school. The other school stays available.

| Bait | Leader | First bite on an undisturbed school | First strike window | Later strike window |
| --- | --- | --- | --- | --- |
| Strip | 39 cm | 2.56–3.40 s | 3.30 s | 2.48–2.84 s |
| Flash jig | 25 cm | 1.70–2.30 s | 2.40 s | 1.60–1.96 s |

These are prototype settings. The host chooses an approach at cast time using the rail, bait, cast revision and simulation clock. The first-landing allowance is locked for every cast already in progress. A wary school gets a circling approach with a further 0.76 s wait. Off-school casts can still come up empty. A live transfer keeps the same plan and remaining time.

### Hand off a hooked fish

Stand together at one socket. Have the second player press **R** on the occupied rod. The owner sees the tug prompt and presses **R** to pass or **Q** to brace and keep it. With crew pranks enabled, an unanswered request transfers after 1.5 seconds. With pranks disabled, the owner must accept. Compare hook IDs with F3 before and after. Check that only the new owner reels and lifts. A helper who moves out of range or takes another item cannot take the rod. The fish continues fighting during the exchange.

## Implementation notes

- `Core/FirstFish.cs` holds six value-type rods and one shared tub. `Core/Watch.Fishing.cs` advances them on the host's 50 Hz tick. A live fish belongs to a rail. A transfer changes control of that rail. A successful lift increments the shared catch and consumes the hook in the same server call. Each discrete action includes the observed revision. The server checks sender, range, hands, phase and revision before committing. Reel and ease use the existing input stream. Full snapshots include catch, timers, holders and challengers for late joiners.
- The host derives an outward cast from the current view and samples water at the float. Two moving schools start near the boat, with a larger school farther forward after the first landing. Headlands are a decorative backdrop. They have no shore collision or mooring. One swimmer per hooked rail is constrained by the paid line. Line snags, a physical rope solver, throwing individual fish and full on-foot rod handling are outside this pass.
- The manual packing order is one shared four-fish tub, ice, seal, carry, then the next of six numbered hold slots. Partial batches are allowed. The display uses the GDD estimate of $25 per mackerel. Each fish loses grade independently at four and eight minutes (80% and 50%). Ice locks the current batch value. There is no sale, wallet, quota, persistence or dock. The catch applies a provisional 0.6 kg per fish plus 1 kg for the tub or 3 kg with ice. The distant hills remain placeholders. The old test tote is separate.
- `Runtime/FishView.cs` poses the generated fittings. `Runtime/SeaTrial.Fishing.cs` handles controls, sound and feedback. `Editor/BoatBuilder.Inlet.cs` supplies the new visuals. The original Blender vessel export does not include these Unity scene objects. Regenerate after changing the builder.
- The .NET layout check measured a 1,152-byte snapshot before NGO and transport overhead, up from 1,128 bytes in protocol 8. Verify actual payload and delivery with six players. Profile the extra water queries and visible meshes in the Editor and Windows build.

## Rod and catch presentation

Regenerate **Minnow → 1 Generate and open Sea Trial** if you have a previous 0.6 scene. Earlier scenes lack the shoal, wing, bait and leader references. No package changes, Blender installation or Inspector wiring are needed for play.

- The starter model is a graphite spinning rod with an underslung reel, a left-hand crank and a foam grip. The local right hand secures the seat. The left glove follows the knob through its rotation. The rotor spins four times per turn. Remote crew use the existing blockout sleeves with reach adjusted to the same grip and crank.
- `Editor/Loft.Tackle.cs` and `Editor/Loft.Feeding.cs` produce 27 shared parts. `Editor/TackleBake.cs` creates one HDRP material with colour and mask textures, then reuses the meshes across the six stations and tub. All new pieces are visual only. A station's ten linked sections preserve rod length as load increases. The fish's mouth is the line endpoint. Its rear body and fork move in sequence.
- `Core/RodMotion.cs` samples the windup, forward stroke, tip recovery, dip, hook set, fight, lift and break. `Core/RailPlayback.cs` keeps the shaft angle with the station, interpolates the hook and limits animation extrapolation to two ticks. Local input drives the crank immediately in a fight. Other peers use the host winding flag, so an approaching fish does not turn the handle. Exact crank phase can differ. The host decides every hit, break and landing.
- A cast reaches the surface after 0.94 seconds of presentation. The server already knows its destination. An early strike is still a miss. The surfaced fish rises into view on **Alongside** and remains on the line until the host accepts **Lift**. The catch then appears directly in the tub. Foam and spray are cosmetic. One extra visual height sample per active burst follows the HDRP surface without displacing it.
- The renderer uses a camera-relative pose for the owner and a world pose for observers. Wide turns can pull the line through the boat. The 16-segment line bows with slack. It has no snag, independent water drag or occlusion solver. Check wrist, rail and camera clipping in Unity. The remote arms are a temporary single-piece reach approximation.

### How a fight works

- The host runs `Core/FishFight.cs` at 50 Hz. The swimmer changes direction, dives, turns in and runs outward. The pattern varies by hook ID. The fish gets less room to dive as the line shortens. The pre-bite fish uses the same mesh as the hooked swimmer. Only a successful strike creates a host fish ID.
- The host measures payout from the rail socket to the fish in three dimensions. A moving vessel can create slack or pull the line taut. Aiming into the run helps. Turning across it adds resistance. The solver projects the swimmer onto the line limit and away from the gunwale. This is an approximation of rod and drag forces. Vertical rail travel can briefly exceed the available line in steep seas.
- `Core/LineArc.cs` fits the replicated slack to the distance from the animated tip to the mouth. Directions on the tension gauge are relative to the holder's aim. F3 reports signed depth, loose line and lateral pull. A negative depth means the mouth has cleared the water.
- Contact with the surface emits a short spray and two expanding rings at the point of impact. A wake follows the fish only near the surface. Reeling under slack barely bends the rod and softens the ratchet. A burst can be missed during packet loss. It has no effect on the host.
- `Core/Feeding.cs` stores millimetre offsets, alarm and density loss per school. The host rechecks the feeding radius until the dip. A landing affects the original school even if the holder changed. Three school records add 24 bytes including alignment. The bite plan shares the existing reel flag byte. Protocol 9 separates the layouts.
- `Core/FeedingMotion.cs` derives visual members from the clock and school state. Up to 11 fish per coastal group and 16 in the outer group share meshes. Only surface leaders render beyond 36 m and swimmers cull at 65 m. There are no per-member RPCs, colliders or persistent population records. The fish and birds can overlap, and the displayed visitor can disappear if a school moves out of range. Only a few surface leaders and active splash points receive extra visual water projections. Inspect their cost in HDRP.

### Reproduce the previews

Use .NET 8 in the repo root. The optional animation uses Blender 4.3, Python 3 and FFmpeg with libass. Use an empty scratch directory for outputs. Change the example paths to match your machine.

```sh
dotnet run --project Tools/Tackle -c Release -- ../fight.json
blender -b -P Tools/Tackle/Preview.py -- ../fight.json ../fight- 864 7
python Tools/Tackle/Readout.py ../fight.json ../fight- ../fight.mp4

dotnet run --project Tools/Tackle -c Release -- ../feeding.json feeding
blender -b -P Tools/Tackle/Preview.py -- ../feeding.json ../feeding- 864 6
python Tools/Tackle/Readout.py ../feeding.json ../feeding- ../feeding.mp4
```

The preview harness checks 23,888 triangles, UVs and normals and records a full host fight on a stationary boat with flat water. It starts at the dip and verifies one lift after the last frame. The controller intentionally winds into the first surge briefly before easing to show how tension changes. Fish position, heading, slack and tension come from the C# run. Blender supplies the lighting, sea, underwater particles and cameras. The cutaways and overlay belong to the review video. Gameplay stays in first person. Append frame numbers such as `30 52 99 181` to the Blender command for stills only.

The feeding preview chooses a cast tick that produces two taps. Frames 105–148 use two simultaneous views. The optional overlay combines these into one movie at 20 fps from 24 Hz pose samples, about 83% of real speed. It shows the approach through the hook set. The harness continues through the fight and verifies one lift. The water, cameras and review captions belong to Blender and FFmpeg. Use the in-game **BITE** prompt for real strike timing.

## Evidence and remaining tests

Run `dotnet run --project Tools/Checks -c Release` from the source checkout. All 43 portable scenarios passed, including six simultaneous hooks, a full tub, timed grades, the spawn-to-pad walking route, recovery after disconnect and a moving boat loading the line. A separate fixed-seed harness ran 20 contested handoffs each with two and six simulated crew, 50 ms per leg and 2% independent loss. Every replica finished with one catch per run. Both groups recorded 11.32 s as the slowest scripted time from a prepared rail. This model does not exercise NGO, graphics or human reaction times.

The feeding benchmark exercised all 144 combinations of six rails, two baits and 12 cast times. It passed the rod three quarters of the way through the wait and checked the remaining time with a fresh reader. All 144 produced one landing, with 51 direct takes, 48 double taps and 45 circling approaches. This is a local simulation. The separate network model above exercises the handoff during the fight.

The post-strike benchmark covers six rails, five distances from 5 to 19 m, and 22 hook IDs. All 660 managed fights reached the rail within 13.02 s. Constant winding broke 396 lines. After 1.6 s winding the same port hook, load was 2.5% following it at 1.5 m/s, 39.9% stationary and 68.6% moving away at 1.5 m/s. These are deterministic simulation checks. They do not establish a success rate for players or verify the five-minute target.

The portable checks include bending under load, all 12 rail and bait combinations, mid-cast handoff, stalled snapshots, late join and reset. The Play Mode smoke test now exercises the generated gear using a copy of a host observation. Unity compilation, import, Play Mode, Windows and live sessions remain unverified. After 0.5 integration, run these on a fresh protocol 9 build.

| Trial | What to record |
| --- | --- |
| Rod pose | Try FOV 55, 78 and 105. Cast at the shortest and longest range, crouch, turn, then reel and ease. Record clipping, line continuity, finger contact and whether the float remains visible against foam |
| Feeding signs | Observe both initial schools, then throttle up near one and idle again. Check that gulls and surface breaks match feeding activity. Confirm the outer school stays hidden until the first landing. Profile projected water samples and draw calls |
| Bite timing | Compare both baits, deliberately miss a tap, then cast again. Transfer a waiting rod. Both screens should show the same full dip and only the new holder can hook it. Check that bait and leader disappear on cancel, strike, reset and disconnect |
| Resistance | Compare following the indicated direction with turning across it. Ease for one second. Verify a loose curve, softer reel and falling tension. Try following the fish with the helm, then steering away |
| Surface | Check the wrist and line against the gunwale. Watch the mouth pass through the surface. Rings should remain near impact while the wake moves. Deep runs should stop emitting spray. Check visibility in clear, swell and storm presets |
| Late join | Join during each of cast, surge and alongside. Check that the cast does not restart, the correct hand has the crank and the next lift adds exactly one fish. Park, cut and use F8 while watching both screens |
| First trip | Spawn-to-lift wall time, time to stow, confusing prompts, float visibility in all three seas, rod bend and reel audio |
| Guest and host swap | Record rail and hook ID, owner before and after, payout, count and any tension jump. Reverse roles. Test Q veto and consent with pranks off |
| Six crew | Use every rail. Contest one transfer, fill the tub, park two live rods, stow, then lift both. Compare shared counts and grade across peers |
| Failure recovery | Lose a rod owner or box carrier overboard, via a shove and via disconnect. Rejoin mid-fight and mid-carry. Check no stuck grip, stale action or new duplicate |
| Lag and regression | Repeat with the [network proxy](Testing.md#100-ms-and-2-link). Record actual RTT and loss. Recheck ladder, ring, tote, covers, observer cameras and F8. Save Unity logs and profiler captures |
