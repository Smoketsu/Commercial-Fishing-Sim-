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
| Sort, cut, and lift an iced crate | Benches to port | E |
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
| Untie the cod end. The fish spill out on deck | Forward end of the bag | E |
| Take a pusher, one for each of two people | Starboard bulwark, across from the benches | E |
| Lower the blade and walk the fish into the barred hatch | Middle of the deck | Hold the left mouse button and walk |
| Throw a fish by hand that a blade cannot reach | Beside the fish | R, with free hands |
| Put the pusher back | Anywhere, or at the bulwark | G, or E |

Between two hauls a third person can [mend the net](Net-Mending.md) at the tub beside the drum. The next haul then brings more.

The winch has a third net, for [shrimp](Shrimp.md), and a dredge for [scallops](Scallops.md). In Noio Bay the Blue Heron fishes [with poles](Poles.md) for skipjack, and her ring net brings live bait into a tank.

The ropes and doors ahead of an open trawl drive fish sideways into its path. So a tow that passes up to about 20 m beside a school still meets it, and the engine does not send the school down. In simulated tows of 1.5 m/s in Gull Inlet, with the engine running, a pass 10 m beside a school's middle caught 16 fish on average and one straight over it 12. Before this it was 7 either way.

The count at the top right goes on while the trawl is hauled. Everyone sees the first 12 fish swim and leap behind the floats, inside a coarse netting that ends at a float of its own. They are drawn larger the farther off the net is. The fish tumble as they come out of the cod end.

Below the hatch the fish fill crates by school, and from the sorting table on it is the ordinary work above. The fish count as caught once the bag is on deck. The bag is solid, and the next haul waits until it is empty. Fish left on deck slide with the roll, and the next bag may be opened on top of them.

In the scripted checks a heavy bag takes two people with pushers 26 seconds, one person 34 seconds, and one person throwing by hand 66 seconds. A real crew will be slower.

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
| `On`, `Landed`, `Open`, `Bag` | | The trawl is fitted, the bag lies on deck, it is untied, and the fish in it |
| `Blocked` | | Somebody stands where the bag comes down, so the winch waits |
| `Mouth`, `Pace`, `Shut` | | Where the net's mouth is, its speed, and whether that is too slow to fish |
| `Pushers` | | For both pushers: crew slot of the holder or −1, blade down, and the way it faces |
| `Loose` | | Every fish on deck: `Slot`, `At`, `Yaw`, `Fall` (ticks since it went over the hatch), `Out` (ticks since it slid out of the cod end) and `Kind` |
| `Fresh`, `Spilled` | 50 | `Out` stops there, after one second, and fish that came another way start there. `Spilled` is the trip tick a fish slid out. In the packet `Out` shares five bits with `Fall`: 1 to 18 is a fall, 19 to 31 a fresh fish in steps of 4 ticks |
| `BoxCount` | | Crates the fish in the net, on deck and under the hatch will fill. The net takes no more than the hold has room for, nor more than `Heap` with what still lies on deck, see [Scallops](Scallops.md#names-and-values) |
| `Dump(haul,clock,tick)` | | The end of a haul of the ring net. It puts the fish of `haul` in the net and opens it. They begin to age at the trip's tick `clock`, and `tick` is the plant's |
| `Landed`, `Open` | | A cod end lies on deck. A net is open and its fish run out. `Open` without `Landed` is the ring net |
| `Space` | | How many more fish the deck has places for: `Heap` less `Pieces` |
| `Within`, `Shown` | 12 | Kind and mark of the first fish in the trawl, or of those in the ring net while it is hauled, for drawing them in the water. None for the shrimp net and the dredge. A packet with more than 12, or with a kind that neither net takes, is refused |
| `Herd` | | One tick of driving schools into the path of the open trawl. `ahead` is the way it is towed, `along` how far a school is ahead of the mouth, and `side` how far off to one side. It uses `NetHaul.Draw`, with the reach and speed of Tin Minnow's net |
| `HeronHull.CodEnd`, `Bagged` | | Size and place of the bag, and whether it lies there and blocks the way |
| `HandPose.Pusher` | after `Crate` | Both hands hold a pusher. Walking is at most 1.3 m/s with the blade down and 2.4 with it up |

The loose fish slide in the same [SpillBed](../Assets/Minnow/Core/SpillBed.cs) as the [deck practice](Deck-Spill-Unity.md). [TrawlView.cs](../Assets/Minnow/Runtime/Heron/TrawlView.cs) draws everything. The hatch, pushers, loose fish and the net bag on deck are copies of the detailed models in [Tools/Astra](../Tools/Astra/README.md), so generate Sea Trial again after pulling them. A coloured band on the blade tells the two pushers apart. While it comes aboard it hangs, tied end down, from two ropes to the port power block and the starboard post (`hoists`). The rope on the bag (`Tie`) is hidden once the bag is open. The towed net is still floats, ropes and coarse netting. [TrawlCrew.cs](../Assets/Minnow/Core/TrawlCrew.cs) is the scripted deckhand of the checks.

What [TrawlView.cs](../Assets/Minnow/Runtime/Heron/TrawlView.cs) keeps for the fish in the nets and the ones that fall:

| Name | Value | Meaning |
| --- | --- | --- |
| `tail`, `bunt` | 11, 6 | Length of the towed net behind its floats, and how far behind them the fish swim, metres |
| `belly` | 2.9 | From the middle of those fish to the netting on each side of a wide open net, metres |
| `least` | .27 | The narrowest that a net with fish in it is drawn, as a share of its full width, so that they still fit |
| `back`, `half` | | Rows of the netting: metres behind the floats, and half the width there |
| `water` | | The [NettedFish](../Assets/Minnow/Runtime/NettedFish.cs) that moves the fish and makes their splashes. Tin Minnow's net uses the same class |
| `caught`, `caughtKind` | | Models of those fish, and the kind each one shows now |
| `open`, `room`, `spread` | | In `Catch`: 1 with the net all the way out and 0 when it is in, the radius of the ball of fish, and the size of their leaps and splashes |
| `NetBall.Fit(half,open)` | | In Core/HaulGuide.cs: that radius for a net drawn `half` metres wide to each side. The ball fills at most 80 percent of it. 0 when no fish fit any more, so they leave the water just before the ring is all the way in |
| `fell` | | When the fish in each deck slot left the net, seconds |
| `rise`, `ringRise` | 4, 2 | Seconds before the end of a haul when the bag shows at the stern, for the trawl and for the ring net |
| `bait`, `start`, `coming` | | In the drawing of the bag: the ring net holds bait for the tank, so no bag comes aboard. `rise` or `ringRise`. And the bag is on its way up, or the ring net still hangs there while its fish drop |
| `left`, `wet` | | Ticks that a fish still counts as fresh, now and in the last frame. When they go up, the slot holds another fish than before and its fall starts. Then the fall runs by itself, also when no packet comes |
| `NetBall.Drop(age)` | .6 m, .35 s | In Core/HaulGuide.cs: how far above its place a falling fish still is, and how far it still turns, `age` seconds after it fell |
| `HeronView.Rod` | | The rod whose splashes are copied |

The working deck, in [HeronShip.cs](../Assets/Minnow/Core/HeronShip.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `MaxBoxes`, `PerBox` | 96, 4 | Crates that her racks hold (`CommercialHold.Racks`), fish per crate |
| `CommercialHold.Racks` | 96 | In Core/CommercialHold.cs: twelve racks of eight. The company's books and the save use the same number. The save looks as before, but an older build refuses one with more than 12 crates in a trip |
| `PortCodec.Largest` | 32 MB | In Core/PortCodec.Commercial.cs: most bytes in a save. A full hold every day for 255 contracts comes to about 15 MB |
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
| `HeronPracticeProtocol` = 648 | SeaTrial.cs | Network version of the new practice. Ordinary builds are 642, commercial builds 643 and test companies 646 |
| `HeronWire.Layout` = 142 | Core/HeronWire.cs | Version of the machinery packet, and the old practice scene's protocol. Rebuild that scene for all players |
| `ShipPacket` | Core/HeronShip.cs | About 450 bytes of deck state, and up to 850 with a full trawl bag loose on deck. With shrimp on the table a few dozen bytes more. The fish in the net add up to 36 more while it is out. With 96 fish on deck about 1,250, and with a hold full of crates in hands and on the floor up to 2,100. `Datagram` = 1,200: a longer one goes reliably, because only then does the network cut it into pieces. With a deck full of rock and scallops about 1,250. It carries `layout` = 154. 151 was for [net mending](Net-Mending.md), which adds 7 bytes, and 152 for the ring net, which adds no bytes but lets salmon lie on deck, 153 for the [scallop beds](Scallops.md), which add 2, and 154 is all three together. Sent reliably on every change and otherwise 12 times a second |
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
