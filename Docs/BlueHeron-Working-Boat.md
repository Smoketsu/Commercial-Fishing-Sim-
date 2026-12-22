# Blue Heron as a working boat

The Blue Heron now sails in the main game. She has her own sea handling, a stern net that catches the same schools as the rods, a packing line, a chute to the hold, racks to latch and a breaker that can trip. The old [Blue Heron practice scene](BlueHeron-1.4.md) is still there and works as before.

**Status:** the rules pass the portable checks and the code compiles the way Unity compiles it. In Unity at `70070c3`, Edit Mode passed 244 of 244, Play Mode passed 26 with 6 skipped, and one scripted two-player trip passed: both windows agreed on 3 crates, she floated at 1.28 m and reached 10.8 knots. Standing still she ran at about 202 to 212 frames per second, against 243 to 250 for Tin Minnow.

Still untested in Unity: playing by keyboard, buying her in a company, the boat change at the dock, the unlatched crate warning, and jams, breaker trips, spills or storms with a crew.

## Try her

1. Run **Minnow → 1  Generate and open Sea Trial** again. An older scene has no Blue Heron in it.
2. Press Play and choose **Practice / Host Blue Heron**. The seed box picks the fish, as in moving grounds practice.
3. A second player chooses **Join Blue Heron**, at UDP port 7777. A Tin Minnow player cannot join by mistake, because the protocol number differs.

In a commercial test build (`MINNOW_COMMERCIAL`) a company can buy her at the shop for $1,800 after two cleared contracts. She replaces Tin Minnow from the next trip. A normal company cannot buy her.

The quickest way in a company is **Host test company** on the start screen, which works in any build. Tick **Heron** in the [test menu](Test-Menu.md) at the pier, then depart. You can do this alone.

## One catch, start to finish

| Step | Where | Key |
| --- | --- | --- |
| Find a school | The panel at the top right shows distance and compass bearing to the nearest one | |
| Stop with the school beside the port rail, under 3 knots | Wheel | E, W and S, A and D |
| Shoot the net, then haul it | Winch controls at the stern | E |
| Sort, cut, and lift an iced crate | Benches to port | E |
| Send the crate down | Chute to starboard | E |
| Go below | Ladder amidships, or the one in the wheelhouse | E |
| Take the crate and stack it in an open rack | Hold | E, and R opens or latches a rack |
| Latch the rack. Only latched crates are sold | Hold | R |

**G** puts a crate down. **Q** while walking pushes loose crates.

Three jobs make a crew: one steers and works the net, one packs, one stows and looks after the power. Two people can do it all by moving around.

What can go wrong:

- Haul above 4.5 knots and the ring sweeps open. The fish go back to the school.
- Roll 9 degrees with a rack open and its crates fall out and slide.
- Roll 10 degrees while a crate is in the chute and it jams. Lock the feed on deck, then set the brake and hold E at the handwheel below.
- Run the net, the bilge pump and the chute together for a second and the breaker trips. Any two are fine. An overheated engine trips it too. Reset it at the board in the engine room.

## Provisional choices

These are the easiest versions to change later. None of them is approved yet.

| Choice | Now |
| --- | --- |
| Fishing gear | Stern net only. The six rod holders are not used on this boat |
| Hold | 12 crates of 4 fish, the size the ledger already had for her |
| Buying her | She becomes the only boat the company sails. Tin Minnow's net and longline kit do not fit her |
| What she may sell | Net fish, without buying the separate Net |
| Speed | About 10 knots, and about 4 with the net out |
| Inside ladders | They move you at once, behind a short blink. There is no climbing animation |
| Being towed home | The rescue scene is still framed for Tin Minnow |

Prices, quotas, unlock order and the save format are unchanged.

## Names and values

The boat, in [HeronHull.cs](../Assets/Minnow/Core/HeronHull.cs). Positions are deck metres from the middle of the boat: +X starboard, +Y up, +Z forward.

| Name | Value | Meaning |
| --- | --- | --- |
| `Mid` | 9 | Distance from the transom to the middle. The model measures from the transom, so model Z = deck Z + `Mid` |
| `Width`, `Length` | 6.7, 18 | Inside width between bulwarks, and length at the waterline |
| `Bulwark` | .94 | Height of the side to jump over |
| `Low` | −2.33 | Height of the hold floor |
| `DryKg` | 141506 | Empty weight |
| `Float`, `Draft` | 1.3, 1.2 | Main deck above flat water, and depth of the buoyancy points at rest |
| `Damping` | 3.2 | How quickly heave, roll and pitch die out, per second |
| `Thrust` | 86000 | Full ahead, newtons |
| `DragScale` | .5 | Water drag per kilogram compared with Tin Minnow |
| `RudderForce`, `SternArm` | 20000, 8 | Rudder newtons per m/s of flow, and its distance aft of the middle |
| `YawDamping` | 16 | Resistance to turning, per kilogram |
| `NetDrag` | .13 | Extra drag with the net out, per kilogram |
| `Inertia` | 29.3, 32.5, 5.3 | Resistance to pitch, yaw and roll, per kilogram |

The working deck, in [HeronShip.cs](../Assets/Minnow/Core/HeronShip.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `MaxBoxes`, `PerBox`, `FishGrams` | 12, 4, 600 | Crates aboard, fish per crate, grams per fish |
| `RingRadius`, `RingDepth` | 6, 4 | Size of the net ring, metres |
| `RingCentre` | 10 m to port, 7 m aft | Middle of the ring beside the boat |
| `SounderRange` | 150 | How far away a school is shown, metres |
| `SpillKnots` | 4.5 | Hauling faster than this loses the catch |
| `powerLimit` | 6 | What the generator carries. Net 3, pump 2, chute 2 |
| `overloadTicks` | 50 | Ticks above the limit before the breaker trips. 50 ticks is one second |
| `FishLot` | | The fish in one crate: `Id`, `School`, `Fish` (one bit each), `Kind`, `Air` (tick caught), `Ice` (tick iced, −1 before) |
| `InRing`, `Aboard`, `Booked` | | Fish in the ring, crates aboard, and crates latched and counted |
| `Tripped`, `Escaped` | | The breaker opened by itself, and the last haul lost its fish |

Code and network:

| Name | Where | Meaning |
| --- | --- | --- |
| `Deck.Boat`, `Deck.Big` | Core/Deck.cs | The boat being sailed, and true for the Blue Heron and the Northbound. Walking, stations and collision all read this |
| `HeronWatch.Fitted` | Core/HeronWatch.cs | True when the machines run in the main game, which then owns the crew, helm and hull |
| `HeronWatch.Haul`, `Strapped` | Core/HeronWatch.cs | Crates the next haul brings, and crates per rack already sold to the books |
| `RailKit.Drum` | Core/LineRig.cs | The Heron's own net. It switches off every rod holder |
| `HeronPracticeProtocol` = 26 | SeaTrial.cs | Network version of the new practice |
| `HeronWire.Layout` = 142 | Core/HeronWire.cs | Version of the machinery packet, and the old practice scene's protocol. Rebuild that scene for all players |
| `ShipPacket` | Core/HeronShip.cs | About 450 bytes of deck state. Sent reliably on every change and otherwise 12 times a second |
| `practiceBoat`, `shipSeen` | SeaTrial.Heron.cs | The boat hosted for practice, and what this screen knows about the deck |
| `Permits` | Core/Commercial.cs | Which gear may sell a species. Owning the Heron now counts as a net |

## Checks

```powershell
dotnet run -c Release --project Tools/Checks -- only Heron
```

`only` runs the checks whose names start with that text. The seven Heron checks cover every walkway and station, going overboard and climbing back, a full hold, all the failures above, floating and turning in a storm swell, a scripted two-player catch, and buying her and selling twelve fish for $300 with a reload.

For Unity, build the Windows development player and run:

```powershell
python Tools/HeronTrip/pair.py --exe Build/SeaTrial/Minnow.exe
```

In Play Mode, `TestMenuSmoke.HeronSailsAndSellsInTestCompany` checks that she changes at the dock, floats and sells a crate in a test company.

Two windows open for the script. The host drives for 45 seconds and then works the hold while the guest works the net and benches. It compares both windows, checks float height, speed and heel, and saves pictures and frame rate in `Build/HeronTrip`. `--port` is the UDP port, 17925 by default, and `--output` is the folder. The script places the boat on the school and presses no keys, so the keyboard prompts still need a person.
