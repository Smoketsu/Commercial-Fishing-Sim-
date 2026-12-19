# Fishing evidence · 0.9.2

[Unity handoff](Unity.md) · [Before](Before.csv) · [After](After.csv) · [Quota sensitivity](QuotaSensitivity.csv)

The previous fixed four-second pattern let a blind pulse release enough stress between turns. The new swimmer changes run onset, duration, strength and turns by hook, bait and bout. The marker leads a turn and the rod warns 0.4 seconds before a run. Crosswise winding loses retrieve speed. A loaded upward stroke pulls against the fish, up to 1.45 m across 16° and at most 0.087 m per host tick. Lowering without winding pays the stroke back. Work tires the fish, loose line lets it rest. The escape counter advances above 0.55 m slack, resets below 0.22 m and expires at 125 accumulated ticks. These are first-pass mackerel settings. The solver never counts clicks.

## Matched post-strike comparison

Each row uses 6 rails × 5 ranges (5, 8, 11, 15, 19 m) × IDs 1–22 × both baits. The same patterns recur across ranges and rails. Start at the bait leader depth plus 0.145 m, socket-to-mouth payout, load 0.26, outward yaw, neutral pitch, no talents, hull at 0.8 m. Stop at the rail, loss or 45 seconds at 50 Hz. Timings below cover successful fights only, excluding bite, lift and deposit. A quick success among many breaks does not measure expected time to a catch.

| Flat-water strategy | Before at rail | After at rail | Breaks before / after | Median seconds before / after | Slowest seconds before / after |
|---|---:|---:|---:|---:|---:|
| Hold LMB | 528 | 306 | 792 / 1,014 | 1.98 / 1.82 | 2.58 / 3.68 |
| 0.2 s on / 0.2 off | 1,320 | 228 | 0 / 1,092 | 9.34 / 7.23 | 18.04 / 19.30 |
| 0.3 on / 0.2 off | 1,320 | 192 | 0 / 1,128 | 7.28 / 2.61 | 14.18 / 15.58 |
| 0.5 on / 0.5 off | 1,320 | 306 | 0 / 1,014 | 9.24 / 10.06 | 18.14 / 19.34 |
| 0.3 / 0.3 with jitter | 1,312 | 232 | 8 / 1,088 | 9.29 / 7.58 | 20.20 / 19.74 |
| Surge reference | 1,320 | 1,320 | 0 / 0 | 5.72 / 9.10 | 13.06 / 19.84 |
| Tension only | 1,320 | 1,320 | 0 / 0 | 5.18 / 6.34 | 10.52 / 13.92 |
| Beginner | 1,320 | 1,320 | 0 / 0 | 6.10 / 9.68 | 14.02 / 20.44 |
| Pump, fixed yaw | 1,320 | 1,320 | 0 / 0 | 6.10 / 5.43 | 14.02 / 10.48 |
| Pump, proportional tracking | 1,320 | 1,320 | 0 / 0 | 6.08 / 4.43 | 14.00 / 9.98 |
| HUD arrow and action alone | — | 1,320 | — / 0 | — / 5.05 | — / 10.54 |

Zero escapes and timeouts in every matrix row. A separate regression over-eases to escape and transfers during that window. A second attempt takes up the loose line and deposits once. The jitter seed is rail × 1000 + ID × 20 + bait + zero-based distance index. Each interval starts at 15 ticks plus an independent .NET 8 Random.Next(-4,5), starting on. The recorded baseline was two higher than the handoff's scratch result. The reason is unresolved.

The surge reference eases on a run until slack exceeds 8 cm, then releases both. Other reactive controllers read at 5 Hz. LoadOnly eases above 63% load. Beginner winds except on a run or above 72%. Both pump controls add 40°/s strokes to Beginner. TrackPump additionally uses proportional pull (available in F3). **HudOnly** sees only the displayed direction and action, turning 27.5°/s and moving pitch 31.5°/s. It has no old HUD equivalent. No controller reads a future move or host fatigue. A tension-only strategy remains viable by design. The advantage of pumping is speed.

| Condition | Beginner median | Fixed yaw pump | Tracked pump | HUD only | Blind 0.2/0.2 at rail |
|---|---:|---:|---:|---:|---:|
| Flat | 9.68 | 5.43 | 4.43 | 5.05 | 228 |
| Swell | 9.79 | 5.43 | 4.39 | 5.00 | 255 |
| Toward | 8.82 | 5.56 | 4.49 | 4.80 | 486 |
| Away | 9.71 | 5.26 | 4.44 | 5.18 | 78 |

Each reactive column above reached 1,320 in each condition. Swell combines a 0.35 m sinusoidal surface with 0.21 m heave and 0.14 rad roll. Translation uses 0.6 m/s on flat water. The separate 1.6 s port load test at ±1.5 m/s measured 2.5% following, 21.3% stationary and 49.3% departing.

## First quota risk

Beginner took 3.58 s longer at the median. Following the new prompts took 1.05 s less than the old beginner. To test sensitivity, a scratch copy of Tools/Economy added 3.58 s to the base delivery interval for SlowFishing or subtracted 1.05 s for FastFishing, replacing its 25% multipliers before the usual random timing draw. Ran only those two variants and Reference with unchanged seeds, 1,000 three-day contracts per size per variant. The reference reproduces the existing results.

| Modeled clear rate | 2 crew | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|
| Reference | 73.6% | 73.0% | 75.4% | 76.7% | 79.4% |
| Full beginner delay | 69.8% | 67.1% | 67.8% | 68.0% | 64.5% |
| Full prompt saving | 74.8% | 74.9% | 76.6% | 78.5% | 82.4% |

This deliberately assumes every fight-time change passes through to crew-wide throughput. Parallel work, player skill, failed casts and actual voyage times could change the effect. Watch six-player beginners especially. Leave balance decisions with Nate.

## Verification

- .NET SDK 8.0.408 passed 73 original scenarios before changes and 83 after the HUD alignment revision, including ten new fishing and presentation cases. Existing recovery, six-rail, 144 feeding transfers, 660 managed fights, payroll and company benchmarks passed.
- With 50 ms per leg and 2% independent loss, all 20 contested handoffs at each of two and six crew converged on one deposit despite duplicate requests. Slowest prepared landing was 17.24 s at either size. The old fixed 990 ms check once saw Swing tick 39 on the guest while the host had reached Loose. The bench now waits up to 1.4 s for all replicas, preserving the state and identity assertions.
- Ten more waves at each size drove simultaneous hooks through three-command InputWindow packets and delayed 25 Hz observations. Lost 189/8,916 messages with two and 549/27,090 with six. All 80 reached the rail. Latest observations were 6.34 s and 6.22 s. This model starts after direct strikes and sends the relevant observed rod per client. It measures control timing only.
- Raw .NET layout from CrewPeer field declarations measured 56 bytes per rod, 1,208 per snapshot and 72 per input packet. Actual NGO overhead remains unmeasured. A .NET Standard 2.1 compile covered Core, scenarios, FishView, ShipView and SeaTrial.Fishing using 2021.3.33 engine references and stand-ins for missing application, Input System, network and ocean dependencies. Unity 6 compilation, generated scene, Edit/Play Mode, HDRP, Windows, human comfort and live networking remain open.

## Meter and focus revision

The preview and Unity share FightDial geometry and FightFraming corrections. The dial is 36% larger and moves to the right. The focus lens eases from 78° to 62° at default settings. Its new time constant keeps the initial zoom rate below 50°/s. F1 can disable the feature.

- The portable suite checks focus and release at 30, 60 and 144 Hz, all eight bands, arrow states, and the crank, grip and shaft joints in 21,600 poses. FishRoll covers intermittent surfacing, the fixed hook point, consistent motion between viewers, and lighting reset on deep dives or lift.
- The Tackle clearance check projects both baked glove meshes in 50,400 poses across seven aspect ratios from 4:3 to 21:9 and five vertical fields of view from 55° to 105°. Neither glove bounding box reached the dial square with a 10-unit allowance for the pointer. The smallest remaining separation was 6.9 units at 850 units of HUD height. The check excludes sleeves, other menus and scene occlusion.
- Compared with `96fa7a17`, all 124 fighting samples retained the same mouth coordinates, tension, slack, direction, depth, surge and payout. The same 44 benchmark rows reproduced exactly. Projected mouth positions were 49–70% down the image, with rod tips at 28–53%. The median projected diagonal of the mackerel body and rear mesh bounds grew from 17.5 to 22.1 pixels at 960 × 540. At least one body or rear vertex cleared the flat reference surface in 24 samples, previously 11. These are geometry checks. They do not establish visibility through HDRP water.
- The review renderer approximates water transmission with a 52% transparent shader mix, previously 38%. The Unity change is confined to the fishing camera, HUD and tackle presentation. Underwater scale highlights use a local property block on the owner's fish, with normal depth testing. Confirm brightness and framing in the generated Unity scene.

## Scale regression

At half load on a 1920 × 1080 default-scale deck, reproducing the old transform order displaced the white marker by 271.55 pixels. A unit-scale test concealed the error. The previous video used a separate software calculation that always kept the marker on the band.

The new ScaledDial case covers 101 loads, eight resolutions and four scale policies, including the original and integrated HUDs. An independent scratch run against the integrated DeckDisplay.Scale method also checked a translated parent at the three HUD preferences, with a maximum center error below 0.001 pixel across 2,424 measurements. This measures coordinates before rasterization. The feature suite passed 83 scenarios and a detached copy of integrated main at `788a8156` passed 139 with the patch applied. Unity Edit Mode and a live Game view capture remain to be verified.

## Reproduce

Run from the repository root. The first command runs all checks. The next two isolate the comparison and delayed fights. For the original comparison use commit `70dad706` in a separate checkout with the pulse option. Gameplay is in `f069e3e6`, presentation and scenarios in `103cf51c`, preview tools in `e5b305a4`.

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Checks -- --pulse
dotnet run -c Release --project Tools/Checks -- --link
dotnet run -c Release --project Tools/Tackle -- --clearance
```

For the 8.71 s preview use Blender 4.3, Python 3, Open Sans and FFmpeg with libass. The portable Watch drives the actual gear poses, line and fish at 24 samples/s. The review captions, translucent sea and synthesized audio approximate Unity. Keep the generated 413 MiB raw RGBA sidecar adjacent to the JSON until encoding. The clip ends alongside during the visual lift. The harness then verifies a single swing and deposit off camera.

```sh
dotnet run -c Release --project Tools/Tackle -- ../fight.json hybrid
blender -b -P Tools/Tackle/Preview.py -- ../fight.json ../pump- 864 6
python3 Tools/Tackle/Hybrid.py ../fight.json ../pump- ../Minnow-Fishing-Visibility.mp4
```
