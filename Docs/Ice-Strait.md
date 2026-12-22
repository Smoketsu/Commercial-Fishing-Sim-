# Ice Strait

A cold sound between two coasts, split by Anvil Island. The wind blows in from the open east at 070°. The region is contract-ready water: coast, depth, shelter, icebergs and fish. It stays off the contract desk (`Open` is false) until its scenery and ice buildup are in the game.

**Status:** passes the portable checks. Not run in Unity yet, and nothing in the game sails here.

![Chart of Ice Strait. Pink water takes the full wind and blue water is sheltered.](IceStrait/Chart.png)

Pink water takes the wind, blue water is sheltered. Pale circles are icebergs stuck on the bottom.

## The choice it gives a crew

| Way out to the east | Length | Wind |
| --- | --- | --- |
| North channel | Shorter | Open water nearly all the way, so the most spray |
| South channel | Longer | Mostly behind Anvil Island and Cold Cape |

Stillwater Cove, off the south channel, is nearly calm. A crew can clear ice there. It is also a refuge for the tsunami the design plans for this region, which is not built.

## Fish

Existing species at their existing prices. Every ground is stocked fresh each day.

| Fish | Gear | Where |
| --- | --- | --- |
| Mackerel | Rods | Six schools, most of them near sheltered water |
| Herring | Nets | Five grounds, all in the wind |
| Cod, halibut | Longline | Three and two grounds. Halibut lie in the trench and the East hole |

## Names and values

All in [IceStrait.cs](../Assets/Minnow/Core/IceStrait.cs). Distances are metres.

| Name | Meaning |
| --- | --- |
| `Id` | Region code, `q4.ice-strait.01` |
| `Width`, `Height` | Chart size, 2000 by 1500. Its edges are closed |
| `WindFrom` | Compass degrees the wind and swell come from, 70 |
| `Fetch` | Open water upwind that gives the full sea, 800 |
| `P(e,n)`, `EN(p)` | Chart metres east and north of the south-west corner to a world point, and back |
| `Land` | Outlines of the south shore, north shore, Anvil Island, pier and shed |
| `Bergs` | Icebergs: `Point`, `Radius` at the water and `Tall`, the height above it |
| `Names`, `Routes` | The two channels and the way into the cove, as turning points |
| `Cove` | Middle of Stillwater Cove |
| `Banks`, `Herring`, `Bottom` | Rod, net and longline grounds, in the same form as Gull Inlet's |
| `Mackerel` | Fish in each mackerel school on a new day, 24 |
| `Shallow` | Least depth away from the shores, 20 |
| `Clearance(p)` | Distance to the nearest coast, iceberg or chart edge. Negative inside one |
| `Depth(p)` | Depth. A trench runs along the north channel and widens in the east, to about 55 |
| `Leg(a,b,pad)` | Whether a hull `pad` wide each side can go straight from a to b |
| `Beam(a,b,depth)` | Whether a sounder at a sees a target that deep at b |
| `Exposure(p)` | 0 behind land, 1 with `Fetch` of open water upwind |
| `Open(seed)` | The day's schools for a trip seed |
| `Move(sea,boat,throttle,speed)` | Moves the schools one tick. A loud or fast boat scares those within 32 |

## Checks

`dotnet run -c Release --project Tools/Checks -- only IceStrait`

They cover both channels and the cove being wide enough, depth matching the coast, the north channel being shorter and windier, the cove being calm, every school staying afloat and off land for a minute, rods ignoring net and bottom fish, and the region switch.
