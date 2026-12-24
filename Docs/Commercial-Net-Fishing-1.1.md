# Commercial net fishing 1.1 • Tin Minnow deployment

This page covers the winch practice, which has no fish. To catch and sell fish with the net, see [Tin Minnow net](TinMinnow-Net.md).

## 1.1.1 • Unity agent priority

Run the [two-player launcher and footage checklist](../Tools/NetPair/README.md) on this build. Return the continuous deckhand view from 0 to 110 m and back to 0, plus the separate winch rescue. The launcher includes an AVI writer for machines without FFmpeg. Distinguish the scripted host/guest run from a two-person test.

The first-person winch now uses the articulated movement gloves. The rail hand braces while the lever hand follows the drive. Watch the load dial on the drum guard. Its red band begins at approximately 3.6 kN. The dial, arm pose and spatial sound follow existing gear images, with no protocol or solver changes. The hydraulic loop uses the recorded Bilge clip, strain uses FieldAudio/Strain, and drum, engagement and brake use Winch, Shift and Latch from the recorded deck bank. Check the mix on the actual deck.

## Unity agent • test the practice rig first

This branch now includes runtime code under Assets/Minnow. Start with the port winch and an empty set. The later sections describe the catch and hauling design targets. They are separate from the deployment test.

1. Use the current branch in an isolated Unity 6 HDRP project. Update Assets/Minnow including metadata, wait for compilation and regenerate **Minnow → 1 Generate and open Sea Trial**. Keep water script interactions enabled. Build the Windows clients from that same generation. No inspector wiring is required.
2. Run Edit Mode and Play Mode including **NetDeploymentSmoke.HostRigFeedsRealWaterAndStops**. The test places a host at the controls, advances the production solver with synthetic input and actual scene water, checks the visible mesh and verifies the stop. The manual pass below exercises input, reach and networking.
3. Select **Practice / Host net rig**. Guests enter the host IPv4 address and port and select **Join net rig**. These two buttons select protocol 358. The standard Host company, Join crew and rod practice paths keep their original protocol and deck. The rig is created at run time under the display hull as **Port net station**.
4. Start with a skipper and a deckhand. The skipper takes the helm and steers manually at roughly 4–5 kn. The deckhand walks aft to port, stands just inboard of the winch around local X −0.78, Z −4.12 and looks down at the striped gold lever. Use the normal F3 overlay to inspect local position.

| Input | Expected behavior |
| --- | --- |
| E on lever | Claim or leave. Only one operator at a time. Walking away, losing free hands or disconnecting sets the brake. |
| Hold left mouse | Pay out up to 110 m. The orange marker and floats follow the wet edge. Newly released weights sink toward a 5 m drop. |
| Release left mouse or press right mouse | Stop motor demand. Passive clutch slip can still feed under load. Observe length, load and SLIP. |
| Hold left Shift, then press and hold left mouse | Recover empty web. Change direction with a new press. At the limit the motor brakes. |
| X near controls | Emergency stop available to nearby crew. Aim at the lever and press E to reset and take the winch under brake. Require fresh drive input. |
| Left Shift + X while already stopped and aimed at lever | Cut away a deployed practice net. Confirm zero reaction. The detached web is discarded. Host F8 restores the trial. |

## Two-player corrective pass

Use the same new build on both Windows PCs. Record the build SHA, host and guest screens and any mismatch. Swap skipper and operator, then repeat at 100 ms round-trip latency with 2% loss in each direction. Start in calm water and repeat the turn in moderate swell. Leave catches and sales disabled.

1. **Rescue while paying out.** Look from the occupied winch toward a crewmate stumbling at the stern opening. When the catch prompt appears, press and hold E once. The host must brake, release ownership and catch the valid target on that request. Release E to set them down on clear deck. Also try a downed crewmate, a target that slips out of reach, and ordinary E with nobody in danger. A missed catch should brake without grabbing a standing player. Use the life ring for swimmers. F6 teleports beyond catch range, so use an actual stumble at the rail for the catch test.
2. **Leave the helm.** At 0.39 throttle step off the wheel. Repeat in reverse with the guest piloting and disconnect that guest. Check zero throttle and rudder, heading hold off, continued coasting and a neutral handoff. A deckhand disconnect must leave the skipper in control. The old solo test that left power on while walking aft no longer applies.
3. **Set and recover.** With the hull at rest, pay out to 110 m. Expect “Slack piling up” and no pickup cue. Haul back to zero, then pay out while making a port turn. Ease down on the last approach. Compare with a fast pass and an approach stopped short. Check that both players see the same cue and the operator stays identified. The marker must first clear 5 m from the roller. The host compares total horizontal float spans with deployed length. Below 30% spread with at least 6 m out it warns of piling and suppresses pickup. These are trial settings. Log false warnings in swell.
4. **Read the controls.** Check 1280×720, 1920×1080 and the original 1954 px wide Game view at normal and enlarged UI scale. Verify payout and recovery on the upper panel, brake, stop and leave at the reticle, and the rescue prompt taking priority. Have the second player hit X. E to reset also takes control with the brake engaged. Require a fresh press to drive.
5. **Surge under emergency stop.** With line remaining on the drum, create load above 3.6 kN while stopped. Verify STOPPED and SLIP together, no operator and no powered motion even with LMB held. Passive payout is possible. At 2.3 kN expect no slip. Interrupt guest updates for over 450 ms and check LINK LOST alongside the last drive state. Resume, disconnect the operator under power, reconnect and confirm brake and current length.

Portable coverage includes the three new crew, helm and marker cases and a stopped-clutch surge. Run **NetStatusKeepsMotorAndClutchVisible** in Unity as well. The host sends the slack flag using a spare byte in the protocol 202 gear image. Verify 1,000 bytes and length offset 988 on the target build. Do not mix builds.

## Acceptance evidence requested

Append a new section to [the integration reply](Integration-Reply-1.1-commercial-nets.md) with the tested SHA, Unity version, build and test counts, console issues, and any skipped exercises. Return actual Unity captures on this branch. Keep the earlier trial film labelled as a reference.

- Record a first-person guest operating the lever and a simultaneous host view from the helm or C camera. Include payout, a turn back toward the marker, braking, a surge and recovery. After the departure and spread checks above, check the marker alongside cue after one second within 3.5 m on the port side below 1.2 m/s relative speed, with at least 70% deployed. The cue is diagnostic. No latch or purse closure yet.
- Capture the rail, stern roller, line into the water and weighted edge in calm water and moderate swell. Check for hull penetration, visual gaps, wrong winding direction, hand reach, material stripping in the player, water projection misses and frame cost at full payout.
- With two, four and six peers, race the claim, test a non-owner stop, disconnect the operator while paying out, rejoin midway, then reset. Repeat at 100 ms RTT and 2% loss in each direction. Check single authority, held brake, current length and matching wet edges after reconnect. Never carry a drive command across a reset.
- Confirm port rods 2 and 3 are unavailable only on this kit. Walk all six box pads, service grate and stern ladder. Recover a swimmer. Verify ordinary practice and company decks remain unchanged on a new connection.

## Implementation and limits

The [host model](../Assets/Minnow/Core/NetGear.cs) uses the existing 50 Hz Watch tick, up to 37 float and lead pairs, local water height samples, panel age, buoyancy, drag and tension-only constraints. SeaTrial applies one bounded reaction at the physical roller. The model approximates bulk resistance in still water with waves. It does not resolve net contact with the hull, seabed, propeller or individual fish. Verify the tuning in Unity.

[Network and controls](../Assets/Minnow/Runtime/SeaTrial.Net.cs) use reliable intent and ownership changes with separate self-contained 10 Hz motion images. Snapshot and WorldRpc are unchanged. Guests interpolate [local web geometry](../Assets/Minnow/Runtime/NetRigView.cs). Collision uses the same practice-only movement blocks on the host and predicted guest. The davit and well are passive fittings. Catch, brailing, processing and sales remain outside this build.

Run `dotnet run --project Tools/Checks` from the root. The added cases are WinchAuthority, NetDeployment, NetBreakaway, NetClearance, WinchRescue, NetHelmRelease and NetMarkerReturn. Run `dotnet run --project Tools/Brail/Trial` for the separate mock transfer. Its fixture paths now work from the repository root.

## Follow-up design • first lift

**After deployment acceptance.** Extend step 7 in the practice build on the current combined tree. Keep newer integration work. The [prior reply](Integration-Reply-1.1-commercial-nets.md) also covers the standalone brail trial. Run the standalone checks explicitly, then exercise the working gear in Unity. A clean Editor compile alone cannot test these files under Tools.

- [Watch the deckhand reference](NetFishing/Minnow-1.1-Brail.mp4) and open [the timing drill](../Tools/Brail/Crew-Drill.html) locally in the checkout. In the drill, occupy one slot, wait for the palm to drop and try a pull. Clear the intake and retry. Timings, offsets, overlays and fish paths are review aids.
- Run these commands from the repository root with .NET 8, Python 3 and NumPy. The console test uses two local CSV fixtures. See [setup and expected results](../Tools/Brail/README.md).

```sh
cd Tools/Brail
dotnet run --project Trial/HaulTrial.csproj
python3 check.py
```

### Implement the deck interaction

1. Brake the drum and draw a local fold of the pocket to the rail eye at (−2.276, 1.037, −3.228) with two ratchet strokes. Latch the strap between strokes and station changes. Preserve depth under the raised web. Check the sweep against submerged mesh as well as the float line.
2. Give the rail hand a grabbable pole with a rim joint. Drive the submerged hoop from the grip and hoist, sample wet drag and sway, and let the sweep miss. Load at most four fish from the host's wet pocket. Keep the pole hand and winch claims separate. Only a supported, braked load can wait unattended while a two-person crew changes jobs.
3. Check intake space before swing. The pole hand guides the basket over the port receiver. A raised palm means hold. Give the receiving player a separate, visible orange ring and require a fresh manual pull after clearance. Check the actual moving intake and relative speed again at release. Start with 0.32 m of ring travel, a 0.28 m envelope, clear half-widths 0.34 and 0.35 m and tip speed below 0.30 m/s. Validate vertical clearance, ownership and range in the scene. Discard early inputs. Never auto-dump on power restoration or after space returns.
4. Use [Trial.cs](../Tools/Brail/Trial/Trial.cs) as a local guard test. Keep its queue, counter, Main and CSV input out of Assets. The film's one-based IDs 1, 3, 6, 8 land once, leaving 9, 11, 13, 14, 16 wet. Live play must use the reserved IDs actually swept, preserving wet, suspended, in-flight and accepted ownership. Follow the 1.2 transfer contract below. Reserve before opening, resolve the same transfer on retries and keep unaccepted IDs accounted for. Do not debit the grounds twice.

### Return evidence on this feature branch

Append a dated section to the integration reply with the tested commit, Unity version, standalone output and separate Editor and live results. Include matching deckhand and guest clips of the strap, sweep, raised palm, release and blocked recovery. Report unavailable tests explicitly.

| Practice scenario | Pass condition |
| --- | --- |
| Two players without voice | Swap jobs with the brake set, keep the web latched and finish one lift with visible signals. |
| Off-centre load, fast swing, early or partial pull, or one slot occupied | Retain the load. Correct the condition and require a new pull. |
| Stop, power loss or operator departure mid-lift | Brake, retain the load and reject stale commands. A fresh local rearm restores control. |
| Guest reconnect and duplicated release during a drop | Restore the active operation from the host. Resolve every tag once, including any still in flight. |
| Six crew in moderate swell | Verify rail and hatch access, pole reach, mesh and hull clearance, and the rescue route while the hopper is blocked. |

## Underwater integration update

[Watch the 34-second underwater trial](NetFishing/Minnow-1.1-Underwater.mp4) and [run the fish and mesh checks](../Tools/Underwater/README.md). The new trial extends step 4 below. Use the original bench for deck, return and winch checks. Its static depth slice remains a diagnostic only.

1. Reproduce the paired sets before changing the gear model. In set A, tag 10 clears the open end. Tag 12 passes below the last sinking panel after the surface ends join. In set B, the same tag turns along the mesh. The numbers on the film are one-based. Population indices are zero-based.
2. Keep the simulation on the host. Bind actual deployed float and leadline pairs to the hull and water samples, preserve each panel's deployment tick, and use the local moving mesh for avoidance and contact. Replace the circular test geometry, scripted draw curve and fixed escape direction when hooking up live vessel motion. Leave the test seed, Main, stock reset and debug overlays outside Assets.
3. Use the existing Population and recheck availability at lock. Reserve surviving sample IDs with a fresh operation ID for each set. Honor the mask actually granted, including prior rod claims and the 12-fish limit. Release on abort and commit once on capture. Keep wet catch separate from the processing hopper.
4. Return matching underwater and deck captures, one host and one guest, including a late join during pursing. Log the two escape routes, the local edge depth at the crossing and final reserved IDs. Check the seam, a fast approach, stop and restart, an empty haul and a cut. Keep true fish positions and gold tracking markers out of normal player views.

## Start here

- [Illustrated proposal](NetFishing/Minnow-1.1-Net-Design.pdf) covers deck dimensions on pages 2–3, turning and escape on pages 4–6, crew and load on pages 7–11, and synchronization and trials on pages 13–15. The stock, protocol and ownership notes below supersede the early design.
- [Interactive concept](NetFishing/Minnow-1.1-Set-Trial.html) runs offline. Open the checked-out HTML in a browser. Try **Take the drum**, let the clutch trip, select **Pay out**, then **Drive**. The courses are prescribed, the catches scripted and the loads illustrative.
- [First trial and limitations](NetFishing/First-Trial.md) explains the [test code](../Tools/NetTrial/) and [recorded CSVs](../Tools/NetTrial/Results/). Run from the repository root with .NET 8.

```powershell
dotnet run -c Release --project Tools/NetTrial/Bench.csproj
```

Expect one deliberate baseline rescue miss. Both confirmed-aim groups should pass 20/20 at two and six seats. The benchmark compiles directly against the checked-out Core sources. Keep Tools outside Assets. Its Main, scenario inputs, synthetic packet timing, direct stock seeding and scripted hull are test-only.

## First playable slice

1. Add a practice-only kit switch and simple generated geometry. Mask rod stations 2 and 3 (zero-based indices 1 and 2) in both the host and prompts. Retain six flush lids. Match movement boxes and generated solids. Check port fender and cleat conflicts. Keep both seams, service grate, chest, center landing and starboard ring usable during the entire lift.
2. Use local X, Y, Z metres. Roller (−2.38, 1.24, −5.12), operator feet (−0.87, 0, −4.20), drum base 0.96 × 0.74 at X/Z (−1.68, −4.96), davit pivot (−2.10, −4.20), 0.78 m arm and 0.28 m basket clearance radius. Reserve the intake footprint 0.72 × 0.78 at (−1.78, −3.49), rim Y 0.85. Confirm it with processing before finalizing meshes.
3. Start with a retrievable floating marker, 110 m working web and a nominal 5 m drop. Feed from the moving roller at 4–5 kn. Check the return lead by bearing, relative speed and clear side. Pin only if the bridle is reachable. Test a second 124 m rig. An early close must physically recover the free end. Keep an empty recovery and deliberate guarded cut available.
4. Use 50 Hz host steps with bounded substeps. Seed float/weight pairs as the web leaves the roller. Sample height and water-relative velocity, constrain lengths, let the top bunch inward as the purse closes, and track actual sink age per panel. Sweep host sample motion against the changing panels and both escape routes. Do not award a catch from the final polygon alone.
5. Apply the compliant lead reaction once at the roller using Frame.At and the actual lever arm. Start with the Lead fixture in Trial.cs. Add motor inertia, torque, relief slip and the moving wet end before judging stability in the water. The bench prescribes the rise and models no resulting hull acceleration. When the skipper leaves, stop thrust explicitly. Ordinary heading hold is unavailable with two living crew, including a swimmer.
6. Bind station claim and release to E, powered motion to primary, persistent brake to secondary and guarded reverse to Shift + primary. Require host range, line of sight, free hands, authority and revision checks. Anyone at a stop can halt equipment. On lost operator, brake immediately. A stale command cannot restart the drum. Require a fresh local rearm. Keep handoff, disconnect, throw and rescue commands independent.
7. Test a four-fish brail over a mock receiver. Capture the marker return, the lift, a surge and a rescue from both helm and deck. Leave actual sale and progression disabled in the trial.

## Boundaries with the other teams

- **0.9.10 owns the only fish population.** Use the current [grounds contract](DynamicGrounds-0.9.10.md) and Watch.Grounds. Query stable sample IDs at the host tick. Reserve against rod claims and close each operation once. Limit the wet pocket to 12 total. No separate daily net allowance. Keep true positions off player charts.
- **1.1 owns wet catch, hoist, swing and release.** Stamp individual fish at first air exposure. Keep lot IDs and timestamps through retries, spills and returns. Transfer weight between supported locations exactly once.
- **1.2 owns the sole hopper**, its two wells, reservations, accepted contents, trays and processing. Ask for compatible space before swing. Validate the scoop over the opening and relative tip speed below 0.3 m/s. Send one idempotent transfer with epoch, trip, set, lot, transfer ID, species, quantities and freshness stamps. Retain unaccepted fish. Never retry with a new ID until the old transfer is resolved.
- **1.3 owns auxiliary power.** Keep the starter drive separate from the larger seiner's budget. On loss of power, remove motor demand, retain brake and load, and require a new input after restoration. Never let a power grant alone wind the drum.
- **Network and presentation.** Coordinate any protocol change with the integrated project. Send a separate bounded gear image and reliable phase or ownership transitions. Rebuild a returning guest from a baseline before applying newer ticks. Preserve the existing HUD, physical gauges, voice routing and recovery. Do not append the whole net to WorldRpc.

## Return to Nate

- Ten calm and ten moderate passes per rig, with at least 8/10 clean pickups per condition. Log port-side reach ≤3.5 m, relative speed ≤1.2 m/s for at least 1 s and absence of hull, fender, web or prop contact. Include a missed pass.
- Locked, drive and relief traces for a 0.22 m rise. Target at least 25% lower peak with metered relief. Check slack, energy decay, heel, yaw and zero residual force one tick after cut.
- Twenty actual rescue and reboard runs at each of two and six players, guest and host alternating, at measured 100 ms RTT and 2% loss each way. First active reel under 20 s. Require zero trapped players, permanent drift or stale restarts. Reproduce stale aim before changing the throw action.
- Film one no-mic two-person set and a six-person rescue with a blocked hopper. Include station loss, repeated transfer, reconnect, tow and skip. Check one catch debit and zero duplicate credits. Report Unity version, build SHA and outstanding checks. Existing [.NET results](NetFishing/First-Trial.md) do not constitute live multiplayer acceptance.
