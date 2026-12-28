# Scripted two-player company tests

`Tools/CrewTrial/pair.py` plays short company trips with two scripted players, a host and a guest, each in its own game window on one PC. The players can fall overboard, drop out, rejoin, catch a fish and sell it. Afterwards the script compares what both windows saw.

This is not a two-person test. Both windows share one PC and a perfect connection, nobody presses real keys, and nobody judges how it feels. The two-PC checks in [Testing.md](Testing.md) are still needed.

## Run it

1. In Unity, choose **Minnow > 2 Build Windows test player**. It has to be a development build.
2. From the repository folder, run `python Tools/CrewTrial/pair.py`. Add case names to run only some of them, such as `hold sale`.
3. Leave the windows alone. Each case takes two to four minutes. The sound is off.

The whole campaign takes hours, so it only runs when you name it. `--crew` sets how many players there are, two to six, each in its own window:

```powershell
python Tools/CrewTrial/pair.py campaign
python Tools/CrewTrial/pair.py campaign --crew 4
```

To play them on a slow connection, start the delay program in a second terminal and send the guest through it. This adds 50 ms each way and drops 2 in 100 packets:

```powershell
python Tools/lag.py --listen 17894 --dest 17893 --ms 50 --loss 0.02
python Tools/CrewTrial/pair.py --guest-port 17894
```

Reports, logs, an end picture from each window and the company save go to `Build/CrewTrial/<date and time>/<case>`. Each run makes a new save, so your own companies are not touched.

## Cases

| Case | What happens | What must be true |
| --- | --- | --- |
| `overboard` | The guest walks off the stern and is left in the water. | Both windows see the guest back on deck after 35 seconds, and the day goes on. |
| `hold` | The guest drops while holding a fish. The host ices it. The guest returns. | One fish on the deck, one iced, none in the guest's hands. |
| `sale` | The guest ices a fish and the crew sells it, with the sale sent twice. The guest is away while wages are signed, also sent twice. | One sale of $25, wages of $10 and $15 paid once, and the same money in both windows. |
| `harbor` | Both close the desk, walk off the boat and look at each other. The host is given a Blue Heron, then leaves while both are on the quay. | Both windows see both players ashore, the guest's own feet are never corrected by more than 0.1 m, and both stand on deck at sea. It takes about one minute and saves pictures of each player as the other one sees them. |
| `campaign` | An ordinary company starts at contract one with $200 and gets nothing for free. The crew shops, signs, sails, fishes, ices, sells and pays wages until it has worked every region, boat and kind of job, or cleared 40 contracts. The first guest leaves at sea and comes back in contract two. After that contract everybody leaves and the company is opened from its save. | Every window sees the same books after every payday and after the reopening. No voyage, catch or sale fails. |

A company is only offered what the desk happens to draw for it. In a trial of random companies about three in four had seen everything after 40 contracts. If yours hasn't, `pair.py` says so but that is not a failure.

## What is real and what is not

- The guest goes overboard by walking through the gap in the stern rail.
- Fishing, ordering, mooring, selling and paying send the same requests as a real player's game.
- The guest drops by closing its connection, so the host knows at once. A crash or a pulled cable takes longer to notice and is not tested.
- In the four short cases, the one shortcut is moving the boat to the fish and back to the pier. The host's window does that to itself.
- None of this exists in a normal build. In a development build it needs the `-crewSeat` start option, and no message from a guest can start it or move the boat.

### In the campaign case

| Part | Real | Skipped |
| --- | --- | --- |
| Port | Every order for gear, contracts, sailing, tying up, selling and wages, sent as the desk sends it | Keys and menus |
| Sailing | The way out and home, steered on real water, once for every region and boat | The other days, when the boat is put at the ground and back at the pier |
| Fishing | The first day of every new region, boat and kind of job, until the first catch is booked. The host and the first guest work rods, net, longline, the Blue Heron's nets and the crab pots. The boat is put beside the fish. | The rest of that day and all other days, when a good day's catch is put in the hold. Crab pots don't have to soak. |
| Squid, tuna, shrimp, scallops and the gillnet | Sailing there, selling and pay | All of the fishing. No script plays these in the real game yet. |
| The day clock | It runs the whole time | No day is played for its full 21 minutes |
| Larger crews | Everybody joins, sails, is paid and joins again, and the quota is the one for that crew | Only two of them work |

So a person still has to try whole days, squid, tuna, shrimp, scallops and the gillnet, bad weather and other hazards, and how it all feels.

## Names and values

| Name | Where | Meaning |
| --- | --- | --- |
| `-crewSeat` | Start option | `Host` or `Guest`, and `Guest2` to `Guest5` for the extra players of a larger crew. Without it, nothing here runs. |
| `-crewTake` | Start option | Folder for this case's reports. |
| `-crewPort` | Start option | UDP port: the one the host opens, or the one the guest joins. The host accepts this PC only. |
| `-crewCase` | Start option | Which case to play. |
| `-crewSize` | Start option | Players in the crew, 2 to 6. 2 unless changed. Only `campaign` takes more. |
| `--crew` | `pair.py` | The same number. |
| `LONG` | `pair.py` | Cases that only run when named, and the most seconds each may take: five hours for `campaign`. |
| `CampaignMost` = 40 | `SeaTrial.TestCampaign.cs` | Contracts before the test ends without having worked everything. |
| `CampaignWage` = 25 | `SeaTrial.TestCampaign.cs` | Dollars for each player a day. |
| `CampaignPatience` = 1500 | `SeaTrial.TestCampaign.cs` | Seconds a guest waits for the host's next step. |
| `testSeat`, `testSize`, `TestGuests` | `SeaTrial.TestCrew.cs` | This window's seat, the crew's size, and the seats of all guests. |
| `testStep`, `step-N-name`, `did-N` | `SeaTrial.TestCampaign.cs` | The host leaves an empty file for each step, and each guest answers with one when it has done it. |
| `testHelm`, `CampaignHelm` | `CampaignCourse.cs` | The scripted helmsman. `Arrived` and `Lost` end a voyage. `Stops` counts the times land made it turn back. |
| `day-P-D` | Reports, `campaign` | What this window saw after payday: contract P, day D. |
| `sail-…`, `fished-…` | Host report | Seconds each voyage, and each first catch, took. `FAILED` or `LOST` fails the case. |
| `filled-P-D` | Host report | Whether the rest of the day's catch went into the hold. |
| `trouble-P-D` | Host report | A day that ended late or with the boat lost. |
| `reopened`, `same-books` | Reports, `campaign` | The company after it was opened again, and whether it is the one that was closed. |
| `regions`, `boats`, `jobs`, `everything` | Host report | What the company has worked, and whether that is all there is. |
| `--exe`, `--port`, `--output` | `pair.py` | The built game, the port (17893 unless changed), and the folder for all reports. |
| `--guest-port` | `pair.py` | The port the guest joins. The same as `--port` unless a delay program sits between the two. |
| `SWIM` = 35 | `pair.py` | Expected seconds in the water. Keep it equal to `Danger.Exposure`, which is in ticks, 50 a second. |
| `SLACK` = 2 | `pair.py` | Allowed error on that, in seconds. |
| `WALK_ERROR` = 0.1 | `pair.py` | Largest allowed correction while walking the quay, in metres. |
| `testPath`, `testLeg` | `SeaTrial.TestHarbor.cs` | Points the scripted player walks to, and the next one. |
| `walking`, `ashore`, `mate-ashore` | Reports, `harbor` | Whether this player left the desk, stands on the quay, and sees the other one there. |
| `correction` | Reports, `harbor` | Largest difference between a guest's own steps and the host's, in metres. |
| `new-boat` | Reports, `harbor` | Whether this window shows the Blue Heron at the berth and both players still on the quay. |
| `stragglers`, `aboard` | Reports, `harbor` | Whether the depart button counted both on the quay, and whether this player was on deck after leaving. |
| `Rail` = 3 | `TestCrew.cs` | The fishing rod used, starboard and nearest the cabin. |
| `Pause` = 25 | `TestCrew.cs` | Ticks between requests, half a second. |
| `left`, `back`, `ended` | Host report | Host tick when the guest dropped at sea, returned, and when the day ended. 0 means it did not happen. |
| `swam` | Reports, `overboard` | Seconds this window saw the guest in the water. |
| `held-when-lost`, `fish-aboard`, `fish-aboard-after` | Host report | Whether the guest was holding the fish when it dropped, and the fish on deck or in hands just after that and at the end. |
| `caught`, `iced`, `deposited` | Reports | Fish taken from the sea, in the ice chest, and sold. |
| `living`, `cash`, `wallets` | Reports | Players connected, company money, and each player's money in dollars. |

## Checks without Unity

```powershell
dotnet run -c Release --project Tools/CrewTrial
python Tools/CrewTrial/test_pair.py
```

The first runs the same scripted players against the real crew and fishing rules, with 0, 4 and 10 ticks of delay. The second checks that `pair.py` refuses bad reports.

```powershell
dotnet run -c Release --project Tools/CampaignTrial
dotnet run -c Release --project Tools/CampaignTrial -- day
dotnet run -c Release --project Tools/CampaignTrial -- captain
```

The first sails every boat to every ground and back and prints only the trips with trouble. The second, two and a half minutes, prints what two scripted players earn in a day at each ground after the time it takes to sail there. `ok` means three days out of three made the most a contract asks for, `mean` only their average, and `SHORT` neither. The boat is put beside the fish, so looking for them is not counted. Every job can be done, but a longline alone earns $40 to $275 of the $448 to $560 it needs. The crew has to fish with rods on the same day. `day 6` puts four more people on deck who only stand there. It makes no difference. The third, ten seconds, plays only the books: what the scripted captain buys and signs, until every kind of job, boat and region has been worked. It fails when the test company of `CampaignSmoke` has not got there by contract 17, which leaves the smoke test its three contracts more, or when the captain plans for gear that is not the kit aboard.

| Name in `Tools/CampaignTrial` | Meaning |
| --- | --- |
| `hands` | Players aboard. Only the first two work. |
| `trace` | Prints one voyage as it is sailed. |
| `Smoke` | First number of the id of the company in `CampaignSmoke`. |
| `sail`, `left`, `need`, `got` | Ticks sailed there and back, ticks left to fish, dollars a contract asks for that day, and dollars earned. |
