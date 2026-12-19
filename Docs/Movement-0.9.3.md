# 0.9.3 · Movement and physical presence

Unity integration candidate on `feature/0.9.3-movement`. The base is integrated main `7ad96af66b6cd133ce7b7f4d87fa047f600df93b`. The branch stands alone. Protocol 15 and CFY4 remain unchanged.

**Playtest question** — Can you stop naturally beside a casting rail, feel the deck through your boots and climb back aboard visibly soaked while keeping a comfortable horizon?

## Boarding and water entry

Main at `00d8594` already includes movement through `34146b1`. Apply only the subsequent movement changes to that integration. Use the same build on host and guests. The protocol is unchanged but the predicted climb duration has changed.

Both independent and ring-assisted climbs now take **88 ticks at 50 Hz (1.76 s)**, up from 63 ticks (1.26 s). Swim speed, ladder access, towing and input are unchanged. Each glove takes the load before the body rises. The two lifts include a brief downward shift of up to 24 mm at full motion, followed by a press over the sill. The contact sounds use the same timing as the hands. Check the lower motion setting independently. Gloves remain cosmetic and yield to equipped items.

Watch the initial splash side-on. On confirmed entry the effect accounts for up to 85 ms of travel since first contact. Water rises in 42 uneven sheets, breaks into up to 378 small drops and spreads into 84 foam segments. Compare a small fall with a fast throw. Check for late bursts, spray through the deck and repeated splashes after a network correction. The original lens drops remain.

1. Swim away from the stern, ease off, sprint back and hold forward against the ladder. Watch a fingertip enter, the palm turn back against the water, then the elbow lead the return. Spray should break on the catching side. Check the moving entry foam and the original edge drops independently at zero and default screen water. Confirm zero procedural motion leaves a stable horizon and no moving wash.
2. Watch from both the swimmer and a second client. Grab low left, then right. Feet and eye rise in two pulls. The higher hand takes the load as the other opens, reaches and closes. Both palms turn onto the horizontal rails for the last push. Listen for four staggered wet grip sounds. Check the last pair of contacts while looking down and turn sideways during the climb to check the grip stays on the rail. From the deck, look for bent elbows, the torso tipping forward over the rail and alternating boot soles planted on the 306 mm rung spacing. Check the change back to the ordinary crew rig on landing and on an interrupted climb.
3. Check both sides at maximum Use distance and while towed. The hands ease in if initially out of reach. Repeat at 55°, 78° and 105° FOV, normal and reduced motion, and in swell. The rail targets expect 43 mm radius pipes at x ±0.41 m, z −5.72 m, returning at y 0.81 m. Check the upper rubber sleeves on the refitted Tin Minnow and recheck after any geometry change.
4. Profile startup and six simultaneous entries. Sixteen 320 × 160 RGBA wash frames are baked at setup, about 3.13 MiB before texture overhead, and released on teardown. The shared dynamic spray mesh now allows 56,808 vertices, within 16-bit indexing. Check restart, allocations, HDRP water occlusion and frame time on target hardware.

BoardingPace checks all 88 ticks, grip timing, boot plants and the final step. EntryCrown checks impact scaling, spray expiry and the six-person mesh budget. Previous tests cover a full stroke loop, 1,000 climb samples at each of three motion levels, and splash direction, geometry and wash variation. The centred approach retains at least one planted grip from 10.6% through 84.9% of the climb. These checks evaluate hand targets and geometry. Unity must still verify the visible glove contact and camera comfort. The 14.46-second Minnow-Boarding-Trial.mp4 opens with a real-time exterior view. At 8 s it repeats entry from the opposite side at half speed. At 10.8 s it switches to the real-time first-person approach and climb. These are scripted review angles. No gameplay camera was added.

## Earlier movement integration

The earlier refinements add no packages, controls, equipment or network fields. The empty-hand rig is cosmetic and never grants a handling bonus.

- Walk away from a rod and back. Check alternating foot contact, rapid stops, a short strafe and a turning jump in both views. Compare an empty hand with the fishing rig, a carried tote and a held crewmate. The movement gloves must yield immediately to occupied hands. The procedural arm geometry is built once, then only the vertex positions and normals change.
- Watch a swimmer from the deck while they alternate reach and pull. Check that the surface contact is beside the reaching hand. Try entry at speed, a stationary tow release and turning away from the hull. The new spray has a short ballistic phase followed by a broken foam edge. At zero screen water there should be no lens marks or immersion wash. Zero procedural movement disables the dip, moving waterline and droplet travel.
- Hold forward against the bottom rung for two seconds before pressing E. At the centre the eye eases to 0.69 m aft of the ladder and the stroke shortens. The waterline stays at the same height and the interaction origin is unchanged. Verify both free swim and a ring tow. Board from either side, while looking aside and while looking straight at the rails. The visual path keeps the eye outside the transom through the pull and rejoins the original landing point. Watch for stretchy sleeves, camera clipping and hand overlap at 55, 78 and 105 FOV. Look back at the heel and tread marks and check that they dry while turning.
- In the Profiler check a dry walk, six wet crew and session restart. The rig uses one local mesh with five material groups. Two pooled effect meshes cover spray, foam, 36 runoff drops and 72 boot marks. Audio uses two baked takes per cue. The Play Mode smoke test checks rig creation, visibility, fishing-hand exclusion in Swim and reuse after restart.

## Results for this revision

The standalone branch passed **87/87** portable cases (previously 85). A temporary combined tree with main `00d8594` passed **131/131** (previously 129) and all benches. The movement runtime partials and Core compiled against .NET Standard 2.1 and Unity 2021.3.33 references with stand-ins for surrounding APIs, with zero errors or warnings. This does not verify Unity 6.

The combined harness simulated 100 ms RTT with 2% independent loss for crews of 2, 4 and 6. These are complete scripted cycles, including time outside the climb.

| Route | Cycles passed | Previous worst | New worst |
| --- | ---: | ---: | ---: |
| Direct ladder in swell | 60 | 2.38 s | 3.10 s |
| Ring on flat water | 60 | 7.44 s | 7.96 s |
| Ring in swell | 60 | 7.40 s | 7.80 s |

## Integrate and run

1. Preserve local Unity fixes and back up saves. Use a separate Unity 6000.0 LTS HDRP project and the [import instructions](../README.md#first-launch-on-windows). Update Assets/Minnow including metadata. Run **Minnow → 1 Generate and open Sea Trial**. The SeaTrial partials bind the generated Boot, Bib, shoulder transforms and shared crest paint automatically. No new packages, serialized fields or manual scene wiring.
2. In Test Runner run Edit Mode (87 portable cases on this branch) and Play Mode (five smoke tests). SpawnFloatRecoverAndRestart now checks entry count, duplicate snapshot rejection, respawn cleanup and session restart. Save both XML files and Editor.log with the revision and Unity patch.
3. Host practice. Start with normal FOV and sensitivity. Walk and stop at rails 2 and 5, move along the rail, then press into it. Sprint, duck, brace, carry a tote, jump on a turn and enter and exit the helm including C. Repeat in the cabin. Confirm no stride while blocked, braced, at the wheel, held or down. Try 1/2/3 for calm, swell and rough water.
4. Compare F1 defaults against hull tilt 0 and procedural movement 0. Repeat with screen water 0, then low cabin motion. Close F1 to save and verify preferences after restart. At each setting repeat E interactions, a middle-mouse station ping, cast, strike and reel. Check that a fixed target stays selected and that gear and the crosshair remain usable. Try 0.18 tilt separately.
5. Walk out through the middle of the stern opening, turn, swim to the orange handles, press E and look back after crossing the deck. Compare with F6 and a crew throw. Listen from both sides of the hull. Check spray, a single entry sound, resurfacing breath, alternate strokes, four ladder contacts, final plant, dripping and fading prints. Check ring visibility, warnings, voice and bite cues. Drop a tow with G, respawn with F7, reset with F8 and try a ghost, F2 recovery, disconnect, rejoin and restart.
6. Build **Minnow → 2** once and share the same Windows development build on every PC. Run direct LAN first, then the [lag proxy](Testing.md#100-ms-and-2-link) at approximately 100 ms measured RTT and 2% loss per leg. For 2, 4 and 6 crew rotate swimmers for 20 pickup, fall, attachment, haul and return cycles per size. Repeat independent climbs and test a four-second input outage. Preserve failed attempts in [TrialLog.csv](TrialLog.csv).

Record both views and Player.log, F3 corrections, entry counts and spray/print counts, native query failures, CPU/GPU frame times, voices, allocations and peak effects with six wet crew. The entry counter counts observed incidents for all crew in the current session. It clears on recovery or session teardown. Effects count rendered mesh elements. Verify zero after drying, no stranded or duplicated rescue, and no sustained memory increase. Visual water projections do not increment the gameplay query counters.

## Controls and implementation

WASD, Shift, Ctrl, Space, Q, E and the rescue rules are unchanged. F1 retains saved hull tilt (default 0.12), FOV and mouse sensitivity. The new independent sliders are procedural movement (0.65), water on screen (0.75) and movement sounds (1). Low motion inside the wheelhouse scales tilt and procedural offsets to 22% there. Set motion and tilt to zero for an unanimated level view. The standing eye still follows its physical point on the hull.

- Motor records the supported deck delta divided by 0.02 after collision. Takeoff still adds point velocity once. Grips clear velocity, carries retain their own branch, the tote computes its own displacement, and knockdowns and boarding clear momentum. No training, reward, exposure, gear or collision rules changed.
- Presence consumes accepted, monotonic host samples only. Deck travel drives gait. Short visual phase interpolation never contributes work. Camera offsets are translations after the aim pose. Pings use its unshifted origin and forward direction. Fishing commands keep raw yaw and pitch. Exterior and recovery cameras bypass these effects.
- Entry comes from the first observed Swim or Towed transition. Visual height changes only adjust its appearance and strength. The last airborne sample and the local change in projected water height approximate entry speed. A missing Air sample uses a fallback. Late joins, changed occupants, epoch changes and gaps over 25 ticks rebase without replay. A completely unobserved incident cannot be reconstructed. Guest contacts can trail local prediction by transport delay.
- Per crew slot there are three audio sources, two disturbance slots and twelve hull-local print slots. Two dynamic meshes reuse existing HDRP paint. Footprints thin out over 4.2 seconds, shedding ends after seven seconds, and the local overlay has at most 48 small peripheral droplets. Only movement sources are low-pass filtered. All wetness is cosmetic.

## What ran outside Unity

Run `dotnet run -c Release --project Tools/Checks` at the repository root with .NET 8. Baseline 73/73 passed. The new walking test failed before the fix. The initial pass reached 78/78. The earlier refinement reached 82/82. The swimming and climbing revision passed 85/85 with all existing benches. A .NET Standard 2.1 compatibility build of runtime and tests passed with older Unity references, temporary Rigidbody property substitutions and stand-ins for missing packages and test APIs. Raw structs measured 1,208 bytes for Snapshot and 72 for InputPacket.

| Measurement | 0.9.1 | 0.9.3 |
| --- | ---: | ---: |
| Alternating walk, 1,500 steps at 50 Hz | 100.501 m, 0 duty ticks | 100.501 m, 1,500 duty ticks |
| Walk / sprint / crouch | 3.35 / 5.60 / 1.95 m/s | Same |
| Full start / full reversal | 20 / 20 ms | 20 / 20 ms |
| Coast after release | 0 m | 0 m |
| Six idle crew on moving hull for 10 minutes | 0 m local drift | 0 m local drift |
| Ten-minute synthetic link, peak / final | 0.107 / 0.0000 m | 0.107 / 0.0000 m |

The scaled-input ramp experiment took 60 ms to reach walking speed, 100 ms to reverse and added 0.0268 m of coast. Keep the immediate motor. On a scripted 12° roll the eye reached 0°, 1.44° and 2.16° at influence 0, 0.12 and 0.18. Keep the existing default pending human comparison.

Fresh duties on the moving, pitching hull measured 7.370 m and 110/110 ticks straight, 1.421 m and 30/30 along a rail, and zero travel and credit for each 1,500-tick idle, braced and fully obstructed case. Carrier and passenger earned 80 and 0 ticks respectively. A single accepted step followed by idle earned 150 ticks including that step. Walking 1.340 m in the berth earned zero.

| Crew | Linked rescues | Dropped / sent | Observer entry and return pairs | Duplicates / stranded |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 20 | 194 / 9,729 | 40 | 0 / 0 |
| 4 | 20 | 560 / 28,867 | 80 | 0 / 0 |
| 6 | 20 | 999 / 48,072 | 120 | 0 / 0 |

The moving rescue harness uses prepared starting positions, a scripted hull, flat sea, host-forced falls and simulated 50 ms legs with 2% independent loss. Worst cycle was 7.96 s. Separately, 20 direct climbs passed and 1,620 throws produced 1,136 deck recoveries and 484 swims with zero unresolved. Tests also exercise turning launch and landing, doorway, roof clearance, load, rail, helm, tow release, missed states, ghost, reconnect, duplicate samples and four-second input recovery. The correction comparison uses the same seed-528 sideways path on a stationary hull for both revisions.

**Open verification** — Unity 6 import and code generation, real HDRP water, audio balance, live NGO, performance and player comfort all require the checks above. The offline preview uses exported Loft geometry, Watch motor samples, oilskin vertices, boot targets, splash geometry and timed sounds. The crew body is reconstructed for the preview. Water shading, lighting, compositing, ambience and stereo mix are offline approximations.

## Merge notes

The likely overlaps are Runtime/SeaTrial.cs (Awake, teardown, Accept and LateUpdate), SeaTrial.Controls.cs (F1, F3 and camera), SeaTrial.Orders.cs (ping origin), Tests/Scenarios.cs, PlayTests/SeaTrialSmoke.cs and Tools/Checks/Program.cs. Preserve sibling registrations. Keep the order BodyFrame → CameraPose → EyeMotion → view.Show → ShowPresence → fishing visuals → EmptyHands. Keep the last call after any other held-item rig and extend its occupied-hand checks for future props. Keep ObservePresence out of Predict and replay. No edits to fishing, hull generation, crew wire format, ocean, global mix or saves.

### Fishing integration check

Main advanced to `0614d00afda7d42d0f786c1c4c79c3014fd10f4c` during development. MovementBench runs after ProbeBench to keep the fishing-only command switches intact. Applying this branch's diff to a temporary export of that main revision passed **83/83** portable cases, all benches and the same compatibility compile. This branch still uses the original base. Include the [fishing handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/0614d00afda7d42d0f786c1c4c79c3014fd10f4c/Docs/Fishing/Unity.md) when testing both together. Check F3 panel spacing, bite audibility while walking, grip alignment through a footfall and the same pump direction at zero and default camera motion.
