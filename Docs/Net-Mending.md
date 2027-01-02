# Mending the net

A job for a third person and up on the [Blue Heron](BlueHeron-Working-Boat.md). While the net is on its drum, a piece of it lies over the tub beside the drum, with three tears in it. Lace them up while you sail out or look for the next school, and the next haul reaches deeper or wider. Nobody has to do it: a torn net catches what it always did, so a crew of two loses nothing.

![The net lies over the tub beside the drum, one tear closed and one half done](Nets/Mending.jpg)

*The boat's real models with the net drawn over them, rendered outside Unity. Colours and light differ in the game.*

**Status:** the rules are checked without Unity, and the code compiles against Unity's own engine modules. Nobody has seen it in Unity or played it yet. Everyone aboard needs the same build. Saves don't change, and Sea Trial need not be generated again.

## How to play

1. Go to the tub beside the net drum. Each tear is a double row of pale knots with a wooden needle at one end.
2. Look at the needle and hold **LMB** to take it.
3. Draw it to the big yellow knot, across the tear. Then to the next one, back on the first side, and so on to the end. Orange twine shows what is done.
4. Don't skip a knot. The twine tangles, the last two stitches come out, and that hand needs just over half a second to get free.
5. Letting go is fine. The stitches stay, and the needle waits at the last one. Two or three people can each lace a tear.

Look where the net is going. If somebody lets it out while you have a needle in your hand, or within a second after it, you go over the port rail with the net. The prompt at the winch warns them with **Somebody is mending the net!**, and they can do it anyway.

| Net | Torn | Each tear you close | All three closed |
| --- | --- | --- | --- |
| Ring net | Down to 4 m | 4 m deeper | Down to 16 m |
| Trawl | 12 m wide mouth | 2.4 m wider | 19.2 m wide |
| Shrimp net | 12 m wide mouth | 2.4 m wider | 19.2 m wide |
| Dredge | Nothing to mend | | |

- The ring net takes the whole school, torn or mended. A torn one reaches only schools that feed near the top. One closed tear also brings up a school that noise has driven down, and three bring up one that isn't feeding, at about 14 m. Over a deeper school the panel says **School too deep**.
- In the tests, four tows of a trawl brought 67 fish with a torn net and 124 with a mended one. How much it helps depends on how well the tow goes across the school.
- Every haul tears the net again. So does the kraken when it takes the net.
- Each net keeps its own tears. Changing the net at the winch loses nothing, and the new net or the dredge never takes along somebody who mended the one before.
- Mending changes nothing about how much fits [on deck and in the hold](BlueHeron-Working-Boat.md#one-catch-start-to-finish).
- When the ring net is for live bait, the tank's room is still the limit.
- The [hired deckhand](Deckhand.md) mends nothing. It leaves the net on the drum while you mend and for five seconds after, so it never takes you overboard.
- The panel at the top right shows how many tears are closed.

Real crews do this. The U.S. Fish and Wildlife Service teaches [simple net repairs](https://www.fws.gov/fish-sampling-techniques/gear-and-maintenance/net-repair) with the same kind of needle. What a mended net gains, and the zigzag in place of real net knots, were chosen for the game.

## How it works

The host owns everything. Mending uses the same hands as [sorting shrimp](Shrimp.md): the host works out where each person at the tub looks. Guests get the state with the normal deck packet. Knots never move while a net is on the drum, so only how many are done is sent.

| File | What it does |
| --- | --- |
| [NetMending.cs](../Assets/Minnow/Core/NetMending.cs) | `NetBench`: the tears, the needles, and who goes over with the net |
| [HeronTrawl.cs](../Assets/Minnow/Core/HeronTrawl.cs) | The wider mouth |
| [HeronShip.cs](../Assets/Minnow/Core/HeronShip.cs) | The deeper reach of the ring net, new tears after a haul, the prompts, and the throw over the rail |
| [Deckhand.Big.cs](../Assets/Minnow/Core/Deckhand.Big.cs) | The deckhand waits |
| [MendView.cs](../Assets/Minnow/Runtime/Heron/MendView.cs) | Draws the netting, knots, twine, needles and hands |
| [SeaTrial.Heron.cs](../Assets/Minnow/Runtime/SeaTrial.Heron.cs) | The mouse, sounds and messages |
| [MendScenarios.cs](../Assets/Minnow/Tests/MendScenarios.cs) | The tests |

### The net over the tub, in `NetBench`

| Name | Value | Meaning |
| --- | --- | --- |
| `Tears`, `Knots` | 3, 8 | Tears in a net, and knots along each. Trial |
| `Top` | 0.88 m | Height of the netting above the deck. The tub's rim is at 0.87, measured on the `LandingWell` model |
| `Hands` | 0.82 m | `Top` less `SortTable.Over`. With it a hand lies on the netting itself, so the crosshair is right on a knot |
| `Port`, `Starboard`, `Aft`, `Fore` | -1.8, -1.09, 3.17, 3.93 | The tub's edges, model metres |
| `Middle` | | The middle of the tub |
| `Across` | 0.045 m | From the middle of a tear to the knots on each side. Trial |
| `apart`, `along` | 0.195, 0.07 m | Between two tears, and between two knots on the way forward. Trial |
| `pick` | 0.07 m | How close to a needle you have to look to take it. Trial |
| `catches`, `slip` | 0.035, 0.03 m | How close to the next knot the needle goes through, and how close to a later one it tangles. Trial |
| `loses`, `tangle` | 2, 30 ticks | Stitches that a tangle pulls out, and how long that hand rests: 0.6 s. Trial |
| `snatch` | 50 ticks, 1 s | How long after the last stitch the net still takes you along. Trial |
| `patience` | 250 ticks, 5 s | How long after the last stitch, also the one that closes the last tear, the deckhand still waits and the winch still warns. Trial |
| `near` | 1.2 m | How close to the middle of the tub you have to stand |
| `laced` | 0 to 8 | Knots done, for each net (0 ring net, 1 trawl, 2 shrimp net) and tear. Guests know only the net on the drum |
| `net` | -1 to 2 | The net on the drum, as in `laced`. -1 for the dredge |
| `hold` | -1 to 5 | Crew slot of whoever has the needle of each tear, or -1 |
| `grip` | ticks | Counts down from `patience` since each person last had a needle. 0 for everybody when another net is fitted. Host only |
| `Fit(t)` | | Looks which net is on the drum. Runs every tick, and again when the net goes out, because it can have been fitted in that very tick |
| `Spread` | true or false | The net lies over the tub |
| `Busy` | true or false | There is something to mend |
| `Wanted` | true or false | Somebody mends, or did in the last 5 seconds |
| `Worn` | 0 to 255 | Counts the nets that came back torn. The zigzag then starts on the other side |
| `Taken`, `Drags` | | Who went over with the net the last time, one bit for each crew slot, and a count of those times, 0 to 255 |
| `Laced(tear)`, `Holder(tear)`, `Closed` | | Knots done on a tear, who has its needle, and how many tears are closed |
| `Knot(tear, k)`, `Rest(tear)` | | Where a knot is, and where a needle lies |
| `Beside(feet)`, `At(w, seat)` | | Somebody is close enough, and can also mend now. They can't with full hands, at the sorting table, or where E does something else |
| `Hand(h)` | | The spot on the net that somebody looks at |
| `Caught(w, seat)`, `Snatch(w, by)` | | Whether the net would take somebody along, and the moment it goes out. `by` is whoever lets it out, who stays |
| `Tear()`, `Step(w)`, `Act`, `Leave` | | New tears, one tick, one hand in that tick, and a person who leaves |
| `Write`, `Read` | 7 bytes | Its part of the deck packet: tangled hands with `Spread` and `Wanted`, `Worn`, `Taken`, `Drags`, and one byte for each tear |

### What a mended net does

| Name | Value | Meaning |
| --- | --- | --- |
| `HeronTrawl.wider` | 1.2 m | What each closed tear adds to the mouth on both sides. Trial |
| `HeronTrawl.Half` | 6 to 9.6 m | Half the width that the net fishes now |
| `HeronShip.deeper` | 4 m | How much deeper each closed tear lets the ring net reach. Trial |
| `HeronShip.claims` | | The fish of one haul are reserved in portions of at most 12. These are their numbers |
| `Watch.Snatch(over, hull)` | 6.5 m/s to port, 3.2 up | Throws the people in `over` across the port rail. Trial |

### On screen, in `MendView`

| Name | Value | Meaning |
| --- | --- | --- |
| `mesh`, `thin` | 0.05, 0.0022 m | Between two strands that run the same way, and half their thickness |
| `hang` | 0.13 m | How far the netting hangs over the tub's rim |
| `apron`, `flange` | 1.02, -1.25 m | Height where the netting leaves the drum, and its starboard edge there |
| `cloth`, `circle` | | The netting, built once, and the ring around a hand |
| `knots`, `looks`, `laces` | | The knots, their colours, and the twine between them. The first of each tear's `laces` runs to the needle in somebody's hand |
| `needles`, `rings`, `ringLooks` | | A needle for each tear, a ring for each hand, and its colour |
| `waiting`, `next`, `free`, `hurt` | pale, yellow, yellow, red | Colours of a knot, of the next knot, of a hand and of a tangled hand |
| `Held(trawl, seat)` | | The needle in somebody's hand. Crewmates see the left glove on it. `TrawlView`, `HeronView` and `ShipView` pass it on as `Needle` |

In `SeaTrial.Heron.cs`:

| Name | Value | Meaning |
| --- | --- | --- |
| `Mending` | true or false | You stand at a torn net with free hands. Then the mouse doesn't raise your hands for a catch, and the prompt is lower on the screen and hides no knot |
| `HearMending` | | The sounds, and **went over with the net!** |
| `heardMesh`, `heardStitches`, `heardClosed`, `heardDrags` | | Which net lay there in the last frame, its knots and tears that were done, and `Drags`. A change of net makes no sound |

## Limits

- The netting does not move in the wind or with the boat's roll, and it vanishes from the tub the moment the net is let out.
- On a guest's screen the twine is a moment behind the hand.
- The netting on the deck between the drum and the tub doesn't stop or trip anybody.
- The trawl in the water is drawn wider when it is mended. The ring net is not drawn larger.
- There is no net mending on Tin Minnow.

## Checks

`dotnet run -c Release --project Tools/Checks -- only Mend` checks the lacing, a skipped knot, two people at once, each net's own tears, which schools each net reaches, what a guest sees, going over the rail from every side of the tub, and the waiting deckhand.
