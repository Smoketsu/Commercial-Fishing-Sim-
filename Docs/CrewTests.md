# Scripted two-player company tests

`Tools/CrewTrial/pair.py` plays short company trips with two scripted players, a host and a guest, each in its own game window on one PC. The players can die, drop out, rejoin, catch a fish and sell it. Afterwards the script compares what both windows saw.

This is not a two-person test. Both windows share one PC and a perfect connection, nobody presses real keys, and nobody judges how it feels. The two-PC checks in [Testing.md](Testing.md) are still needed.

## Run it

1. In Unity, choose **Minnow > 2 Build Windows test player**. It has to be a development build.
2. From the repository folder, run `python Tools/CrewTrial/pair.py`. Add case names to run only some of them, such as `rejoin last`.
3. Leave the windows alone. Each case takes two to four minutes. The sound is off.

Reports, logs, an end picture from each window and the company save go to `Build/CrewTrial/<date and time>/<case>`. Each run makes a new save, so your own companies are not touched.

## Cases

| Case | What happens | What must be true |
| --- | --- | --- |
| `rejoin` | The host dies. The guest drops and is back after 20 seconds. | The day is still running 70 seconds after the drop, with the guest alive and the host still dead. |
| `absent` | The host dies. The guest drops for 75 seconds. | A crew wipe, 60 seconds after the drop. |
| `last` | The host dies, then the guest dies. | A crew wipe in the same step as the second death. |
| `hold` | The guest drops while holding a fish. The host ices it. The guest returns. | One fish on the deck, one iced, none in the guest's hands. |
| `sale` | The guest ices a fish and the crew sells it, with the sale sent twice. The guest is away while wages are signed, also sent twice. | One sale of $25, wages of $10 and $15 paid once, and the same money in both windows. |
| `harbor` | Both close the desk, walk off the boat and look at each other. The host is given a Blue Heron, then leaves while both are on the quay. | Both windows see both players ashore, the guest's own feet are never corrected by more than 0.1 m, and both stand on deck at sea. It takes about one minute and saves pictures of each player as the other one sees them. |

`rejoin` and `absent` need the 60-second wait from [pull request 3](https://github.com/Smoketsu/Commercial-Fishing-Sim-/pull/3). Without it they fail, because the day ends the moment the guest drops.

## What is real and what is not

- A player dies by walking through the gap in the stern rail and staying in the water for 35 seconds. No command kills a player.
- Fishing, ordering, mooring, selling and paying send the same requests as a real player's game.
- The guest drops by closing its connection, so the host knows at once. A crash or a pulled cable takes longer to notice and is not tested.
- The one shortcut is moving the boat to the fish and back to the pier. The host's window does that to itself.
- None of this exists in a normal build. In a development build it needs the `-crewSeat` start option, and no message from a guest can start it or move the boat.

## Names and values

| Name | Where | Meaning |
| --- | --- | --- |
| `-crewSeat` | Start option | `Host` or `Guest`. Without it, nothing here runs. |
| `-crewTake` | Start option | Folder for this case's reports. |
| `-crewPort` | Start option | UDP port both windows use. The host accepts this PC only. |
| `-crewCase` | Start option | Which case to play. |
| `--exe`, `--port`, `--output` | `pair.py` | The built game, the port (17893 unless changed), and the folder for all reports. |
| `REJOIN_TICKS` = 3000 | `pair.py` | The expected wait, 60 seconds at 50 ticks a second. Keep it equal to `Watch.RejoinTicks`. |
| `SLACK` = 10 | `pair.py` | Allowed error on that wait, a fifth of a second. |
| `WALK_ERROR` = 0.1 | `pair.py` | Largest allowed correction while walking the quay, in metres. |
| `testPath`, `testLeg` | `SeaTrial.TestHarbor.cs` | Points the scripted player walks to, and the next one. |
| `walking`, `ashore`, `mate-ashore` | Reports, `harbor` | Whether this player left the desk, stands on the quay, and sees the other one there. |
| `correction` | Reports, `harbor` | Largest difference between a guest's own steps and the host's, in metres. |
| `new-boat` | Reports, `harbor` | Whether this window shows the Blue Heron at the berth and both players still on the quay. |
| `stragglers`, `aboard` | Reports, `harbor` | Whether the depart button counted both on the quay, and whether this player was on deck after leaving. |
| `Rail` = 3 | `TestCrew.cs` | The fishing rod used, starboard and nearest the cabin. |
| `Pause` = 25 | `TestCrew.cs` | Ticks between requests, half a second. |
| `left`, `back`, `ended` | Host report | Host tick when the guest dropped at sea, returned, and when the day ended. 0 means it did not happen. |
| `all-dead` | Host report | Ticks the day went on with everyone aboard dead. Must be 0. |
| `exposed` | Host report | Ticks the guest had spent in the water when last seen. 1750 is fatal. |
| `held-when-lost`, `fish-aboard`, `fish-aboard-after` | Host report | Whether the guest was holding the fish when it dropped, and the fish on deck or in hands just after that and at the end. |
| `caught`, `iced`, `deposited` | Reports | Fish taken from the sea, in the ice chest, and sold. |
| `living`, `cash`, `wallets` | Reports | Players alive and connected, company money, and each player's money in dollars. |

## Checks without Unity

```powershell
dotnet run -c Release --project Tools/CrewTrial
python Tools/CrewTrial/test_pair.py
```

The first runs the same scripted players against the real crew and fishing rules, with 0, 4 and 10 ticks of delay. The second checks that `pair.py` refuses bad reports.
