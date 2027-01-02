# Blue Heron as a working boat

The Blue Heron now sails in the main game. She has her own sea handling, a stern net that catches the same schools as the rods and the herring that rods cannot, a packing line, a chute to the hold, racks to latch and a breaker that can trip. The old [Blue Heron practice scene](BlueHeron-1.4.md) is still there and works as before.

**Status:** the rules pass the portable checks and the code compiles the way Unity compiles it. In Unity at `70070c3`, Edit Mode passed 244 of 244, Play Mode passed 26 with 6 skipped, and one scripted two-player trip passed: both windows agreed on 3 crates, she floated at 1.28 m and reached 10.8 knots. Standing still she ran at about 202 to 212 frames per second, against 243 to 250 for Tin Minnow.

The trawl went in with the combined update. At `5261db4` its scripted two-player trip passed: both windows agreed on the catch, with no exceptions. The trawl itself has not been played by keyboard. No picture yet shows the towing ropes or the last fish on deck clearly.

Still untested in Unity: playing by keyboard, buying her in a company, the boat change at the dock, the unlatched crate warning, and jams, breaker trips, spills or storms with a crew.

## Try her

1. Run **Minnow → 1  Generate and open Sea Trial** again. An older scene has no Blue Heron in it.
2. Press Play and choose **Practice / Host Blue Heron**. The seed box picks the fish, as in moving grounds practice.
3. A second player chooses **Join Blue Heron**, at UDP port 7777. A Tin Minnow player cannot join by mistake, because the protocol number differs.

A company can buy her at the shop for $1,800 after two cleared contracts. She replaces Tin Minnow from the next trip.

The quickest way in a company is **Practice → More → Start or resume a test company** in the main menu, which works in any build. Tick **Heron** in the [test menu](Test-Menu.md) at the pier, then depart. You can do this alone.

## One catch, start to finish

| Step | Where | Key |
| --- | --- | --- |
| Find a school | The panel at the top right shows distance and compass bearing to the nearest one | |
| Stop with the school beside the port rail, under 3 knots | Wheel | E, W and S, A and D |
| Shoot the net, then haul it | Winch controls at the stern | E |
| Push the fish into the barred hatch with a deck pusher, or carry them | Middle of the deck | Hold the left mouse button and walk, as after the [trawl](#trawling) |
| [Sort, gut and ice](Bench-Games.md) each box, a little game at each bench, then take the crate | Benches to port | Hold the left mouse button and turn the look, then E |
| Send the crate down | Chute to starboard | E |
| Go below | Ladder amidships, or the one in the wheelhouse | E. Going up past a loose crate that has E: R |
| Take the crate and stack it in an open rack | Hold | E, and R opens or latches a rack |
| Latch the rack. Only latched crates are sold | Hold | R |

The net does not have to go exactly round the school. While it is in the water, a school within 20 m of the middle of its ring stays calm, also with the engine running, and gathers there. The panel at the top right counts the fish in the ring. While the ring is hauled the count stays, and everyone sees up to 12 of those fish circle and leap in it.

One haul takes the whole school, which is 16 to 32 fish. The net comes up over the stern, opens by itself and drops them all on deck. There they slide with the roll until somebody brings them to the hatch.

Her catch has no set limit. Two things have room for only so much:

- **The deck** has places for 96 fish. When those in the net would be more, the rest stay in the sea and the panel says **Clear the deck first**.
- **The racks** hold 96 crates, eight in each of the twelve. That is 384 fish.

A school that noise has frightened swims deeper, and some schools never come up to feed. The panel then says **School too deep**, and a [mended net](Net-Mending.md) reaches them.

## Trawling

She carries a second net on the same drum. It takes more fish at once and more work on deck.

| Step | Where | Key |
| --- | --- | --- |
| Fit the trawl instead of the ring net. The net must be on the drum | Winch controls at the stern | R |
| Shoot it | Winch controls | E |
| Tow it through the schools. The panel shows the fish in the net and warns when you are too slow | Wheel | W and S, A and D |
| Slow down below 3 knots and haul. Nobody may stand on the starboard side of the stern | Winch controls | E |
| Untie the bag that hangs over the deck. The fish burst out and spill across it | Just forward of the bag | E |
| Take a pusher, one for each of two people | Starboard bulwark, across from the benches | E |
| Lower the blade and walk the fish into the barred hatch | Middle of the deck | Hold the left mouse button and walk |
| Throw a fish by hand that a blade cannot reach | Beside the fish | R, with free hands |
| Put the pusher back | Anywhere, or at the bulwark | G, or E |

Between two hauls a third person can [mend the net](Net-Mending.md) at the tub beside the drum. The next haul then brings more.

The winch has a third net, for [shrimp](Shrimp.md), and a dredge for [scallops](Scallops.md). In Noio Bay the Blue Heron fishes [with poles](Poles.md) for skipjack, and her ring net brings live bait into a tank.

The ropes and doors ahead of an open trawl drive fish sideways into its path. So a tow that passes up to about 20 m beside a school still meets it, and the engine does not send the school down. In simulated tows of 1.5 m/s in Gull Inlet, with the engine running, a pass 10 m beside a school's middle caught 16 fish on average and one straight over it 12. Before this it was 7 either way.

The count at the top right goes on while the trawl is hauled. Everyone sees the first 12 fish swim and leap behind the floats, inside a coarse netting that ends at a float of its own. They are drawn larger the farther off the net is.

The net runs off the drum and over the roller on the transom, cod end first, and opens as the two ropes pay out. The drum gets thinner meanwhile. In the air it is one gathered bundle, and in the water it spreads. Hauled in, it narrows and winds up again until only the full bag is left behind the boat. Meanwhile the folding crane swings out over the stern. It lifts the bag over the transom, streaming with water, and holds it over the deck. It is a bag of netting packed with fish: it hangs limp under its steel ring, presses the crane down and swings with the boat until somebody unties it. Then its mouth opens, the fish pour out, and the bag sinks in above them as they go. They fall, bump into each other, bend, pile up and flap for some seconds. A few skid straight into the hatch. The empty bag dangles for a moment. Then the crane carries it round over the stern and lays it on the drum, the drum winds it up like the rest of the net, and the crane folds back over the port side. The ring net opens out from the port side, comes back over the crane's block onto the drum, and its bag empties itself over the same spot. Its haul takes 10 seconds, so that the crane has time to carry the heavy bag (`HeronWatch.RingShoot` and `RingHaul`, 4 and 10 s).

For each counted fish up to three more are drawn beside it, so that a haul looks like one. They lie near it, can be pushed like it and go down the hatch with it. The count on screen, the crates and the pay only know the counted ones. The more fish a haul has, the fewer are added, and never more than 220 are drawn for one haul. Those of a haul before it that still lie on deck come on top.

Below the hatch the fish fill crates by school, and from the sorting table on it is the ordinary work above. The fish count as caught once the bag is aboard. The bag is solid, and the next haul waits until it is empty. Fish left on deck slide with the roll, and the next bag may be opened on top of them.

In the scripted checks a heavy bag takes two people with pushers 15 seconds, one person 26 seconds, and one person throwing by hand 75 seconds. A real crew will be slower.

## The rest of the work

**G** puts a crate down. **Q** while walking pushes loose crates.

Three jobs make a crew: one steers and works the net, one packs, one stows and looks after the power. Two people can do it all by moving around.

What can go wrong:

- Haul above 4.5 knots and the ring sweeps open. The fish go back to the school.
- Roll 9 degrees with a rack open and its crates fall out and slide.
- Roll 10 degrees while a crate is in the chute and it jams. Lock the feed on deck, then set the brake and hold E at the handwheel below.
- Run the net, the bilge pump and the chute together for a second and the breaker trips. Any two are fine. An overheated engine trips it too. Reset it at the board in the engine room.

## The life ring

Its post is at the stern to starboard, in reach of the winch controls and of fish that lie loose on deck. Take the ring with E, throw it with the left mouse button, and hold the same button beside the post, with free hands, to haul it in.

The line comes in at 5.6 m/s past the boat, whatever way she has on. Before, it came in at that speed through the water, so at her full speed of about 5 m/s the ring hardly got nearer, and it looked as if hauling did nothing. Boat and ring were measured at -2 to 7 m/s, from eight sides, up to 28 m off, level and rolling, with and without a swimmer: 960 cases on each of the three boats, and every one comes aboard.

The prompt for hauling now stays beside the prompt of the working deck. Before, a loose fish or the winch in reach hid it.

| Name | Where | Meaning |
| --- | --- | --- |
| `gone` in `Watch.StepRing` | Watch.cs | How far the ladder moved over the water in this tick, metres. The ring moves as far while it is hauled |
| `tickHull` | Watch.cs | The boat at the start of the tick |
| `Watch.Hauling` | Watch.cs | The prompt "Hold LMB  Haul line" |
| `ship` in `SeaTrial.ShipHint` | SeaTrial.Heron.cs | What the working deck offers where the player stands. Shown behind `Hauling` when both apply |

## Provisional choices

These are the easiest versions to change later. None of them is approved yet.

| Choice | Now |
| --- | --- |
| Fishing gear | The ring net and the trawl. The six rod holders are not used on this boat |
| Trawl | Comes with the boat at no cost, because the design has no price for one. It catches mackerel, pollock and herring only. The [shrimp net](Shrimp.md) and the [scallop dredge](Scallops.md) come with the boat too |
| Hold | 96 crates of 4 fish, as many as the racks hold. Nate asked to take out the earlier limit of 12 |
| Buying her | She becomes the only boat the company sails. Tin Minnow's net and longline kit do not fit her |
| What she may sell | Net fish, without buying the separate Net |
| Speed | About 10 knots, and about 4 with the net out |
| Inside ladders | They move you at once, behind a short blink. Landing from a jump does not blink. There is no climbing animation |
| Being towed home | The rescue scene is still framed for Tin Minnow |

Prices, quotas, unlock order and the save format are unchanged.

## Names and values

The boat, in [HeronHull.cs](../Assets/Minnow/Core/HeronHull.cs). Positions are deck metres from the middle of the boat: +X starboard, +Y up, +Z forward.

| Name | Value | Meaning |
| --- | --- | --- |
| `Mid` | 9 | Distance from the transom to the middle. The model measures from the transom, so model Z = deck Z + `Mid` |
| `Width`, `Length` | 6.7, 18 | Inside width between bulwarks, and length at the waterline |
| `Bulwark` | .94 | Height of the side to jump over. Beside the wheelhouse the way is closed up to its roof, 3.3 m, because nobody could walk out of there again. That part starts at deck Z 1.5, where the walkway map narrows to the steps |
| `Beside(p)` | Z 1.5 to 5.66, 1.7 to 3.75 m from the middle line, below 3.3 | The same strip for the tote. `p` is the tote's middle in deck metres. It is solid for a tote, which bounces off and stays on the after deck, because nobody can fetch one from there |
| `Low` | −2.33 | Height of the hold floor |
| `DryKg` | 141506 | Empty weight |
| `Float`, `Draft` | 1.3, 1.2 | Main deck above flat water, and depth of the buoyancy points at rest |
| `Damping` | 3.2 | How quickly heave, roll and pitch die out, per second |
| `Thrust` | 86000 | Full ahead, newtons |
| `DragScale` | .5 | Water drag per kilogram compared with Tin Minnow |
| `RudderForce`, `SternArm` | 20000, 8 | Rudder newtons per m/s of flow, and its distance aft of the middle |
| `YawDamping` | 16 | Resistance to turning, per kilogram |
| `NetDrag` | .13 | Extra drag with the net out, per kilogram |
| `Inertia` | 29.3, 32.5, 5.3 | Resistance to pitch, yaw and roll, per kilogram |

The trawl, in [HeronTrawl.cs](../Assets/Minnow/Core/HeronTrawl.cs). The design has no numbers for it, so everything marked trial is a first guess.

| Name | Value | Meaning |
| --- | --- | --- |
| `ShootSeconds`, `HaulSeconds` | 8, 14 | Winch time out and in. Trial |
| `Warp` | 30 | Metres from the stern to the mouth of the net. Trial |
| `HalfMouth` | 6 | Half the width of the mouth of a torn net, metres. Trial |
| `Half` | 6 to 9.6 | The same with the tears that are [mended](Net-Mending.md), 1.2 m more for each. The dredge keeps its own |
| `Mend` | | The `NetBench` where the crew mends it |
| `Reach` | 16 | Deepest fish it catches, metres. The ring net stops at 4, or up to 16 when it is mended. Trial |
| `MinPace` | .6 | Below this speed in metres a second the mouth hangs shut. Trial |
| `throwTicks`, `throwReach` | 75, .9 | Ticks for one hand-thrown fish, and how close it must be in metres. Trial |
| `HatchHalf`, `HatchAft`, `HatchFore` | .62, 3.3, 4.9 | Edges of the barred hatch, model metres |
| `Knot`, `Rack` | 1.45, 2.8 and 2.75, 7 | Where to stand to untie the bag and to take a pusher. Starboard and forward, model metres |
| `Arm` | .83 | From the feet to the middle of the blade, metres |
| `On`, `Landed`, `Open`, `Bag` | | The trawl is fitted, the bag hangs over the deck or the dredge lies on it, it is untied, and the fish in it |
| `Blocked` | | Somebody stands where the bag comes down, so the winch waits |
| `Mouth`, `Pace`, `Shut` | | Where the net's mouth is, its speed, and whether that is too slow to fish |
| `Pushers` | | For both pushers: crew slot of the holder or −1, blade down, and the way it faces |
| `Loose` | | Every fish on deck: `Slot`, `At`, `Yaw`, `Fall` (ticks since it went over the hatch), `Out` (ticks since it slid out of the cod end) and `Kind` |
| `Fresh`, `Spilled` | 50 | `Out` stops there, after one second, and fish that came another way start there. `Spilled` is the trip tick a fish slid out. In the packet `Out` shares five bits with `Fall`: 1 to 18 is a fall, 19 to 31 a fresh fish in steps of 4 ticks |
| `BoxCount` | | Crates the fish in the net, on deck and under the hatch will fill. The net takes no more than the hold has room for, nor more than `Heap` with what still lies on deck, see [Scallops](Scallops.md#names-and-values) |
| `Dump(haul,clock,tick)` | | The end of a haul of the ring net. It puts the fish of `haul` in the net and opens it. They begin to age at the trip's tick `clock`, and `tick` is the plant's |
| `Landed`, `Open` | | A full cod end is aboard. A net is open and its fish run out. `Open` without `Landed` is the ring net |
| `Space` | | How many more fish the deck has places for: `Heap` less `Pieces` |
| `Within`, `Shown` | 12 | Kind and mark of the first fish in the trawl, or of those in the ring net while it is hauled, for drawing them in the water. None for the shrimp net and the dredge. A packet with more than 12, or with a kind that neither net takes, is refused |
| `Herd` | | One tick of driving schools into the path of the open trawl. `ahead` is the way it is towed, `along` how far a school is ahead of the mouth, and `side` how far off to one side. It uses `NetHaul.Draw`, with the reach and speed of Tin Minnow's net |
| `HeronHull.CodEnd`, `Hung`, `Bagged`, `Hanging` | | Size and place of the dredge on deck and of the hanging bag, whether one of them is there and blocks the way, and that it is the bag |
| `Pour`, `High` | 1.45, 1.95 and .8 | Under the middle of the hanging bag, model metres, and how high over the deck the fish leave it. They start forward from there, every third one 2.6 times as fast |
| `gush` | 6 | Ticks after the untying in which two fish come out in each tick. After that one a tick, and one in two ticks for the last 8. Faster, and the packet of a usual haul no longer fits one datagram. Trial |
| `Any(k)` | −1 to 1 | The next fish's own number `k`, for its place, speed and turn |
| `SpillBed.Fish.Firm`, `Heap`, `Rest`, `Slump` | .1, .36, 4 s | Share of its room on deck that a fish keeps others off. It is `Heap` when it falls in among others, and grows to `Rest` in four seconds, which makes the heap slide apart. The fish of the deck practice and the ones from the poles keep 1 |
| `HandPose.Pusher` | after `Crate` | Both hands hold a pusher. Walking is at most 1.3 m/s with the blade down and 2.4 with it up |

The loose fish slide in the same [SpillBed](../Assets/Minnow/Core/SpillBed.cs) as the [deck practice](Deck-Spill-Unity.md). [TrawlView.cs](../Assets/Minnow/Runtime/Heron/TrawlView.cs) draws everything. The hatch, pushers, loose fish and the net bag on deck are copies of the detailed models in [Tools/Astra](../Tools/Astra/README.md), so generate Sea Trial again after pulling them. A coloured band on the blade tells the two pushers apart. The rope on the bag (`Tie`) is hidden once the bag is open. [TrawlCrew.cs](../Assets/Minnow/Core/TrawlCrew.cs) is the scripted deckhand of the checks.

Each screen works out the picture by itself from what the packet already held, so these animations cost no traffic. The packet layout has been 155 or higher since the turn of a fish on deck takes one byte instead of two, which keeps the packet of a usual haul in one datagram.

The shape of the nets, in [HeronNets.cs](../Assets/Minnow/Core/HeronNets.cs). It has no Unity in it, so the checks can watch it (`only HeronNetLook`, `only HeronNetLengths` for every length on the way out and in, `only HeronNetRise` for full nets that come out of a rough sea, and `only HeronNetAgain` for a net that goes out again straight after a haul):

| Name | Value | Meaning |
| --- | --- | --- |
| `Step(w,mouth,afloat,dt)` | | One frame. `mouth` is the middle of the trawl's headline, and `afloat` gives the place on the sea above or below a point, both in model metres |
| `Twine`, `Rope`, `Drops`, `Corks` | | Strands with two ends and a radius, for netting, ropes and running water, and floats with a diameter |
| `Folds`, `Heart`, `Sides` | 14 | Tubes of cloth, as rings of 14 points: gathered netting wherever a net is in the air, and the dark inside of the bag behind the fish |
| `Rise`, `RingRise` | 5.5, 5.5 | Seconds before the end of a haul when the bag leaves the water, for the trawl and for the ring net |
| `Tail` | 11 | Length of the trawl behind its headline, metres |
| `Long`, `skirt` | 1.7, .24 | Length of the bag from its steel ring to the knot, and of the loose netting under the knot, metres |
| `Hang`, `Aboard(left,afloat)`, `Away(since)` | | Where that ring hangs over the deck, its way there from the sea, and its way to the drum `since` seconds after the last fish fell out |
| `Crane`, `Swing(w,afloat,catching,dt)` | | The crane below, and what sends it to where it is needed next |
| `side_`, `tow`, `fall` | .85 m | Middle of the crane's block while the ring net runs over it and while it tows the dredge, and the rope between that and the bag's ring |
| `Reeve(from,radius)` | | The rope from the bag's ring up over the sheave and back |
| `Spool`, `trawl`, `seine` | | The net on the drum, see below, and the two nets that can be wound up there |
| `Reel(to,from,dt)`, `on`, `aim`, `miss`, `known` | m | Winds the net until `to` metres are on the drum, coming from the point `from`. `on` is what is there, `aim` what should be, and `miss` the difference that is left when the net passes from one hand to the next, such as from the winch to the crane. It evens out within a second. `known` is false before the first frame of a net, which then lies there at once |
| `Held`, `Brail`, `floats`, `whole`, `gap` | 10.5, 1.5, 44 | Metres of the ring net without corks, metres by which the ends of the trawl's headline come aboard before its middle, corks on the ring net, half its length, and metres from cork to cork |
| `Bag`, `Hook`, `Low`, `Tied`, `Gape` | | Whether the bag is in sight, its upper and lower end, that nobody has untied it, and how far its mouth is open, 0 to 1 |
| `Afloat`, `trail`, `cod`, `lying` | | A bag with fish still floats at the end of the net, and the crane has not taken it. `Bag` is false then. `trail` is the line through its middle, which `Towed` and `Ringed` give to `Lift`, and `cod` the metres at the end of the trawl that `Lift` draws instead of `Towed`. `lying`: the crane has it, but its neck is not out of the water yet, so the fish still float |
| `foot`, `head`, `under`, `lies_` | | Metres from the drum between which the trawl's netting hangs in the air, metres from the cod end's float up to the sea, and that somebody who has just come sees a bag that still floats |
| `Drip(place,wide,afloat)`, `Drop(i,round)`, `Fall(at,age,full,floor)` | 30 | Water that runs out of a net on its way in. `place` gives the middle of the net from the sea (0) to where it is dry (1), `wide` is half its width. `Drop` tells how many seconds ago drop `i` fell and how often it has, and `Fall` draws it. The bag uses those two as well |
| `Kind`, `Mates` | | What is in it, and how many fish are drawn beside each counted one |
| `load`, `Fat`, `Deep` | | Smoothed weight of the bag, in mackerel. From it come half its thickness and how high the fish stand in it |
| `chain`, `old`, `side`, `links` | 9 | Points of the line through the middle of the bag, where they were a hundredth of a second ago, and a way across the bag at each. They hang, swing and fold like a rope, stiffer where the fish are. `Rail` keeps them off the transom and the bulwark: `Wall` pushes a point out at the side if it is nearer to that than to the top. After a frame of more than `longest` (.3 s) the bag moves along with its hook |
| `bob`, `heave`, `sag`, `heavy`, `beat`, `rest` | .2 m, 170, 8, 2.6 | How far its ropes have stretched and how fast, how far a full bag stretches them, the load that counts as full, and the pace and calming of that spring. An emptied bag jumps up |
| `Thick(d)`, `Surface(d,a,more)` | | Half the thickness of the bag `d` metres over the knot, and the place there at the angle `a` round it |
| `Within(p,r)` | | Keeps one ball of a fish, `r` half as wide, inside the netting while it pours out. False once it is under the mouth |
| `Gather(line,from,folds,twine,wound)`, `line`, `Twines` | 6 | Gathered netting along `line`: folded cloth with twine wound round it, `Twines` strands each way. Each point of `line` has its place (`At`), half the thickness of the netting both ways (`Wide`, `Tall`) and the way it is spread (`Flat`). `from` is the metres of net up to the first point, so that the folds travel with the net. Without `twine`, or past the first `wound` points, no twine is wound round it: meshes lie over it there instead |
| `Across(along,flat,w,h)` | | The way across a net that runs along `along`. Where it runs off sideways its rows slide past each other, so a bend makes it narrower (`w`) and it does not cross itself |
| `Lace(from,all)` | | The two ropes along the edges of the netting in `line`, and the floats that are not on the drum yet |
| `lies`, `turns`, `sideways`, `folded` | 0 to 1 | In `Lift`: how far the rows of the net to the hanging bag have turned where it folds back over the coils, how far they should, the way they lie then, and whether it does fold back |
| `knee`, `lift`, `slip` | | In `Lift`, for the slack net behind the bag: where along it the roller on the transom is, 0 to 1, how far that holds it up, metres, and how far the empty ring net has slipped off the crane's block |
| `Wet`, `Broke` | | Seconds since the bag broke the surface, and where |
| `Anew`, `tick` | | This was the first step of a trip, seen by `HeronWatch.Tick` starting again. `HeronNets` and `FishPour` then forget the last trip |
| `Shoal`, `Room` | | Middle of the fish still in the water, and half the net's width there |
| `left`, `phase`, `spare` | | Seconds left of the haul or the shooting, smoothed, the winch's phase in the last frame, and seconds not yet stepped |
| `cells`, `front`, `back` | 16 | Diamonds across the trawl, and the two rows of knots that are being tied together, also for the ring net's `band` |
| `Buoy` | .32 m | Size of the float on the trawl's cod end: in the water, on the hanging bag and on the drum. It is drawn once, and stays on the sea until the bag's knot comes up to it |
| `rims`, `rim`, `full`, `hump`, `Hump(m,wide)` | | In `Towed`, for the trawl in the water. It is gathered netting as on the drum, with meshes over it. `full` is 1 where that goes from edge to edge, near the boat and at the cod end, and 0 where the net is wide open. There only its middle seam and its two edges are gathered: `rims` holds those, `rim` is half their width. `hump` is how far its back stands out of the water |
| `half1`, `half2` | | Places halfway from the middle of a row to its edges. They ride on the waves too, so that the meshes do not sink between |
| `Neck(m)`, `join`, `dry_`, `clear_` | | Half the width of the net where it comes out of the water, `m` metres from its cod end. `join` is 0 there and 1 a metre farther out. `dry_` counts the points of `line` that are in the air. `clear_` goes to 1 once all of the cloth is in the water: then it no longer narrows to the bundle |
| `cut` | | How far from the middle the headline crosses a row, 0 to 1. Ahead of it there are no meshes |
| `mouth_`, `near` | | Metres from the sea at the stern to the middle of the headline, and half the width there. The headline stays drawn out along the net until that has opened |
| `wet`, `span`, `band`, `parts`, `fall`, `across` | 1.5 m, 5 | In `Ringed`: metres of each half that are in the water (`wet`, and `span` at most the whole half), half the width of the gathered netting along the corks, which gets wider as the ring gets smaller, its pieces, how far the netting hangs down from the corks, and the meshes across the band |
| `Rest(dt)` | | Winds the rest of the net onto the drum within about a second, between two sets and while the dredge is fitted |
| `gone`, `burst` | | Seconds since the last fish left the bag and since it was untied |
| `idle`, `carry`, `leave` | .4, 3.3, 6.2 s | How long the empty bag still hangs there, how long the crane then takes to lay its neck on the drum, and when the drum has wound it up, counted from the last fish |
| `shed`, `Shed(w)`, `Out(since,afloat)` | | A new net goes out while the crane still holds the empty bag. The bag is the end of that net, so the crane takes it out to the sea again: `Shed` starts that, and `Out` is where its ring then is. Once the bag lies on the drum it goes out with the net instead |
| `lead`, `run_`, `Sheds(t)`, `Since(w)` | 1.4, 2.6 or 1.7 s | Seconds of the shooting until the net's end is at the sea, which are `run_` from the drum and `Sheds` with the empty bag on the crane (trawl, ring net), and how long the shooting has lasted |
| `let`, `low` | | Seconds since the crane let go of the end of a new net, and how far its bare hook is down at the sea, 0 to 1. It goes down before a haul and up again after a net went out |
| `part`, `again`, `lifts`, `aside` | | In `Towed`: share of the net between drum and stern that is out while the crane has the bag, whether the crane takes it out first or lifts it in, and how far the net's end is drawn across to where the crane takes it, 0 to 1 |
| `Wind(since)`, `wind`, `laid` | 4.4 | How far the drum has turned by then to wind up the empty bag, and how far it turns in all, radians. `laid` tells that the neck is on the drum and the crane has let go |
| `share`, `far`, `reach`, `open`, `spread` | | In `Towed`: share of net and ropes that is out, metres from the drum to the cod end and from the transom to the mouth, and how wide the mouth is |
| `Middle(s)`, `Wide(m)` | | Middle of the net `s` metres from the drum, and half its width `m` metres from its cod end |
| `ajar`, `half`, `sure`, `drawn`, `ends`, `tip` | | How far the mouth is open, smoothed, half with too little speed and 1 with enough. In `Towed`: share of the time that the net itself takes and not its ropes, how much the net points to its mouth and not straight astern, how far the headline is drawn out along the net, 0 to 1, metres from the drum to the ends of the headline, and to where the cloth starts. That draws back to the middle of the headline once its ends are off the drum |
| `At(d)`, `run`, `tail` | | In `Ringed`: a place on the cork line, `d` metres of net from the far side of the ring, metres of each half that are out of the water, and how far the end of the net is from the water, on its way out from the drum or in again |
| `road`, `mile`, `Road(p)`, `Way(s)` | | In `Ringed`: the way of the net through the air, as points and the metres to each, from the water over the sheave to the drum and round it. `Road` adds a point, and `Way` gives the place `s` metres along |
| `Spread(s)`, `Half(s)`, `pull`, `corner` | −.05 m | Which way the net is spread there and half how wide, how much of the ring is drawn to the corner of the boat, and how far forward of the transom that corner lies |

The net on the drum, in [HeronSpool.cs](../Assets/Minnow/Core/HeronSpool.cs). Each net is worked out once as a long spiral, and every metre that comes in or goes out is a metre of it. So the net grows coil by coil, and its floats lie where they came on:

| Name | Value | Meaning |
| --- | --- | --- |
| `Hub`, `Brim`, `bit` | .74 m, .2 rad | Middle of the drum, how far from its axle the whole net reaches, and the turn from one ring of cloth to the next |
| `Coil(towed,lead,net)` | | One net, wound up: `towed` for the trawl, which lies wide over its own ropes, and not for the ring net, which goes from cheek to cheek (`across`, 3.9 turns) and then starts the next layer. `lead` and `net` are metres of rope and of netting |
| `Cloth`, `Twine`, `Rope`, `Corks` | | Its tube of cloth, its strands, and its floats, each with the turn it lies at, its place across the net and its size. All as they lie at a turn of 0 |
| `Full`, `Lead`, `Most`, `Bare`, `first`, `metre` | | Metres of it, metres of rope at its start, the turn with all of it on, rings of the spiral that have no netting, the turn where the netting starts, and the metres at every `bit` |
| `Far(turn)`, `Along(turn)`, `Wide(turn)`, `Tall(turn)`, `Last(turn)` | | How far from the axle and along it the net lies at a turn, half its width and thickness, and how far it is drawn together at its end |
| `Ring(turn,drum)`, `Edge(turn,side,drum)` | | The ring of cloth and a place on the outside there, with the drum turned by `drum` |
| `Angle(on)`, `Metres(turn)` | | The turn at which so many metres are on, and back |
| `Net`, `On`, `Coiled`, `Face`, `Turned` | | The net that is fitted, its metres on the drum, the turn of the drum since it was bare, where the net leaves it as an angle from the top, and the turn of the drum: `Coiled` and `Face` together. It grows while the top goes forward, which brings a net in |
| `Rings`, `Threads`, `Bits`, `End` | | How many rings of `Cloth`, strands of `Twine` and pieces of each rope are on, and where the net leaves the drum |
| `Fit(net)`, `Wind(on,to,dt)`, `Hold(on)`, `Spin(turn)`, `Meet(to)` | | Puts another net on, all of it. Winds it to `on` metres with the net coming from `to`, does that without turning `Face`, turns the drum on with the end of the net, and the angle where a net from there meets the drum |
| `Leave(line,to,from)` | | Starts a line of free netting at the drum. Gives the place where it leaves and the metres up to its first ring (`from`) |

The folding crane on the port side holds all of this, in [HeronCrane.cs](../Assets/Minnow/Core/HeronCrane.cs). Like the nets it is only a picture that each screen works out by itself: nobody bumps into it, it is not in the packet, and no rule waits for it. It swings out over the stern when a haul starts, lifts the bag with its block, dips under the weight, springs up as the fish run out, and folds back. The ring net runs over its block on the port side, and the dredge is towed and lifted by it. `only HeronCraneArm` checks it:

| Name | Value | Meaning |
| --- | --- | --- |
| `Bone` | 11 | The stiff parts: what stands still (`Fixed`, with the exhaust stack that is in the same model), the turning `Crown`, the `Inner` and `Outer` boom, the `Tip` of the beam, the hanging `Block` and its `Wheel`, and barrel and rod of the two cylinders |
| `Foot`, `Elbow`, `End`, `Axle` | | The joints in the resting model, metres: foot of the inner boom, elbow, end of the outer boom, axle of the sheave |
| `heelLow`, `heelHigh`, `kneeLow`, `kneeHigh` | | The pins at both ends of the two cylinders |
| `Step(over,quick,dip,pull,way,dt)` | | One frame. `over` is where the end of the boom should be, or null to rest, `quick` how eagerly it follows (1/s), `dip` how far a load presses it down, `pull` the way the block hangs, `way` the level way a net runs over the sheave |
| `Reset()`, `known` | | The next step puts it straight where it belongs, as on a screen that has just joined |
| `at`, `speed`, `rest`, `fastest` | .55 rad/s, 1.9 and 1.7 m/s | The end of the boom as an angle round the post, metres out and metres up, how fast that changes, where it rests, and the most it may change |
| `bent`, `down`, `twist`, `spin`, `fed` | | The smoothed dip, the way the block hangs, the turn of its swivel, the turn of the sheave, and the metres of rope `Feed` heard of last |
| `Slide`, `straight`, `Out` | 2.75 m, .985 | Most that the beam slides out of the outer boom, the share of their full length to which the booms stretch before it does, and how far it is out |
| `inner`, `outer`, `innerUp`, `outerUp`, `across` | | Lengths of the booms, how steep they are at rest, and the axis they fold round |
| `Place(dip)`, `Ram(…)`, `Set(…)` | | Works out the joints from the end of the boom, aims a cylinder from one pin to the other, and stores the turn and shift of a part |
| `Pose(bone)`, `Move(bone,p)` | | Turn and shift of a part, and where a point of the resting model is now |
| `Hub`, `Tip`, `Along`, `Level`, `Groove` | .36 m | Middle of the sheave, end of the boom, the way the outer boom points, the level way ropes run over the sheave, and the radius they run at |
| `Cable`, `OnCable(p)` | | The cable from the mast to the elbow, which now moves, and whether a point of the mast's model is on the stiff one that it replaces |
| `Bind(points,faces,first,second,share)`, `Part(low,high)` | | Sorts the model's points by part. The model is one mesh of some 460 loose pieces, and the box round a piece tells where it belongs. Only the bright rods belong to two parts, so that they get longer |

[CraneView.cs](../Assets/Minnow/Runtime/Heron/CraneView.cs) puts those bones (`bones`, under `hold`) into copies of the crane's near, far and shadow mesh, and draws the two halves of the beam (`beams`), the steel collars that they slide out of (`collars`), and the cylinder on top with its bright rod (`rams`). `Moves` tells that this worked. The game has to read the meshes for that, so `AstraModels` keeps `HeronGantry` and `HeronMast` readable. Without it the crane stands still and a warning is logged.

The fish in the bag and on deck, in [FishPour.cs](../Assets/Minnow/Core/FishPour.cs). Every screen works them out for itself, around the places that `HeronTrawl` gives the counted ones:

| Name | Value | Meaning |
| --- | --- | --- |
| `Step(w,nets,dt)`, `Shown`, `Packed` | | One frame after `HeronNets.Step`, every fish to draw with its place, turn and bend, and how many of them are still in the bag |
| `Place(slot)` | | Middle of the drawn body of the counted fish in that slot of the deck, or null |
| `One.Out` | | What the host said last of how long that fish has been out. When it goes back, another fish has the slot. `Match` also tells fish apart by their size, and never gives a fish on deck the body of one that is on its way down the hatch |
| `Most`, `Mates(haul,kind)` | 220 | Most fish drawn for one haul, and how many are drawn beside each counted one |
| `Bulk(kind)` | | Room that one takes in the bag, in mackerel |
| `One.P`, `One.O`, `dots` | 4 | The balls that a fish is made of, from tail to nose, now and one step ago. Their speed is the difference |
| `One.Slot`, `Lead`, `Off`, `Goal` | | Its slot on deck, or the counted fish it belongs to and where beside that one it wants to lie, and where it is drawn to |
| `One.Cheek`, `Spin`, `Radius`, `Gap` | | The way its upper cheek faces, how fast it rolls, half the width of a ball, and metres from ball to ball |
| `One.Down`, `Landed`, `Keen` | | It goes into the hatch, it has touched the deck or another fish, and it is so far from its goal that the others give way |
| `One.Inside`, `Net` | | Some of the fish is still in the bag, and the step that keeps it from going through the netting |
| `One.Still`, `Asleep` | .7 s | Seconds since it last moved. After that it rests and costs nothing until something touches it |
| `One.Flap`, `Hard`, `Lively` | 12 s | Seconds into a burst of flapping, how hard it is, and how long a fish flaps after it came out. Trial |
| `packed` | | For each fish in the bag how far up it lies, and its own number. The lowest leave first and the others sink |
| `Spray` | | Drops that the first fish throw up when they hit the deck |
| `h`, `pairs`, `cells`, `next` | .01 s | One step, the balls that may touch in it, and the grid that finds them |
| `Hold`, `Touch`, `Ground`, `Blades` | | A fish keeps its length and bends only so far, two balls push each other apart, the deck with its fittings, and the pushers. A blade slides over a fish that the host's blade has left behind |
| `Curl(at,normal,length,bend)` | | Bends a corner of a fish model |

Everything else that lies loose, in [DeckPile.cs](../Assets/Minnow/Core/DeckPile.cs): scallops, rubble and scoops of shrimp.

| Name | Value | Meaning |
| --- | --- | --- |
| `Settle(fish,lie)` | | How high each piece lies on the ones that came before it, and how it leans |
| `Pose(n,kind,age,lie,from)` | | Height and turn of piece `n`, `age` seconds after it left the net at the height `from`: it tumbles, bounces once and lies still |
| `high`, `deep`, `ends` | .55, .19, .32 | Highest that a piece lies, metres, and as shares of its length its width and where it rests on others |

What [TrawlView.cs](../Assets/Minnow/Runtime/Heron/TrawlView.cs) keeps for the fish in the nets and the ones that fall:

| Name | Value | Meaning |
| --- | --- | --- |
| `nets`, `pour` | | The `HeronNets` and the `FishPour` of this screen |
| `twine`, `ropes`, `drops`, `corks`, `folds`, `heart`, `inside` | | The three `StrandMesh`es that show the strands, the floats, the two `ClothMesh`es for the tubes of cloth, and the paint of the bag's inside, which is pink behind shrimp |
| `spool`, `coil`, `coilTwine`, `coilRopes`, `coiled` | | What turns with the drum: the cloth, twine and ropes of `HeronSpool.Coil`, and the net that they show. They are built once for each net, and `Cut` then draws as much of them as is on the drum. `HeronView` hides the net of the drum's own model, and a steel barrel (`Drum barrel`, .42 m) fills the drum under the coils |
| `limp`, `Limp`, `looks`, `Look`, `Bends` | 13 | One object for each fish of the pour, and for each kind its materials and its mesh bent in 13 steps. Only a mesh that the game may read can be bent, so `AstraModels` keeps `LooseMackerel` and `LooseHerring` readable. Another one stays straight |
| `water` | | The [NettedFish](../Assets/Minnow/Runtime/NettedFish.cs) that moves the fish and makes their splashes. Tin Minnow's net uses the same class |
| `caught`, `caughtKind` | | Models of those fish, and the kind each one shows now |
| `open`, `room`, `spread` | | In `Catch`: 1 with the net all the way out and 0 when it is in, the radius of the ball of fish, and the size of their leaps and splashes |
| `NetBall.Fit(half,open)` | | In Core/HaulGuide.cs: that radius for a net drawn `half` metres wide to each side. The ball fills at most 80 percent of it. 0 when no fish fit any more, so they leave the water just before the ring is all the way in |
| `fell` | | When the fish in each deck slot left the net, seconds |
| `lie`, `lift`, `ground`, `face` | | For pieces that are no fish: how each one lies on the others, the same smoothed, where it would be on the bare deck, and how it would be turned there |
| `left`, `wet` | | Ticks that a fish still counts as fresh, now and in the last frame. When they go up, the slot holds another fish than before and its fall starts. Then the fall runs by itself, also when no packet comes |
| `HeronView.Rod` | | The rod whose splashes are copied |

The working deck, in [HeronShip.cs](../Assets/Minnow/Core/HeronShip.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `MaxBoxes`, `PerBox` | 96, 4 | Crates that her racks hold (`CommercialHold.Racks`), fish per crate |
| `CommercialHold.Racks` | 96 | In Core/CommercialHold.cs: twelve racks of eight. The company's books and the save use the same number. The save looks as before, but an older build refuses one with more than 12 crates in a trip |
| `PortCodec.Largest` | 48 MB | In Core/PortCodec.Commercial.cs: most bytes in a save. Her full hold every day for 255 contracts comes to about 15 MB, and sixteen full crab baskets on the Northbound to about 40 MB |
| `Whole` | | The ring holds everything that is left of its school. The hired deckhand waits for it. Host only |
| `NetHaul.MackerelGrams`, `HerringGrams`, `PollockGrams` | 380, 135, 1,100 | Typical weight of one fish in grams, on both boats. `NetHaul.Weigh` varies it by up to 30 percent |
| `RingRadius`, `RingDepth` | 6, 4 | Size of the net ring, metres. Each [mended](Net-Mending.md) tear lets it reach 4 m deeper (`deeper`). A school whose middle is in the ring comes up whole as soon as one of its fish is within reach |
| `RingCentre` | 10 m to port, 7 m aft | Middle of the ring beside the boat |
| `SounderRange` | 150 | How far away a school is shown, metres |
| `SpillKnots` | 4.5 | Hauling faster than this loses the catch |
| `powerLimit` | 6 | What the generator carries. Net 3, pump 2, chute 2 |
| `overloadTicks` | 50 | Ticks above the limit before the breaker trips. 50 ticks is one second |
| `FishLot` | | The fish in one crate: `Id`, `School`, `Fish` (one bit each), `Kind`, `Air` (tick caught), `Ice` (tick iced, −1 before) |
| `InRing`, `Aboard`, `Booked` | | Fish in the ring that a haul would bring, crates aboard, and crates latched and counted |
| `Bait(kind)`, `Room(kind)` | | Whether a kind goes into the bait tank, and the most fish of a kind that one haul of the ring net can take now: what the tank, or the hold and the deck, have room for |
| `Tripped`, `Escaped` | | The breaker opened by itself, and the last haul lost its fish |

Code and network:

| Name | Where | Meaning |
| --- | --- | --- |
| `Deck.Boat`, `Deck.Big` | Core/Deck.cs | The boat being sailed, and true for the Blue Heron and the Northbound. Walking, stations and collision all read this |
| `HeronWatch.Fitted` | Core/HeronWatch.cs | True when the machines run in the main game, which then owns the crew, helm and hull |
| `HeronWatch.Haul`, `Strapped` | Core/HeronWatch.cs | Crates that a haul puts on the sorting table, only in the old practice scene now, and crates per rack already sold to the books |
| `RailKit.Drum` | Core/LineRig.cs | The Heron's own net. It switches off every rod holder |
| `HeronPracticeProtocol` = 720 | SeaTrial.cs | Network version of the new practice. Ordinary builds are 714, commercial builds 715 and test companies 718 |
| `HeronWire.Layout` = 143 | Core/HeronWire.cs | Version of the machinery packet, and the old practice scene's protocol. 143 is for the nearest bench being the one E works, which came with the games at the benches. Rebuild that scene for all players |
| `ShipPacket` | Core/HeronShip.cs | About 450 bytes of deck state, and up to 850 with a full trawl bag loose on deck. With shrimp on the table a few dozen bytes more. The fish in the net add up to 36 more while it is out. With 96 fish on deck about 1,130, and with a hold full of crates in hands and on the floor up to 2,100. `Datagram` = 1,200: a longer one goes reliably, because only then does the network cut it into pieces. With a deck full of rock and scallops about 1,200. A box on each of the [benches](Bench-Games.md) adds about 70. It carries `layout` = 157. 151 was for [net mending](Net-Mending.md), which adds 7 bytes, and 152 for the ring net, which adds no bytes but lets salmon lie on deck, 153 for the [scallop beds](Scallops.md), which add 2, 154 is all three together, 155 sends the turn of a fish on deck in one byte, 156 is for the games at the benches, and 157 sends how many animals are in the net (`Ringed`, 4 bytes, see [Prices.md](Prices.md)). Sent reliably on every change and otherwise 12 times a second |
| `ShipPacket.Predict` | Core/HeronShip.cs | Runs a guest's deck on by one tick until the next packet, for at most half a second. It holds `NetTime` at .1 s or more, because only the host ends a haul. Otherwise a guest would see four boxes of plain fish on the table before the real catch arrives |
| `practiceBoat`, `shipSeen` | SeaTrial.Heron.cs | The boat hosted for practice, and what this screen knows about the deck |
| `Permits` | Core/Commercial.cs | Which gear may sell a species. Owning the Heron now counts as a net |

## Checks

```powershell
dotnet run -c Release --project Tools/Checks -- only Heron
```

`only` runs the checks whose names start with that text. `only Shrimp` runs the three for [shrimp](Shrimp.md), `only Scallop` the seven for [scallops](Scallops.md). `only HeronDump` hauls four schools onto an uncleared deck, and `only HeronFullHold` books, sells and saves 96 crates. The Heron checks cover every walkway and station, going overboard and climbing back, a full hold, all the failures above, floating and turning in a storm swell, a scripted two-player catch, buying her and selling twelve fish for $300 with a reload, a whole trawl catch from the tow to the company's hold, and loose fish through ten minutes of storm without losing or doubling one.

For Unity, build the Windows development player and run:

```powershell
python Tools/HeronTrip/pair.py --exe Build/SeaTrial/Minnow.exe
```

Add `--trawl` for a trip with the trawl. The host tows, the guest works the winch and unties, and both clear the deck and then pack and stow the catch.

In Play Mode, `TestMenuSmoke.HeronSailsAndSellsInTestCompany` checks that she changes at the dock, floats and sells a crate in a test company.

Two windows open for the script. The host drives for 45 seconds and then works the hold while the guest works the net and benches. It compares both windows, checks float height, speed and heel, and saves pictures and frame rate in `Build/HeronTrip`. With the trawl, Towing, Fish on deck and Last fish are taken from above the deck, and the other pictures show what that player sees. `--port` is the UDP port, 17925 by default, and `--output` is the folder. The script places the boat on the school and presses no keys, so the keyboard prompts still need a person.
