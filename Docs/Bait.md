# The bait station

A job for a third person and up on the [Northbound](Northbound-Working-Boat.md). Chop a jar of bait while the pots soak, climb into the next pot and hang it there. A pot with bait fills in 2 minutes 40 seconds instead of four. Nobody has to do it: a pot without bait works as it always did, so a crew of two loses nothing.

Status: the rules are checked without Unity. A host and a guest have also gone through all of it in Unity with scripts, over a slow line too. Nobody has played it by hand yet. Sea Trial has to be generated again, because the bench model is new on this boat. Everyone aboard needs the same build. Saves don't change.

## How to play

1. Go to the bait bench at the port rail, across from the sorting table. Four frozen fish lie on it, each with two yellow marks.
2. Look at a mark and press **LMB**. The knife comes down, the fish hops, and the mark turns red. A blow beside the marks spoils the cuts that fish already has. Keep your hand away from a crewmate's knife, or it hurts and can't chop for just over a second.
3. When all four fish are cut at both marks, a full jar stands on the bench. Up to four can be ready, one for each pot. Two people can chop together.
4. Press **E** to take a jar. **G** puts it back. If a crab basket stands on the deck beside the bench, E picks up that first.
5. When a pot stands on the launcher, go to the sorting table beside it and press **E  Climb into the pot**.
6. Hold **LMB** and keep the swinging hook in your crosshair until the bait hangs, two and a half seconds in all. Looking away only pauses the work.
7. Press **E** to climb out.

While you are in there, the two at the pot controls can hold LMB and RMB as always. Their prompt says **Somebody is in the pot! Tip it anyway**. You see it tilt and can still climb out. Once it slides it is too late: you go over the side with the pot, let go of it under water and swim. Bait that did not hang yet is lost. Bait that hangs goes on fishing.

- The bait is eaten when the pot comes up, so every set needs a new jar.
- The wells take more baskets than a day has time for, so every pot that fills sooner can be one more basket, $1,500. Until version 53 four baskets filled her, and bait only made the day shorter.
- A fall, a storm wave or a player who leaves costs no bait. The jar stands on the bench again.
- The [hired deckhand](Deckhand.md) chops no bait. It waits with the next pot while you have a jar in your hands or lie in the pot, and never tips you over. Meanwhile it still clears the return pipe, latches wells and takes baskets below.
- In the wheelhouse the panel shows how many jars are ready, and whether the pot on the launcher has bait.

Real crews do this. On crab boats the [bait station](https://www.distractify.com/p/deadliest-catch-jobs) is a job of its own, and [somebody fastens the bait inside each pot](https://jobs.alaska.gov/seafood/seafood_harvest_jobs.html) before it goes over the rail. That a baited pot fills half again as fast, and that one without any catches at all, was chosen for the game.

## How it works

The host owns everything. Chopping uses the same hands as [throwing crab back](Northbound-Working-Boat.md#throwing-crab-back): the host works out where each person at the bench looks. Guests get the state with the normal deck packet. The fish are placed from a count of blows, so no positions are sent. The hook swings by the trip clock, so every screen shows it in the same place.

| File | What it does |
| --- | --- |
| [Bait.cs](../Assets/Minnow/Core/Bait.cs) | `BaitBench`: the fish, the knife and the jars. `InPot`: the hook, and where somebody in the pot lies |
| [NorthboundShip.cs](../Assets/Minnow/Core/NorthboundShip.cs) | Who carries a jar, who is in the pot, what a baited pot does, and the prompts |
| [BaitView.cs](../Assets/Minnow/Runtime/Northbound/BaitView.cs) | Draws the bench, fish, knives, jars and hook |
| [SeaTrial.Northbound.cs](../Assets/Minnow/Runtime/SeaTrial.Northbound.cs) | Keys and camera in the pot, sounds and messages |
| [BaitScenarios.cs](../Assets/Minnow/Tests/BaitScenarios.cs) | The tests |

### The bench, in `BaitBench` and `BaitFish`

| Name | Value | Meaning |
| --- | --- | --- |
| `Cuts` | 0 to 3 | Marks of a fish that are cut: 1 toward its tail, 2 toward its head, 3 both |
| `Hits` | 0 to 63 | Blows on that fish. Starts again at 0 after 63. Every blow moves the fish a little |
| `Done` | `Cuts` is 3 | That fish is finished |
| `Most` | 4 | Fish for one jar. Trial |
| `Shelf` | 4 | Most jars that are ready or carried. With that many, no new fish come |
| `Top` | 0.9 m | Height of the bench's surface, measured on the `BaitTable` model |
| `Port`, `Starboard`, `Aft`, `Fore` | -4.33, -3.44, 19.88, 21.32 | Edges of the bench in model metres |
| `Mark` | 0.1 m | From the middle of a fish to each mark. Trial |
| `Near` | 0.05 m | How close to a mark a blow has to be. Trial |
| `half`, `wide` | 0.26, 0.11 m | A blow this far along and across from its middle still hits the fish. Trial |
| `glove` | 0.07 m | A blow this close to a crewmate's hand hurts it. Trial |
| `swing` | 15 ticks, 0.3 s | Shortest time between two blows of one person. Trial |
| `sting` | 60 ticks, 1.2 s | How long a hurt hand rests. Trial |
| `rest` | 25 ticks, 0.5 s | Time between a full jar and the next four fish. Trial |
| `Spot` | -3.05, 0, 3.6 | Where a person stands at the bench, deck metres |
| `At(feet)` | 1.1 m | Somebody is close enough to `Spot` to chop or take a jar |
| `Aim(feet, yaw, pitch)` | | The spot on the bench that somebody looks at |
| `Fish`, `Busy`, `Batch` | | The four fish, whether they lie on the bench, and a count of the sets so far, 0 to 255 |
| `Place(k)` | | Where fish `k` lies and which way it points, from `Batch` and `Hits` |
| `tired`, `ids`, `wait` | | Ticks until each person can strike again, who had each crew slot in the last tick, and ticks until the next fish. Host only |
| `Bytes` | 6 | Its part of the deck packet: hurt hands and `Busy`, `Batch`, and one byte for each fish |

### In the pot, in `InPot`

| Name | Value | Meaning |
| --- | --- | --- |
| `Time` | 2.5 s | Work until the bait hangs. Trial |
| `Aim` | 5.5 degrees | How close to the hook you have to look. Then the hook turns green. Trial |
| `Slack` | 5 degrees | What the host allows on top, because a guest sees the hook a little late. Trial |
| `Rest` | 25 ticks, 0.5 s | You can't climb out sooner, so a second press of E does nothing |
| `body`, `Eye` | | Where your belt and your eyes are, metres from the middle of the pot |
| `Hook(clock)` | | Where the hook is. Two swings that never line up |
| `Place(pose, at)`, `Body(pose)` | | Turns a place in the pot into a place on deck, and the same for your belt |
| `On(yaw, pitch, clock, width)` | | You look within `width` degrees of the hook |
| `Mode.InPot` | | You lie in the pot. You move only with it |

### On the ship, in `NorthboundShip`

| Name | Value | Meaning |
| --- | --- | --- |
| `BaitRate` | 1.5 | How many times faster a pot with bait fills. Trial |
| `CrabPot.Bait` | true or false | Bait hangs in that pot. Gone once the pot is landed |
| `Bench`, `Jars` | | The bench, and the full jars on it |
| `carry`, `Jar(seat)`, `AnyJar` | one bit each | Who has a jar. `seat` is a crew slot, 0 to 5 |
| `Loaded(seat)` | | That person's hands are full, with a basket or a jar |
| `Inside` | -1 to 5 | Crew slot of whoever is in the pot, or -1 |
| `Hang` | 0 to 1 | How far they are with hanging the bait |
| `entered` | trip clock | When they climbed in. Host only |
| `Open` | | A pot is on the launcher and not sliding yet, so people can climb in and out |
| `LetOut(clock)`, `Out(lost)` | | E in the pot, and whatever else empties it. `lost`: they went down with it, and so did a jar in their hands. In a boat that is too fast a sliding pot stops, and then they can climb out too |
| `StepHook` | | The work on the hook, every tick |
| `CrabJob.Jar`, `CrabJob.Climb` | | Take a jar, and climb into the pot |
| `CrabGuide.Inside(ship, seat)` | | The prompt for whoever is in the pot |

### On screen, in `BaitView`

| Name | Value | Meaning |
| --- | --- | --- |
| `large` | 2 | The fish is the `PackingHerring` model, this many times longer: 0.52 m |
| `hop`, `swing` | 0.22, 0.16 s | Time a fish is in the air, and the knife goes down and up |
| `raised` | 0.1 m | Height of the knife's point between two blows |
| `tall`, `thick` | 0.2, 0.13 m | Size of a jar |
| `roof` | 0.41 m | Where the hook's cord is tied, above the middle of the pot |
| `fish`, `marks`, `cuts` | | The drawn fish, their yellow marks and the red cuts |
| `from`, `turned`, `hit`, `hits`, `batch` | | Where and how each fish lay before the last blow, when that came, the blows it had, and the set of fish in the last frame |
| `jars`, `held`, `hung` | | Jars on the bench, one in each person's hands, and the one on the hook |
| `knives`, `struck` | | A knife for everyone at the bench, and when it last came down |
| `ring` | | Where your hand is on the bench |
| `free`, `hurt`, `done` | yellow, red, green | Colours of that ring and of the hook: waiting, hurt hand, in the crosshair |
| `line`, `hook`, `hookLook` | | The cord, the ring at its end and its colour |
| `clock`, `Clock` | ticks | Trip clock that the hook is drawn at. It runs on between two packets |
| `NorthboundView.Pose`, `HookClock`, `Strike(seat)` | | The pot as drawn, `Clock`, and your own knife coming down. `ShipView` passes them on as `Pot`, `HookClock` and `Chop(seat)` |
| `NorthboundPotTrial.bare`, `Cage` | | The pot draws no bait of its own, and the part of it that tips |

In `SeaTrial.Northbound.cs`:

| Name | Value | Meaning |
| --- | --- | --- |
| `PotInput` | | In the pot only E and LMB do anything |
| `PotCamera` | 60 degrees to each side, 50 up, 35 down | Your eyes in the pot. The view tips with it |
| `inPot` | true or false | You lay in the pot in the last frame |
| `OnHook` | true or false | The hook is in your crosshair |
| `chopAt` | 0.3 s after a blow | When your knife can come down again |
| `grab` | true or false | You clicked. It goes out with the next command as `tap`, so a very short click also chops. The chart or a menu forgets it. The water ski uses it too |
| `chop` | | Where your hand is over the bench |
| `heardChops`, `heardInside` | | Blows, and who was in the pot, in the last frame. For the sounds and **went over with the pot!** |
| `AtTable` | true or false | Fish lie on the bench and you stand at it. Then the prompt is lower on the screen, like at the shrimp table, and hides no fish |
| `cut` | true or false | Your hand is hurt by a knife, not by a crab |

## Limits

- A jar that is dropped is back on the bench at once. It never lies on the deck.
- A crewmate's arms in the pot only reach forward. They don't follow the jar.
- On a guest's screen the view in the pot and the hook's colour are one frame behind the pot, and the knife ring can be a little off while a position correction is smoothed away.
- When two people chop at the same spot in the same moment, who gets hurt can depend on the order of their crew slots.
- Somebody who has just been helped up is protected, and a wave leaves the jar in their hands.
- In a boat over 3 knots the pot stops where it is, even in the air, and E gets you out. Otherwise you could be stuck there.
- Somebody who jumps on the bench is set down beside it.
- A damaged network packet with impossible bait values is not refused. The next valid packet that is accepted puts it right, and the host's own state is never touched.
- From outside, the pot's net runs across the hips of whoever lies in it, and the hem of their coat cuts slightly into the red board.
- There is no bait station on the Blue Heron or Tin Minnow.

## Checks

`dotnet run -c Release --project Tools/Checks -- only Bait` checks the chopping and the hurt hand, where jars go when somebody falls or leaves, hanging the bait, the faster pot, what a guest sees, the deckhand's waiting with a blocked pipe and dropped baskets, and going over the side with the pot before and after the bait hangs.
