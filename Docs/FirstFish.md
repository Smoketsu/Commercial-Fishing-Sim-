# 0.6 First Fish · Gull Inlet

> **0.9 branch** · Use [Full Loop](FullLoop.md) for current setup, protocol 15 and the Unity checklist. Earlier milestone notes follow for reference.

Use `feature/0.6-first-fish` in its own project copy. The [0.5 Unity handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6e73c2baf69c3c94cea37bcc25ac3511d620541c/Docs/Unity-05.md) stays on the 0.5 line. Bring tested integration fixes forward separately.

GDD Revision 3 pages 6, 8, 12–14, 25 and 33 guide this slice. The acceptance targets are a first landing in under five minutes and a two-person handoff without a lost or duplicate fish. Run both with real players.

## Run

Use the [Unity 6000.0 HDRP installation instructions](../README.md#first-launch-on-windows). Rebuild with **Minnow → 1 Generate and open Sea Trial**. This replaces generated scene edits. The title should say **FIRST FISH 0.6**. Both peers must use the same regenerated project and protocol **10**. Run Edit Mode and Play Mode tests, then build one Windows player using **Minnow → 2**. Keep existing protocol 6 through 9 builds and their generated assets separate.

## First trip

1. Host on LAN in calm water, leave the throttle neutral and start a stopwatch on spawn. The trial starts beside two feeding schools. Walk aft of the port ice chest to the first yellow socket. Stand close to its numbered rail, press **E** and turn outward. On port look left when facing the bow. F3 shows the current rail, hook ID and revisions.
2. Look toward the circling gulls. **E** switches from strip bait to a faster flash jig with a shorter bite window. Aim level for roughly 11 m. Looking down shortens the cast. Click **left mouse** to cast, then release. Short taps can tilt the float. Wait for the full dip and click again when **BITE** appears. An early strike misses. Recast for free after a miss or break.
3. Hold **left mouse** to reel. Follow the left or right pull with your aim. During a surge or high tension, release and hold **right mouse** to ease. Release both buttons when slack appears during the run. When the surge ends, reel up the slack and then draw the fish in. Watch the segmented meter and listen to the ratchet. A skipper running away from the fish increases load. Click the left mouse button at **Swing fish aboard**. The rod parks automatically. Turn toward the deck just inboard of your feet. Either player can press **E** within 1.18 m to grab the flopping fish. Beat it to the stern opening.
4. Carry the mackerel to the port ice chest. You or a friend can open it with **E**. **E** again deposits it, **G** drops it. The first deposit starts the value readout and unlocks the outer school. Check the first-fish time. Time a new player to measure the five-minute target.
5. Collect any remaining loose fish. Keep the chest open. **E** adds ice to the current batch, **E** seals the box, **E** picks it up. Walk to the yellow pad and press **E** to latch it. The colored flush cover marks the used slot. **G** while carrying returns the sealed box to the station. **R** closes the chest, or **E** when the tub is empty. **F8** on the host clears the whole trial including catch. **F9** resets only the original cargo tote.

**Parking a rod.** **G** parks the rod, leaving a live line at its socket. Another player can take it with **E**. **X** cancels the active line and releases any hooked fish. The free rod remains usable. A full tub leaves later fish alongside until space opens. Park those rods, stow a box and reclaim the rods.

### Reading a school

1. Idle the engine near the gulls. A bird banking down, backs leaving the water and a patch of foam show where mackerel are feeding. Aim near the group. The school can drift clear of a cast before a bite.
2. Watch the float. A fish can take directly, touch the bait twice and pull away, or circle before committing. Light taps keep the high-visibility stem above water. Wait for the pronounced dip and **BITE** prompt. The game never asks for a preliminary click.
3. Clicking too early no longer costs the cast. The fish backs off and takes up to a second longer, so clicking all the time never hooks one. Missing the bite itself still ends the cast and briefly unsettles the school. More than 36% throttle or 8 knots near a school pushes it away. A quiet approach makes it easier to keep a cast on the mark. Successful landings briefly reduce the size and activity of the source school. The other school stays available.

| Bait | Leader | First bite on an undisturbed school | First strike window | Later strike window |
| --- | --- | --- | --- | --- |
| Strip | 39 cm | 2.56–3.40 s | 4.00 s | 3.30–3.66 s |
| Flash jig | 25 cm | 1.70–2.30 s | 3.00 s | 2.40–2.76 s |

These are prototype settings. The host chooses an approach at cast time using the rail, bait, cast revision and simulation clock. The first-landing allowance is locked for every cast already in progress. A wary school gets a circling approach with a further 0.76 s wait. Off-school casts can still come up empty. A live transfer keeps the same plan and remaining time.

### Hand off a hooked fish

Stand together at one socket. Have the second player press **E** on the occupied rod. The owner sees the tug prompt and presses **E** to pass or **Q** to brace and keep it. With crew pranks enabled, an unanswered request transfers after 1.5 seconds. With pranks disabled, the owner must accept. Compare hook IDs with F3 before and after. Check that only the new owner reels and lifts. A helper who moves out of range or takes another item cannot take the rod. The fish continues fighting during the exchange.

### Landing and recovery

The angler can pick up their own fish. A helper can wait inboard of the rail with hands free. The rod stays reserved during the swing, on deck and while carried. When several fish are within reach, **E** picks the closest one. Dropping a fish hands the opportunity to anyone. A departing, shoved or airborne carrier leaves the catch at the last known deck position. An escaped fish releases its spot and leaves the rail ready for another cast.

Only **Deposit** awards the estimate, updates the source school, starts freshness and unlocks the next fishing ground. Loose and carried fish each reserve one of four places, so a simultaneous lift cannot overflow the tray. Finish collecting or let a fish escape before icing. **G** returns a sealed box to the chest. Reopen the lid if a crewmate closed it.

## Implementation notes

- `Core/FirstFish.cs` holds six value-type rods and one shared tub. `Core/Watch.Fishing.cs` advances them on the host's 50 Hz tick. A live fish belongs to a rail. A transfer changes control of that rail. A lift reuses the same rail and fish ID. Deposit consumes that ID and increments the shared catch atomically. Each discrete action includes the observed revision. The server checks sender, range, hands, phase and revision before committing. Reel and ease use the existing input stream. Full snapshots include catch, timers, holders and challengers for late joiners.
- `Core/DeckCatch.cs` advances the ballistic swing and short hops in hull coordinates. The host owns velocity. Snapshots reuse the rod phase, owner, timer and point, interpolating a deck position only across matching revisions. `Core/CatchPose.cs` drives the body, rear and fork. The simulation uses a small collision proxy, reduced gravity along the deck slope and a deliberate aft bias after 2.5 seconds. It checks the fixed deck obstacles and movable ballast. Players, the loose tote and other fish do not collide with this proxy. The initial swing follows a fixed arc at each rail. Release, pickup and deposit change poses immediately. Check clipping, especially near an occupied rail.
- `Editor/Loft.Chest.cs` builds the insulated body, liner, hinge, gasket, grip hardware and ice. The removable tray, cover and ice flakes use the tackle atlas. The original chest collision block is unchanged. Lid travel is cosmetic and the open flag changes immediately. Test against both the deck kit and the rail. The full-body crew are still placeholders with single-piece arms. Test one rigged deckhand against all three reach targets (rod, carried fish and lid) before making the other crew.
- The host derives an outward cast from the current view and samples water at the float. Two moving schools start near the boat, with a larger school farther forward after the first landing. Headlands are a decorative backdrop. They have no shore collision or mooring. One swimmer per hooked rail is constrained by the paid line. Line snags, a physical rope solver, throwing individual fish and full on-foot rod handling are outside this pass.
- The manual packing order is one shared four-fish tub, ice, seal, carry, then the next of six numbered hold slots. Partial batches are allowed. The display then used the design's estimate of $25 per mackerel, see [Prices](Prices.md) for today's. Each fish loses grade independently at four and eight minutes (80% and 50%). Ice locks the current batch value. There is no sale, wallet, quota, persistence or dock. The catch applies a provisional 0.6 kg per fish plus 1 kg for the tub or 3 kg with ice. The distant hills remain placeholders. The old test tote is separate.
- `Runtime/FishView.cs` poses the generated fittings. `Runtime/SeaTrial.Fishing.cs` handles controls, sound and feedback. `Editor/BoatBuilder.Inlet.cs` supplies the new visuals. The original Blender vessel export does not include these Unity scene objects. Regenerate after changing the builder.
- The .NET layout check measured a 1,152-byte snapshot before NGO and transport overhead, unchanged from protocol 9. Verify actual payload and delivery with six players. Profile the extra water queries and visible meshes in the Editor and Windows build.

## Rod and catch presentation

Regenerate **Minnow → 1 Generate and open Sea Trial** if you have a previous 0.6 scene. Earlier scenes have different tray, tackle and lid meshes. No package changes, Blender installation or Inspector wiring are needed for play.

- The starter model is a graphite spinning rod with an underslung reel, a left-hand crank and a foam grip. The local right hand secures the seat. The left glove follows the knob through its rotation. The rotor spins four times per turn. Remote crew use the existing blockout sleeves with reach adjusted to the same grip and crank.
- `Editor/Loft.Tackle.cs` and `Editor/Loft.Feeding.cs` produce 30 shared parts. `Editor/TackleBake.cs` creates one HDRP material with colour and mask textures, then reuses the meshes across the six stations and tub. The fish itself is the detailed `LiveMackerel` from `Tools/Astra`, and `LiveMackerelFar` in the schools. The rod and reel are the detailed `RodReel`. The coded mackerel and rod in `Loft.Tackle.cs` now serve only the preview tools. All new pieces are visual only. A station's ten linked sections preserve rod length as load increases. The fish's mouth is the line endpoint. Its rear body and fork move in sequence.
- `Core/RodMotion.cs` samples the windup, forward stroke, tip recovery, dip, hook set, fight, lift and break. `Core/RailPlayback.cs` keeps the shaft angle with the station, interpolates the hook and limits animation extrapolation to two ticks. Local input drives the crank immediately in a fight. Other peers use the host winding flag, so an approaching fish does not turn the handle. Exact crank phase can differ. The host decides every hit, break and landing.
- A cast reaches the surface after 0.94 seconds of presentation. The server already knows its destination. An early strike is still a miss. The surfaced fish rises into view on **Alongside** and remains on the line until the host accepts **Lift**. The line releases as the fish swings inboard. Foam and spray are cosmetic. One extra visual height sample per active burst follows the HDRP surface without displacing it.
- The renderer uses a camera-relative pose for the owner and a world pose for observers. Wide turns can pull the line through the boat. The 16-segment line bows with slack. It has no snag, independent water drag or occlusion solver. Check wrist, rail and camera clipping in Unity. The remote arms are a temporary single-piece reach approximation.

### How a fight works

- The host runs `Core/FishFight.cs` at 50 Hz. The swimmer changes direction, dives, turns in and runs outward. The pattern varies by hook ID. The fish gets less room to dive as the line shortens. The pre-bite fish uses the same mesh as the hooked swimmer. Only a successful strike creates a host fish ID.
- The host measures payout from the rail socket to the fish in three dimensions. A moving vessel can create slack or pull the line taut. Aiming into the run helps. Turning across it adds resistance. The solver projects the swimmer onto the line limit and away from the gunwale. This is an approximation of rod and drag forces. Vertical rail travel can briefly exceed the available line in steep seas.
- The company's rods leave a beginner time. A scripted player who eases a second late lands 93 of 100 fish, up from 5. One who never eases lands about a third. Reading the fish still lands them about twice as fast as clicking without looking. The species practice keeps its harder rules.

| Value in `FishFight.cs`, `DeckCatch.cs`, `FirstFish.cs` | Now | Was | Meaning |
| --- | --- | --- | --- |
| `Company` | 0.6 | 1 | Share of each load that reaches the line. The line breaks when the total reaches 1 |
| `LooseLimit` | 250 | 125 | Ticks on a loose line before the fish slips off, 50 a second |
| `r.Timer>300` in `StepCatch` | 300 | 125 | Ticks a fish lies on deck before it makes for the stern |
| `BiteTicks` | 200 / 150, then 165 / 120 | 165 / 120, then 124 / 80 | Ticks to answer a bite with strip bait / flash jig, on the first fish and later |
| `landed` in `FishRequest` | | | Rod timer when the float hit the water. An early click never sets the wait back further than this |

- `Core/LineArc.cs` fits the replicated slack to the distance from the animated tip to the mouth. Directions on the tension gauge are relative to the holder's aim. F3 reports signed depth, loose line and lateral pull. A negative depth means the mouth has cleared the water.
- Contact with the surface emits a short spray and two expanding rings at the point of impact. A wake follows the fish only near the surface. Reeling under slack barely bends the rod and softens the ratchet. A burst can be missed during packet loss. It has no effect on the host.
- `Core/Feeding.cs` stores millimetre offsets, alarm and density loss per school. The host rechecks the feeding radius until the dip. A landing affects the original school even if the holder changed. Three school records add 24 bytes including alignment. The bite plan shares the existing reel flag byte. Protocol 10 distinguishes the new actions and phases.
- `Core/FeedingMotion.cs` derives visual members from the clock and school state. Up to 24 fish (`Members`) in each of the three groups share meshes. Only surface leaders render beyond 36 m and swimmers cull at 65 m. There are no per-member RPCs, colliders or persistent population records. The fish and birds can overlap, and the displayed visitor can disappear if a school moves out of range. Only a few surface leaders and active splash points receive extra visual water projections. Inspect their cost in HDRP.

### How the rod shows the pull

The rod, the view and the reel sound follow one number, `RailPlayback.Tug`: how hard the fish pulls right now, from 0 to 1. It is worked out on each PC from what the host already sends, so every player sees the same jerks and nothing about the fight, its difficulty or the network messages changes.

A running fish jerks the rod about four times a second, and the first jerk is the hardest. Two light taps come just before a run, and a light nod every 0.6 s at other times. A loose line passes no pull on.

The pull has a direction. The rod in your hands swings toward the fish, so it goes left, right or straight ahead with it, and the view turns a little the same way. Turn after the fish and the rod comes back in front of you. Aim still belongs to the mouse: the view goes back when the pull ends. Crewmates' rods already point at their fish.

An eased reel gives a running fish more line than it takes. The game counts that as slack, so until now the rod went straight and the reel ticked slowly in the middle of a run, for a player who did what the hint says. Now the first 0.9 m of it look and sound tight during a run. The tension gauge, the fight and the **SLACK** hint still use the real slack.

| Value | Now | Meaning |
| --- | --- | --- |
| `RunBeat`, `TapBeat`, `NodBeat` in `RailPlayback` | 13, 10, 31 | Ticks between two jerks in a run, just before one, and the rest of the time, 50 a second |
| `since`, `beat`, `t` in `RailPlayback.Jerks` | | Ticks since this kind of jerks began, ticks between two of them, and seconds since the last one began |
| `jerk` in `RailPlayback.Jerks` | 0 to 1 | Shape of one jerk: up in 0.06 s, mostly gone 0.25 s later |
| `hit` in `RailPlayback.Jerks` | 1, then 0.7 and 0.9 in turn | How hard each jerk of a run is |
| 0.3 and 0.7 in `RailPlayback.Jerks` | | Steady pull during a run, and the share the jerks add |
| 0.35 and 0.22 in `RailPlayback.Jerks` | | Strength of a tap before a run, and of a nod |
| `RunSlack` in `RailPlayback` | 0.9 m | Loose line that still looks and sounds tight during a run |
| `Slack` in `RailPlayback` | metres | Loose line as shown and heard. `Rod.Slack` is the real one |
| `tug` in `RodMotion` | 0 to 1 | At 1 it takes the rod down 13° and from 0.5 up it draws the hands 6.5 cm toward the fish, which keeps the crank in view |
| `Tug` in `RodMotion` | 0 to 1 | The same number, kept for `FightFraming.Rig`. 0 outside a fight |
| 0.6 in `SideLoad` in `RodMotion` | | Share of the sideways bend that goes once the rod itself has turned to the fish |
| `fish` in `FightFraming.Rig` and `Drawn` | metres | Place of the fish from the eye: to the right, up and ahead |
| `angle` in `FightFraming.Rig` and `Drawn` | radians | Angle to the fish from the hands, and from the eye. 0 is straight ahead |
| `toward` in `FightFraming.Rig` | up to 0.7 rad | How far the rod may turn to the fish, 40° at most to either side |
| `Beside` in `FightFraming` | 1 to 0 | Share of the sideways pull that is left: all of it up to 90° from straight ahead, none from 150°. So nothing flips when a fish crosses behind you |
| `shaft` in `FightFraming.Rig` | | Where the rod points before the pull turns it |
| `Give` in `RodMotion` | 0 to 1 | Share of the way the rod, the hands and the view go to the fish: twice `Tug`, 1 at most. The rod turns 0.9 of that |
| `edge`, `left`, `right`, `point`, `Room` in `FightFraming.Rig` | radians | Keep the swung rod inside a narrow window: angle to nearly the side of the view, how far the rod must turn back from each side, angle to one part of the rod, and how far past the edge that part may go |
| `FightFraming.Drawn` | 1.6° and 3° | The farthest a pull turns the view down and to the side. Off when **Zoom and tug the view while fishing** is off in the settings |
| `localTarget`, `levelTarget` in `FightFraming.Step` | metres | Place of the fish from the eye: as the player looks, and for an eye that looks the same way but level (`level` in `FrameFishing`). Looking down makes a fish under your feet count as ahead in the first, so the second decides too |
| `Share` in `FightFraming` | 0 to 1 | How much of the zoom and turn a fish there gets. It fades from 30° to 62° to the side and from 68° to 86° down, and is 0 behind you. `Step` takes the smaller share of the two places |
| `right`, `down` in `FightFraming.Angles` | degrees | Angles from the eye to the fish |
| `pulled` in `SeaTrial` | a rotation | That turn of the view for this frame. It is added after a crew order has taken its aim, so a jerk never changes whom an order points at |
| `placed` in `SeaTrial` | yes or no | The camera was placed in this frame. Right after a practice reset it is not, and the last aim stays |
| Reel sound in `ReelSound` | 0.1 to 0.04 s | Time between two clicks while line runs out: shorter and louder in a jerk |

### Reproduce the previews

Use .NET 8 in the repo root. The optional animation uses Blender 4.3, Python 3 and FFmpeg with libass. Use an empty scratch directory for outputs. Change the example paths to match your machine.

```sh
dotnet run --project Tools/Tackle -c Release -- ../fight.json
blender -b -P Tools/Tackle/Preview.py -- ../fight.json ../fight- 864 7
python Tools/Tackle/Readout.py ../fight.json ../fight- ../fight.mp4

dotnet run --project Tools/Tackle -c Release -- ../feeding.json feeding
blender -b -P Tools/Tackle/Preview.py -- ../feeding.json ../feeding- 864 6
python Tools/Tackle/Readout.py ../feeding.json ../feeding- ../feeding.mp4

dotnet run --project Tools/Loft -c Release -- ../boat.json
blender -b -P Tools/Loft/Preview.py -- ../boat.json ../Minnow-Ice- 1280 Chest Open
dotnet run --project Tools/Tackle -c Release -- ../deck.json landing
blender -b -P Tools/Loft/Preview.py -- ../boat.json ../deck- 768 Landing ../deck.json
python Tools/Tackle/Readout.py ../deck.json ../deck- ../deck.mp4
```

The preview harness checks 27,016 tackle triangles, UVs and normals and records a full host fight on a stationary boat with flat water. It starts at the dip and verifies one lift and deposit after the last frame. The controller intentionally winds into the first surge briefly before easing to show how tension changes. Fish position, heading, slack and tension come from the C# run. Blender supplies the lighting, sea, underwater particles and cameras. The cutaways and overlay belong to the review video. Gameplay stays in first person. Append frame numbers such as `30 52 99 181` to the Blender command for stills only.

The feeding preview chooses a cast tick that produces two taps. Frames 105–148 use two simultaneous views. The optional overlay combines these into one movie at 20 fps from 24 Hz pose samples, about 83% of real speed. It shows the approach through the hook set. The harness continues through the fight and verifies one lift. The water, cameras and review captions belong to Blender and FFmpeg. Use the in-game **BITE** prompt for real strike timing.

The landing shot uses 151 samples from a 50 Hz host, taken every other tick. Playback is 20 fps (80% speed). It starts with the swing and includes the walking route, an open lid and exactly one deposit. A review camera follows the throw, cuts to the deck, then shows the hands and tray. Camera, glove framing and cuts are specific to the preview. The boat export has 97,466 triangles across 17 meshes. This export is separate from the pinned 0.5 handoff.

## Evidence and remaining tests

Run `dotnet run --project Tools/Checks -c Release` from the source checkout. All 46 portable scenarios passed, including six simultaneous hooks, a full tub, timed grades, the spawn-to-pad walking route, recovery after disconnect and a moving boat loading the line. A separate fixed-seed harness ran 20 contested handoffs each with two and six simulated crew, 50 ms per leg and 2% independent loss. Every replica finished with one catch per run. Simultaneous requests competed for the loose fish, followed by duplicate deposit requests. The slowest scripted deposit from a prepared rail took 12.84 s for two peers and 12.74 s for six. This benchmark positions the winner at the chest. The separate first-trip scenario walks the route. This model does not exercise NGO, graphics or human reaction times.

The feeding benchmark exercised all 144 combinations of six rails, two baits and 12 cast times. It passed the rod three quarters of the way through the wait and checked the remaining time with a fresh reader. All 144 produced one landing, with 51 direct takes, 48 double taps and 45 circling approaches. This is a local simulation. The separate network model above exercises the handoff during the fight.

The escape sweep starts at the rail. Across six rails, three ballast positions and 24 fish IDs, all 432 fish were reachable at 1.12 s and exited via the stern in 4.54–9.18 s when ignored. The hull follows a scripted roll, pitch, heave and translation. This is a tuning range for the test poses only. The shortest recovery window needs a human playtest.

The post-strike benchmark covers six rails, five distances from 5 to 19 m, and 22 hook IDs. All 660 managed fights reached the rail within 13.02 s. Constant winding broke 396 lines. After 1.6 s winding the same port hook, load was 2.5% following it at 1.5 m/s, 39.9% stationary and 68.6% moving away at 1.5 m/s. These are deterministic simulation checks. They do not establish a success rate for players or verify the five-minute target.

The portable checks include bending under load, all 12 rail and bait combinations, mid-cast handoff, stalled snapshots, late join and reset. The Play Mode smoke test now exercises the generated gear using a copy of a host observation. Unity compilation, import, Play Mode, Windows and live sessions remain unverified. After 0.5 integration, run these on a fresh protocol 10 build.

| Trial | What to record |
| --- | --- |
| Deck catch | Bring two crew to one rail. Both try **E** on deck. Verify a single carrier. Drop, exchange, shove, jump, disconnect and rejoin. Compare the pending count, then check a single deposit, and test F8 while carrying |
| Ice chest | Open from both sides of the aisle. Try closing before deposit. Verify no credit through a closed lid. Check the tray and ice at all fill levels, lid clearance, the hinge and carrying a sealed tray. Repeat in swell |
| Escape | Ignore a loose fish at each rail. Verify the catch leaves through the ladder gap, releases its rail and reservation and never adds value. Try a pickup while rolling at the stern under lag |
| Rod pose | Try FOV 55, 78 and 105. Cast at the shortest and longest range, crouch, turn, then reel and ease. Record clipping, line continuity, finger contact and whether the float remains visible against foam |
| Feeding signs | Observe both initial schools, then throttle up near one and idle again. Check that gulls and surface breaks match feeding activity. Confirm the outer school stays hidden until the first landing. Profile projected water samples and draw calls |
| Bite timing | Compare both baits, deliberately miss a tap, then cast again. Transfer a waiting rod. Both screens should show the same full dip and only the new holder can hook it. Check that bait and leader disappear on cancel, strike, reset and disconnect |
| Resistance | Compare following the indicated direction with turning across it. Ease for one second. Verify that the rod jerks while the fish runs, then a loose curve, softer reel and falling tension. Try following the fish with the helm, then steering away |
| Surface | Check the wrist and line against the gunwale. Watch the mouth pass through the surface. Rings should remain near impact while the wake moves. Deep runs should stop emitting spray. Check visibility in clear, swell and storm presets |
| Late join | Join during each of cast, surge and alongside. Check that the cast does not restart, the correct hand has the crank and the next deposit adds exactly one fish. Park, cut and use F8 while watching both screens |
| First trip | Spawn-to-deposit wall time, time to stow, confusing prompts, float visibility in all three seas, rod bend and reel audio |
| Guest and host swap | Record rail and hook ID, owner before and after, payout, count and any tension jump. Reverse roles. Test Q veto and consent with pranks off |
| Six crew | Use every rail. Contest one transfer, fill the tub, park two live rods, stow, then lift and collect both. Compare shared counts and grade across peers |
| Failure recovery | Lose a rod owner or box carrier overboard, via a shove and via disconnect. Rejoin mid-fight and mid-carry. Check no stuck grip, stale action or new duplicate |
| Lag and regression | Repeat with the [network proxy](Testing.md#100-ms-and-2-link). Record actual RTT and loss. Recheck ladder, ring, tote, covers, observer cameras and F8. Save Unity logs and profiler captures |
