# Tin Minnow net: catching, icing and selling

Tin Minnow can now fish with the net from the winch practice. A crew of two or more, or one player with the [autopilot](Navigator-Guide.md#sailing-alone-draw-a-path), rings a school, shuts the bottom, scoops the fish aboard, ices them and sells them through the company. The net costs **$600** after the first cleared contract.

**The scripted Unity tests pass. Nobody has tried the keys and shop buttons by hand, or played it on two separate PCs.** See [what was tested](#what-was-tested-and-what-was-not).

## Set up

1. Check out the game in its own folder and open it with Unity 6000.0.58f1.
2. Choose **Minnow → 1 Generate and open Sea Trial**, then **Minnow → 2 Build Windows test player**. Copy the same build to every PC.
3. A company can buy the net once it has cleared its first contract. No special build is needed.

Host and guests must use the same build.

| Mode | Network version |
| --- | --- |
| Normal company and rod practice | 678 |
| Net rig practice (winch only, no fish) | 680 |
| Longline practice | 681 |
| Commercial test build | 679 |
| Net fishing practice | 683 |

## One set, step by step

1. Host presses **Practice / Host net fishing**. Guests enter the address and press **Join net fishing**.
2. Steer to a school. The top right names the nearest herring ground, with its distance and bearing. Mackerel can be ringed too. Schools keep swimming, so put the ring a little ahead of them. Once 33 m of net is out, a school within 20 m of the middle of the ring gathers toward that middle, so the turn does not have to be exact. In most regions the place it keeps to moves along with it for the rest of the day, but never by more than 50 m. In Gull Inlet it swims home afterwards.
3. A deckhand looks at the winch lever at the left rear corner and presses **E** to take the winch. Hold **LMB** to pay out.
4. The skipper turns left round the school at 4 to 5 knots. With about 60 m of net out, steer back to the marker and slow to a crawl beside it. A label shows how far it is, and a line at the top right counts the fish in the ring. If the skipper leaves the wheel, the engine order and rudder go to zero. A player alone draws a path at the chart table instead (**E** opens the chart, then **P**), and the [autopilot](Navigator-Guide.md#sailing-alone-draw-a-path) rings the school and comes back to the marker.
5. When the prompt says so, press **E** to hook the marker. The marker must be within 14 m of the left rear corner for half a second, passing slower than 6 knots, with at least 33 m of net out. It may lie as far over as the middle of the stern.
6. Let go of the mouse, then hold **Shift + LMB** to shut the bottom, about 8 seconds. There is no rush: no fish starts to dive for the first ten seconds after the marker is hooked. After that they go one by one until the bottom is shut. More than 36% engine makes them dive sooner.
7. Keep holding **Shift + LMB** to haul. The winch stops by itself with the last 9 m and the fish alongside.
8. Press **E** to leave the winch, then go to the well beside the davit. **E** dips the scoop. When it hangs over the well, wait until it is steady and press **E** to tip it. Tip while it swings and one or two fish land on deck. **E** picks them up.
9. **E** takes up to four fish of one kind from the well, or **R** while **E** still works the scoop. Carry them to the ice chest and press **E** to put them in the tub. If the chest is closed, **E** opens it first.
10. Pack each box by hand, as with the rods: **E** adds ice, **E** seals it, **E** picks it up, and **E** latches it on the pad that the marker shows. One box holds four fish of one kind, so a box that is full or holds the other kind has to go first. The last box of a set may have fewer than four.
11. When the pocket is empty, go back to the lever and haul in the rest.

| Key | Action |
| --- | --- |
| E at the lever | Take the winch, hook the marker, or leave the winch |
| LMB, Shift + LMB | Pay out, or shut the bottom and haul |
| RMB, X | Brake, or emergency stop |
| Shift + X after a stop | Cut the net away. A spare is ready in 30 seconds |
| E, R, G at the well | Scoop or tip, take fish, let the last fish go when no box is left |
| E at the ice chest, hands empty | Add ice, seal, pick up. At its pad: latch |
| G with a box in hand | Put it back in the chest |
| G with fish in hand | Put them down. At the chest with no box left, throw them back |
| Delete | Practice host only: winch power off or on |

The winch brakes by itself when someone is in the water, the engine is overheated or half flooded, or the operator lets go. When the cause is gone and the button is still held, it goes on by itself. A hard pull, for example from a wave, only makes it wait. After RMB or an emergency stop it needs a fresh press.

| Value in `NetGear` | Now | Meaning |
| --- | --- | --- |
| `Command.Press`, `Presses`, `by` | count | How often this player has pressed the left button since their game started, plus 1. Every input and every winch order carries it, because they arrive apart and inputs can be lost. The host compares only these counts, never input numbers. Scripts and the hired deckhand have no mouse and send 0: their orders always count, and their held button only keeps a running winch going |
| `press` | count | The newest press of the present owner that the host has heard of. Anything from an older press is ignored |
| `spent` | count | This press and those before it start nothing any more. A brake by hand sets it, also while a swimmer, a power cut or missing packets already hold the winch. So do taking the winch and a reset, for a press from before. `press` and `spent` never go down before the winch changes hands |
| `taken` | revision | When the present owner took the winch. A brake order counts from then on, however late it is, but not one from an earlier turn. A new owner starts with both counts at 0, so a guest who joins again is no trouble |
| `now`, `down`, `ease` | | The input belongs to the newest press, and has the left or the right button down. Input number 0 means that nothing came from that player for a tenth of a second, which is not letting go |
| `Start` | | Starts the motor one way, for a press as well as for a held button |

`WinchMouse` in the same file runs on the player's own PC and turns the mouse into orders and keys, one drawn frame at a time. `NetMouse` in the checks plays it without a mouse.

| Value in `WinchMouse` | Meaning |
| --- | --- |
| `pressed`, `held`, `released` | The left button went down in this frame, is down at its end, or was let go in it. All three can be true on a slow frame. The brake order then belongs to the press before the new one |
| `clicked`, `right`, `braked` | The right button went down in this frame, is down, or was down in this frame or the last one |
| `spent` | The present press met the right button. It gives a brake order, and `Keys` leaves the left button out of what is sent until the next press. So nothing starts when the right button is let go, or when the inputs arrive before the order |
| `shift`, `hauls` | Shift is down, or was at some time during this press. While `hauls` is on and Shift is up, `Keys` leaves the left button out. So Shift can be let go first and the net never pays back out |
| `drive` | What the winch does on this player's screen |

The mouse is read once a frame. When two buttons change within one frame, the game can't tell which came first and leaves the winch still, so the player presses again. Only a tap of Shift shorter than a frame can still be missed.

`AskedNet` and `askedNet` in `SeaTrial.Net.cs`: the same rules hold from the moment this player asks for the winch, because the host can obey them before their screen shows the winch as theirs. `askedNet` is the revision on their screen when they asked. It ends when the revision changes, or when they leave the lever or fill their hands.

## Tips on screen

The top line on the right is the next step for you, in a few words. The skipper, the player at the winch and everyone else each see their own line. It starts with a key only when that key works at once. Beside the marker it shows a number only for the rule that still fails, such as "Slow down: 4.1 of 3 kn". A player alone is told to draw a path at the chart table until the autopilot steers, and then gets the same tips as a deckhand. The shop and the practice menu mention the autopilot too.

Under that line, everyone aboard sees whether there are fish in the net:

| Line | When |
| --- | --- |
| `No fish in the ring yet` | At least 33 m of net is out, and hooking the marker now would catch nothing |
| `Fish in the ring   8 of 12` | The same, with the fish it would hold. 12 is a full net |
| `Fish in the net   8 of 12` | The marker is hooked. The number falls if fish dive out before the bottom shuts, and as they are scooped |
| `No fish in the net` | The marker is hooked and the ring is empty |

`HaulGuide.Inside` makes these words from `HaulState.Netted`, which the host counts five times a second while the ring is open. It is the last byte of the message, so the rest reads as before.

## Fish in the net

From the moment the marker is hooked, everyone sees the caught fish circling in the net, as many as the count above says and each at its own size. They mill about at the surface with their silver sides flashing and leap in turn, and each leap leaves white water and drops. They swim in a wide ball while the net is open and in a tight one once the bottom is shut, and they come alongside with the net. In the wide ball, 15 m from the winch, they are drawn larger than life and leap higher, so that they can be told at a glance. The school is no longer drawn where it swam. Its splashes and gulls follow the net until that is empty, and then the fish that were not caught swim back to their place. This is only a picture: `NetHaul` decides what is caught.

The ball is never smaller than `Tight`, so it sticks out a little when the bottom is shut and the net is a narrow bundle without an inside. An open ring narrower than about 1.2 m, or bent so far that its middle lies outside it, would show the same. None of 3,280 simulated shapes did, so the picture has no guard against that.

| Value | Now | Meaning |
| --- | --- | --- |
| `Within` | | Kind and mark of each fish in the closed net. Guests get them as `Pocket`, `PocketHerring` and the marks |
| `NetBall.Tight`, `NetBall.Wide` | 0.61, 2.4 | Smallest and largest radius of the ball, metres |
| `Clear` | 0.8 | Share of the open water between the middle and the nearest netting that the ball fills |
| `Air` | 0.8 | Time a leap takes, seconds |
| `every` | 1.7 to 2.5 | Seconds from one leap of a fish to its next |
| `Leap` | | How high a fish is above the water (up to 1.04 m in an open net, 0.44 m alongside), how far its nose points up, and the seconds since it last broke the surface |
| `Open` (`open`, `spread`) | 0 to 1 | How open the net is round the fish: 0 alongside, 1 in the widest ball |
| `grow` | 1.25 to 2.3 | How many times larger than life the fish in the net are drawn, by `Open`. Salmon 1.1 to 1.6 |
| `NettedFish` | | Moves the fish in the net and makes their splashes, also for the Blue Heron's nets. `Swim` places one fish, `Rest` clears the splashes of the others, `Shine` puts the silver on. The next four rows are in it |
| `froth`, `Rings` | 4 a splash | Broken white rings that spread from where a fish last broke the surface. Copies of the ones round a hooked fish (`Disturbance`), always glowing a little, so they show at night |
| `drops`, `Showers` | 2 a splash | Clouds of small drops over it, copied and glowing in the same way |
| `broke`, `since`, `Never` | | Where each fish last broke the surface, and the seconds since then. The white water stays there while the net moves on. `Never` (99) means it has not yet |
| `silver`, `shining` | | Brighter, slightly glowing paint for the fish in the net, and the fish models that wear it now |
| `netMiddle`, `netRoom` | | Middle of the net in the world and radius of the ball on this screen, smoothed. The radius is 0 without fish |
| `swum` | | Time the fish have circled, slower in a wide ball |
| `NetSchool` (`caught`) | | Which drawn school is the one in the net: the nearest to its middle as the net closes. Schools that the net passes later stay free |
| `Reach` | 17.5 | Farthest that this school's middle may be from the middle of the net at that moment, metres |
| `Jump` | 6 | A school farther than this from where the caught one was in the last frame is another one, metres |
| `slot`, `real` | | Its place among the drawn schools, or -1 for none, and where it really was in the last frame |
| `share`, `netted` | | How far it has gone over into the net, 0 to 1 |
| `full`, `trip` | | Whether the net held fish in the last frame, and the trip that frame was in. On a new trip, or for a player who just joined, the choice is made again |
| `Schools` | | Fish in the ring by school, largest first. That is the order in which the net keeps them, and so the order they are drawn in |
| `squeeze` | | Width of its splashes against a free school's. Its gulls rise as this falls, up to 3 m |

## Fish in the well

When the scoop is tipped, its fish fall out of the bottom from where they hung. They tumble, land on the fish already in the well, slide down toward the outlets and come to rest on their sides or leaning on a wall. A long salmon that sticks out at the top is tipped over, so that it ends up lying from corner to corner. They slide again when some are taken or when the boat rolls by about 5 degrees. The empty scoop hangs there for 0.8 seconds more. Each outlet of the well has a closed gate, so a fish that leans on the front leans on steel.

`WellPile` works this out on each screen, only for the picture. Which fish are in the well comes from the host as before, so everyone sees the same fish, though they may lie differently. Fish that miss the well still appear on deck at once.

| Value | Now | Meaning |
| --- | --- | --- |
| `Dt` | 0.005 | One step, seconds |
| `G` | 9.81 | Gravity, m/s². It points the way the boat leans |
| `Fastest` | 5 | Most a fish moves, m/s |
| `Rub` | 0.4 | Friction. A slope of 22 degrees makes them slide |
| `Calm`, `Rest` | 0.02, 0.4 | Slower than this in m/s, for this many seconds, and the pile sleeps. It then costs nothing |
| `Wake` | 0.09 | Change in the direction of gravity that wakes it |
| `Rim` | 0.87 | Top of the well above the deck, metres |
| `Rounds` | 6 | How often each step pushes the fish apart |
| `Hang` | 1.45 m above the deck | Middle of the scoop's hoop over the well. `sway` moves it to starboard. A tipped load always falls from here, even on a screen that missed the scoop coming over |
| `Falls` | 0.5 | Time a fish gets to fall in before one that sticks out is tipped over, seconds |
| `Tilt` | 0.002 | Most that each push tips it, metres |
| `Longest` | 6 | After this many seconds the pile sleeps even if a fish still wriggles |
| `Front`, `Back`, `Side` | 0.283, -0.327, 0.34 | Insides of the walls from the middle of the well, metres |
| `plates` | | The insides of the well: floor, its curl at the back, and four walls |
| `Nose`, `Tail`, `WasNose`, `WasTail` | | Ends of a fish now and one step ago, deck metres |
| `Turn` | | How the fish is turned: nose to +X and back to +Y before it |
| `Back`, `Belly`, `Fork` | .192, .133, .117 | How far a salmon reaches from its middle line to the tips of the fins on its back, of those below, and of its tail, as shares of its length. For the smaller fish all three are `Tall` |
| `Room(fish,face,back,belly)` | | How far a fish stays off a wall that lies in this direction, so that nothing of it shows through: `Thin` while its side is to the wall, more while its back or belly is |
| `past` | | How far the tail fin reaches past the end of the rod, toward the wall |
| `Thin`, `Tall`, `Rod` | | Half its thickness, half its height from back to belly, and its length without the rounded ends, metres |
| `Age`, `Out` | | Seconds since a fish left the scoop, and whether it sticks out at the top |
| `still`, `awake`, `late`, `down` | | Seconds that nothing moved, seconds since the pile was last disturbed, time not stepped yet, and direction of gravity when the pile last moved |
| `pile`, `well`, `hung` | | In `NetCatchView`: the pile, the fish the host says are in the well, and those seen in the scoop in the last frame, with the place of each from the middle of the hoop and how it was turned |
| `sway`, `open` | | The scoop's distance from the middle of the well when it was last full, metres, and until when it hangs there empty |

## How the tip is chosen

`HaulGuide.Step` picks the line from the catch and `NetSight`, which holds what else the screen knows. The tip itself needs nothing extra from the network. Ghosts, players whose hands are busy with other work and guests who have lost the link get no tip.

| Value | Now | Meaning |
| --- | --- | --- |
| `Job` | | Skipper, Winch or Deck: what this player is doing. Deck at the wheel too while the autopilot steers |
| `Held`, `HeldKind` | | Fish in this player's arms, and their kind |
| `Crew` | | Players aboard, you included. The autopilot works only for one |
| `Living` | | Those of them who are not ghosts. With one left and a ghost aboard, the tip says that a set needs two |
| `Steered` | | Someone has the wheel, or the autopilot steers |
| `Stuck` | | The winch button has been down for half a second. After a brake by hand the winch starts only on a fresh press, so holding it does nothing |
| `winchPress` | | When this player last pressed the winch button, seconds |
| `Manned`, `Drive` | | Whether someone holds the winch, and what it is doing |
| `Metres`, `Range` | | Net out, and distance from the roller to the marker, metres |
| `Inside` | | The marker is on the boat's side of the roller, where it cannot be hooked |
| `Pace` | | The boat's speed at the roller, metres per second. The marker's own drift is left out |
| `Throttle` | | Size of the engine order, 0 to 1 |
| `Ready`, `Piled` | | The marker can be hooked now, and slack net is piling up |
| `TurnBack` | 60 | Metres of net out when the skipper is sent back to the marker |
| `Approach` | 15 | Metres from the marker where the hook's rules start to show |

## Company trip

1. In a commercial test build, press **New test company / First contract already cleared**. The button exists only in development builds.
2. As captain, press **Review Net $600**, then **Confirm**.
3. If the company also owns the longline kit or the [gillnet](Gillnets.md), the captain picks which one is fitted next, at the same counter. Only one fits on the rail. Without a pick, the newest purchase is fitted. The pick is not saved with the company.
4. Depart, fish, tie up with **M** and hold **H** to sell.

Mackerel pay $25 each and herring $37.50, or $150 for a full box of four. These are the prices the buyer already had. Old saves load as before. An older build cannot open a company that owns the net.

## What was tested, and what was not

Tested outside Unity on 22 December 2026:

- `Tools/Checks`, `Tools/Longline`, `Tools/Marine` and `Tools/Operations/ledger-check.py` pass.
- Nine new net tests cover a whole set, a slow close, a cut net, spills, a guest leaving, power loss, a swimmer, full boxes, herring stock, the purchase and the sale.
- In one of them a scripted deckhand works a whole set from the prompts and the data a guest receives.
- The game scripts and both kinds of Unity test compile without errors against the files Unity 6000.0.58f1 uses, in the normal and the commercial build. That does not cover scenes, shaders or how the game behaves.

Tested in Unity on one Windows PC on 22 December 2026, with scripted players:

- The Play Mode test **NetHaulSmoke** passes.
- `python Tools/LineKit/pair.py --kit net` passes. A scripted host and guest work a whole set in two windows, with a power cut and a guest who leaves and rejoins.
- The same with `--company` on a commercial test build passes three times out of three. The two players also buy the net and sell the catch, and both windows show the same money.

Not tested yet:

- [ ] Real keys and mouse, the prompts, and the shop buttons, used by hand.
- [ ] Two separate PCs.
- [ ] How the scoop, fish, well and boxes look from the deck and the helm.
- [ ] Whether ringing a school by hand feels fair now. Nate found it too hard on 27 December 2026, and could not tell whether there were fish in the net. The fish count, the gathering school and the 14 m hook came after that, and have only been tried with simulated players.
- [ ] How the fish in the net, their gulls and their splashes look while the net closes and comes in. Only their places and number were checked, outside Unity.
- [ ] How the fish look as they fall into the well and lie there. Their movement was only checked outside Unity.
- [ ] The net rig practice, longline practice and an older company save still work.
- [ ] Rods 2 and 3 are gone while the net is aboard and come back afterwards.

## Limits

- One player cannot steer and work the winch at the same time. Alone, draw a path on the chart and the boat steers and comes back to the marker. See [the navigator guide](Navigator-Guide.md#sailing-alone-draw-a-path).
- One set holds 12 fish. The well holds 8 and the scoop 4.
- Net boxes share the six deck pads with rod boxes. Mackerel and herring need separate boxes.
- Net fish and rod fish share one tub, but never at the same time. Pack the one before starting the other.
- A box that nobody packed is still sold at the end of the trip, as before.
- Fish thrown back or lost with a cut net are dead and do not return to the stock.
- Sharks can take fish from a net left in the water. They come on Bell Bank contracts that report them. See [Sharks](Sharks.md).
- The net cannot foul the propeller or tear on rocks, seals do not raid it, and there is no upkeep cost.
- In the shut net the ball of fish can stick out up to half a metre, because the net is then folded into a narrow bundle.
- Herring live only in trips with the net, or aboard the Blue Heron. Rods cannot catch them, and rod fishing is unchanged.

## The ice chest

Since 31 December 2026 the ring net and the [gillnet](Gillnets.md) use the same tub and the same latched boxes as the rods. Before that, their fish vanished when they were iced, and boxes appeared on deck by themselves. The longline, the squid jigs, the tuna and the Blue Heron still work in their own way.

The host keeps each net fish in `NetHaul` or `GillRig` as before, so prices, weights and stock are unchanged. The tub, `CatchHold`, holds a copy of its size and freshness, which every screen already receives.

| Name | Where | Meaning |
| --- | --- | --- |
| `CatchHold.Net`, `Netted` | FirstFish.cs | The kind of net fish in the tub, kept in bits 22 to 26 of `Packed`. 0 means rod fish |
| `CatchHold.Pad` | FirstFish.cs | Pad for this box, 0 to 5. Rod boxes start at the first pad, net boxes at the last |
| `CatchHold.Next` | FirstFish.cs | What the box needs next: ice, seal or carry |
| `CatchHold.Fill(kind,air,size)` | FirstFish.cs | Adds one net fish. `air`: tick it left the water. `size`: its size number. The first one reserves the pad (`ReservedSlots`) |
| `CatchHold.Clear()` | FirstFish.cs | Puts an empty tub in the chest |
| `Pack.Latched` | FirstFish.cs | A net box is on its pad and waits a tick for the company's books. If they refuse it, it stays there and is tried again |
| `Fishery.NetSpace(kind)` | FirstFish.cs | Net fish of this kind that fit in the tub now |
| `Fishery.NetRoom(kind)` | FirstFish.cs | Those that the tub and all free pads still take. 0 means that fish must be thrown back |
| `Fishery.NetTub` | FirstFish.cs | Net fish in the tub while it stands in the chest |
| `Watch.Tray` | Watch.Fishing.cs | Where the tub is, for its weight: the chest or the feet of whoever carries it |
| `Space(kind)`, `Tub`, `Packing` | NetHaul.cs, GillNet.cs | `NetSpace`, `NetTub`, and whether the box in the chest already has its ice |
| `HaulState.SpaceBig`, `SpaceHerring`, `Tub`, `Packing` | HaulGuide.cs | The same for guests |
| `HaulState.Waiting`, `Pack` | HaulGuide.cs | Fish still on their way to the chest, and whether the box there has to be packed now: it is full, begun, or the last one |
| `CatchHold.Box` | FirstFish.cs | Tells one box in the chest from the next: pads taken, and the kind of net fish |
| `HaulState.More(kind,slot,spot)`, `Well(kind)` | HaulGuide.cs | More fish for the box in the chest are aboard or in the closed net, also when the well has no room for them yet, not counting those of crew slot `slot`. `spot`: such a fish on deck, or -1. `Well`: fish of a kind in the well |
| `GillRig.Goes(at)` | GillNet.cs | A fish at this place would still go into that box |
| `mate`, `more` | NetDrill.cs, Deckhand.Small.cs | The deckhand brings those fish first and waits for the ones a crewmate carries, before it closes a part-full box |
| `HaulAct.Drop`, `Toss` | NetHaul.cs | Put the armful down, which never loses it, and throw it over the side, which works only when no box is left |
| `HaulGuide.NoTub` | HaulGuide.cs | The prompt when the fish in hand don't fit in the tub |
| `IceStation.NetFish(...)` | IceStation.cs | Place of a net fish in the tray. `longest`: length of the longest one, metres. `grow`: drawn size against life, below 1 only for fish longer than the tray (0.80 m) |
| `Flakes`, `tall` | IceStation.cs | 0.04 m, top of the ice in the tray, and 0.29, height of a fish against its length |
| `FishView.NetFish`, `NetBoxes(count,hull)` | FishView.cs | Net fish to draw and where, and the net boxes on the pads |
| `heardBoxes` | SeaTrial.NetHaul.cs | Net boxes at the last frame, for the sound of the latch |

## Where the code is, and what each value means

Paths are under `Assets/Minnow`. Each field and value has a comment in the code.

| File | Purpose |
| --- | --- |
| `Core/NetGear.cs` | The net and winch. New here: hooking the marker, shutting the bottom, and the last metres that stay out |
| `Core/NetHaul.cs` | Host: which fish are caught, and each one's way to a box |
| `Core/HaulGuide.cs` | What guests receive (`HaulState`, at most 1,045 bytes), and the prompts made from it |
| `Core/Grounds.cs` | `HerringGround`: the 24 herring grounds of Gull Inlet |
| `Core/WellPile.cs` | How the fish in the well fall and lie |
| `Core/NetDrill.cs` | Scripted skipper (`Return`) and deckhand (`NetCrew`) for tests |
| `Runtime/SeaTrial.NetHaul.cs` | Keys, messages, weights, readout and sound |
| `Runtime/NetCatchView.cs` | Fish and scoop |
| `Core/FirstFish.cs`, `Core/Watch.Fishing.cs` | The tub that rods and nets share, and how it is packed |
| `Runtime/FishView.cs` | The tub, the net fish's places in it, and all latched boxes |
| `Runtime/NettedFish.cs` | How the fish in a net swim, leap and splash |
| `Runtime/SeaTrial.NetDrill.cs` | Two-window drill. Development builds only |
| `Tests/NetHaulScenarios.cs`, `PlayTests/NetHaulSmoke.cs` | Tests outside and inside Unity |

| Value | Setting | Meaning |
| --- | --- | --- |
| `MostFish` | 12 | Fish one set can hold |
| `ScoopFish`, `WellFish` | 4, 8 | Fish in one scoop, armful or box, and in the well |
| `PocketLength` | 9 | Metres of net left alongside while it holds fish |
| `LiftTicks` | 110 | Scoop's way to the well, at 50 ticks a second |
| `SpareTicks` | 1500 | Time to rig the spare net |
| `MostLoose` | 60 | Fish on deck that one message to guests can list |
| `Steady` | 0.2 | Largest swing in metres that spills nothing. Up to 0.3 one fish lands on deck, beyond that two |
| `Grace` | 10 | Seconds after the ring closes before the first fish starts to dive. The rest follow over the next 30 |
| `Mass` | 150 | Dry kit weight added to the hull, kg |
| `PurseSeconds` | 8 | Time to shut the bottom under a light load |
| `HookNear`, `HookPace`, `HookNet` | 14 m, 3.09 m/s, 33 m | Hooking the marker: distance, speed (6 knots), and net that must be out. The winch practice keeps 3.5, 1.2 and 77 m |
| `HookSide` | 2.4 | How far to starboard of the roller the marker may be, metres. The winch practice allows none |
| `HerdPace` | 0.5 | Speed at which the net drives a school toward the middle of the ring, metres per second. Salmon go no more than 20 m off their way (`SalmonRun.Aside`). A school in the ring does not hear the engine (`Alarm` stays 0) until the bottom is shut, so a skipper who hurries back to the marker no longer scares it out |
| `step` | | That move in one tick, metres. It also undoes the school's own swimming in that tick (`Velocity`), which can be as fast. `Shift` moves the place the school keeps to (`den`) as far as its middle (`Center`), because most regions work out the first from the second. In Gull Inlet (`Population.Roams`) schools steer themselves, so only the middle moves |
| `least` | 0 or -0.009 | Fastest that a school's `feedingLevel` may fall in a tick, in `Population.Advance`. Herring feed at the surface in turns and then go down to 8 m, under the net. In a ring that closes round them they stay up (0) |
| `Astray` | 50 | Farthest that nets may drive a school in one day, metres. Bell Bank's mackerel would otherwise end up on the reef. In Gull Inlet it is how far outside its own water a school may be led |
| `School.driven` | | How far nets have moved a school's `den` today, metres |
| `Clear`, `Around` | 16 | Looks at 16 places on the school's circuit before a step moves it. The step is refused when the circuit would touch land, ice or shallow water, or come to where guests take the school for another fish. That keeps bait fish within about 16 m of their ground in Noio Bay. Salmon are refused any step into the closed water |
| `before`, `sum`, `move` | | In `Shift`: where the school was before the step, all that nets have moved it with the step, and the part of the step that it takes |
| `HerdReach` | 20 | Farthest a school's middle may be from the middle of the ring to be driven, metres |
| `Netted` | | Fish the net has round it, at most `MostFish`. While the ring is open, those it would hold if the marker were hooked now |
| `Rounding` | | The ring is open and at least `HookNet` of net is out, so the fish are counted and driven |
| `round` | | Fish inside the open ring at the last count |
| `HookReel` | 2 | Speed at which a hooked marker is drawn in, metres per second |
| `gap`, `under` | | Metres the hooked marker, and the bottom line below it, still have to come in. The emergency stop holds both |
| `Fishery.Quiet` | 0.36 | Engine order fish do not hear, 0 to 1. The same for rods and nets |
| `HerringGround.Width` | 30 | How far a herring school wanders from its ground, m |
