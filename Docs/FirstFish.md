# 0.6 First Fish · Gull Inlet

Use `feature/0.6-first-fish` in its own project copy. The [0.5 Unity handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6e73c2baf69c3c94cea37bcc25ac3511d620541c/Docs/Unity-05.md) stays on the 0.5 line. Bring tested integration fixes forward separately.

GDD Revision 3 pages 6, 8, 12–14, 25 and 33 guide this slice. The acceptance targets are a first landing in under five minutes and a two-person handoff without a lost or duplicate fish. Run both with real players.

## Run

Use the [Unity 6000.0 HDRP installation instructions](../README.md#first-launch-on-windows). Rebuild with **Minnow → 1 Generate and open Sea Trial**. This replaces generated scene edits. The title should say **FIRST FISH 0.6**. Both peers must use the same regenerated project and protocol **7**. Run Edit Mode and Play Mode tests, then build one Windows player using **Minnow → 2**. Keep existing protocol 6 builds and their generated assets separate.

## First trip

1. Host on LAN in calm water, leave the throttle neutral and start a stopwatch on spawn. The trial starts beside two feeding schools. Walk aft of the port ice chest to the first yellow socket. Stand close to its numbered rail, press **R** and turn outward. On port look left when facing the bow. F3 shows the current rail, hook ID and revisions.
2. Look toward the circling gulls. **B** switches from strip bait to a faster flash jig with a shorter bite window. Aim level for roughly 11 m. Looking down shortens the cast. Click **left mouse** to cast, then release. Wait for the float to dip and click again when **BITE** appears. An early strike misses. Recast for free after a miss or break.
3. Hold **left mouse** to reel. During a surge or high tension, release and hold **right mouse** to ease. Watch the segmented meter and listen to the ratchet. A skipper running away from the fish increases load. Click again at **Lift**. The tub gains one mackerel. Check the first-fish time, estimated value and new school bearing. A first-time human run is the acceptance measure.
4. **G** parks the rod, leaving a live line at its socket. Another player can take it with **R**. **X** cancels the active line and releases any hooked fish. The free rod remains usable. A full tub leaves later fish alongside until space opens. Park those rods, stow a box and reclaim the rods.
5. At the port ice chest press **E** to open. **R** adds ice to the current batch, **R** seals the box, **R** picks it up. Walk to the yellow pad and press **R** to latch it. The colored flush cover marks the used slot. **G** while carrying returns the sealed box to the station. **E** closes the chest when hands are free. **F8** on the host clears the whole trial including catch. **F9** resets only the original cargo tote.

### Hand off a hooked fish

Stand together at one socket. Have the second player press **R** on the occupied rod. The owner sees the tug prompt and presses **R** to pass or **Q** to brace and keep it. With crew pranks enabled, an unanswered request transfers after 1.5 seconds. With pranks disabled, the owner must accept. Compare hook IDs with F3 before and after. Check that only the new owner reels and lifts. A helper who moves out of range or takes another item cannot take the rod. The fish continues fighting during the exchange.

## Implementation notes

- `Core/FirstFish.cs` holds six value-type rods and one shared tub. `Core/Watch.Fishing.cs` advances them on the host's 50 Hz tick. A live fish belongs to a rail. A transfer changes control of that rail. A successful lift increments the shared catch and consumes the hook in the same server call. Each discrete action includes the observed revision. The server checks sender, range, hands, phase and revision before committing. Reel and ease use the existing input stream. Full snapshots include catch, timers, holders and challengers for late joiners.
- The host derives an outward cast from the current view and samples water at the float. Two moving schools start near the boat, with a larger school farther forward after the first landing. Headlands are a decorative backdrop. They have no shore collision or mooring. The fish fight is a distance and tension model. Line snags, a physical rope solver, throwing individual fish and full on-foot rod handling are outside this pass.
- The manual packing order is one shared four-fish tub, ice, seal, carry, then the next of six numbered hold slots. Partial batches are allowed. The display uses the GDD estimate of $25 per mackerel. Each fish loses grade independently at four and eight minutes (80% and 50%). Ice locks the current batch value. There is no sale, wallet, quota, persistence or dock. The catch applies a provisional 0.6 kg per fish plus 1 kg for the tub or 3 kg with ice. Gulls and distant hills still use placeholder meshes. The old test tote is separate.
- `Runtime/FishView.cs` poses the generated fittings. `Runtime/SeaTrial.Fishing.cs` handles controls, sound and feedback. `Editor/BoatBuilder.Inlet.cs` supplies the new visuals. The original Blender vessel export does not include these Unity scene objects. Regenerate after changing the builder.
- The .NET layout check measured a 1,128-byte snapshot before NGO and transport overhead, versus 736 bytes for 0.5. Verify actual payload and delivery with six players. Profile the extra water queries and visible meshes in the Editor and Windows build.

## Rod and catch presentation

Regenerate **Minnow → 1 Generate and open Sea Trial** even if your previous scene already uses protocol 7. Existing scenes lack the new rig references. No package changes, Blender installation or Inspector wiring are needed for play.

- The starter model is a graphite spinning rod with an underslung reel, a left-hand crank and a foam grip. The local right hand secures the seat. The left glove follows the knob through its rotation. The rotor spins four times per turn. Remote crew use the existing blockout sleeves with reach adjusted to the same grip and crank.
- `Editor/Loft.Tackle.cs` produces 22 shared parts. `Editor/TackleBake.cs` creates one HDRP material with colour and mask textures, then reuses the meshes across the six stations and tub. All new pieces are visual only. A station's ten linked sections preserve rod length as load increases. The fish's mouth is the line endpoint. Its rear body and fork move in sequence.
- `Core/RodMotion.cs` samples the windup, forward stroke, tip recovery, dip, hook set, fight, lift and break. `Core/RailPlayback.cs` keeps the shaft angle with the station, interpolates the hook and limits animation extrapolation to two ticks. Local input drives the crank immediately in a fight. Other peers estimate rotation from the hook's horizontal speed and surge tension. Exact crank phase can differ. The host decides every hit, break and landing.
- A cast reaches the surface after 0.94 seconds of presentation. The server already knows its destination. An early strike is still a miss. The surfaced fish rises into view on **Alongside** and remains on the line until the host accepts **Lift**. The catch then appears directly in the tub. Foam and spray reuse the hook height and do not displace the HDRP water.
- The renderer uses a camera-relative pose for the owner and a world pose for observers. Wide turns can pull the line through the boat. The straight line has no snag or occlusion solver. Check wrist, rail and camera clipping in Unity. The remote arms are a temporary single-piece reach approximation.

### Repeat the art check

Run the following in the repo root with .NET 8. For the optional Blender preview, use Blender 4.3 and an existing output folder. Remove the trailing frame numbers to render all 216 frames at 24 fps.

```sh
dotnet run --project Tools/Tackle -c Release -- gear.json
blender -b -P Tools/Tackle/Preview.py -- gear.json preview- 1280 40 18 124 211
```

The tool checks the 22,354 triangles and normals, then samples the same C# motion curves used in play. The demonstration shortens the wait and scripts the fish path, tension, lighting, water and final camera move. The close-up is for art review. The game leaves camera control with the player. The preview files are disposable and should stay outside source control.

## Evidence and remaining tests

Run `dotnet run --project Tools/Checks -c Release` from the source checkout. All 32 portable scenarios passed, including six simultaneous hooks, a full tub, timed grades, the spawn-to-pad walking route, recovery after disconnect and a moving boat loading the line. A separate fixed-seed harness ran 20 contested handoffs each with two and six simulated crew, 50 ms per leg and 2% independent loss. Every replica finished with one catch per run. Slowest scripted times were 13.96 s and 14.02 s from a prepared rail. This model does not exercise NGO, graphics or human reaction times.

The portable checks include bending under load, all 12 rail and bait combinations, mid-cast handoff, stalled snapshots, late join and reset. The Play Mode smoke test now exercises the generated gear using a copy of a host observation. Unity compilation, import, Play Mode, Windows and live sessions remain unverified. After 0.5 integration, run these on a fresh protocol 7 build.

| Trial | What to record |
| --- | --- |
| Rod pose | Try FOV 55, 78 and 105. Cast at the shortest and longest range, crouch, turn, then reel and ease. Record clipping, line continuity, finger contact and whether the float remains visible against foam |
| Late join | Join during each of cast, surge and alongside. Check that the cast does not restart, the correct hand has the crank and the next lift adds exactly one fish. Park, cut and use F8 while watching both screens |
| First trip | Spawn-to-lift wall time, time to stow, confusing prompts, float visibility in all three seas, rod bend and reel audio |
| Guest and host swap | Record rail and hook ID, owner before and after, payout, count and any tension jump. Reverse roles. Test Q veto and consent with pranks off |
| Six crew | Use every rail. Contest one transfer, fill the tub, park two live rods, stow, then lift both. Compare shared counts and grade across peers |
| Failure recovery | Lose a rod owner or box carrier overboard, via a shove and via disconnect. Rejoin mid-fight and mid-carry. Check no stuck grip, stale action or new duplicate |
| Lag and regression | Repeat with the [network proxy](Testing.md#100-ms-and-2-link). Record actual RTT and loss. Recheck ladder, ring, tote, covers, observer cameras and F8. Save Unity logs and profiler captures |
