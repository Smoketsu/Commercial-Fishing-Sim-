# Ice Strait

A cold sound between two coasts, split by Anvil Island. The wind blows in from the open east at 070°. Spray freezes to the boat here, and the crew knocks it off. Contracts send crews here from contract four, and it is also a practice trip of its own.

**Status:** passes the portable checks and compiles without Unity. Tin Minnow and the Blue Heron have been played here by the scripted two-window run. The Northbound and the contract trips have not been run in Unity here yet.

**To play:** in the main menu choose **Practice → More → Ice Strait**, then **Start**, **Start on the Blue Heron** or **Start on the Northbound**. The last one shows only when the scene was generated with her model. **Tutorial** on the same page teaches the mallet and the pusher alone at the pier, see [Tutorials](Tutorials.md). Guests type the host's join code or IPv4 address on the same page, then choose **Join a friend's practice**. The seed box sets the day's fish and squall. Nothing is saved.

## Contracts

- The captain can sign for pollock, herring, cod or halibut here from contract four. Every one of these contracts has `Freezing` weather: squalls as in Gull Inlet, and ice on the boat.
- `Region.Share` is 80. The nearest herring are about 380 m from the pier, the nearest cod 220 m and the nearest halibut about 1,000 m, and somebody has to clear ice. Worked out from the chart, not measured with players.
- There are no crab here. A company with two big boats can still bring the Northbound.
- Gull Inlet's quay is hidden here, because the pier fills the same place. Its red and green berth markers go with it.
- Working the coast out takes seconds, so it starts on another thread as soon as an Ice Strait contract is on the desk or its practice page is open. The first visit waits only for what is left.

![Chart of Ice Strait. Pink water takes the full wind and blue water is sheltered.](IceStrait/Chart.png)

Pink water takes the wind, blue water is sheltered. Pale circles are icebergs stuck on the bottom.

## The choice it gives a crew

| Way out to the east | Length | Wind |
| --- | --- | --- |
| North channel | Shorter | Open water nearly all the way, so the most spray |
| South channel | Longer | Mostly behind Anvil Island and Cold Cape |

Stillwater Cove, off the south channel, is nearly calm. A crew can clear ice there. It is also a refuge for the tsunami the design plans for this region, which is not built.

## The Northbound here

She fits both channels and the cove. In the portable check she steers every course out and home with her own rudder and keeps at least 17 m of water beside her hull, except at the pier. **Leave the pier straight ahead.** Turning beside it swings her stern to within 2 m.

Her pots, winch and live wells work as in her own practice. The strait has no crab ground, so a pot fills at the slow rate of poor bottom. The desk says so (`NoCrab`) beside the choice of boat and beside the Northbound while she is for sale, for every region whose `Fish` leaves out crab, and still lets the crew buy or take her.

## Fish

Existing species at their existing prices. Every ground is stocked fresh each day.

| Fish | Gear | Where |
| --- | --- | --- |
| Pollock | Rods | Ten schools. Six are near the land, most of them in sheltered water, and four are farther out in the wind |
| Herring | Nets | Seven grounds, all in the wind |
| Cod, halibut | Longline | Four and three grounds. Halibut lie in the trench, the East hole and the Far hole. No job names the Far hole, because it is too far for a longline in one day |

## Names and values

All in [IceStrait.cs](../Assets/Minnow/Core/IceStrait.cs). Distances are metres.

| Name | Meaning |
| --- | --- |
| `Id` | Region code, `q4.ice-strait.01` |
| `Width`, `Height` | Chart size, 2000 by 1500. Its edges are closed |
| `WindFrom` | Compass degrees the wind and swell come from, 70 |
| `Fetch` | Open water upwind that gives the full sea, 800 |
| `Chop` | Steady swell in the open, 0.45 of the worst squall's. It fades to nothing in shelter, through `Region.Breeze` |
| `P(e,n)`, `EN(p)` | Chart metres east and north of the south-west corner to a world point, and back |
| `Land` | Outlines of the south shore, north shore, Anvil Island, pier and shed |
| `Bergs` | Icebergs: `Point`, `Radius` at the water and `Tall`, the height above it |
| `Names`, `Routes` | The two channels and the way into the cove, as turning points |
| `Cove` | Middle of Stillwater Cove |
| `Banks`, `Herring`, `Bottom` | Rod, net and longline grounds, in the same form as Gull Inlet's |
| `RodFish` | Fish in a pollock school on a new day, 24. Those more than 900 m out have 32 |
| `Shallow` | Least depth away from the shores, 20 |
| `Clearance(p)` | Distance to the nearest coast, iceberg or chart edge. Negative inside one |
| `Depth(p)` | Depth. A trench runs along the north channel and widens in the east, to about 55 |
| `Leg(a,b,pad)` | Whether a hull `pad` wide each side can go straight from a to b |
| `Beam(a,b,depth)` | Whether a sounder at a sees a target that deep at b |
| `Exposure(p)` | 0 behind land, 1 with `Fetch` of open water upwind |
| `Open(seed)` | The day's schools for a trip seed |
| `Move(sea,boat,throttle,speed)` | Moves the schools one tick. A loud or fast boat scares those within 32 |

## Ice on the boat

White Shelf's weather, ice and strike rules ([Icing 2.2](Icing-2.2.md)), placed on each boat.

1. Spray freezes to the windward rail, the roof, the Blue Heron's net drum and the Northbound's pot stack. More comes aboard with speed, a head wind and a squall. None forms behind land or within 40 m of the pier.
2. The ice has real weight where it sits, so the boat leans to windward and rides lower.
3. Enough ice on one side puts that rail under. Water comes aboard more slowly than one pump clears it.
4. Take a rubber mallet to break it. Ice struck off a rail falls outside. Ice off a roof, the drum or the pot stack lands on deck.
5. Take a pusher to shove the deck ice under the rail. Loose ice slides to the low side by itself when she leans. It stops at whatever is in its way and comes off again when she rolls back. It never comes to rest where nobody can get behind it.

| Key | What it does |
| --- | --- |
| E at the tool rack | Take a mallet |
| R at the tool rack | Take a pusher |
| Hold LMB | Swing at the ice in view, or lower the pusher and walk |
| G | Put the tool away |

The rack is on Tin Minnow's cabin wall, beside the chute on the Blue Heron, and on the front of the Northbound's house, port of the door. A tool goes back by itself when hands are needed for anything else, such as a rescue.

Estimated lean with nobody clearing, steering north in the open. Sums from the weights, not measured in Unity.

| Boat | Time | Ice | Lean | In a squall |
| --- | ---: | ---: | ---: | --- |
| Tin Minnow | 5 min | 226 kg | 1.6° | 376 kg, 2.7° |
| Tin Minnow | 10 min | 451 kg | 3.3° | 752 kg, 5.9° |
| Tin Minnow | 20 min | 902 kg | 7.4° | |
| Blue Heron | 10 min | 2,300 kg | 2.2° | 3,900 kg, 3.8° |
| Northbound | 10 min | 3,200 kg | 3.1° | 5,300 kg, 5.2° |

On the Northbound ice forms only on the working deck, between her house and her forecastle. Her stern, house and foredeck stay clear.

### Where the code is

| File | Job |
| --- | --- |
| [BoatIce.cs](../Assets/Minnow/Core/IceStrait/BoatIce.cs) | Where ice forms on each boat, the rack, reach, and the network packet |
| [IceWatch.cs](../Assets/Minnow/Core/IceStrait/IceWatch.cs) | Host rules: weather, growth, orders, loads and flooding |
| [IceGuide.cs](../Assets/Minnow/Core/IceStrait/IceGuide.cs) | Aim and words on screen |
| [IceArt.cs](../Assets/Minnow/Core/IceStrait/IceArt.cs) | Astra's coast: cliffs, snow, shore ice, pier and harbor, with their textures. `DustRock`, `CoatRock`, `DustShale` and `CoatShale` are the two kinds of rock with light and thick frost; generate the scene again after a surface is added. `HarbourWorks` builds the quay, and `PierHead` the seaward 5 m of the pier. The gear on both (nets, boxes, pots, drums, tanks, boats, timber, derrick) is not in it: [IceBuilder.cs](../Assets/Minnow/Editor/IceBuilder.cs) stands detailed models there, made by [Tools/Quay](../Tools/Quay/README.md). [Tools/IceCoast](../Tools/IceCoast/README.md) checks and draws it |
| [IceCoast.cs](../Assets/Minnow/Core/IceStrait/IceCoast.cs) | Unseen shore walls that stop hulls, and the icebergs |
| [SeaTrial.Ice.cs](../Assets/Minnow/Runtime/SeaTrial.Ice.cs) | Starts the practice, sends orders and ice, keys and tiles |
| [SeaTrial.IceDrill.cs](../Assets/Minnow/Runtime/SeaTrial.IceDrill.cs) | The scripted host and guest. `iceDrill` is on in a window that plays the script |
| [IceCrust.cs](../Assets/Minnow/Core/IceStrait/IceCrust.cs) | The shape of the ice: a crust round the rails, roof and net drum, with icicles, and the broken pieces |
| [BoatIceView.cs](../Assets/Minnow/Runtime/BoatIceView.cs) | Draws ice, heaps, tools and the rack |
| [IceScenery.cs](../Assets/Minnow/Runtime/IceScenery.cs) | Draws the coast, icebergs and pier, with colliders for the hull |

### Ice values

| Name | Now | Meaning |
| --- | ---: | --- |
| `iceSky.AirC`, `SeaC` | −14, −0.5 | Air and sea temperature, °C |
| `iceSky.Wind` | 13, up to 22 in a squall | Wind, m/s |
| `iceSky.Rate` | 18 | How many times faster than the base formula ice grows. White Shelf uses 6 |
| `iceSky.Spray` | 0–1 | Shelter times weather: 0.6 in clear air, 1 in a squall |
| `IcePlan.Patches` | 8, 9 and 8 | Surfaces that collect ice: `SR`, `PR` rails, `RF`, `HS` roofs, `DR` net drum, `RK` pot stack |
| `IcePlan.Bite` | 4,000, 20,000 and 20,000 | Grams one good strike breaks on Tin Minnow, the Blue Heron and the Northbound |
| `IcePlan.Stern`, `Bow`, `Sill`, `Half`, `Eject` | per boat | Deck edges loose ice stops at, the sill's reach inboard, half width, and what keeps ice out of fittings. The Blue Heron's `Bow` is 1.5 m, short of the wheelhouse steps. At 3.2 m ice slid into the corners beside the wheelhouse, where nobody fits |
| `BoatIce.gap` | 0.2 | Metres kept between a piece and a fitting, so a pusher gets behind it |
| `BoatIce.Edges`, `s0`, `s1`, `f0`, `f1` | metres | The edges of a fitting with that gap: port, starboard, aft and forward. No edges for what hangs overhead or lies flat |
| `BoatIce.Clear`, `Way` | | Moves a piece out of a fitting by its nearest free side. A side is not free against a rail, the stern or the bow, or where another fitting stands. `half`: deck half width there. `least`, `toS`, `toF`: the shortest way out so far and where it leads |
| `s0`, `f0` in `IceField.Step` | metres | Where a piece slid to before a fitting moved it. If it was moved, it loses its speed in that direction |
| `BoatIce.Awash` | 900, 11,000 and 13,000 | Sideways pull that puts a rail under, kg times metres off the middle |
| `BoatIce.Rack`, `Grab` | per boat, 1.1 | Where to stand for a tool, and how close, metres |
| `IceHand.Has`, `Tool`, `Down`, `Since`, `Said` | | A person's tool, whether the blade is down, ticks since their last strike, and the answer to their last order |
| `IceState.Tick`, `Sea` | | Host clock and trip number the picture belongs to |
| `IceState.Freezing`, `Wash`, `Spray` | | Ice forming now, the side under water, and percent of full spray |
| `IceState.Attached`, `Cracked`, `Revision` | | Grams frozen and falling on each patch, and the strikes it has taken |
| `IceState.Loose`, `Hands` | | Heaps on deck and tools by crew slot |
| `IceState.Grams`, `Pull` | | All ice aboard, and its sideways pull in kg·m |
| `IceState.MostBytes`, `BoatByte`, `BoatShift` | 530, 8, 3 | Largest packet, the byte that names the boat, and the lowest of its two bits there |
| `IceState.BoatOf(raw)` | | The boat a packet was written on, or none if it is damaged |
| `ColumnTop` | 96, or 170 with ice | Top of the deck, net and longline readouts, below the two ice tiles. Screen units |
| `Freezing` | | Spray freezes on this trip: the practice, or a contract with that weather. Host only |
| `IceScenery.Prepare`, `drawing` | | Starts working the coast out on another thread, and that work until the coast is built |
| `IceScenery.Part` | | One mesh of it: `Surface`, `Points`, `Normals` and `Uv` |
| `ExpectIceCoast` | | Calls `Prepare` unless the coast is already built |
| `CrabGround.Here` | | True in Gull Inlet, the only region with crab grounds |
| `Watch.Ice`, `IceHands`, `IceChanged`, `IceWash`, `IceSpray` | | The host's live copies of the same things |
| `IcePracticeProtocol` | 686 | Network version of this practice |
| `other` in `IceGuide.Hint` | | What else a key does where someone stands with a tool. The tool's keys come first, and the screen shows two actions |
| `iceRequest`, `icePractice` | | The next connection is this practice, and the current one is |
| `iceSeen`, `iceView`, `iceCoast` | | Newest ice this screen has, and the two things that draw it |
| `nextIceWork` | | When a held button may act again, seconds |
| `IceCoast.Shelf` | 2.6 | Height of the shore ice, metres |
| `SeaTrial.icePier` | | Prefab with the pier's and quay's gear, made with the scene. A build stops when it or a texture is missing |
| `SeaTrial.iceSurfaces` | | The coast's materials, in the order of `IceArt.Surfaces`. Generate the scene again to make them |

## Checks

`dotnet run -c Release --project Tools/Checks -- only IceStrait`, and the same with `BoatIce`

They cover both channels and the cove being wide enough, depth matching the coast, the north channel being shorter and windier, the cove being calm, every school staying afloat and off land for a minute, rods ignoring net and bottom fish, and the region switch. They also cover the drawn coast staying on the charted one.

`BoatIce` checks run on all three boats: every patch can be reached and cleared from the deck, tools, growth and shelter, flooding against one pump, the network packet, and prompts that match what the host allows. `IceStraitSmoke` is the Play Mode test. It hosts each boat, breaks ice and checks that Gull Inlet comes back afterwards. `NetIceStrait` works Tin Minnow's net on the two nearest herring grounds, and `CareerWhole` takes the Blue Heron here on a contract.

`python Tools/IceTrip/pair.py` starts two windows of a development build, for each boat. `--boat Northbound` runs one boat only. A scripted guest takes a mallet, clears one rail, drops out and comes back. The script then compares the ice both windows see, and saves reports and pictures in `Build/IceTrip`. `--exe`, `--port` and `--output` name the built game, the port (17927 unless changed) and the folder for reports. It presses no keys, so the prompts and the pusher still need a person.

## Not built

- The tsunami, sea ice and seals.
- The rack never runs out of tools, and tools do not lie on deck.
