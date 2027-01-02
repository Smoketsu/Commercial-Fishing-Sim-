# Prices

What the dock pays for each animal, and how many of them a catch holds.

**Nate's choice, 2 January 2027:** the real price for everything, and much bigger catches to go with it. So a mackerel brings 50 cents, and a line comes up with 32 of them.

**Status:** checked by scripts. Not run in Unity and not played yet.

**Undo it:** set `Prices.Opening` to `Prices.First` in [Prices.cs](../Assets/Minnow/Core/Prices.cs). New contracts then sell at the old prices. The quotas in `CatchPlan.All` would have to go back too.

## What the dock pays

| Catch | One animal | One piece of the catch | A piece brings | Before |
| --- | ---: | --- | ---: | ---: |
| Mackerel | $0.50 | A line of 32 | $16 | $25 |
| Pollock | $4 | 4 | $16 | $25 |
| Haddock | $5.33 | 3 | $16 | $25 |
| Wolffish | $8 | 2 | $16 | $25 |
| Redfish | $0.34 | A line of 47 | $16 | $25 |
| Black rockfish | $2 | 8 | $16 | $25 |
| Atka mackerel | $0.40 | A line of 40 | $16 | $25 |
| Herring | $0.14 | A basket of 200 | $28 | $37.50 |
| Salmon | $10.50 | 3 | $31.50 | $37.50 |
| Cod | $20 | 3 | $60, gutted $75 | $40, gutted $50 |
| Halibut | $175 | 1 | $175 | $55 |
| Giant tuna | $2,600 | 1 | $2,600 | $600 |
| Skipjack | $22 | 5 | $110 | $37.50 |
| Squid | $0.72 | A basket of 50 | $36 | $37.50 for ten |
| Shrimp | $0.05 | A scoop of 1,000 | $50 | $37.50 |
| Scallop | $1.20 | A bag of 40 | $48 | $37.50 |
| Jonah crab | $1.30 | 20, so 1,600 in a basket | $26, a basket $2,080 | $12.50, a basket $250 |
| King crab | $68 | 1, so 80 in a basket | $68, a basket $5,440 | $12.50, a basket $250 |

- These are fish of the usual size. A bigger one brings more, because the dock pays by weight: see [What size pays](Fish-Size.md#what-size-pays).
- Every kind on the rods pays the same $16 a piece, because the ice chest keeps one price for all of them. The number of fish in a piece makes that fit the real price of each.
- "Before" is version 52. Pull request 381, which was never published, had crab at $25 and 80 in a basket.

### How it looks in the game

The crew still works with the same number of pieces, so a box, a full chest and a full hold take as long as before. What changed is what a piece stands for:

- Labels: **32 mackerel · 36 cm · 100% · $16**.
- The deck, the nets, the table, the receipt and the sea's catch line count animals: **1,600 fish in the ring**.
- Where a count mixes several kinds of fish it is in pieces, because their animals can't be added up: what the pelicans got, and what got away or stayed on deck on the receipt.
- The gillnet shows how full it is in percent. Heads that a seal left take up room, so they count, and the eaten share stands beside it.
- Tin Minnow's net shows how full it is, in percent, because the count is not known before it closes.
- The drawn fish are the same as before. One fish on the hook stands for the line.

shortcut: the cargo's weight, which makes the boat sit deeper, still goes by the piece and not by all its animals. So the weight is no longer shown beside the count. Change it when the boats are tuned to carry tonnes of fish.

## Where the prices come from

Prices are dollars a pound at the dock, for the whole fish unless it says otherwise. Each is from the newest year found.

| Catch | Dollars a pound | Source | How sure |
| --- | --- | --- | --- |
| Mackerel | About 0.50 | [NOAA, 2024](https://www.fisheries.noaa.gov/species/atlantic-mackerel): 2 million pounds for $1 million | The page rounds both numbers |
| Redfish | 0.62 | [NOAA, 2024](https://www.fisheries.noaa.gov/species/acadian-redfish): 13 million pounds for $8 million | Good |
| Herring | 0.46 | [New England, 2024](https://d23h0vhsm26o6d.cloudfront.net/261201-2027-2031-Atlantic-herring-specifications-SEA-FINAL.pdf) | Read from an automatic summary of a long report |
| Pollock | 1.69 | [Portland, 2021](https://www.nationalfisherman.com/northeast/northeast-groundfish-some-popularity-for-pollock-as-market-sorts-out-from-covid) | A small pollock, and some years old |
| Cod | 2.68 | [New Bedford, 2023](https://www.seafoodsource.com/national-fisherman/new-england-groundfish-fleet-faces-cod-haddock-challenges) | Good |
| Halibut | $150 to $300 for a fish of 25 to 40 pounds | [Maine, 2016](https://www.islandinstitute.org/working-waterfront/hail-the-mighty-halibut/) | Old. An Alaskan price of $5.44 a pound in 2023 fits it |
| Sockeye salmon | 1.77 | [Cook Inlet, 2025](https://www.adfg.alaska.gov/static/fishing/pdfs/commercial/2025_preliminary_season_summary_tables.pdf) | Good |
| Skipjack | 2.23 | [US Atlantic, 2023](https://www.fisheries.noaa.gov/s3/2026-09/safe-report-2024-2025.pdf) | Good, but not from Hawaii |
| Bluefin tuna | 6.12, dressed | [US Atlantic, 2024](https://www.fisheries.noaa.gov/s3/2026-09/safe-report-2024-2025.pdf) | Good |
| Longfin squid | 1.10 | [Rhode Island, 2025](https://dem.ri.gov/sites/g/files/xkgbur861/files/2026-06/2025_Annual_Report.pdf) | Good |
| Northern shrimp | About 2 | [Maine's last season, 2013](https://asmfc.org/wp-content/uploads/2025/05/NShrimp_Amendment4_May2025.pdf) | Read from an automatic summary |
| Sea scallop | 15.80, meat only | [Rhode Island, 2025](https://dem.ri.gov/sites/g/files/xkgbur861/files/2026-06/2025_Annual_Report.pdf) | Good |
| Jonah crab | 1.00 | [Rhode Island, 2025](https://dem.ri.gov/sites/g/files/xkgbur861/files/2026-06/2025_Annual_Report.pdf) | Good |
| Red king crab | 10, and 6.8 pounds a crab | [Bristol Bay, 2024](https://www.kyuk.org/alaska-state-news/2024-10-23/red-king-crab-harvest-looking-very-good-so-far-for-bristol-bay-fleet) | Good |
| Haddock | 2.00 to 2.26 | No link was kept | Weak |
| Atka mackerel | 0.26, in 2023 | No link was kept | Weak |
| Wolffish, black rockfish | | None found, so these two are **estimates** | Weak |

Some prices per animal are rounded, so that a piece comes to a whole amount.

## What a day brings

`dotnet run -c Release --project Tools/CampaignTrial -- day` plays it with two scripted players who never miss. The boat is put beside the fish, and only the way out and home is sailed. Real crews land less. "Most asked" is the highest quota a contract can have for one day there. Only five or six players are ever asked for that. Two players owe 68% of it at the most.

| Boat and gear | Where | Landed | Sold | Most asked |
| --- | --- | --- | ---: | ---: |
| Tin Minnow, rods | Gull Inlet, mackerel | 24 lines, 768 fish | $870 to $1,040 | $437 |
| Tin Minnow, net | Gull Inlet, herring | 24 baskets, 4,800 fish | $670 | $586 |
| Tin Minnow, gillnet | Gull Inlet, cod | 15 to 19 lots of three | $900 to $1,140 | $437 |
| Tin Minnow, longline | Gull Inlet, cod | 2 to 5 lots of three | $120 to $300, and the rods beside it | $175 |
| Tin Minnow, squid | Gull Inlet, at night | 1,200 squid | $860 | $612 |
| Tin Minnow, tuna | Gull Inlet | One or two tuna | $2,390 to $4,170 | $2,100 |
| Blue Heron, mackerel only | Gull Inlet | 5 hauls | $3,240 to $3,550 | $2,975 |
| Blue Heron, herring only | Gull Inlet | 5 hauls | $4,460 to $4,620 | $3,500 |
| Blue Heron, pollock only | Ice Strait | 4 or 5 hauls | $2,480 to $3,730 | $2,240 |
| Blue Heron, salmon only | The Sounding | 3 hauls | $2,500 to $2,530 | $2,231 |
| Blue Heron, scallops | Gull Inlet | 2,560 scallops | $3,070 | $2,450 |
| Blue Heron, shrimp | Gull Inlet | 36,000 shrimp | $1,800 | $1,575 |
| Blue Heron, skipjack | Noio Bay | Two schools | $4,020 to $7,000 | $2,800 |
| Northbound, Jonah crab | Gull Inlet | 6 or 7 baskets | $12,480 to $14,560 | $8,750 |
| Northbound, king crab | White Shelf | 3 or 4 baskets | $16,300 to $21,800 | $11,200 |

So the Northbound earns more than the Blue Heron, as Nate asked.

### The Blue Heron's bench games

Her rows for nets and poles count the time that people need at the benches for sorting, gutting and icing. They were measured on version 55 with `GutBench.ByHand` = 1, so one fish of each box is gutted by hand. The script plays those games faster than people do. So a box waited longer at two benches: 385 ticks more at sorting, which makes 11 seconds, and 295 more at gutting, which makes 6 seconds for the cut and 3 for the ice. That is how fast the testers in Unity were. Without the games she sold $5,400 of mackerel, $7,300 to $8,600 of herring and $11,000 of salmon a day.

One scripted player works all three benches alone. A crew that shares them does better. The sorting games for shrimp and scallops have no extra time in the table.

Whoever changes `ByHand` or the games has to measure again and change `CatchPlan.Day` with it. This is what two players owe for a day at the most, against what the script sold on its worst ground:

| Fish | Good day, `Day` | Two players owe | The script sold | Share |
| --- | ---: | ---: | ---: | ---: |
| Mackerel, Gull Inlet | $3,400 | $2,023 | $3,237 | 62% |
| Pollock, Ice Strait | $3,200 | $1,523 | $2,482 | 61% |
| Herring, Gull Inlet | $4,000 | $2,380 | $4,463 | 53% |
| Herring, The Sounding | $4,000 | $2,023 | $3,008 | 67% |
| Herring, Ice Strait | $4,000 | $1,904 | $2,666 | 71% |
| Salmon, The Sounding | $3,000 | $1,517 | $2,498 | 61% |
| Skipjack, Noio Bay | $4,000 | $1,904 | $4,021 | 47% |

### Near and far

`-- trip GullInlet` sails the Blue Heron for a whole day on three days. She nets every kind she finds, goes from school to school and is home in time. Near is within 700 m of the berth, far is from 900 m out. The time at the benches is counted as above.

| Region | Near | Far |
| --- | --- | --- |
| Gull Inlet | $2,194, $2,913, $2,118 | $2,818, $2,925, $1,324 |
| Bell Bank | $3,125, $3,061, $3,038 | $4,601, $4,551, $4,551 |
| Needle Sound | $2,215, $2,140, $2,219 | $2,671, $2,665, $2,686 |

A far day brings about half as much again in Bell Bank and a fifth more in Needle Sound. In Gull Inlet it comes to about the same: two far days were better and one was worse, because she found only three schools in time. Before the bench games a far day there brought $3,570 to $7,450 against about $3,950 near the harbor.

## What did not change

- Boats, gear, training, new offers and everything on Lantern Row cost what they did. Near the harbor a full chest on Tin Minnow brings about $390 to $500, before $600 and up. Farther out it brings more than before. The big boats earn far more than they cost, and pay for themselves in a day or two.
- Crab, shrimp and squid have one price for every size.

## Contracts

Contract one asks $800 of a crew of four, before $1,200, because a full chest from near the dock brings less than it did. Two players owe $560, three $680, five $920 and six $1,040. Every fish counts. In `Tools/Economy`, which plays a thousand first contracts for each crew size, 70 to 75 in a hundred are cleared. A scripted player alone with the deckhand sells $1,221 in the three days and owes $560.

From contract two a quota is a share of what good days bring in the contract's own fish, and no longer a fixed curve:

`Day` × the region's `Share` × days × `Contracts.Share(period)` × `Contracts.Crew(seats)`, and never more than seven eighths of the good days.

| Contract | 2 | 3 | 4 | 5 | 6 | 7 and later |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Share of good days, four crew | 60% | 65% | 70% | 75% | 80% | 85% |

| Crew | 2 | 3 | 4 | 5 | 6 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Against four | 70% | 85% | 100% | 115% | 130% |

The old curve rose from $1,600 to $4,400 and then by a tenth each time, whatever the fish was. With real prices one crab is worth 136 mackerel, so one curve can't fit both.

## Old saves

Prices are numbered lists. Each contract names its list and keeps it to its last day.

- A company from an older version opens, and its contract goes on at the old prices. The next contract it signs has the new ones.
- A company that was saved before it ever sailed has signed nothing, so it starts at today's prices and owes $800, not $1,200.
- An old contract on the Northbound lands 80 crab to a basket at $12.50 each. A basket brings $1,000 until that contract ends, and in version 52 it brought $250.
- While an old contract runs, the shop's signs show the prices of that contract.
- Past sales never change, because each receipt is checked with the list of its own contract.
- Crab sold in an older save keep $12.50.
- Saves written by this version have new marks: `CFYE` in contract one, `CFYF` after it, `CFYG` for a test company. Older versions refuse them.
- Friends need the same build. The network numbers went up by 36, to 714 to 725, because the company report, the offers and the Blue Heron's packet changed. The next joined version writes its own numbers into the other guides.
- To change a price after it was published, add a list and raise `Now`. Never edit a list that is in somebody's save.

## Names

| Name | File | Meaning |
| --- | --- | --- |
| `Prices.First`, `Now` | Prices.cs | 0 and 1: the list from before lists had numbers, and today's |
| `Prices.Opening` | Prices.cs | The list of a new contract. Only tests change it |
| `Prices.At`, `Use(list)` | Prices.cs | The list of the trip being sailed, and what sets it. Labels, counts and rod fish go by it |
| `Prices.Known(list)` | Prices.cs | Whether this build knows a list. A save with another one is refused |
| `Prices.Each(fish)` | Prices.cs | Cents for one animal of the usual size on today's list |
| `Prices.Pack(fish, list)` | Prices.cs | Animals in one piece of the catch |
| `Prices.Of(fish, list)` | Prices.cs | Cents for one fresh piece of the usual size |
| `Prices.Rod(list)` | Prices.cs | The same for anything from the rods: 1600, before 2500 |
| `Prices.CutCod(list)` | Prices.cs | The same for gutted cod, a quarter more |
| `Prices.Power(fish, list)` | Prices.cs | The power of its length a fish is paid by: 3 is by weight. 1 on the first list, and for tuna, whose size number already goes by weight |
| `Prices.Count(fish, pieces)`, `Say(animals)` | Prices.cs | The number on a screen, for pieces and for animals: 1,600 |
| `Contract.List`, `CommercialHold.List` | Contracts.cs, CommercialHold.cs | The price list of a contract, and of the boxes in the books |
| `Company.list` | Payday.cs | The list of contract one |
| `CatchPlan.Day` | Contracts.cs | Dollars one good day brings in this fish |
| `Contracts.Share(period)`, `Crew(seats)` | Contracts.cs | The two tables above, in percent |
| `Harbor.Target(crew, list)` | Payday.cs | What contract one asks of a crew on that price list |
| `Contracts.Quota(period)` | Contracts.cs | The old curve. Only the test menu's stand-in contracts use it |
| `HeronTrawl.Tally`, `HeronShip.Ringed` | HeronTrawl.cs, HeronShip.cs | Animals in the Blue Heron's net, and inside her open ring |
| `OldPrices` | Scenarios.cs | In tests: the first list until it is disposed |
| `RingDay`: `far`, `target`, `used`, `stops` | Tools/CampaignTrial/Fishing.cs | Schools from 900 m out, the school of this haul, those already netted, and how many |

## Checks

`dotnet run -c Release --project Tools/Checks -- only Fish`, `only Career` and `only Contract`. `-- benches` runs only the long checks that come after the scenarios, so that both halves can run side by side.
