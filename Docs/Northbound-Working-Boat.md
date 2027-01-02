# Northbound as a working crab boat

The 34 m Northbound sails in the main game. She sets and lifts crab pots, keeps the crab alive in four live wells, and sells it. In Gull Inlet they are Jonah crab, and in the White Shelf king crab, see [Fish places](Fish-Places.md).

**Status:** merged with the combined update (PR 39). Its Edit Mode tests, her Play Mode test, the Windows builds and the scripted two-window trip passed. Nobody has played her with a keyboard yet, and her frame rate has not been measured.

## Try her

1. Make her model once. Run `python Tools/Northbound/R6/FBX/Unpack.py`, then **Minnow → Northbound → Generate and open walkable ship** in Unity and choose the `Ready/Full` folder. Her model is too large for the repository. Everyone who plays needs it in their game: without it, a company that owns her cannot be opened or joined, and the start screen says why. A guest without it gets in for a moment before the game sends them back.
2. Run **Minnow → 1  Generate and open Sea Trial**. Without step 1 it warns, and she is left out of the start screen and the shop.
3. Press Play and choose **Practice / Host Northbound**. Others choose **Join Northbound**, at UDP port 7777.

In a company she costs $5,200 after four cleared contracts. The quickest way is **Host test company**: tick **Northbound** in the [test menu](Test-Menu.md) at the pier, then depart. At sea the same menu can ripen every pot in the water, so nobody has to wait four minutes.

A company that owns both the Blue Heron and the Northbound always goes out with the one that catches the fish of the signed contract, and the desk shows only that one (`Contracts.OnlyBoat`). Nothing the other caught would count. The captain picks where either may go: in contract one, in contracts from before only their own fish counted, and where neither boat catches the fish. Until they pick, the game does (`Contracts.ForHeron`), and it forgets the pick when that contract is done. The pick is not saved, so after a reload the game chooses again. Tin Minnow's net and line kit fit neither.

In port she lies at the quay with her stern at the gangway. The crew boards through the gap in her stern rail. [Harbor on foot](Harbor-1.7.md) explains walking there.

On the bridge, beside the red mug, is [a button that nobody should press](Rave.md).

## One catch, start to finish

| Step | Where | Key |
| --- | --- | --- |
| Steer to a crab ground and stop under 3 knots | Bridge | E, W and S, A and D |
| Put a pot on the launcher | Winch controls or the starboard rail | E |
| If somebody has time, hang [bait](Bait.md) in it. Then it fills half again as fast | Bait bench at the port rail, then the pot | LMB, E |
| Tip it over the rail | Winch and rail together | Hold LMB at the winch, RMB at the rail |
| Let it soak. A pot on a crab ground is full after four minutes, one with bait after 2:40 | | |
| Come back within 12 m of the buoy and start the lift | Winch or rail | E |
| Throw the hook and pull in the buoy line | Rail | Hold RMB |
| Lead the line into the hauler | Rail | E |
| Haul. Then brake, pull the pot over the table, and let go to lower it | Winch, with RMB at the rail | LMB |
| Shut the table latch | Rail | E |
| Throw back small crab, and females, which carry dark eggs under the tail. In your hand a crab shows its belly | Sorting table | Look at one from behind, hold LMB, swing to starboard and let go |
| Pack the big males into a basket | Sorting table | E |
| Lower it through the intake hatch, and take it below | Hatch forward of the table, then the sorting room | E |
| Set the basket in a live well and latch it. Only latched baskets are sold | Live wells | E, then E |

**G** puts a basket down. **E** picks it up again, and comes before a new pot, the crab on the table or a jar of bait (`NorthboundShip.Context`). With a pot at the rail, E at the pot controls works the pot. If nobody stands at one of the two pot stations, the person at the other works both, so one player can do it all.

The intake hatch is also a way down. Jump at it from the deck, from up to 1 m away, or 1.5 m at a run, and you drop through its chute and land on your feet in the sorting room. It works at sea, also when the deck drops away on a wave, and in port. Somebody thrown in at sea lands lying down. In port nobody lies down after a throw, on the quay or here, so there they land on their feet too. The ladder is the way back up.

What can go wrong:

- A crab turns its claws toward a hand. Taken from the front, or held for 2.5 seconds, it pinches, and that hand can grab nothing for just over a second.
- The wells hold sixteen baskets, four side by side in each. With all of them in use no more pots can be lifted. No crew has time for that many in a day.
- When several buoys are in reach, the readout shows the fullest pot, and that one comes up.
- A pot without a catch comes up empty on every screen. `NorthboundShip.Laden` says whether there is crab in the pot on its way up. Guests get it as bit 4 of the flags in the deck packet, whose size stays the same.
- Let go of LMB after the haul. The brake needs a new press.
- Above 3 knots the pot stops until the boat slows down.
- A pot that is not braked in time swings past the table. After 20 seconds it hangs over the water again for another try.
- Crab that was in a well loses half its value after 60 seconds without moving water. Water gives the time back at the same rate, but a lost grade stays lost. While a basket is dry the readout says "Crab needs water: half price in 40 s" (`CrabGuide.Dry`; `left` is the seconds until then).
- The return pipe of the wells blocks once a trip. Clear it at the valve beside them.
- An overheated engine trips the breaker. The winch and the wells stop until someone resets it in the engine room.

## Throwing crab back

Real crews may keep only big males. In an [Alaskan pot study](https://www.adfg.alaska.gov/static/home/library/PDFs/afrb/pengv5n2.pdf) most crab in the pots were too small or female. So every pot brings some that go over the side before E packs the rest. They are as few for a pot of eighty as they were for one of twenty. The hand can't take a keeper, so nobody throws money away by mistake.

The rules are `CrabTable` in [SortTable.cs](../Assets/Minnow/Core/SortTable.cs). The hand itself is the one of the [shrimp table](Shrimp.md#names-and-values).

| Name | Value | Meaning |
| --- | --- | --- |
| `CrabTable.Most` | 6 | Throwbacks from a full pot. Trial. A real pot has more of them than keepers, and that many would be a chore |
| `Load(keepers, mix)` | 6 for a full pot, fewer for less, rounded up | Puts them on the table. `mix` spreads them differently for each pot |
| `Female(k)` | every second one | Which throwbacks are females. The others are small males |
| `Top` | 0.96 m | Height of the layer of keepers they lie on. The table is at 0.9 |
| `Left`, `Right`, `Aft`, `Fore` | 2, 3.35, 19.3, 20.95 | Part of the table a hand can reach, model metres. What crosses `Right` goes over the starboard side |
| `sea` | 5.6 | Outside the starboard rail, where a thrown one is gone |
| `At(feet)`, `Aim(feet, yaw, pitch)` | 1.3 m | Someone stands at the table and away from the pot controls, and the spot they look at |
| `ids` | | Who had each crew slot in the last tick, so that a newcomer's hand starts empty |
| `NorthboundShip.Back`, `Table` | | The throwbacks, and the keepers waiting on the table |
| `NorthboundShip.Bytes` | 6 more for each throwback | Length of the deck packet, 595 to 631 bytes |
| `CrabCrew.beat`, `holding`, `Clean` | | The scripted worker's ticks on one crab, whether that crab is in its hand, and its way of clearing the table |
| `NorthboundView.back`, `seen`, `ring`, `ringLook`, `free`, `hurt` | | The drawn throwbacks, which of them were drawn last frame, and the ring at your hand with its two colours |
| `NorthboundView.loose`, `circle` | 1, 0.7 and 0.58 in scale | The drawn keepers, and the shape of the ring. Sizes of a keeper, a female and a small male, all from the `KingCrab` model. The eighteen crab drawn in a basket are at 0.6 |
| `KingCrab`, `KingCrabFar`, `KingCrabEggs` | | The detailed crab, the simple one for keepers over about 1.5 m away and for baskets, and a female's broad flap with her eggs. A scene generated before they were added shows none on the table: generate Sea Trial again |
| `Dress`, `jonah`, `own` | | Puts the crab of this water aboard. `own`: the scene has `JonahCrab`, `JonahCrabFar` and `JonahCrabEggs`, a female's broad flap with her eggs. An older one shows the shrimp table's `TableCrab` with the king crab's eggs |
| `levels`, `near`, `far` | 0.2 | Switches a keeper between the two. The number is the share of the screen's height it fills |
| `who`, `away`, `way` | | Whoever holds a crab, the level direction from them to it, and how it is turned: nose up with the belly toward their eyes |
| `heardBack`, `heardPinch` | | Throwbacks and pinch of the last frame, for the splash and the slap |

## Values

**From the design:** price $5,200 after the fourth cleared contract, 20 boxes, four live wells, 10 power units, 20 crab and 100 kg in a basket, and half value after 60 seconds without water. The design had one basket in each well and $250 for a basket. Hers now holds 80 crab.

**Trial values, chosen here and easy to change:**

| Name | Value | Meaning |
| --- | --- | --- |
| `MarketFish.KingCrab`, `JonahCrab` price | $68, $1.30 | One crab, see [Prices](Prices.md). Contracts from older versions keep $12.50 |
| `Prices.Pack` of a Jonah crab | 20 | Crab that each one drawn stands for, so a basket holds 1,600 and brings $2,080. A king crab is one, so a basket brings $5,440 |
| `NorthboundShip.PerBasket`, `CommercialHold.LiveCount` | 80 | Crab drawn and booked in a full pot, and in the basket they are packed in. Each Jonah crab of them stands for 20 |
| `CommercialHold.Most` | 1,280 | Animals one hold, save or report can list: sixteen full baskets |
| `NorthboundShip.Wells` | 4 | Live wells aboard |
| `NorthboundShip.Baskets`, `CommercialHold.LiveSlots` | 16 | Places for baskets in those wells. Place `n` is in well `n % 4` |
| `NorthboundView.Seat(i)` | 80 by 84 cm apart | Where the basket at place `i` stands. `well` and `spot`: which well, and which of its four places |
| `CrabGuide.Spot(place)` | "1a" to "4d" | Name of a place in the prompts and on the pay sheet: the well, and which of its four baskets |
| `NorthboundShip.PotCount` | 4 | Pots aboard |
| `NorthboundShip.SoakTicks` | 4 minutes | Time to fill a pot on a crab ground |
| `NorthboundShip.PoorBottom` | 5 | How many times slower a pot fills anywhere else |
| `NorthboundShip.BuoyReach` | 12 m | How close the buoy must be to lift its pot |
| `NorthboundShip.WorkSpeed` | 1.6 m/s | Fastest speed for pot work |
| `NorthboundShip.BlockAt` | 1 to 3 minutes | Running water before the return pipe blocks. The day's seed picks it |
| `CrabGround.All` | 3 grounds | Name, position and crab on each. 480, 640 and 800 crab a day, 1,920 in all. The same in the White Shelf |
| `CrabGround.Radius` | 45 m | Size of a ground. The panel at the top right shows the way to the nearest one, and to the best buoy |
| `NorthboundHull.DryKg` | 380 t | Her weight. The model gives no displacement, so this comes from her size and waterline |
| `NorthboundHull.Thrust`, `DragScale` | 150 kN, 0.35 | Together about 10 knots |
| `NorthboundHull.rim` | 0.98 m | Top of the hatch opening above the deck, which is why it takes a jump. Around the hatch it is also all that a jump has to clear, in place of the 1.1 m `Rail` elsewhere |
| `Motor.ChutePull` | 3 m/s | How fast the sides of the chute bring a falling person to its middle |
| `NorthboundHull.RudderForce`, `YawDamping`, `Inertia` | 45 kN, 45, (99, 102, 9.6) | How she turns, pitches and rolls |

Not built: nothing aboard fills her 20 boxes yet, and ice does not form on her. The live tank practice counts Reserve Air as a backup, and she does not have it yet. Two power units are kept free for heating against ice.

She needs four cleared contracts, which a company reaches by signing [generated contracts](Contracts.md). `NorthboundCareer` plays an ordinary company from its first day to buying her and clearing a crab contract. The contract generator asks a company with her for crab, see [what a day brings](#what-a-day-brings) for how much.

## What a day brings

A good day should bring more than one on the Blue Heron, because the Northbound is the bigger and later boat. Up to version 52 a pot held 20 crab at $12.50 and four baskets filled her, which was $1,000 a day. Now a pot holds 1,600 Jonah crab at $1.30 or 80 king crab at $68, and time is what ends the day.

Scripted, with two players who never miss. The way out and home is sailed, and the boat is put beside each school or buoy, so a real crew brings less on both boats. `dotnet run -c Release --project Tools/CampaignTrial -- day` prints the whole table.

| Boat | Ground | Landed | Sold |
| --- | --- | --- | --- |
| Northbound | East hole, Gull Inlet | 7 baskets in 12.8 min, the day is over | $14,560 |
| Northbound | Blue reach, Gull Inlet | 6 baskets in 11.6 min, the day is over | $12,480 |
| Northbound | Priest bank, White Shelf | 4 baskets in 8.8 min, the day is over | $21,760 |
| Northbound | Outer shelf, White Shelf | 3 baskets in 7.6 min, the day is over | $16,320 |
| Blue Heron, herring | Gull Inlet | 5 schools, without the way between them, with the bench games | $4,460 to $4,620 |
| Blue Heron, mackerel | Gull Inlet | The same | $3,240 to $3,550 |
| Blue Heron, scallops | One row of beds | 64 bags of 40 | $3,070 |

New crab contracts follow these numbers. For contract five a crew of two is asked for about $5,250 a day in Gull Inlet and $6,720 on the White Shelf, a crew of four for $7,500 and $9,600, and nobody for more than $8,750 and $11,200. A contract that is already signed keeps its quota.

More hands and [bait](Bait.md) bring more than this, because the script uses no bait and lifts the next pot only when the last basket is in its well.

## How it fits together

| File | What it holds |
| --- | --- |
| [NorthboundHull.cs](../Assets/Minnow/Core/NorthboundHull.cs) | Where every working place is, how she floats, and where a person can stand |
| [NorthboundMap.cs](../Assets/Minnow/Core/NorthboundMap.cs) | Footing on every 5 cm of the real ship. [DeckMap.py](../Tools/Northbound/R6/DeckMap.py) writes it. Run that again when the ship changes. It keeps each stair as wide at both ends as at its narrowest place, so nobody walks along its side into a dead end |
| [NorthboundShip.cs](../Assets/Minnow/Core/NorthboundShip.cs) | Pots, crab, baskets, wells, power, prompts and the packet guests read |
| [Bait.cs](../Assets/Minnow/Core/Bait.cs) | The bench where [bait](Bait.md) is chopped, and hanging it in the pot |
| [CrabWater.cs](../Assets/Minnow/Core/CrabWater.cs) | The 60 second water clock, now shared with the live tank practice |
| [CrabCrew.cs](../Assets/Minnow/Core/CrabCrew.cs) | A scripted worker for the tests, never part of normal play |
| [SeaTrial.Northbound.cs](../Assets/Minnow/Runtime/SeaTrial.Northbound.cs) | Keys, prompts, readouts and her state between players. SeaTrial.Heron.cs changes boats and calls it |
| [NorthboundView.cs](../Assets/Minnow/Runtime/Northbound/NorthboundView.cs) | Draws the ship, the pot, buoys, baskets and wells |
| [NorthboundFit.cs](../Assets/Minnow/Runtime/Northbound/NorthboundFit.cs) | Places the detailed buttons, levers, lamps, crane, hauler, landing boom, stowed pots, round windows, hauler rope, furniture and engine end, and says which plain shapes of the ship model they replace |
| [NorthboundShipScenarios.cs](../Assets/Minnow/Tests/NorthboundShipScenarios.cs) | The tests |

The names a change is most likely to need:

| Name | Meaning |
| --- | --- |
| `practiceBoat` | The bigger boat hosted or joined for practice. Tin Minnow in every other game |
| `BoatFor(company, choice)` | The boat that sails next. `choice` is the captain's pick at the desk, or else the game's, see `NextRail` |
| `Contracts.OnlyBoat(c)` | The one big boat whose catch counts toward contract `c`, or null where either may go |
| `Contracts.ForHeron(c, pick)` | Whether the Blue Heron goes out for contract `c`. False is the Northbound. `pick` is what the captain of both chose, and only counts where either may go. Without it, what the game picks by itself |
| `NorthboundHull.Rollers` | The bottom of the open chute, 1.79 m below the main deck, in its middle |
| `NorthboundHull.Receiver` | The floor beside it, where somebody who came down the chute ends up |
| `NorthboundHull.Chute(p)` | Whether feet at `p` are in the chute, or at most 1.7 m above the deck over it. A jump goes 1.3 m up, and higher on a wave |
| `NorthboundHull.Slide(ref p, drop, pull, thrown)` | Holds whoever is in the chute or jumps over it, and takes them one step along it. `thrown` says that a crewmate threw them: they are only held on the way down. `p` is their feet, `drop` the step's change of height and `pull` the most they move sideways in it, all in metres |
| `priorChute` | The player was falling down the chute in the last frame, so the screen blinks once when they land, as on the ladders |
| `HasNorthbound` | Her model was generated with this scene |
| `ShipView.northbound` | That model, saved by the walkable ship's generator |
| `Crab` | Her working deck: the real one on the host, the newest packet on a guest |
| `crabEpoch`, `crabTick` | Trial and tick of that packet. Older ones are ignored |
| `NorthboundView.Chart`, `ShipView.BridgeChart` | The chart screen on her bridge. The model's own picture on it is a fixed drawing, so the game always covers it |
| `ShowBridgeChart`, `bridgePicture` | Puts the crew's live chart on that screen while you stand on the bridge at sea, and a dark screen otherwise. `show` says which, `picture` is what goes on |
| `NorthboundView.follow` | .08 s, the time over which a guest's pot moves from one packet to the next |
| `NorthboundPracticeProtocol` = 721 | Network version of her practice |

On screen the pot and the moving table are the ones from the [pot practice](Crab-Pots-2.0.md). The pot is Astra's CrabPot model, or a plain frame if the scene was generated before it. The table, its bed, the rams, hauling block, buoys, crab baskets and signal lamps are detailed models from `Tools/Quay`, and the pot practice keeps plain shapes. The guide's lamp stands on a post beside the table. A player who carries a basket sees their gloves on its sides, through `FishView.HoldLoad` like the Blue Heron's crates. The model's own still pot, line, table and six figures are hidden. The pot passes about 30 cm through the hauler block beside the table, because the practice was measured without that block.

`Deck.Boat` says which boat sails. `Deck.Pick(tin, heron, northbound)` gives the value for that boat. `Deck.Big` is true on both bigger boats.

In the company's books a basket is up to 80 crab in slot 20 to 35, `CommercialHold.LiveSlot` onwards, and does not use a box place. Slots 20 to 23 are the first place in each well, as in older saves. Its price comes from the [price list](Prices.md#old-saves) of its contract, so every old day still adds up. `CargoItem.Ice` of a crab is the tick its grade was lost, or -1. The save layout did not change, so older saves still open. An older build cannot open a save that holds crab or the Northbound, and a build from before baskets of 80 cannot open one with crab sold since.

## Hull damage

A hard knock leaves a dent where she was struck: sides, bow, stern or bottom. The dents stay until the trip ends or is reset. They are only drawn. Collision shapes, leaks, saves and money do not change. Only the Northbound shows them.

1. On the host, `Vessel.OnCollisionEnter` turns a collision with anything solid into a `HullHit`. `Watch.StrikeBottom` does the same when she runs aground at over 3 m/s, `Shoals.Hard`.
2. Any other threat calls `Watch.Strike(new HullHit(point, push, energy))` on the host. `point` is in deck metres, `push` is the way the thing moves seen from the boat, one metre long, and `energy` is in joules. `HullHit.From` works the energy out from speed and weight.
3. `HullBlows` keeps the list. The host sends the whole list after each hit and once a second, so a late joiner gets it too.
4. `NorthboundDents` bends copies of her hull meshes in every player's game. The same list gives the same dents. The work runs beside the game, so a dent appears about a second after the hit. All dents are made again after each hit, so with many of them it takes longer. `HullDent.Cores` limits this work to half the processor cores.

| Name | Value | Meaning |
| --- | --- | --- |
| `HullBlows.Least` | 100 kJ | Weaker hits leave no mark. About 1.4 knots square against a pier |
| `HullBlows.Together` | 1.5 m | Hits closer than this make one deeper dent |
| `HullBlows.Most` | 12 | Dents kept. After that a hit deepens the nearest one |
| `HullBlows.Largest` | 1 GJ | Top of the energy of one dent |
| `HullBlows.Revision` | | Rises with every change. Guests ignore older lists |
| `HullBlows.Last` | | Where the newest hit struck. Nothing reads it yet |
| `SeaTrial.bottomQuiet` | 3 s | After "Hull struck", another dent is not heard for this long |
| `SeaTrial.scrapeQuiet` | 3 s | After "Keel strikes bottom", the scrape is not heard again for this long. The caption still shows |
| `Vessel.strikes` | | Time and place of each dent of the last second. A contact within 3 m of one counts as the same hit |
| `Vessel.before` | | Her pose and speed just before a contact |
| `NorthboundDents.shown`, `worked` | | Hits that should be on screen, and hits of the newest work. When they differ, the finished work is dropped |
| `NorthboundDents.Near` | 7 m | Meshes farther than this from every hit are left alone |
| `NorthboundDents.Wide`, `High` | 512, 256 | Size of the scraped paint picture of one dent |

The shape of a dent has its own values, listed in [Tools/HullDamage](../Tools/HullDamage/README.md) with a way to draw it without Unity. The scraped paint uses a material that the walkable ship's generator saves. A ship generated before it shows no dents and logs a warning.

## Check

`dotnet run -c Release --project Tools/Checks -- only Hull` checks the dents. In Play Mode, `HullDamageSmoke` backs her into a wall.

`dotnet run -c Release --project Tools/Checks -- only Northbound`

`NorthboundCrew` there works one pot from the launcher to a live well with two scripted players, one of them seeing late packets. `NorthboundChute` jumps into the chute from three sides, lying still, in waves and in port, throws people in, and checks that nobody gets in without a jump.

For Unity, build the Windows development player and run `python Tools/HeronTrip/pair.py --boat northbound --exe Build/SeaTrial/Minnow.exe`. Two windows do the same trip over the network, then the script compares them and saves pictures in `Build/HeronTrip`. It places the boat on the ground and presses no keys, so the keyboard still needs a person. In Play Mode, `TestMenuSmoke.NorthboundSailsAndSellsInTestCompany` checks the change of boat at the dock, how she floats, and the sale of a basket.
