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
- The manual packing order is one shared four-fish tub, ice, seal, carry, then the next of six numbered hold slots. Partial batches are allowed. The display uses the GDD estimate of $25 per mackerel. Each fish loses grade independently at four and eight minutes (80% and 50%). Ice locks the current batch value. There is no sale, wallet, quota, persistence or dock. The catch applies a provisional 0.6 kg per fish plus 1 kg for the tub or 3 kg with ice. Gear, gulls, distant hills and fish use placeholder meshes. The old test tote is separate.
- `Runtime/FishView.cs` poses the generated fittings. `Runtime/SeaTrial.Fishing.cs` handles controls, sound and feedback. `Editor/BoatBuilder.Inlet.cs` supplies the new visuals. The original Blender vessel export does not include these Unity scene objects. Regenerate after changing the builder.
- The .NET layout check measured a 1,128-byte snapshot before NGO and transport overhead, versus 736 bytes for 0.5. Verify actual payload and delivery with six players. Profile the extra water queries and visible meshes in the Editor and Windows build.

## Evidence and remaining tests

Run `dotnet run --project Tools/Checks -c Release` from the source checkout. All 29 portable scenarios passed, including six simultaneous hooks, a full tub, timed grades, the spawn-to-pad walking route, recovery after disconnect and a moving boat loading the line. A separate fixed-seed harness ran 20 contested handoffs each with two and six simulated crew, 50 ms per leg and 2% independent loss. Every replica finished with one catch per run. Slowest scripted times were 13.96 s and 14.02 s from a prepared rail. This model does not exercise NGO, graphics or human reaction times.

Unity compilation, import, Play Mode, Windows and live sessions remain unverified. After 0.5 integration, run these on a fresh protocol 7 build.

| Trial | What to record |
| --- | --- |
| First trip | Spawn-to-lift wall time, time to stow, confusing prompts, float visibility in all three seas, rod bend and reel audio |
| Guest and host swap | Record rail and hook ID, owner before and after, payout, count and any tension jump. Reverse roles. Test Q veto and consent with pranks off |
| Six crew | Use every rail. Contest one transfer, fill the tub, park two live rods, stow, then lift both. Compare shared counts and grade across peers |
| Failure recovery | Lose a rod owner or box carrier overboard, via a shove and via disconnect. Rejoin mid-fight and mid-carry. Check no stuck grip, stale action or new duplicate |
| Lag and regression | Repeat with the [network proxy](Testing.md#100-ms-and-2-link). Record actual RTT and loss. Recheck ladder, ring, tote, covers, observer cameras and F8. Save Unity logs and profiler captures |
