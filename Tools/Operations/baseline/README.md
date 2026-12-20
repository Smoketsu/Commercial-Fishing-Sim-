# Commercial Fishing Simulator · 1.9 offline economic study

Open **Minnow-1.9-Economy-Review.html** in a browser. Use the two selectors for the scenario and crew inside each quota and the separate spending selector for the equipment funnel. The results are offline scenario comparisons. They do not estimate actual player win rates, prove balance or validate an integrated build.

## Reproduce

Extract the ZIP. In this directory, run the following with Python 3.10 or newer. The review used Python 3.12.16. No packages or network access are needed. Leave Python assertions enabled.

```sh
python run.py
python report.py
```

The first command checks invariants, compares against all 40 Q1 rows, and rewrites the three CSVs under results. The second regenerates the interactive report. Inputs are frozen CSV copies for this review. Never point the script at a company save.

- **Q1-reproduced.csv** contains 8 scenarios × 5 crews. All 16 numeric fields per row agree with the repository reference within its displayed precision. Some means below one cent retain extra decimals. The Python replay implements the same timing and grading arithmetic. It does not execute the C# program.
- **Commercial-scenarios.csv** has 15 new Q2 plans, a reused Q1 rod comparison at Q2 targets and 15 Q3 plans, each with all five crews. A row is 1,000 synthetic three-day contracts. That is 190,000 simulated contract cases across Q1–Q3 plus 5,000 re-scored rod cases. These are paired comparisons, not independent observations. Different scenarios reuse draws. Every contract runs the full three days, even after early qualification.
- **Progression.csv** reuses the reference Q1 and direct Q2 paths. It tracks each cohort from 1,000 initial companies, filtering out failures and missed purchases. Read both the initial and conditional denominators. The standalone Q2/Q3 tables assume the prerequisites are already available.

## Sources and limits

Revision 3 of the GDD, pages 3, 8, 11–13, supplies day length, example prices, proposed crew scaling and purchase gates. Q1 is the shipped test logic in the source reviewed. Q2 and Q3 extend the proposed scale, 70/85/100/115/130 percent, to $1,600 and $2,300. No quota is edited. Q4+ needs encounter, later vessel and gear inputs not present in this pass.

- [Main Q1 program](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6af5af2e3666e3f1c6b25481bbe42def5e5efde3/Tools/Economy/Program.cs) and [reference output](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6af5af2e3666e3f1c6b25481bbe42def5e5efde3/Docs/Payday-Economy.csv). See Core/FirstFish.cs and Core/Payday.cs under Assets/Minnow for grades, rounding and settlement.
- [Bell Bank set trials](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/f92b3a8101af65fc29df06ab2d79fb24849f9402/Docs/BellBank/Sets.csv) and [route evidence](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/f92b3a8101af65fc29df06ab2d79fb24849f9402/Docs/BellBank/Trial.txt). Wet counts are reservations from a scripted pocket. A complete physical set has not been measured by those trials.
- [Needle Sound longline counts](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/dca0e3293d78a3b52c9f22cb4306013724afe9c5/Docs/Longline/longline-results.csv) and [pace model](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/dca0e3293d78a3b52c9f22cb4306013724afe9c5/Tools/Longline/pace.py). The first is a small moving-stock fixture. The second is a schedule for a scripted return. Combining them creates a planning hypothesis.
- The CSVs and program are internal project review materials. Distribution follows project permissions.

## How to interpret each comparison

All days last 1,260 seconds. The close tick itself is late. Timely gross qualifies. Towed boxes pay half for cash only. Loose cargo is lost on tow. Disaster pays zero. Round each batch half-up in dollars. Q2/Q3 assume immediate icing, full stowage including partial boxes, four fish per species-specific box, no spills after successful retention and no other revenue. Later phases omit walking, asset collisions, escalating pressure, latency and other gear. Repeated sets sample separate new opportunities with replacement. They do not model local depletion or guarantee another school exists. No live stock is created.

**Q1.** Use the compatibility sequence for the repository's 3,000 day seeds starting at 71001. One setup of 70–150 s, return of 80–160 s, delivery interval 60 s times daily pace (0.70–1.35) times individual variation (0.45–1.55), divided by 1 + 0.18 × extra crew beyond two. One four-fish tub blocks for 5–15 s to ice and 10 s to stow. Reserve 150 s for return or leave early when full. Ages are in 50 Hz ticks with grade steps at 12,000 and 24,000. Late/early turn changes the reserve to 100/180 s. Slow/Fast changes delivery time ±25%. SlowIce adds 90 s per tub. OneTow forces day two late and caps other journeys at 140 s. EqualThroughput uses the four-player rate for all. Cash starts at $200 and signed wages are zero in this benchmark.

**Q2.** Daily Python random seeds 200000–202999. Direct = two attempts per day with 355.8 s each way plus a single 15 s to dock. Each attempt draws one of 100 matching seed IDs across the three approaches. In the original input, the blind, visual and two-pass strategies reserved 96, 431 and 1,142 fish total respectively. Default to two-pass with visual fallback. Use assumed 85% individual retention, 12 fish max per set and $150 per fresh herring box. Route times vary independently by ±5%. Loaded travel multiplies return seconds by 1 + 0.014 × landed fish. Per set use 34 s observed rehearsal sequence plus an assumed (90 + 6 × landed fish) seconds × uniform 0.85–1.15 divided by 1 + 0.12 × extra crew beyond two. Real search, net handling and gear recovery need measurement. Six boxes total with partial boxes sealed separately by set. The model counts time to complete a planned return even past closing. Negative spare is a modeled overrun.

Blind/Visual change how the set is targeted. OneSet caps attempts at one. EmptyFirst zeros the first attempt of day two. LowRetention/PerfectRetention use 65%/100%. SlowIce adds 45 s per set without changing grade. Guard30 skips the second attempt if an estimated full attempt plus loaded return cannot leave 30 s. Front adds 120 s to day two. WestLip uses 428.7 s legs with the same yield assumptions as Direct, without a visibility benefit. OneTow forces day two late without suppressing other late days. Wipe replaces day two with a zero-cash loss. Relocate60 adds one minute to reach the next set. FixedDeck removes crew efficiency gains. GullRods simply scores existing Q1 mackerel days against Q2. It is neither a Bell Bank rod trial nor a test of every alternate route.

**Q3.** Daily seeds 300000–302999. Use two sets and 60 s soak unless otherwise named. Draw from 16 longline seeds per condition, using only the observed reservation count before pickup. A reserved fish lands with an assumed 90% chance. Of those, one third are halibut ($220 per box), the rest prepared cod ($200) unless bypassed ($160). This mix is a scenario, not a species survey. All fish are fresh. Twelve box limit. Return the same sampled fish across time variants. Allow 240 s out and 300 s home, each ±5%, then 15 s to dock. The clean hold-input pace per crew minus 240, 300, 15 and 90 s estimates deployment and handling, varied ±15% per set. Add selected soak back per set. The model assumes enough bait and no added relocation unless varied. The single-rail schedule gives crews four to six the same handling time. It neither scales work with actual yield nor measures the cost of cutting cod. Test those omissions first.

ThreeSets repeats a third time. ThirdIfTime commits to the third only if nominal remaining work and return leave 30 s. Extra30/60 add those seconds to each of the two gaps on a three-set day. Whole/ThreeWhole bypass cutting at unchanged time. PerfectRetention/ThreePerfect land every reservation. PumpPause/ThreePump add one minute per day to the two/three-set plan. MissPickup adds 34 s each day. ShortSoak and LongSoak use 10 and 180 s with corresponding observed counts. OffContour uses a barren first set each day. No vessel power fault, real cutter or processor queue is simulated. Those are integration tests.

**Purchasing sensitivity.** Each company starts with $200. Daily expenses in the spending examples are the smaller of gross and $100 (or $0 in the control). The $100 is an illustrative allocation from the GDD example. A single wage pool uses 0%, 20% or 40% of the remainder, rounded down to whole dollars. This is neither required pay nor a recommendation. Spending never reduces prior qualifying credit. Pay $600 for the kit after Q1 and check $1,800 net for the Heron or $2,250 with rack after Q2. Compatible transfer assumed. No lease, financing, resale, spare gear or optional purchases. Failure to buy immediately does not prove a progression dead end.

## How to improve the model

Collect real timestamps for finding the next fishable group, secured yield per reservation, batch first-air and ice events, crew activity, equipment pauses and loaded return. Compare matched trips in the isolated integration branch. Replace one group of assumptions at a time and publish changes alongside the untouched baseline. Do not tune quotas from these numbers alone.
