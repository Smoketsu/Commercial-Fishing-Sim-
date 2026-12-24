# How fast crews upgrade

A study, not a change: no price, quota or shop rule is touched. [Source](../Tools/UpgradeStudy/Program.cs) · [Full results](Upgrade-Study.csv) · [Write-up with charts](https://claude.ai/artifact/5J45pUaGEveTe4mB8khjCU)

Quotas, offers, prices and shop rules are the game's own code (`Contracts`, `Commercial`, `Harbor`). How well people fish is **assumed**, because nobody has played the campaign through yet. Replace the numbers in `Skills`, `Gears` and `Sail` after a playtest and run it again.

```sh
dotnet run -c Release --project Tools/UpgradeStudy -- check                       # compares the money rules with the real ledger, seconds
dotnet run -c Release --project Tools/UpgradeStudy -- 1000 > Docs/Upgrade-Study.csv # every table, under a minute on four cores
dotnet run -c Release --project Tools/UpgradeStudy -- 1000 main                   # one set only
```

`check` replays 150 study companies in `Payday`: offers, signing, sales, wages, purchases and lost boats must match to the dollar. It does not check the assumptions, or ordinary tows beyond one.

## Assumptions

| Name | Strong / normal / weak | Meaning |
| --- | --- | --- |
| `Skill.Sail` | 1.15 / 1.4 / 1.8 | Sailing time as a multiple of the scripted helmsman's |
| `Skill.Dock` | 1 / 1.5 / 2.5 min | Casting off, tying up and looking around, each day |
| `Skill.Port` | 3 / 4 / 6 min | Time ashore between two days |
| `Skill.Lost` | 0.5% / 3% / 8% | Chance to lose the boat and catch on a day. Doubled in rough or freezing weather |
| `Skill.Late` | 1% / 5% / 12% | Chance of a tow: half the money, nothing toward the quota |
| `Skill.Grade` | 2% / 5% / 10% | Price lost to fish iced too slowly |
| `Skill.Load` | 0 / 1 / 2 | Column of `Gear.Minutes` and `Gear.Solo` that the crew uses |
| `Gear.Minutes` | see the source | Minutes at the ground for a full load with two players, finding fish included. The scripted crew's time stands beside each |
| `Gear.Solo` | see the source | The same for one player and the hired deckhand |
| `Gear.Full` | fish | A full load. Shrimp is nine boxes, as in the scripted landing. One tuna a day |
| `Gear.Lead` | 0 to 1 | Share of the time before the first fish is aboard |
| `Hands` | 0.18 | Speed gained by each player after the second, from the 0.7.1 economy study |
| `Spread` | 0.25 | Day-to-day swing in fishing time (standard deviation of its logarithm) |
| `First` | 1.5 | Extra time on the first day with a kind of gear |
| `Sail(place, fish, tin)` | minutes | Out and home for the scripted helmsman, from `Tools/CampaignTrial day`. `tin`: aboard Tin Minnow |

Choices the study makes for the crew: it buys what its `Plan` wants as soon as the shop allows, pays every player `Case.Wage` ($25) a day, signs the best-paid job that it expects to clear even after a lost day, and starts a new company when one fails.

## Columns of the CSV

One row is 1,000 crews, each followed for 150 days at sea over as many companies as it needs.

| Column | Meaning |
| --- | --- |
| `set` | `main`, or what is varied: `plan`, `wage`, `pace`, `hands`, `greedy` |
| `crew`, `skill`, `plan`, `wage` | Players, how well they work, what they buy, dollars each a day |
| `slow`, `gain` | Multiplier on all fishing time, and `Hands` for this row |
| `net_`, `line_`, `heron_`, `north_` + `pct` | Percent of crews that ever bought it |
| … `firsttry` | Percent that bought it in their first company |
| … `day10`, `day50`, `day90` | Days at sea by which 10, 50 and 90% had it, failed companies included. Empty: fewer ever did |
| … `contract50` | Contracts cleared at the median purchase |
| … `hour10`, `hour50`, `hour90` | The same as the days, in hours of play with time ashore |
| `fail1` to `fail5` | Percent whose first company was lost on that contract |
| `alive5`, `alive10` | Percent whose first company cleared five, and ten, contracts |
| `failed` | Companies lost per crew in 150 days |
| `dry` | Percent of days on which the full wage could not be paid |
| `dress_day`, `dress_hour` | When wages have added up to boots and a coat, $125 each |
| `failjobs` | Gear of the lost contracts, the three most common |
| `bygear` | Mean dollars a day with each gear, bad days included |
| `heron_purse`, `north_purse` | Median cash when each boat first goes on sale |
| `heron_rich`, `north_rich` | Median day on which the crew first held its price |
| `cash10` | Median cash after contract ten, for first companies that get there |
| `cash` | Median cash after the last day |
