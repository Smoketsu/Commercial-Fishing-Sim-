# 0.7.1 · Q1 economics

[Full results](Payday-Economy.csv) · [Source](../Tools/Economy/Program.cs) · [Unity checklist](Payday.md)

The quota table, fish prices, hold size, grade thresholds, day length and tow rules are unchanged. Each cell below shows the share of **1,000 synthetic three-day contracts** that met the target. These numbers test sensitivity to assumed work rates. They cannot predict how often real players will succeed.

| Conditions | 2 · $840 | 3 · $1,020 | 4 · $1,200 | 5 · $1,380 | 6 · $1,560 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reference | 73.6% | 73.0% | 75.4% | 76.7% | 79.4% |
| Start home 30 s earlier | 98.5% | 97.4% | 96.1% | 94.2% | 89.0% |
| Start home 50 s later | 7.4% | 10.2% | 20.3% | 19.3% | 34.4% |
| 25% more time per delivery | 49.5% | 44.7% | 39.9% | 36.6% | 30.2% |
| 25% less time per delivery | 94.9% | 95.0% | 92.1% | 93.8% | 98.7% |
| Extra 90 s before each full tub is iced | 31.4% | 17.0% | 3.2% | 0.9% | 0.0% |
| Exactly one tow | 25.0% | 16.2% | 5.7% | 0.0% | 0.0% |
| Every crew works at four-player pace | 96.2% | 84.7% | 75.4% | 62.3% | 27.4% |

## How to read the differences

- Six boxes × four fish × $25 = $600 per day. Three perfect loads bank $1,800. The five targets need at least 34, 41, 48, 56 or 63 fresh fish respectively. At a uniform $20 grade, even a full three days only banks $1,440.
- A tow can leave cash for wages but adds zero quota credit. Two perfect days bank at most $1,200. Four players must sell every fish fresh to recover. Five or six cannot recover under current Q1 rules with mackerel alone. This holds regardless of any simulated work rates.
- The six-person reference crew filled the hold on 1,780 of 3,000 days and could leave early. Its advantage depends on the assumed speed gain from additional hands. With the same four-player throughput, all sizes banked a mean $1,372.19 and the six-person clear rate fell by 52 percentage points.
- In the six-person delayed-ice test, mean catch fell from 68.17 to 50.20. Average grade loss rose from $1.45 to $17.17. Most of the harm comes from blocking the only tub. The delay test combines these effects.
- Earlier returns eliminate all tows by construction because the assumed maximum journey is 160 seconds. The difference measures the value of that safety margin under the stated timing distribution. It does not establish a correct turnaround time at sea.

## Run it again

From the repository root with .NET 8, run the following in a terminal. The second command emits only the CSV on stdout. Use UTF-8 when redirecting it to a file.

```sh
dotnet build Tools/Economy -c Release
dotnet Tools/Economy/bin/Release/net8.0/Economy.dll
```

The study uses 3,000 unique daily seeds mixed from base 71001. Draws are paired across sizes and variants, so the 40,000 contracts share conditions. A repeated run produced identical CSV output. The host code processes the clock, catch aging, capacity, sale, tow, signing, balances and final state. Storage is in memory, all crew remain connected, and wages are explicitly zero to isolate sales. The separate file and network tests cover those paths.

Each day starts with 70–150 s for travel and setup. A successful deposit takes 60 s × daily pace (0.70–1.35) × per-fish variation (0.45–1.55), divided by 1 + 0.18 × (crew size − 2). Ranges are uniform. Delivery intervals include assumed misses and handling. No rod inputs, live movement, collisions, steering, human response, contention or network delays are simulated independently. One tub takes four fish, then blocks for 5–15 s to ice and 10 s to stow. A batch that cannot complete packing before the turn remains loose. Travel home including docking and sale takes 80–160 s. The crew turns with 150 s left or immediately upon latching its sixth box, whichever comes first. The early and late variants reserve 180 and 100 s respectively. The single-tow variant forces a day-two timeout and caps other returns at 140 s.

The CSV reports whole-contract means for deposited fish, sales including late cash, on-time credit and pre-rounding grade loss on all deposits. Percentile columns use nearest rank. Full days count 24 deposits including loose fish. Tow and full day counts use 3,000 days per row. No-tow contract and win counts use only contracts with all three timely sales.

## Next evidence

Keep the targets fixed. Run the same route first with two and six people, then with three, four and five. Record departure, first deposit, every fourth deposit, each latch, remaining clock at turnaround, tie-up and sale, late reasons, deposits, lost fish, banked dollars and whether the crew wants another day. Compare turns with 150 and 180 seconds left. Check whether the manual tub limits parallel fishing enough to erase the assumed extra-hand advantage. Decide separately whether a single tow should end any realistic chance of recovery.

## Deferred balance decision · revisit after live Q1 trials

The current five- and six-person opening targets stay at $1,380 and $1,560. If early trials show that one tow makes large-crew starts too punishing, consider lowering only those initial targets. The current two-day ceiling is $1,200, and matching it would still require two perfect fresh loads. No replacement values have been approved. Keep already signed contracts fixed. This decision does not block 0.8.
