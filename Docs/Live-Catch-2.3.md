# Live crab tank practice (2.3)

A separate practice scene. The crew takes baskets of crab from the pot, latches them into a four-place tank and keeps water moving when power or plumbing fails. It uses test values only. Nothing is sold, and no company, save, price or main-game message changes.

**Status, 22 December 2026.** In Unity at commit `6747348`, the code compiled cleanly, all 18 rule checks and the Play Mode test passed, and the Windows player built. A scripted host and guest then played the whole job at 60 frames a second and ended with identical baskets, as in three earlier runs. The guest dropped out while carrying a basket and rejoined each time. All of this ran on one PC.

The pictures from that run show walls hiding the signs, one glint on the sea and signs that change correctly. Three small things are left: an open slot's raised bar can hide its number, the far breaker names can't be read from a steep angle, and WATER STOPPED is faint against the pale wall from the pump side. Not checked: whether the wheel and fan visibly turn, more than one guest, and two separate PCs. No person has played it with a keyboard and mouse.

## Try it

1. In Unity, generate Sea Trial if it is missing, then choose **Minnow → Live crab tank → Generate practice deck**.
2. Open `Assets/MinnowGenerated/LiveCatch/LiveCatch.unity` and press Play, or choose **Build Windows player** in the same menu.
3. Choose **Host practice**. Up to five others enter the host's address and choose **Join by IPv4** (UDP 7823).

| Key | Action |
| --- | --- |
| WASD, mouse | Walk and look. Look down for a near slot, further out for a far one. |
| E | Do what the prompt says: take, seat, latch, unlatch, land, pick up, clear the valve |
| F | Lift out an unlatched basket, or set down the one you carry |
| Q / R | Call "hold" / "a slot is open". The call appears as a caption for everyone. |
| 1–7, 8 | At the power panel: throw a breaker, or send heat to the cabin or the brake |
| F3, Esc | View from above, menu |
| F5 / F6 (host) | Cut tank power for 59 / 60 seconds |
| F7 (host) | Block the return pipe. The pump keeps running. |
| F8, Shift+F8 (host) | Reset with three baskets in the tank and three in the pot, or with a full tank |
| F9 (host) | Choose the Reserve Air backup rank for the next reset |

Each computer saves a CSV of events in Unity's persistent data folder when practice ends. The Console prints the path.

## Rules

- **Four places.** Taking a basket from the pot claims one of four places until it is landed. A carried basket always has somewhere to go. When all four are claimed, the next basket stays in the pot.
- **Water, not power.** The pump sign shows power. The wheel and sign above the tank show moving water. A basket is served only when it is latched and water really moves. A powered pump with a blocked return moves none.
- **60 seconds.** A basket without water for 60 seconds drops to half value once, for good. At 59.98 seconds it is still whole. Each basket has its own clock, which runs back down while water flows.
- **Backup.** Reserve Air gives 15, 30, 45 or 60 seconds in total per run, only while main power is missing. It never refills and does not clear a pipe.
- **Power.** Ten units, all in use at the start. A new request waits until the crew switches something off. Nothing is switched off for them. This matches the icing trial.
- **Leaving.** If a carrier disconnects, the basket is set down where they stood, with its clock still running.

## Short outages: gradual recovery

Nate chose this rule on 21 December 2026 because it is closest to real life. A basket's clock runs up while it has no water and runs back down at the same speed while water flows. A brief restart helps a little but does not wipe the slate clean.

| Outages | Chosen rule | If each started fresh | If they added up |
| --- | ---: | ---: | ---: |
| 35 s off, 5 s on, 25 s off | 100% | 100% | 50% |
| 59 s off, 1 s on, 59 s off | 50% | 100% | 50% |
| Six 10 s flickers, 5 s apart | 100% | 100% | 50% |
| One 60 s outage | 50% | 50% | 50% |

The recovery speed is a game choice and can be tuned after play.

## Assumptions to review

- Time out of the tank counts as time without water once a basket has been accepted. Otherwise lifting it out would pause the clock.
- A seated basket with an open latch gets no water.
- Backup keeps draining if power is lost while the return is also blocked.
- Late tow is unresolved. A $250 basket pays $125 late. A reduced one would pay $63 if both cuts apply, or $125 if only one does. The trial applies neither.
- $250 and 100 kg per basket come from the design's examples. The 8 kg basket and 2,000 kg tank are placeholders.
- The door, valve, panel, pump and landing table positions are placeholders on the NB-01 B test layout. The Northbound needs real mounts, pump access and a second exit from the tank room.

## Bilge request with all ten units in use

Four baskets worth $1,000 in test value. The request arrives at 5 seconds and the run lasts 90.

| Crew switches off | Tank value | Cutter work done |
| --- | ---: | ---: |
| Cutter for 60 s | $1,000 | 30 s |
| Tank for 59 s | $1,000 | 90 s |
| Tank for 60 s | $500 | 90 s |
| Heat for 60 s | $1,000 | 90 s, with no heat for 60 s |

The event logs are in [LiveCatch](LiveCatch). They use the 19 shared White Shelf columns, with ice and roll left blank. `on` and `want` add up circuit numbers: sorter 1, icer 2, cutter 4, winch 8, heat 16, tank 32, bilge 64.

## Checks

```powershell
dotnet run -c Release --project Tools/LiveCatch
```

To play a scripted host and guest in the built game, which opens two windows for about three minutes and saves pictures:

```powershell
python Tools/LiveCatch/pair.py Build/LiveCatch/LiveCatch.exe C:/TankRuns/one
```

For the first command, add `-- <folder>` to write the event logs again. In Unity, the same 18 checks appear in Edit Mode as `TankTests`, and `LiveCatchSmoke` is the Play Mode test.

**Checked outside Unity:** every time limit at ranks 0 to 4, one tick either side; blocked pipe, double fault and empty tank; the contested last place, lost replies and refusals; disconnecting and rejoining at 59.98 seconds; weight, power budget and walking routes; damaged and late network packets; and 40 random six-player runs of three simulated minutes.

**Not done:** two separate PCs; a person's opinion of the controls, picture and sound; real players at 2, 4 and 6, with or without delay and packet loss; frame time; whether players can tell a running pump from moving water; crew-size comparisons; overboard rescue during a load; the 20 repeat cycles; a rolling deck; joining with real pots, icing, power, sale and saves. The pump sound is the recorded bilge pump, `DeckAudio/Bilge`.

## Code

| File | Job |
| --- | --- |
| `Core/LiveCatch/TankState.cs` | Everything the host shares, and its network packet (339 bytes with six baskets) |
| `Core/LiveCatch/TankTrial.cs` | The rules, walking and power stand-in |
| `Core/LiveCatch/TankTrace.cs` | The shared event log |
| `Runtime/TankDeck.cs`, `TankDeck.View.cs`, `TankPeer.cs` | Controls and text, picture and sound, network messages |
| `Runtime/TankDeck.Script.cs`, `Tools/LiveCatch/pair.py` | The scripted host and guest |
| `Editor/TankBuilder.cs` | Generates and builds the scene |
| `Tests/TankChecks.cs` | The 18 checks |

Each variable is explained where it is declared in these files.
