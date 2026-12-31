# 0.8 Danger · Unity agent handoff

> **0.9** · Follow [Full Loop](FullLoop.md) for current setup, save format and protocol 15. The earlier instructions below document the previous build.

> **0.8.1** · Follow the [current recovery setup and tests](Recovery.md) for protocol 14. This page describes the underlying 0.8 rules. Completed drills now return automatically.

The original `feature/0.8-danger` branch builds on [Payday 0.7.1](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/9d1f2b268cf44072c2745054b242ffcb53d17957). Keep the integration copy separate. Reference GDD Revision 3, pages 9, 10, 26 and 31–33. The [large-crew quota option](Payday-Economy.md#deferred-balance-decision--revisit-after-live-q1-trials) stays deferred.

## Start here

1. Back up source edits and the Payday saves in the Unity project's persistent data folder. Use [the Windows setup](../README.md#first-launch-on-windows). Use a fresh save slot for destructive tests. This version reads CFY2 and writes CFY3. Earlier builds cannot read upgraded saves.
2. Regenerate **Minnow → 1 Generate and open Sea Trial** for the new pump locker, leak effects, water gauge and network prefab. Use protocol **13** everywhere. No new packages or manual wiring.
3. Run Edit Mode and Play Mode tests, including `SquallAndFloodDrills` and `PaydayWaitsAtPier`. Build one Windows player with **Minnow → 2** and distribute that same build.
4. Choose **Host practice**. F4 starts a 25-second warning. F5 skips to a double leak in calm water. F8 resets the drill. Use F6 to go overboard. F7 respawns a practice player. Reset a completed drill with F8. These shortcuts cannot inject damage into a company.
5. For a persistent test, choose **Host company**, connect a guest, choose officers and depart. The [Payday trip](Payday.md#run-the-trial) now includes one seeded squall if you stay out long enough. The 35-second return from the water always works, also in practice.

## What the crew can do

| Cue | Response |
| --- | --- |
| Squall horn and countdown | Face the indicated bearing within 45 degrees or slow to 5 knots or less. Hold Q on deck or shelter inside the wheelhouse. A fast, poorly aligned strike opens two seams. Otherwise the hull holds. |
| Flash of foam, impact and sliding load | Unbraced deck crew can fall or stagger. A fast loose tote can knock a sailor down. Help with E. Avoid the stern opening. |
| Hiss, spray and rising bilge | Stand within 0.88 m of the central stern hatch. With free hands tap E to open it and P to run the pump. T takes one patch from the locker. |
| Port or starboard seam | Walk to the visible leak by the forward casting rail on that side. Left click hangs the plate, then [tighten its four bolts](Repairs.md). Get another patch for a second hole. Leave the pump running to remove residual weight. |
| Swimmer callout, bearing and distance | Turn back. At the stern rack use E, throw with left click, have the swimmer catch with E and hold left click at the rack to haul. The click that throws the ring never hauls it: let go once after it lands (`thrower` in `Core/Watch.cs`). A ring that comes down on a pier, shore or island (`fell`) is drawn toward the boat to the first open water. One that comes down in open water stays there, and one just in over an edge slips into the water beside it. A swimmer can also climb the orange stern ladder with E. The count to the automatic return pauses only during an attached, active haul. |
| 35 seconds in the water | The game puts the swimmer back on deck, also when alone or when the boat has sailed off. The top of the screen counts down to it. With the coat it takes 30 seconds, with the survival suit 25. Nobody dies. |
| Alone aboard | At the wheel press P to hold the current course, then E to step away. The rudder needs forward motion. Steering manually, tying up or a crewmate joining cancels heading hold. One player can dock and sell alone. |
| Tug receipt | A sinking loses every unsold fish. A normal late tow still pays half for latched boxes only. Both spend one day. Everyone stays eligible for that day's wages. |

## No player death

A player can no longer die, and the crew cannot be lost. A trip ends early only when the boat sinks.

| Name | Where | Meaning |
| --- | --- | --- |
| `Danger.Exposure` = 1750 | `Core/Danger.cs` | Ticks in the water before the return, 35 seconds at 50 a second. |
| `ExposureLimit(i)` | `Core/ShipWork.cs` | The same for crew slot `i`, 250 ticks less with the coat and 500 with the survival suit. `ExposureFor` in `SeaTrial.Payday.cs` is the copy for the screen. |
| `Sailor.Exposed` | `Core/Motor.cs` | Ticks this player has been in the water. Back to 0 on deck. |
| `StepOverboard(pull)` | `Core/Danger.cs` | Counts and does the return, every tick on every trip. `pull` is true while someone hauls the ring line. |
| `Loss.Wipe`, `ReturnKind.Wipe` | `Core/Danger.cs`, `Core/Recovery.cs` | The old lost-crew ending. Nothing causes it now. Older saves can still hold a receipt with it. |
| `Mode.Ghost`, `Signal`, `SignalTicks` | `Core/Motor.cs`, `Core/Danger.cs` | The old ghost and its knocks. Nothing sets the mode now. The code for it is still there and unused. |

## Where the squall goes

One squall crosses the region each day, unless the day's seed gives none. It used to run along Gull Inlet's path everywhere. Bell Bank's fishing grounds lie up to 1.4 km from that path, so only the one by the quay ever got a squall. Now a region can have paths of its own. Bell Bank has one. It follows the herring grounds from the quay out to the north-east.

The grounds of Needle Sound, Ice Strait, White Shelf and The Sounding do not lie on one line. These regions have two paths, and Ice Strait has three. The day's seed picks one, each about as often as the next. So every ground gets storms, on fewer days than the grounds near the pier used to. Gull Inlet and Noio Bay keep the one path off the pier.

| Region | Paths: point (X, Z) in metres, slant | What lies on it |
| --- | --- | --- |
| Gull Inlet, Noio Bay | (0, 0), 0 | The water off the pier |
| Bell Bank | (650, 364), 0.4 | All net grounds |
| Needle Sound | (675, -66), -0.15 | Pier hole, South wall |
| | (675, 274), -0.1 | Needle foot, Island trench, Outer needles |
| Ice Strait | (675, -106), -0.1 | Pier shelf, Anvil foot and the south shore |
| | (675, 404), 0.1 | West water, Berg alley, Strait trench, Anvil race, East hole, East mouth |
| | (675, 674), -0.65 | North wall, Strait trench, Anvil race, Cape race |
| White Shelf | (675, 94), 0.15 | The quay and Spit shelf |
| | (675, 704), -0.3 | Priest bank, Outer shelf |
| The Sounding | (675, 124), 0.15 | The town's shore, Outer mouth, Middle water, Bay slope, South run |
| | (675, 414), 0.15 | Flats edge, Mud line, the three salmon runs |

| Name | Where | Meaning |
| --- | --- | --- |
| `Region.Squalls` | `Core/Region.cs` | The region's paths, one or more. The table above lists them. |
| `SquallPath.Point` | `Core/Region.cs` | World point, metres, that the path goes through. The squall is there 10.4 to 12.4 minutes after casting off. |
| `SquallPath.Slant` | `Core/Region.cs` | Metres the path runs north for every metre east. |
| `paths`, `path` in `StormFront` | `Core/StormFront.cs` | The region's paths, and today's. `pick` chooses it, so host and guests agree without a message. |
| `pick` in `StormFront` | `Core/StormFront.cs` | The seed's hash `h`, mixed once more. A company's days have seeds 7919 apart. By `h` alone Ice Strait's next storm took the same path 58% of the time. Now it is 33%, as with a die. |
| `StormFront.Center` | `Core/StormFront.cs` | Middle of the squall now, world metres. The day's seed puts it 55 m south to 75 m north of the path. |
| `StormFront.Speed`, `Climb` | `Core/StormFront.cs` | Its speed east and north, metres a second. `Climb` is `Speed` times the path's `Slant`. |
| `StormFront.Crest(f, ahead)` | `Core/StormFront.cs` | Metres along X from the boat `f` to the drawn big wave, 1000 when none is coming. It comes from the time left on the boat's course, `t`, and not from the storm's front edge, because a boat can meet the storm's side first. The wave rolls at the storm's speed, and gains at least that much on a boat that runs before it. `way` is its direction along X, 1 or -1. `ahead` is the seconds until the moment of `f` and the storm is on screen. |
| `shownHull` | `Runtime/SeaTrial.cs` | The boat in the update that the picture is moving towards. The storm's `Until` belongs to that same update, so the wave is worked out from the two together. |
| `Charted`, `wasCharted` | `Runtime/SeaTrial.Danger.cs` | Whether the report of this very trip has come, so that its region is known, now and at the guest's last update. The trip's number, `Generation`, has to match. A guest who rejoins can get the boat's place before the company's report. Until the report the storm is not drawn and the sea follows the host's rough state, and then it settles at once. |
| `Danger.Until` | `Core/Danger.cs` | Ticks, 50 a second, until its middle passes the path's `Point`. Below 0 afterwards. |
| `boat` in `Danger.Practice` | `Core/Danger.cs` | Where the boat is, world metres. The practice squall starts 440 m east of it, so **Moving storm** in the test tools works far from the pier too. It always takes the same path of a region: the first in the table at Needle Sound, White Shelf and The Sounding, the last at Ice Strait. For another path, give the watch the seed of such a day. |
| `cell` in `Danger.Practice` | `Core/Danger.cs` | The practice squall as it passes its path's `Point`. Its place and speed give the time it needs to start 440 m from the boat. |

How often a boat that lies on a Bell Bank ground from minute 3 to 18 meets it, from 400 days of each weather. Rain counts from strength 0.3.

| Ground | Before, rough day: rain, wave | Now, rough day: rain, wave | Now, unsettled day: rain, wave |
| --- | --- | --- | --- |
| Quay reach | 92%, 50% | 100%, 99% | 77%, 77% |
| Middle sound | 0%, 0% | 100%, 94% | 77%, 73% |
| Pair approach | 0%, 0% | 100%, 98% | 77%, 77% |
| West lip | 0%, 0% | 100%, 100% | 77%, 77% |
| Outer rib | 0%, 0% | 100%, 64% | 77%, 49% |
| Inside bells, rods only | 0%, 0% | 82%, 37% | 62%, 29% |

The same count for the four regions with several paths. White Shelf has only rough days. The rows for **Pier head** were counted when it lay about 100 m from the berth. It is at 190 m now, and they have not been counted again. Ice Strait has only freezing ones, which bring a squall as often as unsettled days do.

| Region | Ground | Before, rough day: rain, wave | Now, rough day: rain, wave | Before, unsettled or freezing day | Now, unsettled or freezing day |
| --- | --- | --- | --- | --- | --- |
| Needle Sound | Pier hole | 100%, 100% | 51%, 51% | 80%, 80% | 44%, 44% |
| Needle Sound | Needle foot | 0%, 0% | 49%, 49% | 0%, 0% | 37%, 37% |
| Needle Sound | South wall | 100%, 73% | 51%, 51% | 80%, 56% | 44%, 44% |
| Needle Sound | Island trench | 0%, 0% | 49%, 49% | 0%, 0% | 37%, 36% |
| Needle Sound | Outer needles | 16%, 0% | 49%, 48% | 13%, 0% | 37%, 36% |
| Needle Sound | Pier head, rods only | 100%, 100% | 51%, 50% | 80%, 80% | 44%, 42% |
| Needle Sound | First needle, rods only | 100%, 83% | 51%, 44% | 80%, 68% | 44%, 39% |
| Needle Sound | West bay, rods only | 0%, 0% | 49%, 49% | 0%, 0% | 37%, 37% |
| Needle Sound | South wall, rods only | 56%, 10% | 43%, 22% | 40%, 7% | 32%, 15% |
| Needle Sound | Island lee, rods only | 100%, 67% | 40%, 10% | 80%, 56% | 34%, 10% |
| Needle Sound | North race, rods only | 0%, 0% | 25%, 4% | 0%, 0% | 16%, 3% |
| Ice Strait | Pier shelf | – | – | 80%, 80% | 28%, 19% |
| Ice Strait | Anvil foot | – | – | 79%, 52% | 28%, 28% |
| Ice Strait | North wall | – | – | 0%, 0% | 27%, 27% |
| Ice Strait | Strait trench | – | – | 0%, 0% | 52%, 45% |
| Ice Strait | East hole | – | – | 0%, 0% | 24%, 13% |
| Ice Strait | West water | – | – | 0%, 0% | 22%, 12% |
| Ice Strait | Berg alley | – | – | 0%, 0% | 24%, 20% |
| Ice Strait | Anvil race | – | – | 0%, 0% | 52%, 46% |
| Ice Strait | Cape race | – | – | 64%, 35% | 27%, 27% |
| Ice Strait | East mouth | – | – | 0%, 0% | 23%, 14% |
| Ice Strait | Pier head, rods only | – | – | 80%, 80% | 28%, 28% |
| Ice Strait | Anvil lee, rods only | – | – | 80%, 80% | 26%, 15% |
| Ice Strait | South channel, rods only | – | – | 51%, 20% | 28%, 28% |
| Ice Strait | Stillwater, rods only | – | – | 2%, 0% | 24%, 12% |
| Ice Strait | Cape lee, rods only | – | – | 80%, 69% | 26%, 15% |
| Ice Strait | West bay, rods only | – | – | 0%, 0% | 24%, 16% |
| White Shelf | Spit shelf | 100%, 67% | 51%, 51% | – | – |
| White Shelf | Priest bank | 0%, 0% | 49%, 49% | – | – |
| White Shelf | Outer shelf | 0%, 0% | 49%, 49% | – | – |
| White Shelf | Pier head, rods only | 100%, 100% | 51%, 51% | – | – |
| White Shelf | Spit lee, rods only | 46%, 6% | 51%, 37% | – | – |
| White Shelf | Priest bank, rods only | 0%, 0% | 49%, 39% | – | – |
| White Shelf | Outer shelf, rods only | 0%, 0% | 49%, 48% | – | – |
| The Sounding | Breakwater drop | 36%, 0% | 51%, 50% | 30%, 2% | 44%, 43% |
| The Sounding | Town wall | 93%, 51% | 51%, 33% | 74%, 42% | 43%, 26% |
| The Sounding | South ledge | 32%, 0% | 51%, 42% | 28%, 2% | 44%, 32% |
| The Sounding | Flats edge | 0%, 0% | 49%, 48% | 0%, 0% | 37%, 35% |
| The Sounding | Bay slope | 0%, 0% | 54%, 35% | 0%, 0% | 46%, 32% |
| The Sounding | Outer mouth | 78%, 34% | 51%, 51% | 64%, 29% | 44%, 44% |
| The Sounding | Middle water | 0%, 0% | 56%, 30% | 0%, 0% | 46%, 28% |
| The Sounding | Mud line | 0%, 0% | 49%, 46% | 0%, 0% | 37%, 36% |
| The Sounding | South run | 0%, 0% | 51%, 51% | 0%, 0% | 44%, 44% |
| The Sounding | Flats run | 0%, 0% | 49%, 43% | 0%, 0% | 37%, 33% |
| The Sounding | Middle run | 0%, 0% | 49%, 49% | 0%, 0% | 37%, 37% |
| The Sounding | Outer run | 0%, 0% | 49%, 49% | 0%, 0% | 37%, 36% |
| The Sounding | Harbor mouth, rods only | 100%, 67% | 51%, 46% | 80%, 56% | 44%, 37% |
| The Sounding | Town shore, rods only | 100%, 96% | 36%, 13% | 80%, 78% | 27%, 8% |
| The Sounding | Flats edge, rods only | 0%, 0% | 52%, 30% | 0%, 0% | 40%, 23% |
| The Sounding | Mid bay, rods only | 0%, 0% | 58%, 22% | 0%, 0% | 49%, 22% |
| The Sounding | South shore, rods only | 89%, 54% | 30%, 5% | 71%, 45% | 22%, 4% |

`dotnet run -c Release --project Tools/Checks -- only BellBankSqualls` checks the net grounds, the warning time and the practice squall. `-- only FarSqualls` checks every ground of the four regions above, that their paths come equally often and do not run on for days, and that the other three keep their path. The new paths have not been seen in Unity yet. Both the look over Bell Bank and the sea under the cloud were seen in Unity on 28 December 2026.

### The sea under the cloud

The drawn cloud covers the sky up to about 450 m to either side of the squall's middle. The waves used to answer only within about 250 m, so a crew could lie under a black sky on a flat sea. Middle sound at Bell Bank had over a minute of that on 41% of rough days, and Inside bells on 76%. Now the sea and the wind rise under all of the cloud, in every region. Towards its edge, from 0.7 of the way out, both ease off as the drawn cloud thins. A few thin wisps are drawn beyond the edge, over a calm sea. The rain, the big wave, the warning and the light on deck are as before.

| Name | Where | Meaning |
| --- | --- | --- |
| `Gust` = 0.5 | `Core/StormFront.cs` | Sea and wind under the cloud but outside the rain, as a share of the squall's own. It gives the middle sea state: a long swell of 0.34 against 0.10 when calm and 1.0 in the rain. |
| `Under(p)` | `Core/StormFront.cs` | That sea and wind at world point `p`, 0 to `Gust`. Its 0.54 and 0.325 are the cloud's shape in `SquallBank.shader` (`cover`). Change both together. |
| `Sea(p)` | `Core/StormFront.cs` | Swell to draw and float on, 0 to 1: the highest of the squall's own, `Under` and the region's steady wind. |
| `Wind(p)` | `Core/StormFront.cs` | Wind that raises short waves and whitecaps, 0 to 1. Until now this was the rain alone. |

The boat floats on the same water that is drawn, so she moves with it. `only SeaUnderCloud` checks it.

### Rain in the distance

`SquallBank.shader` draws the rain under the cloud with eight samples along each line of sight. It used to hang in straight, upright bars like a comb, with a hard edge at the side. Two things caused that:

- The rain's shafts were 4 m wide north to south and 33 m east to west. Eight samples, tens of metres to over a hundred apart, turned the narrow ones into bars.
- The samples were spread through a box round the storm. Where the line of sight passed a corner of the box, all samples jumped to another pattern.

Now the shafts are wider and the same both ways, the samples are spread through an oval column, and the rain leans across the storm's way too. As much rain covers the sky as before, with the same number of samples. The rain that falls on deck is drawn elsewhere (`Rain` in `SeaTrial.DangerView.cs`) and has not changed.

| Name | Meaning |
| --- | --- |
| `Column(eye, d, k)` | Where a line of sight enters and leaves an upright oval column round the storm, metres from the eye. `eye` is the eye from the storm's middle, `d` the direction, `k` one over the column's half widths, X and Z. |
| `rain` | The part of the line in the rain's column. `k` = (0.64, 0.31) over the rain's radii, so the column reaches 345 m east to west and 606 m north to south for the practice storm. The rain has faded out before it. |
| `stop` | Distance to the first solid thing, metres. |
| `e`, `v` | Eye and direction, scaled so that the column is a circle of radius 1. |
| `a`, `b`, `q` | The terms of the equation for where the line meets that circle. `q` below 0 means a miss. |
| `rain.y` | Where the line leaves the rain's column, metres. Steep lines end about 1,000 m up instead, or no sample would lie in the rain straight overhead. |
| `up` | Height of that point above the eye, kilometres. |
| `st` | Where the rain at a point left the cloud. Per metre of height it lies 0.084 times the storm's speed (0.37 m) along its way, and 0.2 m across it. |
| `streak` | The shafts, 0 to 1. The 0.07 makes them about 14 m wide, and the 0.007 about 140 m tall. |

### The cloud's edge, and the sun behind it

The cloud gets twenty samples along each line of sight. Three things in it looked wrong in version 38, and none of them needs more samples:

- **Upright stripes at the side edge.** These samples were still spread through a box. They now use an oval column too, so they lie closer together towards the edge.
- **A fine pattern of dots.** Every pixel shifted its samples by up to 0.3 of a step, in a fixed pattern (`jitter`). The shift is gone. It hid no stripes that the column has not removed.
- **The sun as a sharp white disc.** One to three hundredths of the light came through the thickest cloud, and the sun is bright enough for that to show white. Where less than about 5.7% of the light came through, none does now. The sun can still show through a real gap or a thin edge.

| Name | Where | Meaning |
| --- | --- | --- |
| `oval` | `SquallBank.shader` | The part of a line of sight in the cloud's column. Its `k` = (0.49, 0.295) over the rain's radii. The cloud has thinned out before it. |
| `cloud` | `SquallBank.shader` | The part of the line the samples divide: in `oval`, between 14 and 190 m up, and nearer than `stop`. The box that sets the height is wider than the oval, so no flat side is left. |
| `closed` | `SquallBank.shader` | How much of what lies behind is hidden, 0 to 1: 1.06 times what the samples of cloud and rain add up to. It must be exactly 1 where the cloud is closed. Version 40 first worked it out as a number times one over itself, which comes out a hair below 1 on a quarter of the pixels. The sun showed there as white dots, most likely because the picture's 16 bits round such an alpha down to 2047/2048. |
| `_Storm.z` | `SquallBank.cs` | Fade with distance: 1 up to 1,120 m from the boat, 0 at 1,680 m. The storm's strength, 0.85 to 1, used to be in it, which left even the thickest cloud up to 15% clear. |

## Somebody who is stuck

Whoever can't free themselves is put on the nearest clear deck by the host: at sea, on practice and company trips. In port they go to their place on the quay.
Nobody presses a key for it, and guests see it as any other move. What they hold stays in their hands, a crewmate they carry comes along, and whoever braces on deck keeps bracing. F7 is as it was: practice only.
It is the last way out. Each line that it writes to the game's log names a place that needs mending.

It does not help somebody who can walk about in a closed corner. No such place is known.

| Name | Where | What it is |
| --- | --- | --- |
| `longFall` | `Core/Watch.Stuck.cs` | 250 ticks, 5 seconds, in `Mode.Air` without a break. The highest throw from the roof of the Northbound takes less than 4. In port: falling, that is a `Velocity.Y` other than 0 |
| `longStuck` | `Core/Watch.Stuck.cs` | 150 ticks, 3 seconds, on their feet and `Wedged` |
| `stuck[i]` | `Core/Watch.Stuck.cs` | Ticks that crew place `i` has been like that. One free tick makes it 0, and so does a new player in that place (`Join`, `ReleaseSeat`) or a new trip (`Reset`). Only the host has it, and it is not sent or saved |
| `stuckAir[i]` | `Core/Watch.Stuck.cs` | Whether those ticks were in the air. When that changes, `stuck` starts at 0 again |
| `Motor.Wedged(p, cargo, rig)` | `Core/Motor.cs` | True without room to go `Nudge` to any of the four sides, even crouched. `p` is the feet, deck metres, `cargo` the side of the ballast and `rig` the kit on the rail |
| `Quayside.Wedged(p, hull, show)` | `Core/Quayside.cs` | The same in port, also up a step. `p` is the feet, world metres, `hull` the moored boat, and `show` whether the Blue Heron is on display |
| `Nudge` | `Core/Motor.cs` | .02 metre. A crouched step in one tick is .039, and rounding at a wall is far less |
| `Motor.FindFooting(ref p, cargo, rig)` | `Core/Motor.cs` | Finds the nearest place to stand and walk off, up to 4.2 metres from `p`, 1.2 on Tin Minnow. If there is none they go to `Deck.Spawn` |
| `Watch.Unstick(i, f)` | `Core/Watch.Stuck.cs` | At sea, for crew place `i`, right after `Motor.Step`. `f` is the hull now. True when it put them somewhere else. The gnome or crate in their hands is moved along at once, because a wave or a sliding tote may knock it out of them later in the same tick |
| `Watch.UnstickAshore(i, hull, show)` | `Core/Watch.Stuck.cs` | In port, right after `Quayside.Step` |
| `Watch.Log` | `Core/Watch.Stuck.cs` | Gets the line. `SeaTrial` sets it to `Debug.Log`. The line starts with `[Stuck]` and has the boat, whether in the air, on deck or in port, and from where to where in deck metres. No names |

`CrewStuck` puts somebody in solid places on every boat, with empty hands, a tote and a crewmate. `CrewNotStuck` runs throws from the roof, swimming, the rubber duck, and walking and jumping
about on every boat and in port, with one guest whose moves hardly come through, and fails if anybody is moved.

## Rules and implementation choices

The Tin Minnow has **one bilge**. Two independent side loads contribute to a single gauge. Each seam admits 2 points per second. Pumping removes up to 3 per second, favoring the heavier side. Water stays after sealing. At 50 the boat slows, at 80 the horn sounds, and 100 or more for 10 consecutive seconds sinks it. Dropping below 100 resets the grace timer. F3 shows side levels, valve, open seams and living count.

The following are tunable prototype choices. A warning begins 10–12 minutes into the day. The crest follows 25 seconds later, then 45 seconds of storm and 10 seconds of easing. The seed determines the east or west bearing. The strike is scripted, with a physical impulse, independent of HDRP's decorative wave phase. The hull gains 10 kg per point at stern-side load positions. Thrust drops to 55% at the slowdown threshold. The patch locker provides repeatable supplies. Heading hold provides rudder feedback only. There is no collision avoidance.

- `Core/Danger.cs` runs on the host after the existing watch, ring and gear updates. Work and brace use the existing input window. Pump, patch pickup and heading requests check sender, simulation epoch, actor revision, mode and position as applicable.
- `Runtime/SeaTrial.Danger*.cs` handles drills, presentation and audio. `Vessel.cs` applies changing mass, center of mass and inertia. `CrewPeer.cs` carries compact state inside the normal unreliable snapshots. The raw portable snapshot measured 1,192 bytes before NGO and transport overhead. Check this in the profiler.
- `Payday.Tick` settles disasters before ordinary expiry on a shared tick. When time runs out, its `last` argument (`SeaTrial.StowLast`) first books what the crew finished in that same tick, so a box or basket that is shut in time is paid at the late price. A disaster on that tick books nothing. Receipts retain the lost batches for audit with zero proceeds. The previous sales, fixed target and wallets remain intact. The last day still checks banked credit after signing payroll. A failed write freezes the intent for retry.
- A disconnected guest releases tools. Rejoining the same live trip restores where they were and how long they have been in the water. A host interruption replays an unfinished day from the existing pier checkpoint.

## Verification and remaining work

Run `dotnet run -c Release --project Tools/Checks`. All 60 portable scenarios passed, including grace recovery, two concurrent repairs, a moving tote, rescue at the last exposure tick, ghost permissions, and wipe settlement. Four additional day-three contracts covered both loss causes for two and six crew, forced write errors and unsigned and signed reloads. The 0.7.1 economic CSV was reproduced exactly using the existing no-hazard runner. It cannot estimate success with storms.

A separate synthetic test started with the swimmer attached, one second of exposure remaining, two leaks, a running pump and a guest at the rack. The input and observation scheduler used 50 ms per direction with independent 2% packet loss. All 20 hauls per crew size succeeded. Two-player trials dropped 110 of 5,503 transmissions, six-player trials 89 of 5,500. Latest observed recovery was 3.73 s. It uses a stationary hull, flat water and prepared positions, excluding throw accuracy, moving-vessel approach and Unity networking.

The core and loft sources compiled against .NET Standard 2.1. All 65 scripts parsed under C# 9. Local checks using stand-ins exercised the port and danger adapters, including blocked-position ghost reconnect, refusal to sell and revival. A save from the actual previous writer retained day-one wages and tow proceeds through a day-two flood and upgrade.

**Unity compilation, Play Mode, Windows, HDRP and live NGO are pending.** Prioritize the following before 0.9.

- Compare a fast broadside and a slow or bow-on response. Check sudden water preset changes, physical stability, spray timing and whether players understand what caused the breach. Watch the hatch and seams with a full hold. Verify that both remain reachable.
- On a real moving vessel, run the full pickup, overboard, throw, catch and reboard cycle 20 times at two and six players with the [lag proxy](Testing.md#100-ms-and-2-link). Check the last second of exposure, a stopped haul, guest disconnect and timeouts. Measure packet sizes and correction spikes.
- Have a player who is alone leave the helm, repair, return, tie and sell. Confirm everyone receives the correct ledger and can work again.
- Check the 10-second window, both loss receipts and an ordinary late tow. Reload before and after pay. Repeat the final day with the target already met. Confirm a single disposition in each case.
- Capture version, commit, crew size, timestamps, logs, F3 levels, mass, heel, heading, cause of loss and screenshots. See [Storm recovery](Recovery.md) for the sinking and tug sequences added in 0.8.1.
