# Lantern Row: the bar, the casino and Madam Pearl's

A pier at the south end of the Gull Inlet quay with three places to lose your wages. Close the desk with **Esc**, walk past the boats board and turn right. The board over the boards says LANTERN ROW.

Walk up to a counter and press **E** for its menu, then a number key. **E** again, or walking away, closes it. Everything is paid from your own wallet, never with company money, and the places open after payday, like the outfitter. Nothing here is needed to fish, and nothing makes you better at it.

| Place | Where to stand | What it sells |
| --- | --- | --- |
| **The Soggy Gull**, the bar | The middle of the counter | **1** a pint, $4. **2** a round, $4 for each crew mate in the bar who can still drink. If that changes as you press, nothing is sold and the menu shows the new price. **3** Bilgewater, $12, which makes you as drunk as the bar allows at once. |
| **The Lucky Lobster**, the casino | The middle one of the three slot machines | **1** to **3** one pull for $5, $20 or $50 |
| | The roulette table | **1** red, **2** black, **3** the green zero, **4** changes the stake between $5, $20 and $50 |
| **Madam Pearl's** | Her front door | **1** an evening in, $40. The door shuts behind you, the screen goes dark for six seconds and tells you how the evening went, and you come out sober. |

- The pint works like the can from the [break menu](Breaks.md): the view rolls and your steps wander for 90 seconds a beer, and you are cut off at three. The can from the break menu is still free. The bar sells company, the round and the Bilgewater.
- Madam Pearl's is a joke, not a show. Her door stays shut, nobody sees inside, and the evenings are about dominoes, soup and knitting.
- Three women in 1940s dresses stand outside her house. They turn to whoever comes near, wave, salute or pat a tower of hair, and call out to passing fishermen. They sell nothing and there is no key to press.
- All money is the game's own. There is nothing to buy with real money.

## The odds

The reels have ten places each: three boots, three herrings, two cod, a crab and a lobster.

| Reels | Pays, in stakes |
| --- | --- |
| Three lobsters, crabs, cod, herrings, boots | 100, 50, 24, 8, 2 |
| Two lobsters, two herrings | 4, 1 |

A machine pays back 90.9 cents of a dollar over time. The wheel has 37 pockets and one zero. Red and black pay 2 stakes and zero pays 36, which is 97.3 cents of a dollar. `RowOdds` in the checks counts both, so a change to the reels or the prizes shows up there.

The reels and the ball take three seconds. The host books the result at once, but the counter shows a win only when they have stopped.

## What the others see and hear

Crew mates hear the machine, the ball and the door. Someone who is at Madam Pearl's is out of sight until they come out. When the captain departs, everyone is brought aboard from wherever they are. The host saves each order before anyone sees what it brought. If a save fails, play stops with **TRY AGAIN** on the host's desk, and the same result shows once when the save has gone through. A host who leaves instead goes back to what is on the disk. That is the last save, without the order, unless the disk took it and only failed to say so. Someone who drops out before the retry has paid all the same, but does not get the drink or see the result.

Money that only moves between wallets does not raise the company's `Revision` (`purse` in `Payday.Commit`). So the desk does not blink for the others each time someone plays, and the captain can depart. A guest captain who buys gear in the same instant may have to press again, because that order also checks `Generation`. Dice on the quay work the same way.

| Name | Where | Meaning |
| --- | --- | --- |
| `purse` | `Payday.Commit` | Only wallets changed, so `Revision` stays |
| `owed` | `Payday.Once` | What a payment brings, kept back while its save has not gone through. `Payday.Retry` does it |
| `price` | `Watch.BuyRound` | Dollars for the round on the buyer's screen. The order is refused when the round now costs something else |
| `roundPrice` | SeaTrial.Row.cs | The same, as last drawn. 0 when nobody can drink |
| `limit` | `LanternRow.Floor` | Nothing higher counts as floor. Under the porch the pier goes on |
| `Synced` | SeaTrial.Payday.cs | What the newest snapshot and company report together allow |
| `ShownScreen` | SeaTrial.Payday.cs | The same for the picture: still the desk while the two arrive apart in port |
| `ScreenState` | SeaTrial.Payday.cs | The same for keys, mouse and signs: `ShownScreen` while this player walks the quay, otherwise `Synced` |

## For developers

`Core/LanternRow.cs` holds the places, walls, prices, odds and host rules. `InletArt.Row.cs` draws them. Lengths are metres from `Harbor.Berth`, and a tick is 1/50 second.

| Name in `LanternRow` | Meaning |
| --- | --- |
| `Front`, `Back` | Street side and water side of every house |
| `Edge`, `South` | Outer edge and far end of the boards |
| `Link`, `LinkSouth` | East and south edges of the boards that join the pier to the quay |
| `Head`, `Wall`, `Gap` | Ceiling height, wall thickness and height of an open doorway |
| `PorchTop`, `PorchEdge` | Madam Pearl's porch: its boards above the water, and its outer edge |
| `House` | One house: `Name`, middle `Z`, width `Wide`, and half the width of its doorway `Door` (0 is a shut door) |
| `Bar`, `Casino`, `Pearl`, `Houses` | The three houses, and all of them north to south |
| `Stops` | Where **E** opens each menu, with its prompt |
| `Parlour`, `Out` | The room behind Madam Pearl's door, and where people come out |
| `Staff` | Who works here, where their feet are, and whether they face the street (1) |
| `Ladies` | The three women outside Madam Pearl's: where their feet are, and whether they face the street from the houses' side (1) or from the water's side (-1). First the one in polka dots, then the sailor, then the one with the feather boa |
| `Solids` | Every solid thing. `Quayside.Props` includes them. A change here needs new network numbers, because host and guests must bump into the same things |
| `Lanterns` | Where the posts with the strings of lamps stand |
| `Floor`, `On`, `InBar` | Height of the boards under a point, whether it is on the pier, and whether it is in the bar |
| `Pint`, `Bilge`, `Evening`, `Stakes` | Prices and stakes in dollars |
| `Spin`, `Visit` | Ticks that a game and an evening take, 150 and 300 |
| `Signs`, `Strip` | Names of the signs, and which sign each place of a reel shows |
| `triple`, `Pays` | What three of a sign pay, and what a whole result pays, in stakes |
| `Colour`, `reds`, `Of` | The colours of the wheel, its red pockets, and the colour of a pocket |

| Elsewhere | Meaning |
| --- | --- |
| `Stop.Bar`, `Slots`, `Wheel`, `Pearl` | The four counters. `Quayside.OnRow` is true for them |
| `ViceAct.Pint` to `Pearl` | Orders a player sends. `Green`, `Red` and `Black` are bets on the wheel |
| `Habit.Busy` | Ticks until the last game's result shows |
| `Habit.Away`, `Visits` | Ticks left at Madam Pearl's, and how often this player went in, which picks the words |
| `Habit.Game`, `A`, `B`, `C` | The last game and its three signs, or its pocket in `A` |
| `Habit.Stake`, `Won` | What that game cost and paid back, in dollars |
| `Watch.BuyPint`, `BuyRound`, `BuyBilge`, `Gamble`, `CallOnPearl` | The host's side of each order. Each one checks the place, the hands and the wallet |
| `Watch.Round` | Who would get a pint from a round, one bit for each crew place |
| `Payday.Purse` | Takes `price` from a wallet and puts `won` into it in one save |
| `counter`, `stakeAt`, `curtain` in `SeaTrial.Row.cs` | The open menu, the chosen roulette stake, and when the black has cleared |
| `evenings`, `Fade` | What the screen says after a visit, and the seconds the black takes to clear |
| `calls` in `SeaTrial.Row.cs` | What the women call out. Lines take turns, and line 1, 4, 7 and so on belong to the first woman. Each player sees their own, nothing is sent |
| `CallEvery`, `CallShown` in `SeaTrial.Row.cs` | Seconds from one call to the next, and how long its words stay |
| `call`, `she`, `words` in `SeaTrial.RowHud` | Which line is being said, who says it, and the point over her hair where it is written. Only within 9 m |
| `ladies`, `charming`, `turned` in `InletView` | Their models, which of them are on show, and how far each has turned towards the camera, in degrees to the right |
| `asked` in `InletView.Keepers` | How far she would like to turn: up to 65 degrees to a camera within 9 m, otherwise 0. She turns 80 degrees a second |
| `DockHand.Lady(parent, closet, who)` | Makes one of them. `closet`: theirs, `CrewCloset.ladies`. `who`: 0 to 2, as in `Ladies` |
| `DockHand.Charm(feet, way, who, clock)` | Poses one of them each frame. `feet`, `way`: where she stands and faces. `clock`: seconds, different for each of them |
| `since`, `up`, `beat` in `Charm` | Seconds since her gesture began, how far her hands are in it from 0 to 1, and the beat of the waving and patting from -1 to 1 |
| `palm`, `fingers`, `thumb`, `share`, `mirror` in `Charm` | Where a hand goes in the gesture and the ways its fingers and thumb point, how much of the gesture that hand makes, and the turn that makes a right hand's numbers fit the left |
| `CrewFigure.Smile` | A big smile for one frame |
| `PorchLux`, `RowFade` in `InletBuilder` | Light at Madam Pearl's door in lux, and the distance in metres from which the pier's lights are not drawn |
| `BarPower`, `CasinoPower`, `RoomReach` in `InletBuilder` | Strength of each light in the bar and in the casino in candela, and how far it shines in metres. Four lights hang in each room. They shine all round, because no sky light gets into the models' closed rooms |
| `rooms`, `full`, `share` in `InletView` | Those eight lights, their strength in clear weather, and the part of it they give now. `DimRooms` lowers it while the camera opens up at night or in a storm, so the rooms always look the same |
| `row`, `pier` in `InletView` | The part with the detailed houses, and whether this player stands on the pier with Low graphics. Low draws simple shapes everywhere else, but the rooms need their wheel, reels and roof |
| `had`, `glass` in `ViceView` | For each crew place, whether they held a drink at the last look, and whether it is a pint. A drink that starts in the bar is a pint, any other is a can. Every screen works this out itself, so nothing more is sent |
| `beer`, `foam` in `ViceView` | The colours of the pint and its head |
| `clock`, `sweeps` in `SeaTrial.Keep` | How long a save took, and the memory clean-ups before it. A test build writes both to its log when a save takes 20 ms or more |
| `BarLamps`, `Chandeliers` in `InletArt` | Where the lights in the two rooms hang |

The network messages changed, so a version with this needs new network numbers. The save format did not change. Sea Trial must be generated again with **Minnow → 1 Generate and open Sea Trial**.

The models are `RowBar`, `RowCasino` and the others that start with `Row` in [row.py](../Tools/Quay/row.py). [row_screens.py](../Tools/Quay/row_screens.py) draws the wheel, the cloth, the front of the slot machine and the drinks board, with the prices and prizes written on them. Change both when a price changes. Madam Pearl's house is the village's own `HouseTallRed`.

The harbor launch that tows a grounded boat now keeps the width of its hull clear of piers on its way in. Before, it only checked the line of its middle, and the new pier's corner was on one of its routes.
