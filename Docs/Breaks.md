# Beer, cigarettes and dice

Press **I** on deck or on the quay for the break menu, then a number key. It needs free hands, so not at the wheel, with a rod, while carrying something, or at a [repair](Repairs.md). The brands are made up.

| Key | What it does |
| --- | --- |
| 1 | **Soggy Gull lager.** Each one makes your view roll and your steps wander, for 90 seconds a beer. You feel three at most. A fourth at sea puts you on your back for three seconds. In port you are cut off at three. |
| 2 | **Damp Squib cigarette.** Lasts a minute and takes away most of the sway. Going in the water puts it out. Press again to put it out yourself. |
| 3 to 6 | **Dice with the crew mate you face,** for fun, $5, $20 or $50. They press **I** within 15 seconds to accept. Each rolls two dice, the higher total wins, and ties are rolled again. |

In port, [Lantern Row](Lantern-Row.md) has a bar, slot machines and roulette as well.

## Money

- Bets use only the two players' own wallets, which are the wages they have been paid. Company money can never be bet.
- Nobody pays until the other player accepts, both need enough for the stake, and a changed offer needs a new answer. **I** accepts only once the offer has been on screen for half a second.
- In port a bet is saved at once. At sea it is saved with the day's sale, so replaying a day also undoes its bets. A bet in the last second of a day is paid, but its result is not shown.
- No betting during payroll. Practice has no money, so its games are for fun. The practice mate always accepts.

The movement slider in the F1 menu turns the view roll down, or off at zero.

## For developers

The host decides everything in [Vices.cs](../Assets/Minnow/Core/Vices.cs) and sends it at each change and once a second. The save format is unchanged. Beers, cigarettes and offers are not saved, and a new trip clears them.

| Value | Meaning |
| --- | --- |
| `Vices.Limit` | Beers a person can carry, 3 |
| `Vices.Mellow`, `Vices.Burn` | Ticks a beer and a cigarette last, 4500 and 3000. There are 50 ticks a second |
| `Vices.CanSeconds` | Seconds a can stays in the hand, and the shortest time between two, 10 |
| `Vices.Offer`, `Vices.Show` | Ticks an offer stands and a result shows, 750 and 300 |
| `Vices.Reach`, `Vices.Drift` | Metres to offer a game, and the distance that calls one off, 2.5 and 4 |
| `Vices.Stakes` | Dollars a game can be played for |
| `Habit` | One player's `Id`, `Cash` in the wallet, `Beers` felt, and ticks left of `Beer` and `Smoke`. The rest of it belongs to [Lantern Row](Lantern-Row.md) |
| `Dice` | The game: `From` and `To` players, `Stake`, offer `Number`, ticks `Left`, and the dice `A` to `D` |
| `Watch.ViceChange` | Rises when guests must hear something at once |
| `Payday.Wager` | Moves the money of a dice game. The casino uses `Payday.Purse` |

`ViceView` draws the detailed models `BeerCan`, `Cigarette`, `DieBone` and `DieRed`, or plain shapes of the same size in a scene generated before them. The cigarette's `Ember` part glows through [CigaretteEmber.shader](../Assets/Minnow/Resources/Vices/CigaretteEmber.shader), whose `_Coal` is the model's colour sheet. `CrewFigure.Drink` puts a crew mate's can in the glove, half as large again so that it shows. The smoke is one soft thread per smoker, drawn by [CigaretteSmoke.shader](../Assets/Minnow/Resources/Vices/CigaretteSmoke.shader). Its `_FoamLight` is `HullContact.SmokeLight`, the light on white water with the day's skylight also at night, because thin smoke would vanish otherwise. `NightSmoke` (0.15) is the share of it that `ShowVices` keeps at night, and `LampSmoke` (0.5) the share under the lit squid lamps, where the deck is bright. The ember glows by itself and stays as bright, and `_Place` is the crew place, which gives each smoker different curls.

Company games use protocol 702, commercial builds 703 and test companies 706.
