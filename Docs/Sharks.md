# Sharks at the net

Sharks also come on some [squid](Squid.md) nights. There they foul lines instead of taking fish, and leave when the lamps go out. The rest of this page is about the net.

Sharks are the game's first threat. They follow a net that stays in the water and take fish out of it, one at a time. They never touch the boat, the crew or fish already aboard, and nobody is paid for dealing with them. The crew can feed them or drive them off with a [harpoon](#the-harpoon).

**Where they appear:** on every day of a Bell Bank herring contract whose offer says **Sharks reported**, when Tin Minnow sails with the net. About half of the Bell Bank offers for her net say so. Contract one never has them. The host of a test company can also call them with **Sharks** in the [test menu](Test-Menu.md) at sea.

## What the crew sees

1. **Trailing.** An alarm sounds, three fins circle the net in white foam, a **Sharks** label marks the one nearest the middle of the view and a notice counts down 25 seconds. Nothing is lost yet. With no fish in the net, the sharks only follow it.
2. **At the net.** Every 8 seconds a shark takes one fish, for at most a minute. The notice counts the losses.
3. **Gone.** They do not come back that day.

## Ways out

| Choice | What it costs |
| --- | --- |
| Bring the net home during the warning | Nothing |
| Scoop faster. Fish in the scoop, the well or on deck are safe | A fish for every 8 seconds |
| Stand by the well with a fish in hand and press **G** | That fish. The sharks leave the net alone for 16 seconds. The next throw counts 8 seconds after that one, and only while the net holds fish and another bite is still to come |
| Drive them off with the [harpoon](#the-harpoon) | One person's hands, and the fish they take meanwhile |
| Stop the winch and cut the net (**X**, then **Shift + X**) | The fish still in it, and 30 seconds to rig the spare |
| Wait | At most 7 fish of 12 |

## The harpoon

It hangs by the left corner of the wheelhouse on every net and squid trip. A **Harpoon** label marks it while sharks are about and your hands are free.

1. Look at it from beside the wheelhouse door and press **E**. It needs both hands, so put fish, a squid line or the winch down first.
2. Aim at a fin and click **LMB**. It reaches 12 m. Trailing sharks come that close only at the end of the warning.
3. A hit drives that shark off for the day. It is not killed or brought aboard. Two sharks bite every 12 seconds instead of 8, and one every 24. The bite that is already due comes later too, unless a thrown fish keeps them away longer anyway. The third hit ends the visit.
4. The harpoon comes back on its line in 4 seconds, after a hit or a miss.
5. **E** hangs it up from anywhere. It also goes back by itself when you fall in, leave the crew, catch a crewmate, take a patch or other gear, or when the sharks have gone.
6. With it in your hands you can do no other work: no winch, no engine, no life ring rope, no catching fish, no grabbing or shoving, no beer and no games. After it is gone, let go of **LMB** once before you haul the ring. Two things always work: **E** to help a crewmate in trouble, and **X** beside a running winch to stop it.

The boat blocks a throw: the wheelhouse, the deck and the solid part of her sides, 0.6 m high. Between the posts of the rail it goes through. In at the open wheelhouse door it flies on to the wall or the floor behind. A throw into the boat is a miss with a thud, and the harpoon stays there until it is back in hand. The thrower's screen decides that at the click, together with the hit, so everybody sees and hears the same. The **Sharks** label skips a fin that the boat hides, so it only marks one that a throw could go to. The skipper sees out of the wheelhouse as usual. While you hold the harpoon, the tips for the net and the squid lines are off, because you can't do that work. Urgent ones stay: somebody overboard, no power, and the spare net.

Only one player can have the harpoon, and the hired deckhand never takes it, so alone you throw while the deckhand scoops. Feeding them with **G** still works, also for a crewmate while you throw.

## When they come

- The contract names the threat, and each of its days starts with it. A contract without one stays quiet.
- Sharks notice a net after 90 to 149 seconds in the water, three times sooner while it holds fish.
- At most one visit a day.
- They do not start while someone is in the water, during a squall or leak, or for 90 seconds after one. They also stay away when a squall is due within about three minutes, so that 90 quiet seconds follow them. If they have trailed an empty net until too little time is left, they keep trailing and do not attack.
- If a squall warning or a leak begins anyway, they leave at once.

## Where the code is, and what each value means

Paths are under `Assets/Minnow`. Each field also has a comment in the code.

| File | Purpose |
| --- | --- |
| `Core/Threat.cs` | Warning and pacing for any threat, and `Watch.StepThreat`, which knows about squalls, leaks and swimmers |
| `Core/NetHaul.cs` | `StepSharks`: what draws them and what a bite takes. `HaulAct.Feed`: throwing them a fish |
| `Core/SharkHarpoon.cs` | The harpoon: what a throw hits, its prompt, and `Watch.Harpoon`, which takes the orders. `NetHaul.Harpoon` and `SquidRig.Harpoon` first check that the hands are empty. `Watch.EmptyHands` is what all other work asks |
| `Runtime/SeaTrial.Harpoon.cs`, `Runtime/HarpoonView.cs` | Its keys and sounds, and its picture on the rack, in the hands, in the air and on its line. It uses the tuna gear's `TunaHarpoon` model |
| `Core/HaulGuide.cs` | The **G** prompt while they are at the net |
| `Runtime/SeaTrial.Threat.cs` | Sends the threat to guests. Notice, alarm, splashes and captions |
| `Runtime/SharkView.cs` | The fins and the foam round them, and `Spot`, the place for the label. Each shark is a copy of the `Porbeagle` model, which **Generate Sea Trial** puts in the scene. The white water uses the boat's own foam, drawn by `Runtime/HullContact.cs` |
| `Tests/ThreatScenarios.cs`, `PlayTests/SharkSmoke.cs` | Tests outside and inside Unity |

| Value | Setting | Meaning |
| --- | --- | --- |
| `Threat.Warning` | 1250 | Shortest warning in ticks, 50 a second |
| `Threat.Longest` | 3000 | Longest attack in ticks |
| `Threat.Calm` | 4500 | Quiet ticks between two dangers |
| `Threat.SharkBite` | 400 | Ticks between bites |
| `Threat.SharkMeal` | 800 | Ticks one thrown fish buys |
| `Threat.Interest` | 4500 to 7450 at the start | Lure still needed before they notice. An empty net gives 1 a tick, a net with fish 3 |
| `Threat.Left`, `Next` | ticks | Time left in this stage, and until the next bite |
| `SharkView.Shallow`, `Deep` | 0.36, 3 m | Depth of a shark's middle with its fin showing, and when it is hidden or passes under the boat. At 0.36, 0.26 m of fin shows, the height Nate approved |
| `SharkView.Cut` | 0.62 m | Depth at which the fin is under. Its label and white water are gone by then |
| `SharkView.Fore` | 0.37 m | How far the fin is ahead of the body's middle at the water. The white water and the label use it |
| `SharkView.rest`, `skin` | set at the start | The tail's straight position in the model, and the model's paint with a least brightness, so that a dark fin shows on a dark sea |
| `Threat.Losses` | count | Fish taken so far |
| `Threat.Bait` | yes or no | The net holds fish they can reach |
| `Threat.Hungry` | yes or no | A thrown fish would draw them off now. Decides the **G** prompt |
| `Threat.Pack` | 3 | Sharks in a visit |
| `Threat.Gone` | one bit a shark | Those a harpoon drove off. `Driven(i)` reads one, and `Sharks` counts the rest. The time between bites is `SharkBite` x 3 / `Sharks` |
| `Threat.Harpooner` | crew slot from 1 | Who has the harpoon, 0 while it hangs |
| `Threat.Flight` | ticks | Time until a thrown harpoon is back in hand |
| `Threat.Throws`, `Struck` | count, shark from 1 | Throws so far, and what the last one hit, 0 for a miss, `SharkHarpoon.OnBoat` for the boat. A new throw starts the picture and the sound on every screen |
| `Watch.Harpooning(id)` | yes or no | Whether that player has the harpoon now |
| `Watch.EmptyHands(s)` | yes or no | On deck without a tote, ring, crate, crewmate or harpoon in the hands. Callers check rods, patches and raised hands themselves. Rescues, leaks and the emergency stops of the winch and the practice switchboard don't ask it |
| `Watch.harpoonClick` | one bit a crew slot | Who had the harpoon and hasn't let go of the button since. That click doesn't haul the ring. For a click made before the player's screen shows the pickup. Cleared for a new player and at a reset |
| `Watch.biteEvery`, `BiteEvery` | ticks | Time between bites of a whole pack at the gear in use, and of the sharks that are left |
| `Watch.StretchBite(before)` | `before`: sharks before the hit | Puts off the bite already due when a shark goes. `Next` grows by `before` / `Sharks`, up to one whole `BiteEvery`. A longer wait after a thrown fish stays as it is |
| `SharkHarpoon.Find(self, near, t, slot, free, use)` | `near`: the crewmate in front | The words on screen and what **E** does. Nothing while `near` is in trouble |
| `SeaTrial.Harpooning(id)`, `HarpoonMine` | yes or no | That crew member, or this player, has it, as far as this screen knows. Nobody is offered a game with them |
| `SeaTrial.takeUntil` | seconds | Until then a pickup waits for the host's answer, at most half a second. The harpoon keeps the gear keys and the click from most other work meanwhile. A rescue, **X** and the keys that `SeaTrial.Controls.cs` reads before it, such as those for the menu, chart, engine, pump and break, still work |
| `SeaTrial.harpoonPress` | yes or no | The left button was down with the harpoon in hand and has not come up since. `ReadCommand` sends no `Reel` for that press, so it hauls nothing |
| `SeaTrial.throwsHeard`, `HarpoonView.throws`, `fresh` | count, count, yes or no | Throws already heard and shown. The first state after joining sets them, so an old throw is not played |
| `SharkHarpoon.Reach`, `Aim` | 12, 0.6 m | Longest throw from the eye, and how near the fin it must pass |
| `Threat.Hit` | shark from 0, or -1 | The same as `Struck` for whoever needs a shark. -1 for a miss and for the boat |
| `SharkHarpoon.Blocked`, `OnBoat` | -2, 255 | The boat stopped the throw: in the order to the host, and in `Struck`. A miss is -1 and 0 |
| `SharkHarpoon.Contact(from, look)` | deck metres | Where the pole meets the boat on this screen. `from`: the place from `Beside`, or the rack when nobody holds it. `level`: what it tips about, 5 degrees at a time, when it would clear the boat here. `look` gets the way it ends up. The nearest planks when no step finds the boat |
| `TunaView.Behind(mine)`, `Ahead(mine)`, `Carry` | .7 or .2 m, .55 or 1.05 m | How much of a pole sticks out behind the right hand, how far its middle is ahead of its holder, and drawing it so. `mine`: this player's own. A crewmate holds it near its end, clear of their back and hair. The tuna harpoon uses the same |
| `SharkHarpoon.Beside(body, side, look)` | deck metres | Where `Contact` measures from, so that the pole doesn't lie through its thrower. `body`: their middle at the height of their hands. `side`: beside them, in line with the drawn pole. `other`: the same on their other side, for when `side` is in a wall or not over the deck. `right`: level, to their right. `Free`: over the deck with no wall between. `body` when neither side is free |
| `SharkHarpoon.Arc(start, end)`, `Low`, `rise` | metres, .15 m | How high the flight is drawn over the straight way, so that it goes over the boat and not through her. In steps of `Low`, up to 1.5 m. `parts`: the pieces it is checked in |
| `SharkHarpoon.Along(start, end, part, rise)` | deck metres | Where the harpoon is in the air. `part`: 0 to 1 of the way |
| `SharkHarpoon.Side` | 0.6 m | Top of the solid part of the sides, above the deck |
| `SharkHarpoon.house`, `room`, `panes`, `Lintel`, `Sill` | boxes in deck metres, 2.2 m, 1.07 m | The wheelhouse, the room in it between the solid walls and between the windows, the top of its open door, and the top of the solid walls under the windows. The windscreen slopes: `gap` is how far the start is aft of it, and `gain` how much of that the way covers. Measured on `Editor/Loft.House.cs`. `House(from, way)` is `Clear` for the wheelhouse alone: `enter` is where the way meets its outside, `at` that place, and `leave` where it meets the wall behind the door. The wheel and the console in there are left out |
| `SharkHarpoon.solid` | 9 boxes, deck metres | What else stops a throw: hull below the deck, both sides, the stern left and right of the ladder, and the foredeck in four steps. `Low` and `High` are opposite corners. Gear on deck, the rise of the sides toward the bow and the openings low in them are left out |
| `SharkHarpoon.Clear(from, way)` | 0 to 1 | How much of a straight way the boat leaves open. `open` is the least so far. A box it starts in does not count. `Hits`, the label, `Contact` and `Arc` all ask it |
| `SharkHarpoon.Enter(from, way, low, high)` | 0 to 1 | Where the way enters one box. It asks `Cross`, which gives `first` and `last`, the ends of the part inside. `inside` and `outside` are the same while its walls are still being checked |
| `SharkHarpoon.Indoors(eye)` | yes or no | The eye is in the wheelhouse, where nobody throws |
| `HarpoonView.Aboard` | yes or no | The last throw came down on the boat. No line is drawn then. `late` in `Show`: joined after such a throw, so it lies there at once. `point`: where its point stays. `Rest` draws it in hand or on the rack |
| `chest`, `figure` in `TunaView.Hold` | metres, the crew model | Height of a crewmate's hands on a pole: .05 m below their own shoulders, from 1.02 to 1.22 m, and lower in a crouch. At the rail the pole tips to pass it and the hands stay there, see `TunaRig.Shallow` in Docs/Tuna.md |
| `SharkHarpoon.Retrieve` | 200 | Ticks until it is back |
| `SharkHarpoon.Rack`, `RackFeet` | deck metres | Where it hangs, and where to stand for it |
| `SharkView.fled` | metres | How far a driven shark has swum out from the circle. 0 again when a new visit starts |
| `HarpoonView.flown`, `back` | 0 to 1 | How far the throw has flown, and how far it is pulled back |
| `Contract.Threat` | none or sharks | What the crew signed for. Set by `Contracts.Offers`, and read at each departure in `Runtime/SeaTrial.Payday.cs` |
| `Protocol`, `TestProtocol` | 702, 703 with `MINNOW_COMMERCIAL`, 706 for test companies | Network versions. New numbers, because host and guest each work out the offers, and these now name sharks |

### Adding another threat

1. Add its name to `ThreatKind`.
2. From the gear or place that draws it, call `Watch.StepThreat` once a tick on the host. It returns true when a strike lands.
3. Add its words to `ThreatNotice`, and its picture to `ShowThreat`.

## Try it with two windows

`python Tools/LineKit/pair.py --kit net --sharks` plays a whole set with a scripted host and guest while sharks are about, and checks that both windows agree.

## Limits

- Tin Minnow's net only. The Blue Heron's net does not draw them yet, so her offers never name them. Buying a bigger boat takes an unsigned shark job off the desk. A crew that signs for sharks and then sails with other gear or a bigger boat meets none, although the contract still says **Sharks reported**.
- They ignore swimmers.
- The thrower's own screen decides whether a throw hits, because every screen shows the sharks at a slightly different place.
- Reach, aim and the 4 seconds are first guesses. Nobody has played with the harpoon yet.
- A scripted deckhand who never throws a fish lost 0 to 2 of 12 when the sharks came at their usual time. People are slower. Nobody has judged the balance by hand.
