# Gillnet fishing on Tin Minnow

A wall of thin mesh that stands on the bottom and fishes by itself. The crew sets it, does something else for a few minutes, hooks one end again, hauls it over the rail and pulls the fish out by hand. It takes cod, and pollock when a school swims through.

**Status:** the rules pass the portable checks outside Unity. The drawing code compiles against Unity's own engine modules, with stand-ins for the render pipeline, input and network packages. It has not run in Unity and nobody has played it. Every number marked trial is a first guess. No new models, so Sea Trial does not have to be generated again.

**Try it:** Practice, More, Gillnet. In the company game it is in the shop after contract one.

## How to play it

| Step | Where | Key |
| --- | --- | --- |
| Go to a cod or pollock ground. The panel at the top right shows distance and bearing | Wheel | W and S, A and D |
| Stop a little before the middle of it and throw the first marker | At the hauler, left rail | E |
| Steer straight ahead at 3 to 5 knots. The net runs out by itself, 60 m of it, and takes the second anchor along | Wheel | W |
| After half the net you may drop the second anchor early | At the hauler | E |
| Leave it. Fish with the rods, or drive around. Both markers stay on the screen with their distance | Anywhere | |
| Come back beside either marker, slower than 3 knots, and hook it | At the hauler | E |
| Haul. The net pulls the boat along itself, so nobody has to steer in calm water | At the hauler | Hold the left mouse button |
| Pull the fish out of the mesh. Each takes two to four pulls | At the fish pen | E |
| Take up to four from the pen, open the ice chest and put them in the tub | Pen, then chest | E, or R where the pen still has E |
| Pack each box as with the rods: add ice, seal it, pick it up, latch it. One kind of fish in a box | Ice chest, then the marked pad | E, four times |
| Let the marker go again, before any net is in | At the hauler | X |
| Throw fish back that no box has room for | Open ice chest | X |

- **Four fish fit over the pen.** With four still in the mesh the hauler waits for the next one, so one person hauls and another picks. Alone it works too, one after the other.
- **The pen holds eight**, together with the fish in everybody's arms, because those come back when someone falls or puts them down. Then somebody has to ice fish.
- **G puts fish back in the pen** and never loses any. Throwing them over the side is on X, and works only at the open ice chest when no box has room.
- **Pull away with the engine** while the net comes in and it runs out again, until it comes off the hook. Fish that are already aboard stay.
- **Too fast while setting** and the net holds the boat back. The panel says "Too fast for the net".
- **A seal** comes to a net with two or more fish that lies alone. You see its head and the top of its back there for 15 seconds, with small rings of foam round it. After 90 seconds it eats the first fish and leaves the head, then one more every 45 seconds. It leaves when the boat comes within 20 m.
- **The net holds 16 fish.** After that it catches no more. Heads that a seal left count too.
- **While you fish with a rod** the count, the markers and warnings such as the seal stay on the screen.
- **Two rods** at the left rail are put away while the net is aboard. The other four work.

## How you know that you caught something

- A fish that swims in **pulls the nearer marker under** three times with a splash, a sound and a caption. Its label and the panel turn gold and show **+1** for four seconds.
- The panel counts: **Fish in the net 5 of 16**, and how many a seal ate.
- The more fish are in it, the more restless both markers are.
- While you haul, the **fish hang in the mesh** where they swam in. They shine under water, fight, and splash when they reach the surface.
- Over the pen they flap, and jerk at each pull.
- A fish that comes free **falls into the pen with physics**. Fish land on each other, slide and come to rest, and move again when the boat rolls.

## Prices, unchanged

No price was tuned. The gillnet costs **$300, the price of the longline kit**. A lot of three cod sells for $60 and four pollock for $16, see [Prices](Prices.md). What a contract takes as a good day is $500 for cod and $600 for pollock, from the table below, because only the contract's own fish [counts toward its quota](Contracts.md#how-an-offer-is-made). Pollock can also come from the rods, so a pollock contract does not need the net.

## What is true and what is chosen

- NOAA Fisheries describes how it works: [the mesh lets only the head through, and the gills catch when the fish backs out](https://www.fisheries.noaa.gov/national/bycatch/fishing-gear-gillnets). Set nets are held by an anchor system. Cod and pollock are among the fish they are used for.
- A real net on the American west coast [lies for 24 to 48 hours](https://discoverwcseafood.msi.ucsb.edu/how-its-harvested/wild-caught/gillnet). Here a few minutes are enough, because a day lasts 21.
- Seals really do rob these nets. Around Bornholm, [5.65 cod disappeared for each one brought back with bite marks](https://orbit.dtu.dk/en/publications/disappearing-fish-grey-seal-depredation-in-a-baltic-net-fishery/), often without a trace. Leaving the head is our choice, so that the crew sees what happened.
- Length, speeds, the chance that a fish is caught, the seal's timing and the 16 fish are made up for play. Real nets are far longer.

## What a script catches

One net across a school, whole fish in it. Eight seeds, about this many on average:

| Ground | 2 minutes | 4 minutes | 7 minutes |
| --- | --- | --- | --- |
| Gull Inlet cod | 5 | 9 | 11 |
| Needle Sound cod | 5 | 8 | 10 |
| Ice Strait cod | 5 | 7 | 9 |
| The Sounding cod | 5 | 8 | 8 |
| Gull Inlet pollock | | 0 to 12, whether the school swims through or not | |
| Ice Strait pollock | | 5 to 16, about 12 | |

A net 60 m beside the school catches nothing. One person hauls the net and picks 11 fish in two minutes. The deckhand hauls it and ices 12 in five and a half.

A whole day with nothing but the net, one set of four minutes after another, one person hauling, three seeds (`Tools/CampaignTrial day 2`). The boat is put beside the school and back at the marker by the script, so real players land less:

| Ground | Dollars a day | Most a contract asks |
| --- | --- | --- |
| Gull Inlet cod | $900 to $1,140 | $437 |
| Needle Sound cod | $660 to $960 | $393 |
| Ice Strait cod | $300 to $1,080 | $350 |
| The Sounding cod | $120 to $1,020 | $371 |
| Gull Inlet pollock | $0 to $304 | $525 |
| Ice Strait pollock | $16 to $384 | $420 |

The rods fill the time while the net lies. For pollock they are needed.

## Names and values

`Core/GillNet.cs`, `GillGear` (deck metres):

| Name | Value | Meaning |
| --- | --- | --- |
| `Guide`, `Control` | the longline's | Roller where the net leaves the boat, and the hauler's lever |
| `Pen` | 0.7 x 0.6 x 1.1 m | Open box of boards for the fish. Longer than the ring net's well, because a big cod is over a metre |
| `Floor` | 0.1 m | Height of the floor in it |
| `Mesh`, `Hung(seat)` | above the pen | Middle of the net there, and the place of each of the four fish in it |
| `Bin` | 0.55 m each way | The net lies in here while it is aboard |
| `Mass` | 140 kg | Weight of the kit |
| `Blocked`, `AtRail`, `AtPen` | 1.5 m, 1.35 m | What feet cannot pass, and who is close enough to the hauler and to the pen |

`GillRig`, the rules on the host:

| Name | Value | Meaning |
| --- | --- | --- |
| `Panels`, `Pitch`, `Length` | 20, 3 m, 60 m | Pieces of net, length of one, and of all. Trial |
| `High` | 3 m | From the weights to the floats |
| `MostFish` | 16 | Fish the net holds. Trial |
| `RailHolds`, `PenHolds` | 4, 8 | Fish in the mesh over the pen, and in the pen |
| `Armful`, `BoxHolds`, `MaxBoxes` | 4, 4, 6 | Fish in two arms, in a box, and boxes on deck, shared with the rods |
| `Run` | 3.1 m/s | Fastest the net runs out, 6 knots |
| `LinePace`, `NetPace` | 1.5, 0.6 m/s | Hauler on the marker's line and on the net. Trial |
| `MostPull`, `Slow`, `Hang`, `Stretch` | 4000 N, 1500 N, 300 N, 130 N/m | Most it pulls on the boat, where the hauler slows down, a net hanging straight down, and more for each metre it leads away. Trial |
| `HookPace` | 3 knots | Fastest the boat may pass a marker to hook it, as at the longline |
| `Sink` | 0.9 m/s | How fast it sinks |
| `Snag(kind)` | cod 0.05, pollock 0.15 | Chance that a fish which swims through is caught. Cod circle and meet the net again and again. Trial |
| `Look` | 10 ticks | Time between two looks at where the fish swim |
| `TugGap` | 12 ticks | Least time between two pulls |
| `SealShy` | 20 m | A seal leaves when the boat is this close. Trial |
| `SealFirst`, `SealEvery`, `SealShows` | 90, 45, 15 s | Its first bite, each later one, and how long it is seen before. Trial |
| `Kinds` | cod, pollock | What the mesh takes. A halibut is too wide |
| `CodGrams` | 3550 g | A cod of the usual 72 cm, as on the longline |
| `Stage` | `GillStage` | Aboard, Running, Fishing or Hauling |
| `Count`, `Node(i)`, `Place(arc)` | up to 21 | Weights in the water, where each is, and a place along the net |
| `Lead`, `Hauled`, `Touch` | metres, metres, index | Line from the marker to the net, how much has come in, and the first weight still on the bottom |
| `Pull`, `Speed` | newtons, m/s | Force on the boat at the roller, and the hauler |
| `Jammed`, `Rushed`, `Seal`, `Overboard`, `Powered` | switches | Hauler waits for a pick, boat too fast, seal there, someone in the water, hauler has power |
| `Struck`, `Bitten`, `Last` | counters, metres | Fish that swam in, fish a seal took, and where along the net the last of those was |
| `Turned` | switch | The second marker was hooked, so everything is measured from there. It keeps the two markers' colours right on every screen |
| `ids` | six players | Who had each crew slot at the last tick. A new player there inherits nothing |
| `PenFull` | switch | Fish in the pen and in arms fill its eight places |
| `Beside`, `Hookable` | 0, 1 or -1 | The marker in reach, and the same when the boat is also slow enough |
| `Boxes`, `Iced(kind)`, `Room(kind)` | counts | Latched boxes, fish iced this trip, and how many more fit |
| `Space(kind)`, `Tub`, `Packing` | counts, switch | Of those, the fish that fit in the tub now, the net fish in it, and whether that box has its ice. See [the ice chest](TinMinnow-Net.md#the-ice-chest) |
| `SwitchedOff` | false | Practice switch for the hauler's power (Delete) |
| `Fish` | class | One caught fish: `Group` and `Sample` say which, `Lot` is its stock claim, `Kind`, `At` and `Seat` where it is, `Arc` its place in the net, `Tugs` and `Tugged` the pulls, `Head` only a head is left, `Air` and `Ice` the times for freshness |

`Core/GillGuide.cs`: `GillState` is the message to every screen, with the same names as above. `Nodes` are the weights, `Caught` the fish, `InNet` and `Heads` count them, `Held` those in someone's arms, `MostSent` = 80 fish and `MostBytes` = 910 are its limits. `GillGuide.Find` gives the prompt and what E, R, G and X do. `Step` gives the tip and `Inside` the count. `Holds` is true where E would move the ballast beside a net that runs out: there E does nothing and `RunsOut` is the prompt, in place of `Watch.Shifting`. A loose fish, the hatch, the ice chest and a crewmate keep their keys. `NetFull` counts whole fish and heads, `Hangs` says whether something waits over the pen and whether it is only a head, `PenFull` is as above, and `TooFast` means that a marker is in reach but the boat is too fast. `GillAct.Drop` puts fish back in the pen and `GillAct.Toss` throws them away.

`Runtime/SeaTrial.Gill.cs`:

| Name | Value | Meaning |
| --- | --- | --- |
| `NewFish` | 4 s | How long a fresh catch stays marked |
| `OnCod`, `OnPollock` | 30, 60 m | Distance from the middle of a ground at which the tip says to set the net |
| `gill`, `gillSeen`, `gillView` | | The host's rules, the last message, and the picture |
| `gillPractice`, `GillPracticeProtocol` = 689 | | The practice and its network version |
| `gillChanged`, `sentGill` | | Something has to be sent at once, and the last stage sent |
| `fresh`, `freshUntil` | | The number after the +, and until when it shows |
| `heard...` | | What this screen has already made a sound for |
| `gillGrounds`, `gillGroundsOf` | | Charted grounds of cod and pollock, and their region |
| `idleGill` | | A stowed net to draw in port |

`Runtime/GillView.cs` draws it. `Sight` = -6 m is how deep net and fish are drawn, `Across` and `Down` the diamonds in one piece of net, `hit` the time each marker last dipped, `home` the smoothed length that has come in, `shaken` the last pull at each fish, and `pile` the fish in the pen. For the seal, `spot` is the place of its belly, 0.47 m under the sea, `ahead` the way it swims, `neck` where the water goes round it, and `dark` the color of water that its body wears so that only the head stands out. `NettedFish.Splash` draws the rings of foam, and `drip` = false leaves out the drops. `Runtime/StrandMesh.cs` holds the twine mesh, taken out of `NetRigView.cs` so both nets share it.

`Core/WellPile.cs`: `new WellPile(true)` is the pen. `Wide` 0.33 and `Long` 0.53 m are its inside half sizes, and `Half(kind)` is half the thickness of each fish.

Elsewhere: `Installation.Gillnet` and `RailKit.Gill` are new at the end of their lists. `Commercial.Kits` lists the owned kits for the left rail in the order they were bought, and the desk offers all of them. `Protocol` is 678, commercial 679 and test companies 682, because offers and shop changed.

## Known limits

- One net at a time. It never tears on rocks, fouls the propeller or needs mending.
- How deep a pollock swims is not compared with the net.
- A fish head is a whole fish drawn short and red, until there is a model.
- The practice has no step by step tutorial. The tips are there.
- The shop page has no picture yet, so it shows the name in large letters.
- Saves of a company that owns the gillnet do not open in an older build.
- No script plays it in the real game yet, see [crew tests](CrewTests.md).

## Checks

```
dotnet run -c Release --project Tools/Checks -- only Gill
dotnet run -c Release --project Tools/Checks -- only SoloGill
```

- `GillSet`: where it may go, never faster than it runs, half a net, and no other kit beside it.
- `GillCatch`: fish at each ground, and none beside the school.
- `GillAlone`: one person sets, hauls, picks and ices.
- `GillRail`: four at the rail stop the hauler, power, pulling away, and letting go.
- `GillSeal`: seen first, heads left, gone when the boat comes.
- `GillLoss`: no fish is lost at a shut or suddenly full ice chest, the pen never holds more than eight, a new player inherits nothing, a guest who drops out stops the hauler, and a fish at the very end of the net comes in.
- `GillWords`: every prompt names a key that works, and every message survives the trip.
- `GillPurchase`: shop, choice of kit, save and sale.
- `GillPen`: fish fall into the pen and stay in it.
- `SoloGill`: the deckhand hauls it, ices everything, packs every box and shuts the ice chest. Also with one or three rod fish (`rods`) already in the tub, and with one fish less (`fewer`), so that the last box is part-full.
- `PlayTests/GillSmoke.cs` hosts the practice in Unity, sets and hooks the net, and checks the fish that are drawn. It has not run yet.

In Unity, still to look at: the marker's dip and splash from the wheel, the net between roller and water, fish in it under water, fish turned the right way in the pen, and how the boat follows the net.
