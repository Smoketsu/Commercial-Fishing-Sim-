# Northbound as a working crab boat

The 34 m Northbound is getting her place in the main game: she sails, sets and lifts crab pots, keeps king crab alive in four live wells, and sells it.

**Status:** this first part is the rules only, tested without Unity. She cannot be chosen in the game yet. The second part adds her model, controls, screens and the shop button.

## One catch, start to finish

| Step | Where | Key |
| --- | --- | --- |
| Steer to a crab ground and stop under 3 knots | Bridge | E, W and S, A and D |
| Put a pot on the launcher | Winch controls or the starboard rail | E |
| Tip it over the rail | Winch and rail together | Hold LMB at the winch, RMB at the rail |
| Let it soak. A pot on a crab ground is full after four minutes | | |
| Come back within 12 m of the buoy and start the lift | Winch or rail | E |
| Throw the hook and pull in the buoy line | Rail | Hold RMB |
| Lead the line into the hauler | Rail | E |
| Haul. Then brake, pull the pot over the table, and let go to lower it | Winch, with RMB at the rail | LMB |
| Shut the table latch | Rail | E |
| Sort the crab into a basket | Sorting table | E |
| Lower it through the intake hatch, and take it below | Hatch forward of the table, then the sorting room | E |
| Set the basket in a live well and latch it. Only latched baskets are sold | Live wells | E, then E |

**G** puts a basket down. If nobody stands at one of the two pot stations, the person at the other works both, so one player can do it all.

What can go wrong:

- With all four baskets in use no more pots can be lifted.
- When several buoys are in reach, the readout shows the fullest pot, and that one comes up.
- Let go of LMB after the haul. The brake needs a new press.
- Above 3 knots the pot stops until the boat slows down.
- A pot that is not braked in time swings past the table. After 20 seconds it hangs over the water again for another try.
- Crab that was in a well loses half its value after 60 seconds without moving water. Water gives the time back at the same rate, but a lost grade stays lost.
- The return pipe of the wells blocks once a trip. Clear it at the valve beside them.
- An overheated engine trips the breaker. The winch and the wells stop until someone resets it in the engine room.

## Values

**From the design:** price $5,200 after the fourth cleared contract, 20 boxes, four live baskets, 10 power units, 20 crab and 100 kg in a basket worth $250, and half value after 60 seconds without water.

**Trial values, chosen here and easy to change:**

| Name | Value | Meaning |
| --- | --- | --- |
| `MarketFish.KingCrab` price | $12.50 | One crab. It makes the design's $250 basket |
| `NorthboundShip.PotCount` | 4 | Pots aboard |
| `NorthboundShip.SoakTicks` | 4 minutes | Time to fill a pot on a crab ground |
| `NorthboundShip.PoorBottom` | 5 | How many times slower a pot fills anywhere else |
| `NorthboundShip.BuoyReach` | 12 m | How close the buoy must be to lift its pot |
| `NorthboundShip.WorkSpeed` | 1.6 m/s | Fastest speed for pot work |
| `NorthboundShip.BlockAt` | 1 to 3 minutes | Running water before the return pipe blocks. The day's seed picks it |
| `CrabGround.All` | 3 grounds | Name, position and crab on each. 60, 80 and 100 crab a day |
| `CrabGround.Radius` | 45 m | Size of a ground |
| `NorthboundHull.DryKg` | 380 t | Her weight. The model gives no displacement, so this comes from her size and waterline |
| `NorthboundHull.Thrust`, `DragScale` | 150 kN, 0.35 | Together about 10 knots |
| `NorthboundHull.RudderForce`, `YawDamping`, `Inertia` | 45 kN, 45, (99, 102, 9.6) | How she turns, pitches and rolls |

Not built: nothing aboard fills her 20 boxes yet, bait is free and always ready, and ice does not form on her. The live tank practice counts Reserve Air as a backup, and she does not have it yet. Two power units are kept free for heating against ice.

She needs four cleared contracts, which a company can reach now that it signs its own. The second part needs a test that buys her through the normal shop, and a king crab row in `CatchPlan.All` so that contracts can ask for crab.

One balance point to decide: four baskets are at most $1,000 a day, and a Blue Heron with twelve boxes of herring brings $1,800 for a boat that costs a third as much.

## How it fits together

| File | What it holds |
| --- | --- |
| [NorthboundHull.cs](../Assets/Minnow/Core/NorthboundHull.cs) | Where every working place is, how she floats, and where a person can stand |
| [NorthboundMap.cs](../Assets/Minnow/Core/NorthboundMap.cs) | Footing on every 5 cm of the real ship. [DeckMap.py](../Tools/Northbound/R6/DeckMap.py) writes it. Run that again when the ship changes |
| [NorthboundShip.cs](../Assets/Minnow/Core/NorthboundShip.cs) | Pots, crab, baskets, wells, power, prompts and the packet guests read |
| [CrabWater.cs](../Assets/Minnow/Core/CrabWater.cs) | The 60 second water clock, now shared with the live tank practice |
| [NorthboundShipScenarios.cs](../Assets/Minnow/Tests/NorthboundShipScenarios.cs) | The tests |

`Deck.Boat` says which boat sails. `Deck.Pick(tin, heron, northbound)` gives the value for that boat. `Deck.Big` is true on both bigger boats.

In the company's books a basket is up to 20 crab in slot 20 to 23, `CommercialHold.LiveSlot` onwards, and does not use a box place. `CargoItem.Ice` of a crab is the tick its grade was lost, or -1. The save layout did not change, so older saves still open. An older build cannot open a save that holds crab or the Northbound.

## Check

`dotnet run -c Release --project Tools/Checks -- only Northbound`
