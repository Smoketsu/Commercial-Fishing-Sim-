# Commercial net fishing 1.1 • Unity handoff

**Start with one practice set on the Tin Minnow.** Nate approved the port-quarter mount, manual steering with a persistent brake and emergency stop, and host simulation of the two edges with locally rendered mesh. This branch contains the design, a standalone C# test bench and reference results. The Unity scene is unchanged. Pulling this branch alone will not put a net on the boat.

Base [5d258d7](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/5d258d74d5c6d2f0b117f95258aae890132dd6c3) already includes the Dynamic Fishing Grounds population. Preserve any newer local integration fixes. Use an isolated practice copy. Keep the company, prices, quota, purchases, checkpoint format and production loadout unchanged.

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
