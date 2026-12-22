# Generated contracts

Contract one is always the same. From contract two, the game writes three offers for the crew to choose from. This page is for anyone adding a region, a fish or a threat.

**Status:** the generator and the region switch are in the code and pass the portable checks. The company game does not use them yet, so nothing changes for players. Signing an offer, saving it and sailing to Bell Bank come next.

## How an offer is made

`Contracts.Offers` uses the company's saved id and the contract number as its seed. Every computer gets the same offers, and they are the same after a reload.

1. List every open region with every catch it holds, and drop those the company has no gear for and cannot buy gear for.
2. Pick three. The first needs no purchase. The others prefer a new region, then a new fish.
3. Give each one 2 to 4 days, weather from the region's list, and at most one threat.
4. Set the quota from the design's curve: $1,200, $1,600, $2,300, $3,200 and $4,400 for four crew and three days, then 10% more each time. Crew size changes it as before, and so does the number of days.
5. Lower the quota if it is above seven eighths of what the gear brings on good days. Contract one asks up to 87% of a full Tin Minnow, so no offer asks for a larger share than that. This changes no price.

Every sale counts toward the quota, whichever fish the buyer asked for.

## Add a region

1. Add a number at the end of `RegionId` in [Region.cs](../Assets/Minnow/Core/Region.cs).
2. Add its row to `Region.All`. Leave `Open` false until a crew can sail there.
3. Write its water as an `IPracticeWater`, as [BellWater.cs](../Assets/Minnow/Core/BellWater.cs) does. Keep the pier at `Harbor.Berth`.
4. Add its line to `Fill` in [Region.Water.cs](../Assets/Minnow/Core/Region.Water.cs).
5. If the water file uses types from `Grounds.cs` or `BellWater.cs`, exclude it in `Tools/Operations/Operations.csproj`, which builds an older `Grounds.cs`.

`Region.Use(id)` moves the main game there. Depth, coast, swimmers, schools and the chart follow it.

## Add a catch

Add a row to `CatchPlan.All` in [Contracts.cs](../Assets/Minnow/Core/Contracts.cs), and the fish to each region that holds it. `Day` must be what a normal crew can really bring home, because quotas are set from it.

## Add a threat

Add a number at the end of `ThreatKind`, and a `ThreatRule` to the regions the design gives it. Leave `Ready` false until it works in the main game.

## Names and values

| Name | Where | Meaning |
| --- | --- | --- |
| `Region.Id`, `Code`, `Name` | Region.cs | Number used in saves, fixed text name, and the name players see |
| `Region.From` | Region.cs | First contract that may go there |
| `Region.Open` | Region.cs | False keeps the region out of the offers |
| `Region.Fish`, `Weather`, `Threats` | Region.cs | What its contracts can ask for or meet |
| `Region.Now` | Region.cs | Region the main game is in |
| `Region.Coast` | Region.cs | Metres to the nearest shore. Null in Gull Inlet |
| `Region.Water` | Region.Water.cs | The region's water. Null in Gull Inlet |
| `ThreatRule.Kind`, `Fish`, `Ready` | Region.cs | The threat, the only contracts that meet it, and whether it is finished |
| `CatchPlan.Fish`, `Gear` | Contracts.cs | The fish, and the gear's name |
| `CatchPlan.Day` | Contracts.cs | Dollars from one good day at fresh prices |
| `CatchPlan.Buy`, `Heron` | Contracts.cs | Gear or boat to buy first, and whether it needs the Blue Heron |
| `Contract.Region`, `Fish`, `Days`, `Target`, `Weather`, `Threat` | Contracts.cs | What the crew signs |
| `Contracts.Offered`, `Shortest`, `Longest` | Contracts.cs | Offers on the desk, and fewest and most days |
| `Contracts.DaySeed` | Contracts.cs | Picks a day's seed so its squall suits the weather |
| `IPracticeWater.Clearance`, `Open`, `Banks`, `Bottom`, `Herring` | BellWater.cs | Distance to shore, the day's schools, chart names, and longline and net grounds |

| `CatchPlan` | Dollars a day | From |
| --- | --- | --- |
| Rods, mackerel | 600 | Six boxes of four at $25 |
| Net, herring | 900 | Two full sets of 12 at $37.50 |
| Longline kit, cod or halibut | 640 | An estimate. The scripted crew landed 15 fish in six sets, so two boxes of cod and four of rod fish |
| Blue Heron, mackerel | 1,200 | Twelve boxes |
| Blue Heron, herring | 1,800 | Twelve boxes |
| Northbound, king crab | 1,000 | Four live baskets of 20 at $12.50 |

| `TripWeather` | Meaning |
| --- | --- |
| Unsettled | As before: a squall on four days in five |
| Fair | No squall |
| Rough | A strong squall every day |
| Freezing | Unsettled, and spray freezes to the boat |

## Checks

`dotnet run -c Release --project Tools/Checks -- only Contract` and `only Region`.
