# Commercial Fishing Simulator · Tin Minnow

**Tin Minnow longline kit** · [Steps to play, and Unity checks](Docs/Longline/TinMinnow-Kit.md). Select **Practice / Host longline kit** and **Join longline kit** on matching builds (protocol 22).

**1.1 Tin Minnow net practice** · [Deployment controls and Unity test plan](Docs/Commercial-Net-Fishing-1.1.md). Regenerate Sea Trial. Select **Practice / Host net rig** and **Join net rig** on matching builds (protocol 21). Face the gold lever at the port stern and press E. This build supports payout and empty recovery.

**0.9.10 Dynamic Fishing Grounds** · [Player controls](Docs/Navigator-Guide.md) · [Unity handoff and trials](Docs/DynamicGrounds-0.9.10.md). Use matching protocol **17** builds. Company trips use moving schools. Practice offers a replay seed or the original fixed arrangement.

**0.9.1 Foundation Stabilization** · [Unity agent checklist, fixes and results](Docs/Stabilization.md). Run the restored payroll test and then a live two-PC company before four and six players.

**0.9 Full Loop** · [Integration guide and playtests](Docs/FullLoop.md) · [Storm recovery](Docs/Recovery.md) · [Payday](Docs/Payday.md). Regenerate Sea Trial and use protocol **17** on this feature branch on all machines. Back up saves first. The first write upgrades legacy CFY2 or CFY3 to CFY4.

**Train and communicate** · At the pier, open the locker and choose a training job. Buy gear after payday. Enable the microphone individually at the pier or via F1. Hold V for radio, tap middle mouse to mark a station or hold it to issue an order.

**Preview a rescue** · In host practice press F2 for sinking and tow, Left Shift + F2 for a crew wipe or Left Ctrl + F2 for a late tow. The host can press Space to skip.

**Try a squall** · Host practice and press F4, or F5 for an immediate two-seam leak. Brace with Q. Open the stern service hatch with E. Start the pump with P, take a patch with T, then hold Q + T at the marked seam. F8 resets the drill.

**Start a company** · Choose a callsign and a host slot. Use **Host company** and have another player **Join crew**. Choose the captain at the pier and sign the target. Check the pier chart, watch for diving birds and hold N at the port chart table. Return inside the four lamps below 2 knots and press **M** to tie up. Hold **H** for 0.85 seconds to sell. Enter every wage including $0, review and sign. Reuse the same slot and callsign to resume.

**Practice · Original fixed schools** starts at the schools with no save. Use this mode for solo tests, reset controls and drills. See [feeding and fishing controls](Docs/FirstFish.md#reading-a-school).

**Quick start** · Walk to a numbered rail and press **R**. Face the gulls and click to cast. Strike on the dip, hold left mouse to reel and ease with right mouse during a surge. Click to swing the fish aboard. Turn inboard and press **R** near the flopping fish to grab it before it reaches the stern. Walk to the port ice chest, open with **E** and press **R** to deposit. Use **R** again to ice, seal, carry and latch at the highlighted pad. **G** parks a rod or drops a loose fish.

**Weathered vessel update** · Regenerate Sea Trial once to create the new geometry and fifteen generated HDRP maps. The [surface and render guide](Docs/TinMinnow.md#weathering-update) covers caching, Blender export and remaining Unity checks.

Foundation 0.1–0.3 is an **importable Unity 6.0 LTS HDRP implementation**. This repository contains the game code, installer, generator and tests. Start with a fresh High Definition 3D project. Opening the repository root directly in Unity will skip the template and package setup.

**Validation status** — The game compiles in Unity 6000.0.58f1, its Edit Mode and Play Mode tests pass and Windows builds have been played, including multiplayer drills. Several two-player exercises are still open. See the [Unity integration status](Docs/Unity-Integration-Status.md) for the latest results and what has not been played.

## First launch on Windows

1. In Unity Hub install Unity 6.0 LTS (6000.0, current patch for that line) with Windows build support. Create a **High Definition 3D** project with HDRP 17.0.x, for example `C:\Unity\FishingTrial`. Let initial package import finish, then close the Editor.
2. Download this repository as a ZIP and extract it, or clone it. In the extracted folder containing this README, open PowerShell and run the following command with your project location.

   ```powershell
   .\Tools\Install.ps1 -Project 'C:\Unity\FishingTrial'
   ```

3. Reopen the new Unity project. Wait for Package Manager and script compilation. If requested, enable the new Input System and restart. Resolve any HDRP Wizard setup warnings for the fresh template.
4. Select **Minnow → 1  Generate and open Sea Trial**. This replaces the generated trial scene, adds it first in Build Settings, enables Water on the project's HDRP quality assets and creates the network player prefab, hull settings, volumes, materials, light, camera and boat. There are no component fields to wire manually.
5. For an unsaved solo run, press **Play → Practice → Original fixed schools**. Walk down the center of the deck into the wheelhouse, face the console and press **E**. Use **W** for throttle and **C** to see the hull. A solo host can drive in this development scene.
6. For a guest, stop Play Mode and use **Minnow → 2  Build Windows test player**. Start the host again. Run `Build/SeaTrial/Minnow.exe` and use **Join crew** with `127.0.0.1` for the same PC, or the host's private IPv4 address for another PC. Share that same build folder with testers. Separately generated prefabs can have different network hashes. Use a trusted LAN, UDP 7777 by default. The direct connection has no invitation check. Keep it off the public internet.

The script backs up the manifest and player settings in the destination, updates dependencies, enables Both if legacy-only input was selected, and copies the source. It refuses to replace an existing source folder. Keep source edits under version control. Rebuilding the trial overwrites generated scene edits. Adjust the hull settings asset or the generator for durable changes.

### Manual install if PowerShell is unavailable

Use the same fresh template. Install the four package IDs and versions from [dependencies.json](Tools/dependencies.json) through Package Manager. Leave the template's HDRP and core rendering packages paired. Set **Project Settings → Player → Active Input Handling** to **Both** or **Input System Package (New)**. Restart, copy the entire `Assets/Minnow` folder and its contents into the project's Assets folder, and continue at step 4. For an update, close Unity and replace only the previously imported source directory after saving local changes. Preserve the generated folder and its metadata when the two instances need matching prefab IDs.

## Controls

The weather, forced overboard, respawn, practice mate and reset shortcuts are practice-only. The company clock keeps running inside the F1 menu.

| Input | Result |
| --- | --- |
| N held | Scan at the chart or monitor the helm or open service hatch |
| B held | Clear a fouled intake at the open hatch, or hook the practice buoy from the rail |
| Middle mouse | Tap to ping or hold and drag for orders |
| V held | Use crew radio with the mic enabled |
| F2, Left Shift + F2, Left Ctrl + F2 in host practice | Preview sinking, crew wipe or deadline tow |
| Space during the return | Skip for the crew as host |
| F4, F5 in host practice | Start a squall warning or immediate double leak, enabling exposure |
| P near the open hatch | Start or stop the bilge pump |
| T at the open hatch, then Q + T at the leak | Take a patch and brace for three seconds to seal |
| P at the helm as last survivor | Engage or release heading hold |
| T as a ghost | Signal a nearby open seam or loose tote |
| M inside the lamps after returning | Tie below 2 knots, or cast off again. The clock continues. |
| Hold H while tied | Confirm the sale and end the day. Release early to cancel. |
| WASD, mouse | Walk or swim, look around |
| Left Shift, Left Ctrl, Space | Sprint or swim faster, crouch, jump |
| Hold Q | Brace in place on deck |
| E | Use a nearby station, release helm, take ring, catch floating ring, climb from water |
| W/S, A/D at wheel | Increase or decrease retained throttle through reverse, steer |
| C at wheel | Toggle exterior view. Mouse orbits and changes elevation. Leaving restores first person |
| Left click with ring | Throw along view direction |
| Hold left mouse by stern rack | Reel in an empty or attached line |
| G | Return a held ring or release your tow |
| F1 or Esc | Comfort settings, height trials, test controls, disconnect. Close to save settings |
| F3 | Toggle frame rate, RTT, acknowledgement, correction and physics readouts |
| F6, F7 | Send yourself overboard, respawn aboard |
| 1, 2, 3 on host | Calm, moderate swell, rough storm |
| Hold E, release E or G | Grab a nearby crew member or assist a fall, then set them down |
| Space or E while held | Break free |
| Right click, left click while carrying | Shove with free hands, throw a lifted prank passenger |
| F8, F9 on host | Reset hull and crew, return only the tote |
| F10, F11 while hosting alone | Stage a practice partner, start a stern catch drill |

**First rescue.** Leave throttle at zero. Walk aft through the gap between the orange ladder handles, turn around, swim to the ladder and press E. For a team rescue, stand by the orange ring at the starboard stern, take it with E and aim aft. Tilt down for a shorter throw. The swimmer approaches the floating ring and presses E. A deckhand holds left mouse at the rack until the swimmer climbs aboard. F7 recovers a stranded tester. Log each forced reset as a failed trial.

**Vessel fittings.** Press E by the port ice box or the yellow aft service hatch to open or close it. Hold N at the chart left of the wheel to scan. In moving grounds use middle mouse to share a resolved fix.

**Other shared objects.** E by the yellow switch just inside the port side of the cabin toggles the work light. Near the center of the aft deck at the ballast station, E cycles the test load. F1 on the host offers port, unload and starboard buttons, independent weather and wave strength controls, throttle and stopping controls. A slot occupied by a player rejects the load.

## Development

- [0.9 Full Loop and current Unity handoff](Docs/FullLoop.md)
- [0.8.1 Storm recovery and Unity handoff](Docs/Recovery.md)
- [0.8 Danger mechanics and outstanding Unity checks](Docs/Danger.md)
- [Q1 simulation results for two to six players](Docs/Payday-Economy.md)
- [0.7.1 Payday handoff and verified results](Docs/Payday.md)

- [Architecture and technical risks](Docs/Architecture.md)
- [Results, Unity tests and two-PC procedure](Docs/Testing.md)
- [Unity agent handoff and milestone status](Docs/Handoff.md)

Design basis is Commercial Fishing Simulator GDD Revision 3. Reference photos and concept artwork stay outside this source repository. No paid assets or Steam credentials are needed.
