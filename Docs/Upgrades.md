# Better gear

Playtesters owned both big boats after about four hours, and then had nothing left to buy. Now the shop sells better versions of what the crew already has. Everything has two steps, and the second is sold only to someone who owns the first.

## For the boat

The company pays. The captain buys these on the **Better gear for every boat** page of the **Shop** tab, which the boat gear stand on the quay also opens. They work from the next departure, on every boat the company sails.

| Part | Step 1, after contract 1 | Step 2, after contract 3 | What it does |
| --- | --- | --- | --- |
| Winch | Hydraulic winch, $700 | Twin-pump winch, $2,400 | Pulls 20% or 40% faster on Tin Minnow's net, line and gillnets, the Blue Heron's net and dredge, and the Northbound's pots |
| Engine | Rebuilt engine, $900 | Turbo diesel, $3,000 | 10% or 20% more top speed, on top of [tuning](Tune-The-Engine.md) |
| Pump | Big bilge pump, $400 | Twin bilge pumps, $1,200 | With both seams open, step 1 holds the water level and step 2 pumps her dry. The pump she comes with loses |
| Sonar | Color sonar, $500 | Twin-beam sonar, $1,600 | Sees wider and deeper, and names fish 20% or 40% sooner. It adds to the captain's own skills |

All eight cost $10,700. A crew that fishes well earns $1,000 to $1,800 a day.

## For yourself

Each player pays from their own wallet on the **Training** tab, also at the outfitter on the quay. They work at once for the next trip, and stay with the player on every boat.

| Step 1 | Step 2 | What it does |
| --- | --- | --- |
| Grip boots, $50 | Deck boots, $250 | A severe squall shoves you 20% or 40% less |
| Insulated coat, $75 | Survival suit, $350 | You are back on deck from the water 5 or 10 seconds sooner |
| Steel reel, $100 | Big-game reel, $500 | The rod winds 10% or 20% faster and its line takes 10% or 20% more |

## What it changes, measured

By the scripted crews in the checks. A haul also has steps by hand, which a better winch does not shorten.

| Work | As she came | Step 1 | Step 2 |
| --- | --- | --- | --- |
| Tin Minnow's whole net back on the drum | 76 s | 67 s | 60 s |
| One gillnet, with picking the fish | 129 s | 117 s | 108 s |
| Six longlines | 1,388 s | | 1,226 s |
| Closing the Blue Heron's net | 6.0 s | 5.0 s | 4.3 s |
| One crab pot, sea floor to rail | 40 s | 37 s | 36 s |
| Rod fish landed out of 100, by someone who eases one second late | 90 | 97 | 99 |
| Seconds for each of those fish | 8.6 | 7.4 | 6.6 |

## Good to know

- The money is spent for good. **Buy** asks once more, as for all boat gear.
- The Blue Heron's winch clock still starts at the same number of seconds. It counts down faster.
- A save with better gear in it does not open in an older version of the game. Older saves open as before.
- The sonar's history shows fish deeper than 15 m at 15 m.
- The parts look the same on the boat, and the reel looks the same on the rod.

## For developers

| Name | Where | Meaning |
| --- | --- | --- |
| `Installation.Winch2` to `Sonar3` | `Core/Commercial.cs` | The eight parts in the company's orders. Saved by number, so new items go at the end |
| `Works` | `Core/Refit.cs` | The four kinds of part: `Winch`, `Engine`, `Pump`, `Sonar` |
| `Upgrade` | `Core/Refit.cs` | One part for sale: `Item`, `Part`, `Step` (1 or 2), `Price` in dollars, `Opens` (contracts to clear first), `Name` and `Effect` for the shop. `All` is the list, `Of(item)` finds one, and `Before` is the step that must be owned first |
| `Refit` | `Core/Refit.cs` | The step of each part, 0 to 2. `Of(owns)` reads them from the company's orders |
| `Refit.Haul` | `Core/Refit.cs` | What every winch speed is multiplied by: 1, 1.2 or 1.4 |
| `Refit.Push` | `Core/Refit.cs` | What the engine's push is multiplied by: 1, 1.18 or 1.36. Drag grows with speed, so that is 10% or 20% more speed |
| `Refit.Drain` | `Core/Refit.cs` | Units of water the pump takes out in a tick: 3, 4 or 5. One open seam lets in 2 |
| `Refit.Sight` | `Core/Refit.cs` | Ranks added to each of the captain's three sonar skills: 0, 2 or 4 |
| `Trade.Refit` | `Core/Commercial.cs` | The same, for the company in the books |
| `Watch.Refit` | `Core/ShipWork.cs` | The same, for the trip that is under way. The host sets it on departure. `Watch.Reset` clears it, so practice has the boat as she was built. Guests read it from the company's report, to run the Blue Heron's winch clock at the right speed |
| `Watch.Boost` | `Core/Tuning.cs` | `Refit.Push` times the tuning. An overheated engine loses only the tuning. `Vessel.cs` multiplies the thrust by it |
| `NetGear.Haul`, `HeronWatch.WinchPace`, `NorthboundShip.Haul`, `CrabHaulHost.Haul`, `Pickup.haul` | `Core` | `Refit.Haul`, handed to each kind of gear |
| `Fitting.Small(refit)` | `Longline/Core/Fitting.cs` | Tin Minnow's line kit with the running speeds `Run`, `Boost` and `WeightRun` multiplied by `Refit.Haul` |
| `drain` in `Bilge.Step` | `Core/Danger.cs` | `Refit.Drain` |
| `Gear` | `Core/Training.cs` | What a player owns, saved as bits in `Training.Kit` |
| `CrewGear` | `Core/Training.cs` | One thing for sale to a player: `Item`, `After` (what they must own first), `Price`, `Name`, `Effect`. `All` is the list, and `Of(item)` finds one |
| `Training.ReelStep` | `Core/Training.cs` | 0, 1 or 2: the reel this player has |
| `Training.LineRank` | `Core/Training.cs` | Ranks of line strength, 5% each: the Light touch skill, plus 2 for each step of the reel |
| `Training.Crank` | `Core/Training.cs` | What the winding speed of the rod is multiplied by: 1, 1.1 or 1.2. The `crank` of `FishFight.Step` |
| `Training.Shove` | `Core/Training.cs` | Share of a severe squall's shove that reaches the player: 1, 0.8 or 0.6 |
| `Training.Warmth` | `Core/Training.cs` | Ticks sooner that the player is back on deck: 0, 250 or 500, at 50 a second |
| `Upgrades`, `UpgradePage`, `BuyButton` | `Runtime/SeaTrial.Shop.cs` | The page's place in the shop, the page, and the button that asks twice, shared with the posters |

To change a price or an effect, change its line in `Upgrade.All` or `CrewGear.All`. The words in `Effect` do not follow the numbers in `Refit` and `Training`, so change both.

Tests: `UpgradePurchase`, `CrewGearPurchase`, `ReelFight`, `UpgradeHaul` and `UpgradeEffects` in `UpgradeScenarios.cs`, and `BetterWinch` in `DeckKitScenarios.cs`. `MenuImages` takes a picture of the page in Unity.
