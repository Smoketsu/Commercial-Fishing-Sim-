# Shrimp trawling on the Blue Heron

A third net on the [Blue Heron](BlueHeron-Working-Boat.md)'s winch. It is towed along the bottom, and what comes up has to be picked clean by hand on the sorting table.

**Status:** the rules pass the portable checks outside Unity. The drawing code compiles against Unity's own engine modules, except for calls into the render pipeline, input and network packages, which that check cannot see. It has not run in Unity and nobody has played it. Every number marked trial is a first guess.

## How to play it

| Step | Where | Key |
| --- | --- | --- |
| Fit the shrimp net. R changes ring net, trawl, shrimp net, [scallop dredge](Scallops.md) and back, with the net on the drum | Winch controls at the stern | R |
| Go to the shrimp. The panel at the top right shows distance and bearing to the nearest ground | Wheel | W and S, A and D |
| Shoot the net and tow it across the ground | Winch controls, then wheel | E |
| Keep it just above the mud. Slower sinks it, faster lifts it, and it follows about 3 seconds late | Wheel | W and S |
| Haul, untie and clear the deck, as with the trawl | Stern and deck | E, and the pushers |
| Pick the crabs and small fish out of each box and flick them over the port side | Sorting table | Look at one, hold the left mouse button, swing to port and let go |
| Cut, ice and stow, as with any fish | Benches, chute and hold | E |

- **On the bottom** the net slides over the mud and still catches. Much too slow for 3 seconds, and it digs in and snags. Then it catches nothing until it lifts off, and digs up to three crabs into the catch. Speed up.
- **More than 6 m off the bottom** it passes over the shrimp. Slow down.
- **A crab** turns its claws toward a hand that comes near. Take it from behind, and throw it within 2.5 seconds. A pinched hand can grab nothing for just over a second.
- **A small fish** flops and changes place. In a roll above about 7 degrees everything on the table slides.
- **A box moves on by itself** half a second after the last crab or fish is gone. There is no key for it.
- **Several people** can pick at the same table. A ring shows where each hand is, red while it hurts.
- **Shrimp keeps as long as fish**: four minutes from landing until it loses a fifth, eight until half. Ice stops that.

Shrimp is counted in scoops. Four scoops fill a box, and a scoop sells for $37.50, the same as a herring until prices are balanced. No other price changed.

## Where the ideas come from

[North Carolina Sea Grant](https://ncseagrant.ncsu.edu/coastwatch/?p=1247) describes shrimpers emptying the net bag on a culling table, raking out crabs and small fish, and getting the shrimp on ice quickly. The game leaves out the rake, and the grid that lets turtles out of a real shrimp net. The depths, speeds and share of crabs are made up for play.

## Names and values

The grounds and the table, in [Shrimp.cs](../Assets/Minnow/Core/Shrimp.cs). The hands, the pinch and the flick are in [SortTable.cs](../Assets/Minnow/Core/SortTable.cs), which the [Northbound](Northbound-Working-Boat.md#throwing-crab-back)'s crab table shares: everything below from `Eye` on, except `rest`, `Scoops`, `Busy`, `Clean`, `At`, `Load`, `Clear` and `wait`. Positions on the boat are model metres: X starboard, Y up, Z forward from the transom.

| Name | Value | Meaning |
| --- | --- | --- |
| `ShrimpGround.Kind`, `MarketFish.Shrimp` | 7 | Number of shrimp among the schools and in the books. They must be equal |
| `ShrimpGround.All` | (110, 110), (180, −160), (260, −30), (80, −330), (200, 260) | Middle of each ground in Gull Inlet, world metres. 18 to 30 m deep |
| `ShrimpGround.Point`, `Stock` | 28, 28, 32, 32, 32 | A ground's middle, and scoops of shrimp on it each new day. At most 32. Trial |
| `Width`, `Radius` | 14, 16 | How far the shrimp wanders from the middle, and size of the patch, metres |
| `Here` | | The boat is in Gull Inlet, the only region with shrimp |
| `Stray` | | One crab or small fish on the table: `On` still aboard, `Crab` or fish, `At` its place, `Speed`, `Yaw` the way it faces, `Seat` who holds it or −1, `Air` ticks left in flight, `Held` ticks in a hand |
| `Most` | 4 | Strays in one box, one for each scoop |
| `Top`, `Left`, `Right`, `Aft`, `Fore` | .99, −2.86, −1.84, 4.48, 5.66 | Height and rim of the table, measured on the boat's model |
| `sea` | −3.6 | Outside the port bulwark, where a thrown one is gone |
| `Eye`, `reach` | 1.63, 2.3 | Height of the eyes, and how far a hand goes from the feet, metres |
| `Over` | .06 | Height of the hand and of the crabs and fish above the table, metres. So the crosshair is on what you grab |
| `grab` | .17 | How close the hand must be to take one, metres. Trial |
| `flick` | 1.1 | Slowest hand that throws, metres a second. Trial |
| `nipTicks`, `patience` | 60, 125 | How long a pinch hurts, and how long a crab stays quiet in a hand. 50 ticks are a second. Trial |
| `room`, `crawl` | 0.3, 0.5 | A loose crab crawls this far away from the rim, metres, and how fast, metres a second. The players' side is left out. So there is always room behind it |
| `flight`, `rest` | 22, 25 | Ticks a flicked one flies over the table, and ticks before a clean box moves on |
| `Scoops`, `Busy`, `Count`, `Clean` | | Scoops on the table, whether there are any, strays left, and ready to move on |
| `Hurt(seat)`, `At(hand)`, `Aim(…)` | | This crew slot was pinched, somebody stands at the table with free hands, and the spot they look at |
| `Turn(yaw, pitch, lean)`, `TableAim` | | Turns the way the camera looks into deck directions, because by default the camera takes only 12% of the boat's lean and the table takes all of it. `TableAim` in SeaTrial.Heron.cs uses it, then `Level`, on a boat with a sorting table |
| `ShrimpNext` | | The box on the gutting or icing bench holds shrimp, so both screens draw shrimp there instead of fish. One bit of the ship packet |
| `HandYaw`, `HandPitch`, `Hand(hand)` | 0 | `Command` in Motor.cs carries what `TableAim` works out as degrees to add to the yaw and pitch. `Hand` adds them, so only the hand on the table moves. Walking and the body use the plain yaw and pitch. Only turning the look counts as a flick, so a rolling boat or a step can't throw a fish |
| `Level(pitch, eye)` | | Corrects the camera's pitch for the SHORT and TALL eye heights of the pause menu, because the host aims every hand from `Eye`. `TableAim` uses it with the player's standing eye height, so crouching doesn't move the hand |
| `Load`, `Clear`, `Leave`, `Step`, `Write`, `Read` | | Put a box on the table, empty it, let go for a crew slot that changes hands, run one tick, and the packet |
| `nip`, `hand`, `speed`, `pressed` | one for each crew slot | Ticks the hand still hurts, where it was, how fast it moves, and whether the button was already down |
| `span`, `trail` | 6 | Ticks over which a hand's speed is measured, and the way each player looked in them. The speed is how far that turn moved the hand, seen from where the feet are now. Over a single tick, a slow computer's jumps look like flicks |
| `Drawn`, `turned`, `told`, `drawn` | 0 | Time the player's screen took to draw the turn of the look: `turned` adds it up in SeaTrial.Controls.cs, seconds. `Drawn` in `Command` carries that running total in milliseconds, starting over at 65,536, so a lost or skipped command loses no time. `told` is the total each player last sent, and `drawn` keeps the time added in each of the last `span` ticks, seconds. When it adds up to more than `span`, the hand's speed is measured over that time, so a frame that hangs can't turn a gentle release into a flick |
| `wait`, `clock` | | Ticks before the clean box moves on, and ticks since the trip began |

The net, in [HeronTrawl.cs](../Assets/Minnow/Core/HeronTrawl.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `Band` | 6 | Catches this close above the bottom, metres. Trial |
| `deepest`, `lift` | 44, 16 | It hangs at 44 − 16 × pace metres, with pace in metres a second. 20 m of water needs 2.9 knots, 30 m needs 1.7. Trial |
| `drag` | 4 | It may hang this much too deep and slide over the mud before it digs in, metres. So in 20 m anything from 2.5 to 3.6 knots catches. Trial |
| `sink` | 3 | Seconds it takes to follow a new pace. Trial |
| `stuckTicks`, `mud` | 150 | Ticks digging into the bottom before it snags, and ticks so far |
| `taut`, `Slack` | | The boat has pulled the whole warp tight since the net was shot. Before that the panel says "Rope slack   Tow on", and the net neither sinks nor snags. `Slack` is the opposite of `taut` |
| `Shrimping`, `Deep`, `Above`, `Snagged`, `Table` | | The shrimp net is fitted, its depth, metres to the bottom, whether it is stuck, and the sorting table |
| `Catch.Stray`, `Mixed` | 5, 8 and 3 in 16 | What came up with a scoop: a crab, a small fish, or nothing. Trial |

The rest:

| Name | Where | Meaning |
| --- | --- | --- |
| `Job.FitShrimp` | HeronWatch.cs | Fits the shrimp net. At the end of the list, because the number goes over the network |
| `FishLot.Crabs`, `Strays` | HeronShip.cs | Crabs and small fish still in a box |
| `shrimpRange` = 5000 | HeronShip.cs | The nearest ground is always shown, metres. Other schools show at 150 |
| `layout` = 150 | HeronShip.cs | Version of the deck packet |
| `Population.WithShrimp` | Grounds.cs | Stocks the grounds, on trips of the Blue Heron only |
| `Hand.Engaged` | HeronWatch.cs | The player is busy with a crewmate, a patch, the tote or the life ring, so their hand stays off the table |
| `CatchPlan` row | Contracts.cs | Shrimp contracts, in Gull Inlet and for the Blue Heron only. $1,200 a day is an estimate |
| `Protocol` and the practice numbers | SeaTrial.cs, SeaTrial.Ice.cs | 521 to 533. Everybody needs the same build |

What the screen shows, in [ShrimpView.cs](../Assets/Minnow/Runtime/Heron/ShrimpView.cs), called from `TrawlView`:

| Name | Meaning |
| --- | --- |
| `circle` | Shape of a hand's ring, about 240 triangles |
| `add`, `free`, `hurt` | Copies a detailed model into the scene, and the colours of a hand and a pinched hand |
| `table`, `heaps`, `crabs`, `fish`, `rings`, `ringLook` | Everything on the table: two layers of heaps, of which a small box shows only the first, a crab and a small fish for each stray, and a ring for each crew slot |
| `bench` | The box of shrimp on the gutting or icing bench |
| `step`, `bed`, `layer` | Metres between two heaps, height of the table's plate, and height of one layer of shrimp |
| `claws`, `pincers`, `hinge`, `alarm` | The crab's moving parts, the axes its pincers open about, and how far it holds them up and open, 0 to 1. A hand close enough to turn its claws raises them too. A new crab starts with its own claws, not those of the last one |
| `seen` | The stray was drawn in the last frame. Otherwise it appears in place instead of sliding there |
| `Heap(parent, at)`, `Scoop(parent)` | Add a heap of shrimp, on the table or a bench and loose on deck |
| `Show(w, me, near)` | One frame: the machines, your crew slot, and how far to move toward a new place |
| `heardStrays`, `heardNip` | In SeaTrial.Heron.cs. Strays and pinch of the last frame, so the splash and the slap play once |

## Known limits

- The models are `LooseShrimp`, `TableCrab` and `TableFish`. A scene generated before they were added shows none of them: generate Sea Trial again.
- Shrimp is only in Gull Inlet.
- On the cutting and icing benches the box still shows fish.
- The net itself is not drawn under water. Its floats sink out of sight, so no catch is seen in it until the bag comes up. The panel counts the scoops, also while it is hauled.

## Checks

```powershell
dotnet run -c Release --project Tools/Checks -- only Shrimp
```

- `ShrimpTow`: one good tow over each ground, too slow, too fast, and a tow that starts with a slack warp.
- `ShrimpSorting`: pinching, grabbing, throwing, letting go, and ten minutes of heavy rolling.
- `ShrimpTrip`: a whole trip from the net to the hold and its value, which contracts ask for it, and damaged packets.
- `MainMenuSmoke.LeftButtonGrabsAtTheShrimpTable`, in Unity's Play Mode with the Game view in focus: a real press of the left mouse button takes a fish off the table.
- `CareerWhole` also works a shrimp contract.

In `ShrimpTrip` a script that never misses throws out 40 crabs and fish from 12 boxes in about 25 seconds. A person will take several times as long.

In Unity, still to look at: the net sinking, the table from a standing player's eyes, whether the ring sits under the crosshair, and whether a flick with a normal mouse feels right.
