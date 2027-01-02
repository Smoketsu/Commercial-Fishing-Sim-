# Fishing for giant tuna

A day trip in Gull Inlet on Tin Minnow. The crew baits the water, hooks one giant bluefin, follows it with the boat, and brings it aboard together. The gear comes with the boat, so there is nothing to buy.

**Status:** scripts with two players caught, landed and packed a tuna in Unity in version 21. The fixes after that run have not run in Unity, and nobody has played it. The fish, the rod, the gaff, the tail rope and the harpoon have their own models. Every number marked trial is a first guess.

## How to play it

| Step | Who | Key |
| --- | --- | --- |
| Go to a tuna ground, stop and drop the anchor. The panel at the top right shows the nearest ground | Wheel | W and S, X |
| Set a bait on the rod at each stern corner | Anyone | E |
| Throw bait from the tub on the left side, a handful every second or two | Anyone | E |
| A tuna is on. Raise the anchor, and bring the other line in | Wheel, anyone | X, E |
| Take the rod. Let the fish run, and wind while it rests | Angler | E, LMB |
| Ease the drag in a hard run and tighten it again after | Angler | RMB |
| Follow the fish, and keep the line from leading under the boat | Wheel | |
| Under the boat it swims in circles. Wind only while the rod lifts | Angler | LMB |
| Take the harpoon, right of the cabin door, stand at the rail beside the tuna and throw, just behind the fin | Anyone | E, LMB |
| One gaffs the head, another ropes the tail | Two | E, E |
| Cut the gills and tow it slowly until it has bled | Anyone, wheel | E |
| Haul it in at the stern, one arm and then the other. Everyone can pull | All | E, LMB and RMB in turn |
| Gut it, then carry four loads of ice to it from the chest | All | E |

- **One turn of the handle for each press.** Winding against a run brings in nothing and wears the line.
- **What wears the line:** too hard a pull, a lead across or under the boat, much loose line, and the other line left in the water. At nothing left it parts, and a new one takes 15 seconds.
- **Arms tire.** Spent arms bring in half. Let go and have someone else take the rod. It stands in a holder, so the fish stays on.
- **A fast fish is worth more.** Four minutes from bite to ice costs a fifth of the price and eight minutes half, as with every fish. One that did not bleed out counts as four minutes older.
- **Three a day** is the most a boat may keep.
- **Get it aboard first.** A tuna still on the line or beside the boat is lost when you sell or the day ends. A warning comes up at the dock and in the last five minutes, and the sell prompt says so.
- **Alone,** one person does it all: the rod waits in its holder while you steer or fetch the harpoon.

A tuna of 240 kg sells for [$2,600](Prices.md), and others by their weight, from about $1,600 to $3,550. In practice: **Practice → TUNA**. It starts on a ground.

## Where the ideas come from

| What the game does | Source |
| --- | --- |
| An anchored boat, a slick of cut herring, and patience while it builds | [On The Water](https://onthewater.com/bluefin-chunking) |
| Baits under balloons, rods in swivel holders at the stern corners | [FishTrack](https://fishtrack.com/article/targeting-new-england-giants) |
| Leaving the anchor to chase the fish | [Outdoor Life](https://www.outdoorlife.com/fishing/giant-bluefin-tuna-maine/) |
| The other rods cleared at once, circles under the boat won turn by turn, the harpoon behind the fin, gaff and tail rope, cut gills and a tow | [The Fisherman](https://www.thefisherman.com/article/blue-ghosts-of-cape-cod-bay/) |
| The captain angles the boat to help the angler | [On The Water](https://onthewater.com/giant-bluefin-tuna-heartbreak-and-redemption) |
| A long fight heats and spoils the meat, so chill it fast | [Perennia](https://www.perennia.ca/wp-content/uploads/2023/04/Bluefin-Tuna.pdf) |
| Bleeding, gutting and ice | [AFTCO](https://aftco.com/blogs/saltwater-how-to/how-to-harvest-bluefin-tuna) |
| The limit of three a day, and the least length of 73 inches | [NOAA](https://www.fisheries.noaa.gov/atlantic-highly-migratory-species/commercial-atlantic-bluefin-tuna-fishery-statuses-minimum-sizes), the limit for June. It changes in the year |

Made up for play: a real fight can last hours, a real tuna brings far more, and the price steps are the game's own. The strain, wear and tiredness numbers have no source.

## What a scripted crew lands

A script that reads only what a guest is sent fishes 14 minutes on one ground, five days each:

| Crew | Tuna a day | Dollars a day | First one packed after |
| --- | --- | --- | --- |
| 1 | 1.2 | 576 | 5.5 min |
| 2 | 1.2 | 648 | 4.7 min |
| 4 | 1.2 | 720 | 4.6 min |

The contracts count on $2,400 a day (`CatchPlan.Day`).

## Names and values

50 ticks are a second. Positions on the boat are metres: X right, Y up, Z forward.

Grounds and rules, in [Tuna.cs](../Assets/Minnow/Core/Tuna.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `TunaGround.Kind`, `MarketFish.Tuna` | 11 | Number of tuna among the schools and in the books. They must be equal |
| `TunaGround.All` | (500, 130), (620, −20), (570, −270) | Middle of each ground, world metres |
| `Name`, `Point`, `Stock` | 5 | Its name, its middle, and tuna on it each day. Trial |
| `Width`, `Radius`, `Draw` | 15, 12, 60 | How far the school wanders, its size, and how far off the slick draws it, metres |
| `Nearest(p)` | | Number of the ground closest to a place |
| `Limit`, `First`, `Second` | 3, 2, 5 | Tuna a day, and the rod sockets at the port and the starboard corner |
| `ChunkGap`, `Chunk` | 75, .045 | Ticks between two throws that count, and what one adds to the slick. Trial |
| `Thin`, `Wash`, `Enough`, `Bite` | .006, .1, .4, .0006 | What the slick loses in a second still and under way, the least that brings fish, and the chance of a bite in a tick on one bait. Trial |
| `Calm`, `Spool` | 1.5 kn, 500 m | The fastest boat that keeps her slick, and the line on a reel |
| `HotRun`, `Pace` | 800, 5.5 m/s | Ticks of the first run, and the speed of a fresh fish. Trial |
| `Wind`, `Slack` | 1.1, 3 | Metres one turn brings in, and of loose line. Trial |
| `Tire`, `Weak` | .014, .35 | Strength lost in a second of a run against the full drag, and the strength below which it can be held under the boat. Trial |
| `Close`, `Loose` | 16, 25 | Metres of line left when it gets there, and loose line that works the hook free |
| `CrossTicks` | 500 | Ticks to bring the other line in. Trial |
| `TurnTicks`, `TurnGap` | 300, 9 | Ticks of one circle under the boat, and between two turns of the handle |
| `SideTicks`, `Aim`, `RetrieveTicks` | 1300, .45 m, 125 | How long it stays alongside, how near its shoulder the harpoon must pass, and ticks to get a missed one back |
| `Behind`, `trail`, `Miss(places, eye, look)` | 30 ticks | How long after a fish was somewhere a throw at that place still counts, because a guest sees it late, those places, and the metres by which a throw misses them. `eye` and `look`: from where and which way it is thrown. Trial |
| `Abeam`, `Under` | 5 m, .2 m | How far from the middle of the boat a tuna alongside swims, and how deep its middle is there. At 3.1 m the bulwark hid it |
| `AtRail(at, n)` | 1.8 m out | Whether someone stands close enough to the rail to throw. Crouched or farther in, the rail is in the way and nobody can throw. Gaffing, roping and cutting need the same place |
| `Held(n)` | 4.6 m out | Where a harpooned or gaffed fish lies. Nearer, the bulwark hides it from short players |
| `Hang(n, nose)`, `steep` | .8 rad | The middle of a fish tied to the rail by its tail, the way it points, and how steeply it hangs |
| `Lift(at, aim, reach)`: `gap`, `along` | at most .45 m | How far a pole is raised to pass over the top rail. `gap`: metres out to the rail, `along`: how much of it each metre of pole covers |
| `Slide(up, tilt)` | sill at z −5.6, 40° | Where the fish is on its way in through the stern gate. `up`: 0 to 1, `tilt`: how far its nose hangs down |
| `Alone` | 400 | Ticks after which the one with the gaff can also rope the tail |
| `BleedTicks`, `TowLeast`, `TowMost` | 3000, 1, 6 kn | Ticks to bleed out lying still, and the speeds at which it takes a third |
| `HaulKnots`, `KilosAPull` | 3 kn, 6 | Fastest boat it can be hauled aboard, and kilograms for each pull |
| `Cuts`, `Packs`, `CutGap` | 4, 4, 30 | Strokes to gut it, loads of ice, and ticks between strokes |
| `RerigTicks`, `Grade`, `Mass` | 750, 12000, 70 kg | Ticks to tie a line, ticks one price grade lasts, and the weight of the gear |
| `Tub`, `TubFeet`, `Rack`, `RackFeet`, `Bed`, `Gate` | | The bait tub, the harpoon, the place for the fish on deck and the place to haul, with where to stand |
| `Rod` | one at each corner | `Owner`, `Use`, and `Timer` until a new line is tied |
| `Fish` | one at a time | `Group`, `Sample` and `Lot` say which one, `Air` and `Ice` when it took the hook and was iced, `Stage`, `Rod`, `At`, `Deep`, `Out`, `Strength`, `Strain`, `Wear`, `Light`, `Run`, `Rest`, `Way`, `Turn`, `Timer`, `Cut`, `Bled`, `Pulls`, `Guts`, `Packs`, `Since` the bite, `Grams`, `Need` in pulls, `Lifting` |
| `RodUse` | | Ready, Soak, Fish, Rerig |
| `TunaStage` | | None, Fight, Circle, Side, Dart, Gaffed, Roped, Deck |
| `TunaAct` | | An order from a player: Chunk, Bait, Clear, Rod, Harpoon, Gaff, Rope, Bleed, Haul, Gut, TakeIce, Pack, Drop |
| `Slick`, `School`, `Hooked`, `Harpooner`, `Flight`, `Gaffer`, `Haulers`, `Arms`, `Carries` | | The slick from 0 to 1, the school in reach, the fish, who holds what, ticks until a missed harpoon is back, who pulls, tired arms from 0 to 1, and who carries ice |
| `Boxes`, `Landed`, `Waiting`, `Open` | | Tuna booked, packed, packed but not booked, and whether the limit leaves room |
| `Throws`, `Hits`, `Lost`, `Chunks`, `Turns` | | Counters that make sounds |
| `Step`, `Request`, `Stow`, `Loads`, `Tow`, `For` | | One tick, one order, booking, weights on the hull, the fish's pull on the boat in newtons, and whether the gear belongs to this trip |
| `Crossed`, `Alongside`, `Held`, `Shoulder`, `AtTub`, `AtRack`, `AtGate`, `AtBed`, `AtFish` | | Whether the line leads under the boat, where the fish is, where the harpoon belongs, and whether someone stands at a place |
| `Watch.FitTuna` | | Puts the gear on Tin Minnow. Refused with other gear aboard. The other four rods stay ashore |

Screen and network:

| Name | Where | Meaning |
| --- | --- | --- |
| `TunaState`, `Bytes` | TunaGuide.cs | The whole state in 68 bytes. Sent at once after a change, and ten times a second in between |
| `TunaGuide.Find`, `Step` | TunaGuide.cs | The words in the middle of the screen with what E, R and G do, and the tip at the top right |
| `TunaGuide.Over`, `Warn`, `Soon` = 15000 | TunaGuide.cs | Whether a sale or the end of the day would lose the fish, the warning about it, and how many ticks before the end it comes up |
| `TunaGuide.Sale(stage)`, `fish` | TunaGuide.cs, SeaTrial.DeckHud.cs | ", lose the tuna" in the sell prompt while a fish is over the side, and " plus deck tuna" while one lies unpacked on deck. The price shown leaves that one out, and the sale pays for it |
| `TunaState.Bled` | TunaGuide.cs | How far it has bled, at most .99 until it has bled out, on the host's screen and on a guest's |
| `OceanBench.Model.Pivot` | Tools/Checks | The anchor holds the model's origin, as in Unity, instead of her centre of mass |
| `OceanBench.Anchored`: `knock`, `sea`, `load`, `angle`, `peak`, `over` | Tools/Checks | Measures the anchored boat in waves: rogue waves or not, which sea, how she is loaded, where the waves come from, her fastest speed in knots and the ticks above `Calm` |
| `tuna`, `tunaSeen`, `TunaNow` | SeaTrial.Tuna.cs | The host's gear, the last state received, and that state when it belongs to this trip |
| `tunaPractice`, `HostTunaTrial`, `TunaPracticeProtocol` = 688 | SeaTrial.Tuna.cs, SeaTrial.cs | The practice, starting it, and its network version |
| `TunaOrderRpc`, `TunaChangeRpc`, `TunaMotionRpc` | CrewPeer.cs | An order to the host, a state that must arrive, and one that may be lost |
| `sentTuna`, `tunaHeard`, `nextRatchet` | SeaTrial.Tuna.cs | The stage last sent, the state at the last sound, and when the reel clicks next |
| `Way(at)`, `AloneAboard` | SeaTrial.Tuna.cs | The fish's side of the boat in words, and whether nobody else is aboard |
| `OwnGear` | SeaTrial.Payday.cs | The signed contract is for squid or tuna, whose gear comes with the boat, so there is no kit to pick |
| `TunaView` | TunaView.cs | Draws it all. `Bend` 9° is the bend of each joint of a stand-in rod at full strain, `Pieces` 16 the bits of bait in a full slick |
| `TunaRodView`, `heavy`, `bent` | TunaRodView.cs, TunaView.cs | The two tuna rods from the `TunaRod` model, and the mesh they share. `heavy` is null in an older scene, where ordinary rods stand in |
| `Joints` 8, `Fore` .18, `Step` .125, `Bend` 6° | TunaRodView.cs | Where the blank bends: how many places, the first and the distance between them in metres, and the bend of each at full strain. Trial |
| `Stand` = .47, `Raised` = .25 | TunaRodView.cs, TunaView.cs | How far the grip of a tuna rod, or of a stand-in, is above the lip of the holder, metres |
| `Rollers`, `thread`, `Knob` | TunaRodView.cs | Where the line runs over the spool and the rollers, the pieces of that line, and the middle of the crank's knob |
| `Root`, `model`, `spool`, `crank`, `blank` | TunaRodView.cs | The rod, its copy of the model, the two parts that turn, and the joints. `blank` is null when the mesh cannot be read, and the rod stays straight |
| `Show(holder, way, strain, turn, strung)`, `On(at)` | TunaRodView.cs | Draws the rod and gives its tip. `turn`: angle of the crank. `strung`: a line is out. `On` finds a place on the bent rod |
| `Left`, `Right`, `Crank`, `Holder` | TunaRodView.cs, TunaView.cs | What each hand holds, which hand winds (the right on a tuna rod, the left on a stand-in), and where the rod stands |
| `RodFingers(side, crank)`, `RodThumb(side, crank)`, `HoldRod` | ShipView.cs | How fingers and thumb lie on a rod or its crank, and putting both hands of a crewmate there |
| `dart`, `seat` | TunaView.cs | The point of the harpoon's model, which stays in a gaffed fish while the pole hangs by the door, and its place on the shank. A scene without `TunaHarpoon` shows a pipe |
| `hook`, `pole`, `Hook` = 2.15 | TunaView.cs | The gaff's hook end, which moves out along the pole, the gaff's mesh, and the metres from the after hand to the hook on the model |
| `nooses`, `looped`, `tail`, `wide` | TunaView.cs | The tail rope lying ready at each rail, whether it has its model, and the colour and the width in metres of the rope that is hauled |
| `Skin(model, bones, bent, bone, room)` | TunaRodView.cs | Makes a stiff model follow bones. `bent`: the mesh, made once. `bone`: which bone a point follows, from its z. `room`: a box that always holds it |
| `Throw` = 10, `Pole` = .95 | TunaView.cs | How fast the harpoon flies in metres a second, and half its length in metres. Trial |
| `fresh`, `throws`, `hits`, `hit` | TunaView.cs | Nothing shown yet, the counters shown last, and whether the last throw held. A change starts a flight |
| `flown`, `back`, `Aloft` | TunaView.cs | How far the harpoon has flown and how far a missed one is pulled back, both 0 to 1, and whether it is in the air |
| `start`, `splash`, `aim`, `stuck` | TunaView.cs | Where the flight started, where a miss meets the water, the way it points, and its middle in the fish |
| `wait`, `sudden`, `ease` | TunaView.cs | The fish stays put until the harpoon lands, it was not on screen before, and the share of the way it moves in this frame |
| `links`, `HaulRope`, `heave` | TunaView.cs | The straight pieces of the tail rope, drawing it through every hand on it, and whose turn it is: 0 the left hand in front, 1 the right |
| `Bar`, `BarWay` | TunaView.cs | Whether this player's hands are round the tail rope, the harpoon or the gaff, and the way it runs from them |
| `Behind(mine)`, `Ahead(mine)`, `Carry(pole, hand, look, up, mine)` | TunaView.cs | Metres of a pole behind the right hand: .7 for this player (`mine`), .2 for a crewmate, so that it stays out of their back. How far its middle is ahead of its holder. Draws a whole pole that way |
| `TunaRig.Shallow(at, aim, reach, low)` | Core/Tuna.cs | The way to draw a pole in a crewmate's hands, however far down they look. Its point stays over the deck, and it passes over the side rail, or under the top rail in a crouch. It tips and the hands stay below the shoulders, because arms that reach up look broken. `at`: beside the shoulder, raised at most 6 cm for the shortest, or 12 cm in a crouch beside the wheelhouse. `aim`: the way they look. `reach`: metres from `at` to the point. `low`: how far down they are in a crouch, 0 to 1 |
| in it: `flat`, `cap`, `pass`, `end`, `near`, `far` | Core/Tuna.cs | How much of the way is level. Height just over the bulwark, .64 m, and up to .78 m toward the bow. Height to pass the side at: 1.08 m, down to `cap` in a crouch. Where a level pole would end, metres to starboard. 0 half a metre short of the rail and 1 at it, so that the pole comes up smoothly while they turn. Level metres to the rail, or to the end of a pole that does not get there |
| in it: `down`, `deck`, `rail`, `least` | Core/Tuna.cs | The steepest way over the deck, per metre of pole and per level metre. The steepest over the rail. What comes of both |
| `low` in `Hold`, `CrewFigure.Crouch` | TunaView.cs, CrewFigure.cs | How far down a crewmate is drawn in a crouch, 0 to 1. The hands and the pole go down with the body, in a sixth of a second |
| `splash` in TunaView, `end` in HarpoonView | TunaView.cs, HarpoonView.cs | Where a miss comes down, hull metres: 2 to 8 m off, 12 m for the shark harpoon. `Afloat` puts it on the drawn water in every frame of the flight, because the boat rolls and the waves move meanwhile |
| `Afloat(at, under)` in `Show` | TunaView.cs, HarpoonView.cs | The place on the drawn water above or below `at`, hull metres. `under`: metres below the surface, .2 for a tuna and 0 for a harpoon. HarpoonView has no `under` |
| `ahead`, `reach`, `tip`, `spot`, `way` in `Hold` | TunaView.cs | How far the right hand is before the body, and metres of pole ahead of it. True for a crewmate's harpoon, which uses `Shallow`. This player's own poles and the gaff use `TunaRig.Lift`, which raises the hands. The point `at` and the way of the pole, in the hull |
| `Hand(slot, target)`: `from`, `facing`, `to`, `front` | TunaView.cs | Puts a pole in both hands of a crew slot. Their eyes or a crewmate's chest (`chest`, just below the shoulders of their own `figure`), the way they face, what the pole points at, and the left hand |
| `head`, `look` | TunaView.cs | Where the gaff holds, and the way a pole points |
| `RopeFingers(side, up, way)`, `HoldRope` | ShipView.cs | Which way fingers reach across the rope, and putting both hands of a crewmate round it |
| `ahead` | SeaTrial.Squid.cs, `LineHands` | Where the body faces. On the rod, the rope and a pole it turns with the head, up to 90 degrees |
| `thrown` | SeaTrial.Tuna.cs | The caption that waits until the harpoon lands |
| `Heap(seed)`, `heaps`, `count` = 160 | TunaView.cs | A load of crushed ice on the fish, from the broken pieces of Ice Strait. `seed`: which of the two shapes. `count`: pieces in it, 160 |
| `IceTray`, `loads`, `Tray`, `grips` | TunaView.cs | The fish tray filled with ice, one for each crew member, whether this player carries one, and where their hands hold it |
| `TableAim`: `tuna`, `throws` | SeaTrial.Heron.cs | Turns the crosshair of whoever holds the harpoon into deck directions, for a boat that leans more than the camera and for short and tall players |
| `Afloat(at)` | TunaView.cs | Puts the fish alongside at the drawn surface of the water |
| `tray` | SeaTrial.Squid.cs, `LineHands` | This player's hands are on their tray of ice |
| `LooseTuna` | BoatBuilder.cs | The fish: the models `Bluefin` and `BluefinFar`, 2.4 m long, laid on their side by `FishBake.Still` |
| `MenuFish-Tuna.png` | Runtime/Resources | The picture on job slips, from a painted mackerel |

## Limits

- **Generate Sea Trial again**, or the fish is a packed mackerel made larger, the rods are ordinary ones and the gaff is a pipe.
- An older build cannot open a save with tuna in it, and cannot join a newer one.
- The tutorial on the Tuna page teaches the whole catch alone. See Tutorials.md. In a normal trip the tips at the top right lead through it.
- No sharks come for a hooked tuna, though real ones do. Every tuna is over the legal length.
- A tuna hooked in the first four minutes of the day and not bled out loses less than a full grade, because its hook time can't go below 0. Mending that would change the save.
- A new tuna can bite in the same place at once. The school does not leave after a fight.

## At anchor in waves

`dotnet Tools/Checks/bin/Release/net8.0/Checks.dll anchored` puts the anchored boat in five seas with four loads and waves from eight sides. The bait washes away above 1.5 knots.

| Sea | Fastest, waves only | With a rogue wave every 20 seconds |
| --- | --- | --- |
| Swell of 2 m | .08 kn | 1.42 kn |
| Steep sea of 1.8 m | .26 kn | 1.55 kn |
| Made-up swell, three sizes | .22, .46 and .57 kn | 1.50, 1.61 and 1.66 kn |

She was above 1.5 knots for at most .01% of the time, so the rules use her speed as it is. This is a model of the boat, not Unity's water.

## In view from the rail

`Tools/Loft` looks from every place where a throw is allowed, with the three eye heights and the boat leaning up to 7° to either side, past the triangles of the real boat. The shoulder of the tuna is in view in 99.5% of the looks, and 96% of its body. What is left are the thin posts of the rail. The rods, the bait tub and the crew are not in this check.

The harpooned fish and the one tied to the rail are checked too, for each eye height. At least 85% of either must be in view. Farther out than 4.6 m, short players gain almost nothing.

## Still to see in Unity

- **The tuna rod** bends under the fish, its line follows the rollers, and its reel is wound with the right hand while the left holds the foregrip. The butt stays inside the holder.
- **The bluefin** lies on the deck and not in it, also packed, with the ice over its upper side. The tail rope holds it just before the tail fin.
- **The gaff** stands beside the harpoon at the cabin's back wall, its hook up. In use its hook holds the head from above, and the pole is as long as the reach.
- **The tail rope** lies ready inside the rail on both sides. The one on the fish's side is gone while the fish is tied.
- **The harpoon flies** to the fish in about a third of a second, sticks in it, and the fish is then pulled in. A miss goes into the water and is pulled back.
- **Cut the gills** and **Let it bleed:** the fish hangs from the rail by its tail, out into the water, and its head and gills are in view.
- **Hauling:** the rope runs from the tail through both hands of everyone who pulls, also your own, and down to the deck.
- **The harpoon and the gaff** lie in both hands, on your own screen and on the others', and pass over the rail.
- **The angler's sleeves** stay out of the middle of the screen, also when looking at whoever throws the harpoon.

- **At anchor in waves:** the bait builds up, and the tuna stays beside the boat.
- A guest with a slow connection throws the harpoon at the fish on their screen, and it holds. In version 21 two of three such throws missed.
- The tuna alongside from the harpooner's eyes, for host and guest, in calm and in waves.
- The tray of ice in the hands, on this screen and on a crewmate, and the crushed ice on the fish.
- The fish on its way in, between the red ladder posts.
- Two players swap on the rod, and the whole crew pulls on the tail rope.
- The price in the report at the end of the day.
- At the dock with a tuna tied alongside: the warning, the sell prompt, and hauling it aboard there.
