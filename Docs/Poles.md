# Pole-and-line tuna on the Blue Heron

The main job of [Noio Bay](Noio-Bay.md): skipjack, swung aboard one by one with a pole, a short line and a hook without a barb. The [Blue Heron](BlueHeron-Working-Boat.md) carries five poles, a bait tank and a spray along her starboard side while she is there.

**Status:** the rules pass the portable checks, and the play test passed in Unity on 27 December 2026. Nobody has played it by hand yet. The job is offered from contract eight. Every number marked trial is a guess.

## How to play it

| Step | Where | Key |
| --- | --- | --- |
| Net live bait in the lagoon with the ring net. The panel shows the nearest place. One haul fills the tank | Winch controls at the stern | E |
| Go out through the channel and look for diving birds | Wheel | W and S, A and D |
| Stop beside the school, under 3 knots and within 28 m | Wheel | W and S |
| Turn on the spray, then throw bait. Throw more when they lose interest | Bait well, port side near the stern | R, then E |
| Take a pole | Starboard rail, five places | E |
| Look down until the hook is on the water, and flick the mouse up when a fish bites | Starboard rail | Mouse |
| Sort, cut, ice and stow, as with any fish | Benches, chute and hold | E |
| Hang the pole up | Starboard rail | E or G |

- **A bite** lasts just under a second. Too late, and the fish shakes off. Too early, and you wait a moment for nothing.
- **Fish land in the middle of the deck** and slide about like the trawl's. Throw or push them into the hatch. The two poles nearest the stern stand beside it, so most of their fish go straight down. Whoever stands upright behind a pole gets knocked down by a flying fish. Crouch, or stand clear.
- **The frenzy** ends as suddenly as it began, after about 70 seconds of feeding. That school then stays down for three minutes. Go to the next birds.
- **Without the spray** only half as many bite, because they see the boat.
- **A squall** hits outside the reef with full force. The lagoon is [sheltered](Noio-Bay.md), so run in and wait.
- **The bait needs moving water.** Without deck power for a minute, half of it dies.
- **The trawl** stays ashore, because it takes neither skipjack nor the bait.
- **The deckhand** nets the bait, throws it and runs the spray while you hold a pole, and puts the catch away afterwards. Once the hold takes no more of that school, it stops throwing bait and puts the catch away at once. So one player can fish too.
- **Skipjack keeps as long as other fish**, and sells for $37.50, the same as a herring until prices are balanced.

In a check with scripted players, three poles land 64 fish in 129 seconds of feeding, which is 16 boxes. One pole gets 11 from a school. Real players will be slower.

A good day counts as six boxes (`Day=900` in [Contracts.cs](../Assets/Minnow/Core/Contracts.cs)). Two scripted players, one on the bait and one on a pole, bring home 18 to 25 fish, $676 to $938, and the most a contract asks is $630 a day. The last box of a school is often part full, so boxes say little about the money. The bait runs out before the day does, so they never need a third school. Measured with `dotnet run -c Release --project Tools/CampaignTrial -- day`.

**Learn it alone:** the tutorial **Pole fishing** on the Blue Heron's practice page. The tank is full, the boat lies beside a school, and the school stays put and hungry. See [Tutorials.md](Tutorials.md).

## Where the ideas come from

- [Hawaiian Tuna Packers](https://imagesofoldhawaii.com/hawaiian-tuna-packers/) and [NOAA on the sampans](https://sanctuaries.noaa.gov/news/may20/sampans-of-hawaii.html): the boats, the live bait and the barbless hooks.
- [Nehu](https://imagesofoldhawaii.com/nehu/): the small anchovy of the calm bays that the boats netted for bait.
- [NOAA's report on a Hawaiian bait boat](https://spo.nmfs.noaa.gov/sites/default/files/legacy-pdfs/CIRC170.pdf): bait wells in the deck, with sea water moving through them, filled by the bucket.
- [Pole-and-line fishing](https://www.msc.org/en-us/what-we-are-doing/our-approach/fishing-methods-gear-types/pole-and-line): bait and spray to start the frenzy.

The game squeezes this a lot. A real boat baits at night or at dawn, fishes for hours and lands tons. The spray lies on the starboard side only, and there are five poles.

## Names and values

[PoleRig.cs](../Assets/Minnow/Core/PoleRig.cs) holds the rules. A tick is 1/50 second. Places are metres on the boat's model.

| Name | Value | Meaning |
| --- | --- | --- |
| `Skipjack`, `MarketFish.Skipjack` | 12 | Number of skipjack among the schools and in the books. They must be equal |
| `Nehu` | 30 | Number of the bait fish among the schools. It is never sold |
| `Tank`, `Bait` | 24 | Scoops of live bait the tank holds, and how many are in it. One haul fills it. Trial |
| `DryTicks`, `Dry` | 3000 | Ticks without moving water until half the bait dies, and how many have passed |
| `ThrowTicks`, `Throws` | 40 | Fewest ticks between two scoops, and scoops thrown so far, for the sound. Trial |
| `Frenzy`, `Scoop`, `Fade` | 0 to 1, .3, .0008 | How wildly the school feeds, what a scoop adds, and what it loses each tick. Trial |
| `Reach`, `Calm` | 28, 3 | Farthest school from the middle of the boat, metres, and fastest boat that keeps one, knots. Trial |
| `Hunger`, `Away` | 3500, 9000 | Ticks a school feeds, give or take a quarter, and ticks it stays down after. Trial |
| `bite`, `dry` | .006, .5 | Chance of a bite in one tick at full frenzy, and the share of that without the spray. Trial |
| `BiteTicks`, `FlyTicks`, `UpTicks` | 45, 28, 20 | Ticks to swing after a bite, in the air, and before the hook can go down again. Trial |
| `Swing`, `SwingPace` | 12, .8 | Degrees the view must jump up, and the slowest turn that counts, degrees a tick |
| `Lower` | 15 | Degrees below level a player looks to put the hook on the water |
| `step`, `body` | .9, .42 | Walking this far from the rail hangs the pole up. A flying fish hits whoever stands this close to its path. Metres |
| `Rail`, `Well` | | Where to stand with each pole, and at the bait well |
| `Pole` | | One pole: `Seat` who holds it or −1, `Phase` (`Free`, `Down`, `Bite`, `Fly`, `Up`), `Timer` ticks left, `Landed` and `Lost` fish, `pitch` and `rise` for the swing, `school` and `sample` of the fish in the air |
| `School` | | Number of the school in reach, 0 for none. Guests only learn whether there is one |
| `Hits` | | People knocked down by a fish |
| `thrown`, `eaten`, `down` | | Tick of the last scoop. For each school, ticks it has fed and the tick at which it comes up again |
| `Here` | | The boat is in Noio Bay, the only region with poles |
| `Flying` | | Fish in the air now. They have their place in the hold already |
| `HeronShip.PoleRoom(school)` | | How many more fish of a school the hold takes: whole free boxes, and the places left in that school's open box |
| `Drop(pole, landed)` | | Where a fish lands and the way it lies. Host and guests work out the same place |
| `Write`, `Read` | 26 bytes | Its part of the ship packet. Sent in Noio Bay only, behind a bit in byte 7 |
| `Hint`, `Line` | | The prompt at a pole or the well, and the line on the panel |

| Name | File | Meaning |
| --- | --- | --- |
| `Sea`, `Bay` | NoioFish.cs | The six grounds of skipjack outside the reef, and the four of bait in the lagoon |
| `SeaPace`, `BayPace`, `SeaRange`, `BayRange` | NoioFish.cs | How fast the schools travel, metres a second (.8 and .12), and how far they get from the middle of their ground, metres (55 and 8). Trial |
| `At(p)` | NoioFish.cs | Which of the two a school at a place is, for guests |
| `Swing`, `Gap` | HeronTrawl.cs | What puts a swung fish on deck, and room left in the last box of its school |
| `Expects(school)` | PoleRig.cs | More fish of that school may still land, because it is in reach or one is in the air. Its last box waits |
| `Takes(kind)` | HeronTrawl.cs | The net on the winch can catch that kind. The sounder shows no other |
| `Spray`, `StopSpray` | HeronWatch.cs | The two jobs at the well. Each says what it wants, so two players who press at once agree |
| `Tease()` | PoleRig.cs | Keeps the school hungry and wild. For the tutorial only |
| `Holds(i)` | HeronShip.cs | Somebody has a pusher or a pole in both hands |
| `SkipjackGrams` | NetHaul.cs | 4500. A usual skipjack of 60 cm |
| `Bait(…)` | Deckhand.Big.cs | The deckhand's part |
| `HearPoles`, `heardThrows`, `heardLanded`, `heardShaken`, `heardBites` | SeaTrial.Heron.cs | The sounds, and what was already heard |
| `Thin`, `Line`, `Pieces` | PoleView.cs | Length of each piece of a pole and of its line, metres, and pieces in a pole |
| `Leapers`, `Bait`, `Pipe`, `Long` | PoleView.cs | Fish leaping beside the boat, drawn bait fish, and the aft end and length of the spray pipe, metres |
| `PoleWater`, `PoleJets`, `JetDrops`, `PoleBoils`, `jet`, `jetGirth` | SeaTrial.Heron.cs | Draws the jets and flying drops into the same mesh as every other splash. Nozzles, drops at the end of each jet, places where feeding fish whip up the sea, and the points and half thickness of the jet being drawn |
| `Boils`, `Froth` | HullContact.cs | Those places in this frame, and the patch of foam on the sea at each: the same foam as over the boat's propeller |
| `lift`, `bend`, `flown`, `swing`, `held` | PoleView.cs | For each pole: smoothed angle and bend, share of the flight, end of the line, and whether it was in somebody's hands |
| `MenuFish-Skipjack.png` | Runtime/Resources | 400 × 200. The picture on job slips, drawn from the model and its skin |
| `BANDS`, `HALF`, `START`, `END`, `DARK`, `SILVER`, `BODY` | skipjack.py | Where the stripes lie, their width, where they begin and end, their color, the brighter belly, and the bluefin's outline |

The model is the game's bluefin at 60 cm, a close relative of nearly the same shape, with a skin of its own from [skipjack.py](../Tools/Warm/skipjack.py). The scene generator builds it, so **generate Sea Trial again** first. An older scene shows mackerel.

## Checks

| Check | What it proves |
| --- | --- |
| `PoleGrounds` | Every ground is deep enough and can be reached, and birds show skipjack but never bait |
| `PoleBait` | Hauls fill the tank and never a box, and bait dies only after a minute without power. Two players who both turn on the spray leave it on, and R at the winch neither fits a trawl nor lets the net go |
| `PoleFrenzy` | No bait, no bites. A school goes down, its birds leave, and it comes back |
| `PoleSwing` | Late and early swings catch nothing, a fish knocks down whoever stands behind, and one in the air lands even when its pole is hung up |
| `PoleLastBox` | At a full hold, the last box waits for a fish in the air, also when the school is gone |
| `PoleTrip` | Three poles fish until 16 boxes are aboard, every fish ends in one box, and a guest sees the same poles |
| `PoleWire` | A damaged packet is refused |
| `TutorialPoles` | One player finishes the tutorial, however long they wait. Hanging the pole up too soon leads back, and the lesson waits for a fish in the air |
| `CareerWhole` | Companies of two, four and six play from contract one until each has cleared a skipjack contract there |
| `SoloUnstuck` | The deckhand gets on with a crate in its arms and no power, with a crate at the foot of a ladder, on its way up and down, and with a fish on the deck above it |
| `SoloPoles` | One player with the deckhand fills the tank, fishes and books the catch. The deckhand comes up from the hold to throw bait at each new school |
| `SoloPolesFull` | The hold fills up while somebody holds a pole. The deckhand throws bait for the last place, then none, and stows the last twelve boxes |

`dotnet run -c Release --project Tools/Checks -- only Pole` runs those that start with that word.

## Check in Unity

Generate Sea Trial first, for the skipjack model. Then run the play test `SwingsSkipjackAboardInNoioBay` (`PolesSmoke`) with the Game view on screen, at 1920 × 1080 on High. It takes about two minutes, signs a skipjack contract in a throwaway company, and logs one line that starts with `[POLES]`: fish landed and lost, time per frame, and the folder with its pictures.

The second play test there, `TeachesPolesInNoioBay`, starts the tutorial and checks that it begins beside the fish and leaves the bay again. It takes no pictures. In it, `lesson` is the tutorial under way.

| Picture | What to look for |
| --- | --- |
| `0 Desk with the job` | The job's slip has a name and a picture, and its text fits |
| `1 Birds over skipjack, 90 m off` | To the northeast, off the bow: a tall flock of dark birds, most of them big, circles and dives over the school. It must catch the eye |
| `2 Bait well` | It lies flat on the deck, its water is green and not black, and small fish circle in it |
| `3 Bite` | The pole stays in the hands and bends clearly to the left, toward the bow. No buoys stand in the way. The prompt and the POLES line can be read |
| `4 Fish in the air` | The view looks up at it. A striped skipjack flies over the rail, neither huge nor dark |
| `5 From the side` | Taken while they feed. Fine jets leave the pipe and fall on the water, and white water leaps up where the fish feed. No solid shapes hang over the sea. The player's own head may be missing here, because the view is theirs |
| `6 Skipjack on deck` | It lies on the deck, not in it, striped, about 60 cm long |

In the test: `slot` and `path` name its throwaway save, `folder` holds the pictures, `rig` and `pole` are the poles and the third one, `school` is the school it fishes, `click` counts its presses, `pitch` is how far down it looks and `since` how long a fish has been on. `outside` moves the camera off the boat for picture 5.

First run, 27 December 2026: it passed, with three skipjack landed and 15.3 ms a frame on average in the editor. The pictures showed foam as solid ovals over the sea, jets like loose dashes, a pole that hardly bent and a black bait well.

Second run, the same day: jets, foam and the flying fish were right. The pole looked straight from behind, three buoys on the rail stood in the view, the well was still too dark, and three gulls at 90 m were only dots.

Third run, the same day: the pole bends clearly, the well is green and the ring of beads is gone. The first change for the birds, 30 terns or noddies, still showed as dots, and the buoys stood in the way of another pole. It landed two fish in three rounds of 20 seconds. That is luck: a simulation of 4,000 runs of this test gives two or fewer in 6% of them. The fourth and fifth run, with everything below in place, landed three fish each at 12.5 and 19.6 ms a frame on average in the editor. The flock shows from 90 m, no buoy is in view, and the longest frame was 149 ms. The third run had one of 1.6 s, and nobody knows why. Changed since the second run:

- `PoleView.side` bends the pole toward the bow, 13 degrees at each joint. A bend straight down hides behind the pole.
- The buoys moved to the port rail.
- 30 birds of the bay (`BirdView.Flock`) fly over each school in sight, in place of three gulls. `ground` in `ShowBirds` is the number of the school's ground, so that each flock keeps its kinds. In the bay two of every three birds are brown boobies and great frigatebirds, 1.45 and 2.15 m across, which fish over skipjack in Hawaii too. `birds` in `BirdLife.Feed` is how many there are, and every ten more fly wider and higher.
- Skipjack that feed at the top whip up the same white water as beside the boat, in place of a ring of beads.

## Play it by hand

The quickest way to hold a pole is the tutorial: **Practice → Blue Heron → Pole fishing tutorial** in the main menu. It starts beside the fish.

For a whole day, start a [test company](Test-Menu.md): **Practice → More → Start or resume a test company**. In the yellow strip's tools at the pier, add $1,000, own the Heron and go to contract 8, day 1. Sign for skipjack. About one desk in three has it. If yours doesn't, press **NEW OFFERS** on the desk. In 300 made-up companies with the Heron and $1,200, three presses were always enough. Richer companies and those with the Northbound see more kinds of job, and can need four.

A test company has no deckhand, so throw the bait yourself or bring a friend. Things only a person can judge: whether the flick of the mouse feels right, whether a bite is long enough, and whether the way out is too long.

## Known limits

- A person can walk through the low edge of the bait well.
