# Tin Minnow 1.1 • first commercial net trial

19 December 2026 | Approved design decisions and standalone C# evidence

Use the port-quarter mount. Disable rod stations 2 and 3 only while the kit is fitted. Keep six flush lockers and the center rescue route. The skipper steers manually. Give the crew a persistent drum brake and a shared emergency stop. Simulate paired float and weighted edges on the host and draw detailed netting locally.

Nate approved those three directions. The $600 post-quota kit remains a proposal. Pricing, save changes, gear-loss penalties and production integration are outside this experiment.

## What changes after the first test

**Aim ahead of the school.** The mate should mark where fish are likely to be when the skipper is back at the buoy. Show both the old fix and a widening prediction. Leave the wheel with the skipper. Marine conditions, missing observations and a turning school may make a short set or another search pass preferable.

**Watch the return lead.** Show a sighting stripe on the pickup arm and a floating pennant on the actual marker. As the gap narrows, the deckhand calls when to straighten and when to slow. Use a visible moving bearing and line angle. A memorized turn timer fails when the buoy drifts.

**Make the throw carry its aim.** The bench reproduced a missed rescue when the throw used stale orientation. The controlled rerun waited for confirmed aim. For live play, send the sampled aim and input sequence with the throw action. Check actor, ring lease, epoch, sequence and finite angle bounds, then use the current host release point. Compare this against the existing action under packet reordering. Avoid imposing an extra round trip on the rescuer.

## Results

Built with .NET SDK 8.0.408 against unmodified source files from [Dynamic Fishing Grounds 54c4e89](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/54c4e890eea2a73d49a72b945103eb97ccbbd265). [Main 60e148b](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/60e148b7c954c41febe9a9907e020894d0845111) was inspected separately. The grounds branch targets protocol 17. The bench does not change the protocol or create a scene.

### Intercept and population

The test covers 16 schools on each of seeds 27, 44, 83 and 88, with the vessel quiet at the berth. The two diagnostic center fixes are nine seconds apart. At 47.4 s after the second fix, a fully sunk 17 m radius footprint yielded the following geometric overlaps.

| Center used for the footprint | Schools with at least one reachable sample | Total reachable samples |
|---|---:|---:|
| Last fix | 18 / 64 | 66 |
| Linear projection from two fixes | 37 / 64 | 204 |
| Perfect current position, diagnostic only | 48 / 64 | 269 |

Three cases hit by the last fix missed after projection. Exact input positions omit sonar error, and the test does not require an actual scan, navigable approach, or the navigator’s movement gate. Counts indicate depth and footprint overlap, never paid catch. The simulator must use observed fixes for players. The diagnostic uses true positions only in the test runner.

The original independent net allowance on page 12 is superseded by the [0.9.10 shared stock contract](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/54c4e890eea2a73d49a72b945103eb97ccbbd265/Docs/DynamicGrounds-0.9.10.md). Use Watch.Grounds.Query at the host tick. Index by stable school and sample, never a visual slot. On capture use one positive operation below 2^48 per reservation, scoped to the day and epoch. Call Reserve with the eligible mask and remaining pocket capacity, then Close once. Release uncaptured reservations on abandonment. A post-commit cut loses wet catch without returning sold or captured fish to stock.

The branch’s real ledger accepted eight net fish when two of ten were held by rods. Replayed claims and closes added zero. After one rod deposit and one release, nine fish were captured and one remained. Deep-only, alarm dive, mixed-layer, stale tick, 12-fish cap and cancellation checks passed.

A stationary closing pocket centered at the initial fix saw zero eligible samples at 70 s across the 64 cases. A last-frame overlap check would let free-swimming samples pass through the web. During the next trial retain a host-local constrained position per candidate. Sweep against moving panels each tick. Slide a fish along a closed panel, release it through a genuine opening and reconcile against the ledger before commitment. This is the main unresolved catch-model risk.

### Marker return

The C# planar model uses Hydro.Drag and the design’s rudder, drive and damping coefficients. It scores a port approach within 3.5 m at ≤1.2 m/s relative speed for at least one second, with ≥0.35 m clearance from a rectangular buoy exclusion envelope and sufficient web including 4% folds. Both calm runs passed with minimum slow-speed gaps of 1.98 and 2.00 m and 2.2 s of usable time. Both constant-turn controls crossed the marker envelope.

| Relative buoy drift | Rig | Fixed inputs | Change turn exit only | Change exit and slowdown |
|---|---|---:|---:|---:|
| 0.04 m/s | Tight | 7/12 | 12/12 | 12/12 |
| 0.04 m/s | Wide | 4/12 | 10/12 | 12/12 |
| 0.08 m/s | Tight | 1/12 | 7/12 | 10/12 |
| 0.08 m/s | Wide | 0/12 | 6/12 | 7/12 |

Each row covers 12 drift directions spaced 30° apart. The adjusted columns count directions with at least one successful timing choice in a ±2 s search, using 0.2 s turn and 0.4 s slowdown increments. These are best cases found offline. No human or automatic pilot performed the search. The model imposes a marker drift and omits net reaction, wave and propeller interaction, full swept hull checks, shoreline and fender collisions. Treat the five unrecovered high-drift combinations as reasons to allow a go-around or empty haul.

### Load and rescue

A prescribed roller rose 0.22 m at up to 0.9 m/s against a fixed wet-end point. At 100 Hz the compliant span began at 676 N. Continuing to wind reached 2.17 kN. A locked brake reached 1.71 kN. Feeding out at a commanded 0.4 m/s peaked at 1.00 kN, a 41.4% reduction from locked. The trial uses a speed-limited actuator without the proposed relief clutch. It checks the force direction, slack and cut, and records calculated yaw torque. The test does not integrate Rigidbody motion, motor power, relief travel or panel drag.

The host runner uses the branch’s Watch, Motor, Danger and ring logic. A scripted fall starts aft using the practice overboard action. The survivor walks from the wheel or drum to the ring, throws, attaches, reels and waits for the actual climb to finish. The brake fixture zeros the retained lever, rejects stale haul demands and stays latched. The imposed hull drifts, rolls and heaves over a flat water query. Extra seats are occupied but passive. No new kit collisions were inserted.

| Test | Two seats | Six seats |
|---|---:|---:|
| Immediate throw, 2% dropped movement input | 19/20 | 20/20 |
| Same seeds, confirmed aim | 20/20 | 20/20 |
| Confirmed aim with synthetic delay and loss | 20/20 | 20/20 |

The delayed fixture queues movement and ring actions for 40 ms and aim confirmation for 60 ms. It models 2% input and acknowledgment loss with coarse retries for reliable actions. The actor route still reads host truth. The emergency stop is immediate. The slowest first reel was 3.78 s and the slowest completed boarding was 5.80 s. These scripted times exclude human response and live transport. The baseline miss is preserved in the logs. This is a reproducible failure in the runner, not a confirmed live NGO defect.

## Reproduction

Run the [standalone bench](../../Tools/NetTrial/Bench.csproj) from the repository root with .NET 8.

```powershell
dotnet run -c Release --project Tools/NetTrial/Bench.csproj
```

The route part (`returns.csv`) no longer matches the recorded run. The rudder now feels the propeller's jet (`Hydro.RudderFlow`), so the same rings need less wheel: 0.846 tight and 0.744 wide, instead of 1 and 0.88. Both calm runs still pass.

The first console line gives the temporary results folder. Compare its six CSV files with [the recorded run](../../Tools/NetTrial/Results/). The baseline miss is intentional. The two confirmed-aim series must complete 20/20 at each crew size. This version reproduced the original six CSV files byte for byte on integrated main at 5d258d74d5c6d2f0b117f95258aae890132dd6c3. The original study used the earlier grounds branch listed above.

The fixture in Trial.cs prescribes convex edge shapes and uses a conservative depth gate. Moving.cs measures overlap with moving samples. The tests do not simulate a full dynamic curtain. See the [Unity handoff](../Commercial-Net-Fishing-1.1.md) for the remaining implementation and validation work.
