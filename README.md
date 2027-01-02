# Commercial Fishing Simulator · Tin Minnow

A co-op commercial fishing game for one to six players on Windows, made in Unity 6. You crew a small boat, the Tin Minnow, out of Gull Inlet: find the fish, land and ice them, get home through the weather, sell the catch and agree everyone's wages. One player hosts, and the others join with a code over the internet or directly by IP address.

![The trial menu and the opening screen of each trial](Docs/AllTrials/Sheet-AllTrials.jpg)

## What works today

- **The company game** runs on the Tin Minnow. It has saves, crew jobs and training, rod fishing on moving schools, a chart and sonar table, squalls, leaks, rescues, towing, selling and payroll.
- **Nets, longlining, crab pots, fish processing and Bell Bank are separate practice trials.** Nothing carries between them and the company game: no shared save, money, boat or catch. Contracts can also send a company to Bell Bank or Needle Sound in the main game, see [Contracts](Docs/Contracts.md). The exceptions are the [Tin Minnow longline kit](Docs/Longline/TinMinnow-Kit.md), her [net](Docs/TinMinnow-Net.md), the [Blue Heron](Docs/BlueHeron-Working-Boat.md) with her [shrimp net](Docs/Shrimp.md) and [scallop dredge](Docs/Scallops.md), and the [Northbound](Docs/Northbound-Working-Boat.md). A company that has cleared its first contract can buy the first three and sell what it catches. The Northbound comes after its fourth.
- **Testing so far is automated tests and scripted players on one PC.** No session between two separate PCs has a recorded result yet. See [Test status](#test-status).

## Play a ready-made build

1. Download the zip from [Releases](https://github.com/Smoketsu/Commercial-Fishing-Sim-/releases). **All trials** has everything in one menu. **Tin Minnow** has only the company game and its practice modes. These builds can be older than the code here, so check the notes on each one.
2. Back up your company saves if you have any. An older build cannot open a save written by a newer one. Saves are in the `Payday` folder of the game's data folder, under `%USERPROFILE%\AppData\LocalLow`.
3. Extract the whole folder and run `Minnow.exe`.
4. To play together, everyone uses the same build and picks the same trial. The host allows the game through Windows Firewall on private networks. Guests choose **Join a crew** and type the host's local IPv4 address. Builds linked to Unity Cloud can use a [join code](Docs/Online-Play.md) over the internet instead.

A build with a version number on its main menu can [update itself](Docs/Updates.md).

There is no password or invitation check on a direct connection. Use a network you trust and keep the port off the public internet.

From another practice deck, press Left Ctrl + Left Shift + M twice to go back to the main menu. This restarts the program, and a host doing it ends the session for everyone.

## Your first trip

A card on screen tells a new crew what to do next. See [main menu, keys and the first trip](Docs/Main-Menu.md). How on-screen prompts look and are worded: [on-screen prompts](Docs/Prompts.md). The desk, the shop and the F1 menu: [menus](Docs/Menus.md).

**Alone.** Choose **Learn to fish**. You start at the fish and nothing is saved.

1. Walk to a numbered rail and press **E** to take the rod. Face the gulls and click to cast.
2. Click when the float dips. Hold left mouse to reel, and ease with right mouse when the fish surges. Click to swing it aboard.
3. Turn inboard and press **E** near the flopping fish before it slides to the stern.
4. At the port ice chest, press **E** to open the lid and again to put the fish in. Keep using **E** to ice, seal, carry and latch the box at the highlighted pad.

**With a crew, or alone with a hired deckhand.** One player can leave the pier. The game then sends a computer deckhand along, who works the gear while you steer. You pick who comes and pay them a share of the sale. Press **V** to make them work or stand by. See the [deckhand guide](Docs/Deckhand.md).

1. One player chooses **Start a company**, enters a name and a company name, and gives friends the join code. The rest choose **Join a crew**. Later, **Continue** opens the newest company. Always use the same name.
2. At the pier, choose the captain, pick a training job in the locker and turn on your microphone under **Crew voice** if you want voice. The game remembers that choice. The captain signs the sales target.
3. You have 21 minutes at sea each day, and three days to reach the first target. Look for diving gulls, or press **E** at the chart table left of the wheel to scan.
4. Come back inside the four lamps below 2 knots and press **M** to tie up. Hold **H** until the sale confirms.
5. The captain enters every wage, including $0, then reviews and signs. Training and gear are available again before the next day.
6. When a contract is cleared, the captain signs one of three new ones. They differ in fish, days, weather and target, and get harder. The shop opens too, with a net, a longline kit, a [gillnet](Docs/Gillnets.md) and later the Blue Heron. See [how contracts are made](Docs/Contracts.md).

Every region has the sea birds of the real place it stands for: see [birds](Docs/Birds.md).

More detail: [the navigator](Docs/Navigator-Guide.md) · [reading a school and fighting a fish](Docs/FirstFish.md#reading-a-school) · [how payday works](Docs/Payday.md) · [sinking, towing and recovery](Docs/Recovery.md) · [shallow water and running aground](Docs/Shallow-Water.md)

## Test everything quickly

**Practice → More → Start or resume a test company** in the main menu makes a separate company where the host can add money, fit gear, pick the day, weather and time, and sail alone. It never touches a real save. See the [test menu guide](Docs/Test-Menu.md).

Between trips, press **Esc** at the desk to [walk around the harbor](Docs/Harbor-1.7.md) and shop at the quay. A pier at its south end, [Lantern Row](Docs/Lantern-Row.md), has a bar, a casino and Madam Pearl's, where you spend your own wages.

## Practice trials

The first nine are in the main menu: fixed schools are **Learn to fish**, the rest are under **Practice**, and the net rig without fish is under **More**. The others each have their own scene, and a build with every trial lists them under **Practice → More**. The menu command creates that scene in Unity. Every trial except Bell Bank can be hosted on a local network at the UDP port shown. Guests open the same practice page and choose **Join a friend's practice**.

| Trial | What you practice | Players | UDP port | Unity menu command, under **Minnow** |
| --- | --- | --- | --- | --- |
| Moving grounds seed | Finding moving schools. The same seed number replays the same fish. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| Original fixed schools | Fishing, driving, rescues, squalls and leaks, with reset keys. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Net rig](Docs/Commercial-Net-Fishing-1.1.md) | Paying out and recovering an empty net. For fish, use net fishing below. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Net fishing](Docs/TinMinnow-Net.md) | Ringing a school, scooping it aboard and icing it. Needs two. Scripted Unity tests pass. Not yet tried by hand or on two separate PCs. | 2–6 | 7777 | 1  Generate and open Sea Trial |
| [Tin Minnow longline kit](Docs/Longline/TinMinnow-Kit.md) | Baiting, setting and hauling eight hooks, and icing cod and halibut. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Gillnet](Docs/Gillnets.md) | Setting a net on the bottom, leaving it, hauling it and picking out cod and pollock. Not yet run in Unity. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Blue Heron at sea](Docs/BlueHeron-Working-Boat.md) | Driving the bigger boat, netting or trawling real schools, pushing the catch into the hatch, [pole fishing for skipjack](Docs/Poles.md) in a bay that is not open yet, packing, stowing and keeping the power on. Scripted players only so far. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Ice Strait](Docs/Ice-Strait.md) | Sailing in freezing spray on any boat, breaking the ice off and pushing it over the side. Also a contract region. | 1–6 | 7777 | 1  Generate and open Sea Trial |
| [Northbound at sea](Docs/Northbound-Working-Boat.md) | Steering the 34 m ship, setting and lifting crab pots, and keeping crab alive in four wells. Not yet played by people. | 1–6 | 7777 | Minnow → Northbound → Generate and open walkable ship, once, then 1  Generate and open Sea Trial |
| [Bell Bank](Docs/BellBank/Bell-Bank-Unity.md) | Night and fog passages. | 1 | none | Practice → Build Bell Bank from Sea Trial |
| [Blue Heron](Docs/BlueHeron-1.4.md) | Working trips on an 18.5 m second boat. | 1–6 | 7784 | Blue Heron → Generate and open B3 |
| [Processing](Docs/Processing-1.2.md) | Hand and powered fish processing, on a Minnow deck and a Heron deck. | 1–6 | 7791 Minnow, 7792 Heron | Processing 1.2 → Generate both practice decks |
| [Needle Sound longline](Docs/Longline/Longline-1.6.md) | Baiting, setting, hauling and recovering a longline. Most drills suit two. | 1–6 | 7786 | Longline → Generate Needle Sound practice |
| [Northbound crab pots](Docs/Crab-Pots-2.0.md) | Setting and hauling one pot. Crab fishing with the whole ship is the trial Northbound at sea. | 2 | 7820 | Trials → Northbound 2.0 LAN pair. Needs a deck file made first, see the guide. |
| [Live crab tank](Docs/Live-Catch-2.3.md) | Loading four crab baskets and keeping water moving through power and pipe faults. Automated tests and a scripted host and guest pass. Not yet played by people. | 1–6 | 7823 | Live crab tank → Generate practice deck |
| [Marine species](Docs/Marine/Unity-1.8.md) | Recognizing, watching and catching each species. | 1–6 | 7788 | Marine 1.8 → Generate catch practice |
| [Deck pushers](Docs/Deck-Spill-Unity.md) | Pushing a spilled catch into the hatch. | 1–2 | 7816 | Deck spill → Generate two-player deck |
| [White Shelf icing](Docs/Icing-2.2.md) | Finding, breaking and clearing ice before the boat leans too far. Not yet run in Unity. | 1–6 | 7822 | Icing 2.2 → Generate White Shelf practice |

## Controls

These are the standard keys for the Tin Minnow. Change them under **Settings → Keys**. The other trials show their own keys on screen, and their guides are linked above. The game shows a prompt when you are near something you can use.

### Moving and helm

| Input | Result |
| --- | --- |
| WASD, mouse | Walk or swim, look around |
| Left Shift, Left Ctrl, Space | Sprint or swim faster, crouch, jump |
| Hold Q | Brace in place on deck |
| I | Take a [break](Docs/Breaks.md): beer, cigarette, or dice with the crew mate you face. Also accepts their dice offer |
| E | Use a nearby station, take or leave the wheel, open or close the ice chest and stern hatch, climb from the water. Nearly every prompt is on E. Only where two meet does the second keep [a key of its own](Docs/Prompts.md#one-key-first), and the screen shows which |
| W/S, A/D at the wheel | Change throttle, which stays where you leave it and goes into reverse. Steer |
| Hold Space at the wheel | [Hard stop](Docs/Anchor.md). The boat stops within a few seconds and the engine goes to neutral |
| X at the wheel | Drop the [anchor](Docs/Anchor.md), or raise it. It stops the boat and holds her in place, also with nobody at the wheel |
| Hold H at the wheel | Sound the [horn](Docs/Horn.md). Not while tied, when H sells the catch |
| C at the wheel | Toggle the outside view. The mouse orbits |
| E at the stern above 6 knots | [Water ski](Docs/Water-Skiing.md) behind the boat. A/D carve, Space jumps, left click grabs a leaping fish, C looks from outside, E reels you in. Ctrl swaps the board for the rubber duck, once you have found it |
| B at the open engine | [Tune the engine](Docs/Tune-The-Engine.md). Hit A, S, D and F in time with the notes, for a little more speed |
| B at the water ski | [Trail a lure](Docs/Trail-A-Lure.md). Flick the mouse up to cast, lead the fish with the lure, and yank when the line dips. Ctrl ties on the plastic flamingo, once you have found it, and brings sharks |
| E near something floating | [Sea junk](Docs/Sea-Junk.md). Throw the hook, pull it in at the rail, then pry it open |
| E looking up at the garden gnome | Take it off the roof, once you have found [the gnome](Docs/Sea-Junk.md#the-garden-gnome). Left click throws it at a crewmate, E catches it, G puts it down |
| E looking up at the disco ball | Start or stop [the party](Docs/Sea-Junk.md#the-disco-ball), once you have found the ball. Left click on the beat dances |
| Hold LMB at the Blue Heron's benches | [Sort, gut and ice](Docs/Bench-Games.md) each box. The words on screen say how |
| Hold LMB at the net over the tub on the Blue Heron | [Mend the net](Docs/Net-Mending.md). Draw the needle from knot to knot, and the next haul reaches deeper or wider |
| LMB at the bait bench on the Northbound | [Chop bait](Docs/Bait.md). Then E takes a jar, and E at a pot on the launcher climbs in to hang it |
| E at the red button on the Northbound's bridge | [Do not press it](Docs/Rave.md) |
| E at the wheelhouse ladder | [Bird lookout](Docs/Bird-Lookout.md) on the roof. Right click for binoculars, left click marks diving birds on the chart, E climbs down |
| P at the wheel as last survivor | Hold or release the heading |

E also works the light switch just inside the port side of the cabin, and in practice it changes the test load near the center of the aft deck.

### Fishing

| Input | Result |
| --- | --- |
| E at a rail | Take a rod, or ask for one another player is holding. Press it again to hand yours over when asked. With a crewmate right in front of you it is R, because E grabs them |
| E near a loose fish or the ice chest | Pick up the fish, open the lid, put the fish in, then ice, seal, carry and latch the box. R closes the lid |
| Left click with a rod | Cast, strike, or lift a fish that is alongside |
| Hold left mouse, right mouse | Reel in, ease the line |
| E, X with a rod | Change bait, cut the line |
| G | Park the rod or put down the fish |
| Left click with a fish | Tap for a short pass, or hold and release for a longer throw |
| Hold left mouse with empty hands | Raise your hands to catch a pass |

### Chart, crew and port

| Input | Result |
| --- | --- |
| E or N at the chart table | Open or close the chart and sonar |
| Hold N | Watch the gauges at the wheel or open stern hatch |
| At the wheel | The sonar shows bottom right. Turn it off under F1, **Sonar at the wheel** |
| Middle mouse | Tap to mark a station or share a chart contact. Hold and drag to give an order |
| V, sailing alone | Tell the hired deckhand to work or to stand by. See the [deckhand guide](Docs/Deckhand.md) |
| Hold V | Talk on the crew radio, once your microphone is on. Without V, crew within 18 m hear you, quieter with distance. See [crew voice](Docs/Voice.md) |
| M inside the lamps | Tie up below 2 knots, or cast off again. The clock keeps running |
| Hold H while tied | Sell the catch and end the day. Release early to cancel |

The chart needs moving schools, so it works in a company or **Moving grounds seed** practice. Markers set on the chart show in the world for the whole crew. The [navigator guide](Docs/Navigator-Guide.md) covers the rest.

### Rescue and damage

| Input | Result |
| --- | --- |
| E by the orange ring | Take the ring, or grab a floating one while swimming |
| Left click with the ring | Throw it where you look |
| Hold left mouse by the stern rack | Reel in the ring's line |
| G | Put down what you hold, or let go of your tow |
| Hold E near a crew member | Grab them or stop a fall. Release E or press G to set them down |
| Space or E while held | Break free |
| Right click, left click while carrying | Shove, throw a lifted crew member. The host can turn pranks off |
| E at the open stern hatch, with a bare leak | Start the bilge pump, then take a patch. Without a leak E closes the hatch. P always works the pump and T always takes a patch |
| Left click at the leak, with a patch | Hang its plate |
| Hold left mouse on a bolt, Q when the sea surges | [Tighten the plate over a leak](Docs/Repairs.md) |
| E at the open stern hatch with weed in the intake, then mouse and hold left mouse | [Turn a hook and pull weed off the cooling intake](Docs/Repairs.md) |
| L beside a crewmate | [Rock paper scissors](Docs/Rock-Paper-Scissors.md). They press L to accept, then both press 1, 2 or 3. The winner slaps the loser off their feet. Also on the quay |
| E near the cargo tote | Pick it up, or F where E has another job. Left click throws it |
| O when aground | Call the rescue launch, which [tows the boat to deep water](Docs/Shallow-Water.md) |
| Space during a tow or return | Skip it, host only |

**Try a rescue.** With the boat stopped, walk aft through the gap between the orange ladder handles, swim back to the ladder and press E. For a team rescue, take the orange ring at the starboard stern and throw it toward the swimmer, who presses E to grab it. A deckhand then holds left mouse at the rack until the swimmer climbs aboard.

### Menu and practice keys

F1 and F3 work everywhere. The rest work only in practice, and all but F6, F7 and B are for the host. The company clock keeps running while the F1 menu is open.

| Input | Result |
| --- | --- |
| F1 or Esc | Keys, voice, settings and leaving the game, with the test controls in practice. Closing it saves your settings |
| F3 | Show frame rate, network delay and physics readouts |
| 1, 2, 3 | Calm, moderate swell, storm |
| F2, Left Shift + F2, Left Ctrl + F2 | Preview a sinking, a lost crew or a late tow |
| F4, F5 | Start a squall warning, or two leaks at once |
| F6, F7 | Send yourself overboard, return aboard |
| F8, F9 | Reset the boat and crew, or only the cargo tote |
| F10, F11 | Add a practice partner, start a stern catch drill. Host alone only |
| B at the rail | Hook the practice buoy |
| Insert, End, Home | Start the [power and machinery exercise](Docs/Engineering-1.3.md#play-the-job), jam its cutter, heat the engine |

## First launch on Windows

This sets up the Unity project. To only play, [download a build](#play-a-ready-made-build) instead. Opening this repository directly in Unity does not work, because it holds the game code and generator but not a full Unity project.

1. In Unity Hub install Unity 6.0 LTS (6000.0, current patch for that line) with Windows build support. Create a **High Definition 3D** project with HDRP 17.0.x, for example `C:\Unity\FishingTrial`. Let initial package import finish, then close the Editor.
2. Download this repository as a ZIP and extract it, or clone it. In the extracted folder containing this README, open PowerShell and run the following command with your project location.

   ```powershell
   .\Tools\Install.ps1 -Project 'C:\Unity\FishingTrial'
   ```

3. Reopen the new Unity project. Wait for Package Manager and script compilation. If requested, enable the new Input System and restart. Resolve any HDRP Wizard setup warnings for the fresh template.
4. Select **Minnow → 1  Generate and open Sea Trial**. This replaces the generated trial scene, adds it first in Build Settings, enables Water on the project's HDRP quality assets and creates the network player prefab, hull settings, volumes, materials, light, camera and boat. There are no component fields to wire manually.
5. For an unsaved solo run, press **Play → Practice → Original fixed schools**. Walk down the center of the deck into the wheelhouse, face the console and press **E**. Use **W** for throttle and **C** to see the hull. A solo host can drive in this development scene.
6. For a guest, stop Play Mode and use **Minnow → 2  Build Windows test player**. Start the host again. Run `Build/SeaTrial/Minnow.exe` and use **Join a crew** with `127.0.0.1` for the same PC, or the host's private IPv4 address for another PC. Share that same build folder with testers. Separately generated prefabs can have different network hashes. Use a trusted LAN, UDP 7777 by default. The direct connection has no invitation check. Keep it off the public internet.

The install script backs up the manifest and player settings in the destination, updates dependencies, enables Both if legacy-only input was selected, and copies the source. It refuses to replace an existing source folder. Keep source edits under version control. Rebuilding the trial overwrites generated scene edits. Adjust the hull settings asset or the generator for durable changes.

### Manual install if PowerShell is unavailable

Use the same fresh template. Install the five package IDs and versions from [dependencies.json](Tools/dependencies.json) through Package Manager. Leave the template's HDRP and core rendering packages paired. Set **Project Settings → Player → Active Input Handling** to **Both** or **Input System Package (New)**. Restart, copy the entire `Assets/Minnow` folder and its contents into the project's Assets folder, and continue at step 4. For an update, close Unity and replace only the previously imported source directory after saving local changes. Preserve the generated folder and its metadata when the two instances need matching prefab IDs.

The trials in [Practice trials](#practice-trials) each have their own command in the **Minnow** menu. **Minnow → Build all trials in one player (Windows)** then packs every generated trial into `Build/AllTrials/Minnow.exe` with a menu. Trials you have not generated are left out with a warning. For a build without development mode that must contain every trial, see [Release build](Docs/Release-Build.md).

## Test status

Results as of December 21, 2026:

| Test | What it covers | Result |
| --- | --- | --- |
| Portable checks | Game rules without Unity | Pass on `main` at `1b95237`. They [run on GitHub](https://github.com/Smoketsu/Commercial-Fishing-Sim-/actions/workflows/checks.yml) after every push. |
| Unity tests | Edit Mode and Play Mode in Unity 6000.0.58f1 | Edit Mode 224 of 224. Play Mode 24 passed and 4 optional ones were skipped. This run was `1b95237` plus a net update that is not in `main` yet. |
| Scripted players | Real game windows run by scripts on one PC | Longline and deck pushers with two players, and processing with six, all passed just before those updates were merged. |
| Real players on separate PCs | A full company trip by hand | **No recorded result.** Slow connections and performance with a full crew are also untested. |

[Unity integration status](Docs/Unity-Integration-Status.md) has the history for each feature and the known problems.

## Development

| Folder | Contents |
| --- | --- |
| `Assets/Minnow/Core` | Game rules in plain C#, which run without Unity |
| `Assets/Minnow/Runtime` | Unity scripts for the view, input, sound and networking |
| `Assets/Minnow/Editor` | The commands in the **Minnow** menu, which generate scenes and builds |
| `Assets/Minnow/Longline`, `Assets/Minnow/Marine` | The longline and marine species trials |
| `Assets/Minnow/Tests`, `Assets/Minnow/PlayTests` | Edit Mode and Play Mode tests |
| `Tools` | The installer, portable checks and test launchers |
| `Docs` | Guides, handoffs and test evidence |

Run the portable checks from the repository root with the .NET 8 SDK:

```powershell
dotnet run -c Release --project Tools/Checks
```

These are the names and values you are most likely to meet:

| Name | Where | Meaning |
| --- | --- | --- |
| `Protocol` = 678 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | Network version of the company game and ordinary practice. Host and guests must match. Raise it when the layout of network data changes. Joined playtest builds use 200 and up, with a new block of eleven for each build given to friends. |
| `NetPracticeProtocol` = 680 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for net practice. |
| `LinePracticeProtocol` = 681 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for Tin Minnow longline practice. |
| `NetFishingProtocol` = 683 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for net fishing practice. |
| `MINNOW_COMMERCIAL` | Unity scripting define, off by default | Turns on the [commercial ledger trial](Docs/Operations/README.md). It changes `Protocol` to 679 and uses separate saves. |
| `TestProtocol` = 682 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same as `Protocol`, for test companies. |
| `HeronPracticeProtocol` = 684 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for Blue Heron practice in the main game. |
| `IcePracticeProtocol` = 686 | [SeaTrial.Ice.cs](Assets/Minnow/Runtime/SeaTrial.Ice.cs) | The same, for Ice Strait practice. |
| `NorthboundPracticeProtocol` = 685 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for Northbound practice in the main game. |
| `SquidPracticeProtocol` = 687 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for squid jigging practice. |
| `TunaPracticeProtocol` = 688 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for tuna practice. |
| `GillPracticeProtocol` = 689 | [SeaTrial.cs](Assets/Minnow/Runtime/SeaTrial.cs) | The same, for gillnet practice. |
| `MINNOW_NO_TEST_MENU` | Unity scripting define, off by default | Leaves the [test menu](Docs/Test-Menu.md) out of a build. |
| `-Project` | `Tools/Install.ps1` | Path of the Unity project to install into. |
| `-trial` | All-trials `Minnow.exe` | Opens a trial instead of the main menu, by number or title, such as `-trial 3`. |

Further reading:

- [Architecture and technical risks](Docs/Architecture.md)
- [Playing online with a join code](Docs/Online-Play.md), with the Unity Cloud setup
- [Two-PC test procedure](Docs/Testing.md)
- [Scripted two-player company tests](Docs/CrewTests.md)
- [Full Loop playtest guide](Docs/FullLoop.md) and [0.9.1 fixes](Docs/Stabilization.md)
- [Better gear to buy](Docs/Upgrades.md) for the boat and for yourself
- [Danger mechanics](Docs/Danger.md) and the [two repair games](Docs/Repairs.md)
- [Quota results for two to six players](Docs/Payday-Economy.md)
- [Tin Minnow model and surfaces](Docs/TinMinnow.md)
- [Recorded sound credits](Docs/Recorded-Sound-Credits.md) and [gull audio credits](Docs/Gull-Audio-Credits.md)

The design basis is Commercial Fishing Simulator GDD Revision 3. Reference photos and concept artwork stay outside this repository. No paid assets or Steam credentials are needed.
