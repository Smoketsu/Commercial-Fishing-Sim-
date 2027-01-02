# Jigging for squid at night

A night trip in Gull Inlet on Tin Minnow. One player works the lamps that gather the squid under the boat. The others drop hand lines over the side and jig. The gear comes with the boat, so there is nothing to buy.

**Status:** the rules pass the portable checks outside Unity, and the drawing code compiles against Unity's own modules. It has not run in Unity and nobody has played it. The night light, the look of the squid and the sound choices can only be judged there. Every number marked trial is a first guess.

## How to play it

| Step | Who | Key |
| --- | --- | --- |
| Go to a squid ground, stop and drop the anchor. The panel at the top right shows the nearest ground | Wheel | W and S, X |
| Take the lamps, on the box right of the cabin door | Lamp hand | E |
| Light all four, one at a time. The squid gather, but stay deep | Lamp hand | W |
| Put lamps out slowly. The squid rise | Lamp hand | S |
| Lean the lamps, so the boat's shadow and the squid lie under the crew's side | Lamp hand | A and D |
| Take a line at the rail and let it out to the depth the lamp hand calls | Jigger | E, hold RMB |
| Look up sharply, then let the jigs sink. The squid grab on the fall | Jigger | Mouse |
| Haul with one arm, then the other, at an even pace | Jigger | LMB and RMB in turn |
| Duck or look away when the squid reach the surface. They squirt ink | Jigger | Ctrl |
| Take twenty squid from a basket to the ice chest | Anyone | E, or R where a line has E |

- **The depth is a thing to say out loud.** Only the lamp hand sees how deep the squid are and on which side. A jigger sees only the length of their own line. Someone alone on the boat sees both.
- **One lamp at a time.** Two switches within 4 seconds, or all of them at once, scare the school down for 10 seconds.
- **Fewer lamps bring them closer but hold fewer.** They leak away slowly, so the lamp hand gathers them again.
- **Too fast a haul tears squid off, too slow drops them,** because the jigs have no barbs.
- **Sharks** may come on a contract that says so. They wind up in the lines, one every 10 seconds. Untangle with 14 pulls, or cut the line or let go of it and wait 15 seconds for a new one. The [harpoon](Sharks.md#the-harpoon) drives them off one by one. Putting all lamps out sends them away, and scares the squid too.
- **A squall, a running engine or a moving boat** loses the school.

Ten squid travel together and sell as one, for $37.50, the same as a herring until prices are balanced. Four tens fill a box, and six boxes fill the deck.

In practice: **Practice → SQUID**. It starts on a ground. **Delete** switches the lamps' power.

## Where the ideas come from

| What the game does | Source |
| --- | --- |
| Squid gather in the shadow under a lit boat and at its edge | [Fisheries Science, Japan](https://www.jstage.jst.go.jp/article/suisan/77/1/77_1_53/_article), and trials off [Nantucket](https://fisherybulletin.nmfs.noaa.gov/sites/default/files/pdf-content/MFR/mfr427-8/mfr427-87.pdf) and [Washington](https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/MFR/mfr457-9/mfr457-98.pdf) |
| All lamps to gather, then fewer without losing the catch | [Matsushita and Yamashita 2012](https://link.springer.com/article/10.1007/s12562-012-0535-z) |
| Lamps turned inboard, or put out, bring them closer | The same NOAA trials |
| Blue sharks tangled the jig lines, and dogfish circled the light | The same NOAA trials |
| An anchor holds the boat while jigging | [FAO](https://www.fao.org/4/t0511e/T0511E02.htm) |
| Barbless jigs, no slack, and a grab on the slow fall after a snap | Angling guides for squid |
| Small boats land 500 to 1,000 kg in two or three hours | [Fisheries and Oceans Canada](https://waves-vagues.dfo-mpo.gc.ca/Library/273342.pdf) |

Made up for play: real squid often lie deeper than 24 m, a real rack has many more lamps, and a real crew lands many times more. The game's moon is always up, although the best real nights are dark, because players need to see the deck.

## What a scripted crew lands

A script that reads only what a guest is sent plays 14 minutes on one ground:

| Crew | Squid iced | Dollars |
| --- | --- | --- |
| 1, no lamp hand after the start | 100 | 375 |
| 2 | 220 | 825 |
| 4 | 240, full after 6 minutes | 900 |

The contracts count on $600 a night (`CatchPlan.Day`). The script never misses a stroke, so a real crew needs longer.

## Names and values

50 ticks are a second. Positions on the boat are metres: X right, Y up, Z forward.

Grounds, in [Squid.cs](../Assets/Minnow/Core/Squid.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `SquidGround.Kind`, `MarketFish.Squid` | 8 | Number of squid among the schools and in the books. They must be equal |
| `SquidGround.All` | (35, 90), (200, −90), (95, −285), (260, −60), (140, 285) | Middle of each ground, world metres. 21 to 30 m deep |
| `Name`, `Point`, `Stock` | 28, then 32 | Its name, its middle, and tens of squid on it each night. At most 32. Trial |
| `Width`, `Radius`, `Light` | 12, 9, 45 | How far the school wanders, its size, and how far off the lamps draw it, metres |
| `Nearest(p)` | | Number of the ground closest to a place |

Rules, in the same file:

| Name | Value | Meaning |
| --- | --- | --- |
| `Ten`, `Lamps`, `MostOnLine` | 10, 4, 6 | Squid in one unit of cargo, lamps on the rack, and squid one line holds |
| `BasketHolds`, `Armful`, `BoxHolds`, `MaxBoxes` | 3, 2, 4, 6 | Tens in a basket, in one player's arms and in a box, and boxes on deck. The first two are trial |
| `Deepest`, `Sink`, `Pull` | 24 m, 2.6 m/s, .9 m | Longest line, how fast it runs out, and what one arm brings in. The last two are trial |
| `Rushed`, `Slack`, `LetGo` | 5, 75, 100 | Ticks between pulls: fewer tears a squid off, more drops a squid at once and then one a second, and past the last the line fishes again with the squid still on it. Trial |
| `Flick`, `FlickPace` | 5°, .8° a tick | How far, and at least how fast, the view must rise for a stroke. Trial |
| `Stroke`, `FallFrom`, `FallTo`, `Bored` | 30, 12, 70, 250 | Ticks between strokes, when after one squid can grab, and when hooked ones start to leave a still line. Trial |
| `Grab` | .021 | Chance of one squid in one tick of a perfect fall. Trial |
| `Fine`, `Blind` | 1.5, 4.5 | Metres off the school's depth where a line catches less, and nothing. Trial |
| `RailTicks`, `InkTicks`, `InkChance`, `InkReach` | 45, 300, .6, 2.3 m | Warning before squid squirt, how long ink stays, share of hauls that squirt, and how far it flies. Trial |
| `RerigTicks`, `Knots`, `SharkTangle` | 750, 14, 500 | Ticks to tie a new line, pulls that clear a tangle, and ticks between two fouled lines |
| `Startle`, `FrightTicks` | 200, 500 | Ticks that must pass between two switches, and how long a scared school stays down. Trial |
| `Lean`, `Calm`, `Mass` | .25, 1.5 kn, 60 kg | One press of A or D, the fastest boat that keeps a school, and the weight of the gear |
| `Hold` | 0, .35, .6, .85, 1 | Share of the school that stays with 0 to 4 lamps. Trial |
| `Settle` | 16, 5, 9, 13, 18 m | Depth it goes to with 0 to 4 lamps. Trial |
| `Box`, `BoxFeet`, `AtBox` | (1.01, 1.25, .8), (1.01, 0, .25) | The lamp box, where to stand for it, and whether someone does |
| `LampHand`, `Lit`, `Tilt`, `Powered`, `Shining`, `SwitchedOff` | | Who has the lamps, lamps switched on, where they lean from −1 left to 1 right, whether the engine drives them, lamps really shining, and the practice switch |
| `School`, `Gather`, `Deep`, `Side`, `Fright` | | The school in reach, the share of it under the boat, its depth, its side, and ticks it is still scared |
| `Ink`, `Boxes`, `Iced`, `Room`, `Held`, `Basket`, `Loose` | | Ink on each face in ticks, closed boxes, tens iced, tens the boxes still take, tens in arms and in a basket, and single squid in a basket |
| `Line` | one for each rod socket | `Owner`, `Phase`, `Depth` in metres, `Squid` on it, `Timer`, `Since` the last stroke, `Gap` since the last pull, and the counters `Caught` and `Lost` |
| `Batch` | one for each ten | `Group` and `Sample` say which squid, `Lot` the stock claim, `At` and `Seat` where it is, `Air` and `Ice` when it was landed and iced |
| `JigPhase` | | Free, Down, Haul, Rail, Tangle, Rerig |
| `SquidAct` | | An order from a player: Lamps, LampUp, LampDown, Dark, LeanPort, LeanStarboard, Line, Cut, Take, Ice, Drop |
| `Step`, `Request`, `Reach`, `Stow`, `Loads`, `Count`, `For` | | One tick, one order, how well a line fishes from 0 to 1, closing boxes, weights on the hull, tens in one kind of place, and whether this gear belongs to tonight |
| `Watch.FitSquid` | | Puts the gear on Tin Minnow. Refused with a net or longline aboard. The six rods stay ashore |

Screen and network:

| Name | Where | Meaning |
| --- | --- | --- |
| `SquidState`, `Bytes` | SquidGuide.cs | The whole state in 98 bytes, and that length. Sent at once after a change, and ten times a second in between |
| `SquidGuide.Find`, `Step` | SquidGuide.cs | The words in the middle of the screen with what E, R, G and X do, and the tip at the top right |
| `squid`, `squidSeen`, `SquidNow` | SeaTrial.Squid.cs | The host's gear, the last state received, and that state when it belongs to this trip |
| `squidPractice`, `HostSquidTrial` | SeaTrial.Squid.cs | The practice without a company, and starting it |
| `SquidPracticeProtocol` = 663 | SeaTrial.cs | Network version of the practice |
| `SquidOrderRpc`, `SquidChangeRpc`, `SquidMotionRpc` | CrewPeer.cs | An order to the host, a state that must arrive, and one that may be lost |
| `AtLamps` | SeaTrial.Squid.cs | This player has the lamps, so W, S, A and D do not walk |
| `SquidSmoke` | PlayTests | Hosts the practice in the real scene: night, lamps, a line, and the rods and daylight back afterwards. Not run yet |
| `sentJig`, `caughtHeard`, `lostHeard`, `heardLit`, `heardSquidIced`, `heardTangles`, `heardSquid` | SeaTrial.Squid.cs | What was last sent or last made a sound, and the trip it belongs to |
| `MenuFish-Squid.png` | Runtime/Resources | The squid on job slips |
| `InkOverlay`, `JigMiddle` | SeaTrial.Squid.cs | Draws ink on the screen, and the place sharks circle |
| `OwnGear` | SeaTrial.Payday.cs | The signed contract goes out with the squid or tuna gear, so there is no kit to pick |
| `SquidView` | SquidView.cs | Draws it all. `Glow` 4,000 lux is one lamp's light, `LeanDegrees` 15° its swing at full lean, `JigGap` .2 m the space between two jigs, `Held` and `Grip` say where the hands close on a line that is out, `Hands` .42 m how far above the socket a held line starts, `Arm` .45 m how far from the holder it can be before it is drawn in to them, `BoxLux` 1,500 lux the always lit lamp over the lamp box, `TurnsPerMetre` 1 how far a reel turns for a metre of line, `Order` the lamps from the middle out. The first is trial |

Night:

| Name | Value | Meaning |
| --- | --- | --- |
| `Contract.Night` | | True for squid |
| `Ocean.Night`, `SetNight`, `ShowNight` | | The sun stands in for the moon, the switch, and who sets it: a squid trip and the way home from one. The harbor is always in daylight |
| `Ocean.MoonLux`, `NightStops`, `NightStorm`, `MoonTint` | 500, 3.2, .35 | Moonlight in lux, how far the camera opens in stops, the share of light full rain takes, and its color. Trial |
| `Ocean.DayLux` | | What the sun would give by day. Tells how stormy it is |
| `InletDaylight.Moonward` | 46° up | Toward the moon. It stands still |
| `InletView.Night` | | Leaves out the painted clouds and mist, and the gulls |

## Limits

- The dark squall bank on the horizon is left out at night, because it is painted in daylight colors. The alarm and the notice still warn.
- The lamps cast no shadow, so the shadow squid gather in is shown in words and by where they swim.
- The squid a player holds or hauls in are the detailed model `Squid`. All others are the light `SquidFar`, so a full basket stays cheap to draw.
- A scene generated before the squid models were added must be generated again.
- On a squid night the deck floods burn low (`ShipView.DimDeck`): enough to walk by, and the squid lamps still make the difference.
- The fish that rods catch are not drawn on a squid trip. `SeaTrial` hides them after `FishView` draws them.
- The gear is not shown on the boat in port.
- A crew that buys a bigger boat in the middle of a squid contract finishes it by day with her own gear. A contract counts dollars, so other fish still fill it.
- An older build cannot open a save with a squid contract or squid in the hold.
