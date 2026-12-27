# Tutorials

One for each kind of gear, on the **Practice** page of the menu. Ice Strait, the Northbound and Repairs are behind **More** there. You play alone. A card at the top right names one step, a marker shows where to do it, and the prompt in the middle names the key. Do it and the bell rings for the next step. When you finish, the menu says so on that board. **F8** starts the lesson over.

Status: a scripted player finishes every one in the engine-free checks. In Unity, only the first cards of the first eight have been looked at.

| Board | Tutorial | Ends when |
| --- | --- | --- |
| Learn to fish, or Fishing | Rods | A box is latched on a pad |
| Nets | Ring net on Tin Minnow | Fish are on ice |
| Longline | Bait, set, soak, haul | The line is coiled |
| Squid | Lamps and jigging, alone | Ten squid are on ice |
| Tuna | Bait, rod, harpoon, gaff and tail rope, alone | A tuna is packed in ice |
| Blue Heron | Ring net | A box is latched in the hold |
| Blue Heron | Trawl | The deck is clear |
| Blue Heron | Shrimp | The first box is picked clean |
| Blue Heron | [Pole fishing](Poles.md) in Noio Bay. Shows once the bay is open | Three skipjack are down the hatch |
| Ice Strait | Mallet and pusher, on Tin Minnow | The rail and roof ice have been broken off and the deck swept |
| Northbound | Crab pots | A basket is latched in a well |
| Repairs | Weed on the engine's intake, then a leak, on Tin Minnow | The plate over the leak is tight |

Practice with friends has no steps.

## What is done for you

A lesson never does your work, but it does what would need a second person or a long wait:

- The boat steers herself while the net, the line or the trawl is out. Take the wheel and she is yours until you leave it. If land is in her way or she is stuck, she stops and waits, and the card asks you to steer clear.
- The school stays where it is.
- She is anchored for squid, for crab, and while you bait the water for tuna. She raises the anchor herself when one bites.
- She follows the hooked tuna, and tows it slowly while it bleeds. The tuna takes the bait half tired, so it wears out sooner than a real one. It stays alongside until you have harpooned it.
- The first crab pot fills at once. Its card says a real one takes four minutes.
- For the ice tools she lies anchored at the pier with 24 kg of ice on her starboard rail and 24 kg on the wheelhouse roof. No more forms there. If you sail off into freezing spray, new ice doesn't count: pushing the loose ice overboard still ends the lesson.
- For the repairs the intake is clogged from the start, and the port side springs a leak once it is clear. The water stops rising before it can slow her or sink her.
- For the poles the bait tank is always full, and the skipjack stay beside her and go on biting until three are aboard.
- No hook catches on the bottom, because clearing one takes somebody at the wheel.

The net lessons also say the rule for salmon: no nets within 500 yards of streams.

Everything else follows the normal rules. If you lose the fish, cut the net or miss the school, the card goes back to the step you need.

## Writing a step

At most five words for the step and eight for the line under it. The checks fail on longer ones. The line under the step has three forms:

| `Fact` | Shown under the step |
| --- | --- |
| Words | Those words. The gear's own tip is hidden, but its warnings still show |
| Empty | Nothing |
| Null | The gear's own live tip, for a step that needs a depth, a count or a technique |

## Where the code is

| File | Job |
| --- | --- |
| `Core/Tutorial.cs` | The runner and the lessons. No Unity in it |
| `Longline/Core/LineTutorial.cs` | The longline's lesson |
| `Core/IceStrait/IceTutorial.cs` | The lesson for the mallet and the pusher |
| `Runtime/SeaTrial.Tutorial.cs` | Starts one, runs it on the host, draws the card and the marker, remembers which are done |
| `Core/Autopilot.cs` | Steers the boat. Tutorials use its `Pace`, `Still`, `Beside`, `Chase` and `Side` |
| `Tests/TutorialScenarios.cs`, `Lesson` in `DeckKitScenarios.cs` | Play each one to the end |

Run them with `dotnet run -c Release --project Tools/Checks -- only Tutorial` and `dotnet run -c Release --project Tools/Longline -- only Lesson`.

## Variables

| Name | Meaning | Now |
| --- | --- | --- |
| `TutorialStep.Goal` | What to do | up to 5 words |
| `TutorialStep.Done` | Whether it has been done. Asked every tick | |
| `TutorialStep.Pin` | Where to do it, deck metres, or null | |
| `TutorialStep.Fact` | The line under the step, see above | up to 8 words |
| `Tutorial.At` | The step under way, counted from 0 | |
| `Tutorial.End` | Words on the last card | |
| `Tutorial.Start`, `Heading` | Where the boat begins, world metres and degrees. Null leaves her where practice puts her | |
| `Tutorial.Stand` | Where the player begins, deck metres, facing the first marker. Null for their usual place. Only the crab pots use it, because the usual place faces the pot rack | null |
| `NorthboundHull.Clear` | That place: open deck just forward of the pot rack | 0.05 m to starboard, 17.02 m from the transom |
| `StandPlayer()` in `SeaTrial` | Puts them there when they join and when the tutorial starts over | |
| `help` | What is done for the player each tick | |
| `back` | The step to return to after a mistake | |
| `ComeBack` | Net out when the card says to come back for the marker | 60 m |
| `Pace` in `Tutorial.cs` | Towing speed | 1.42 m/s, 2.8 kn |
| `Past` | How far she tows on past the fish | 75 m |
| `Enough` | Fish or scoops that end the tow | 8 |
| `gone` | How far short of the fish a tow begins | 30 m, shrimp 50 m |
| `Follow` | Speed after a hooked tuna | 3.6 m/s, 7 kn |
| `Tired` | Strength the tutorial's tuna takes the bait with. 1 is fresh | 0.6 |
| `Drain` | Open water she wants ahead when she tows it to bleed | 150 m |
| `Salmon` | The line about streams in both net lessons | |
| `enough`, `beside`, `fed` in `Poles` | Skipjack that make the lesson, where the school feeds, deck metres, and whether the first bait is in the water | 3, 12 m to starboard |
| `polePractice` in `SeaTrial` | The lesson for the poles is on, which is in Noio Bay | |
| `Load` in `IceTutorial.cs` | Ice put on each of the two places | 24 kg, six strikes |
| `rail`, `roof` there | The two places, by their number in `BoatIce.Plan` | `SR2`, `RF1` |
| `iced` there | The ice has been put aboard | |
| `Most` | Most water the repair lesson lets in, in the units of `Bilge`: 50 is one point | 1500 |
| `fouled`, `holed` in `Repairs` | The lesson has clogged the intake, and has opened the leak | |
| `Watch.Foul` | Clogs the intake at once, without a run at full throttle | |
| `Ground`, `Course` in `LineTutorial.cs` | Where the line is set, and which way. The course keeps the marker by the rail in that current | Long ledge, 120° |
| `Pace`, `Soak` there | Speed while the hooks go out, and time on the bottom | 1.5 m/s, 60 s |
| `Near`, `Close` there | The marker is further than `Near`, so she goes back for it until it is within `Close` | 4.3 m, 3.2 m |
| `Autopilot.Pace` | Speed on a path that is not a fast one | 2.3 m/s |
| `Autopilot.Still` | Keep still until told otherwise | false |
| `Autopilot.Beside` | A buoy to bring to the longline's roller, or null | null |
| `Autopilot.Chase` | A hooked fish to follow, or null | null |
| `Autopilot.Side` | Degrees off the bow to keep that fish, below 0 to port, so its line stays clear of the hull | 40 on the side of its rod |
| `Autopilot.Apart` | She comes this close to it | 18 m |
| `Autopilot.away` | She sails on to make room, because the buoy is inside her turning circle | |
| `Watch.Lead(to, f, pace)` | Steers her straight to a place without anyone at the chart | |
| `Watch.Blocked` | Land or being stuck stopped her, or land is in her way. True until the player takes the wheel | false |
| `Watch.led` | `Lead` made the newest path. `TakePath` clears it when the player draws one | false |
| `Watch.Led` | She is on a path `Lead` made. Only then may a tutorial change or end it | false |
| `Watch.Park(f)` | Drops the anchor without the captain's order | |
| `asked`, `tutorial`, `tutorialEnd` in `SeaTrial` | The one the menu is starting, the one under way, and when its last card goes away | |
| `TutorialRoom` | Height the card takes. The other readouts on the right move down by it | |
| `minnow.tutorials` in PlayerPrefs | Which are done, one bit for each `TutorialKind` | 0 |

Every tutorial uses seed 83, whatever seed is typed for practice, because the lessons are checked with those fish.
