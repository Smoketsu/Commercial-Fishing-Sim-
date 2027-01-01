# Sea junk

On the way out, old crates, barrels, suitcases and bathtubs float by. The crew hooks them, hauls them in and pries them open. Status: the rules are checked without Unity on all three boats. Played in Unity by two scripted players on version 22. The latest fixes have not run there yet.

## How to play

1. Once the boat has sailed for about 30 seconds, something drifts ahead with a big red flag on it. **Look straight at it** and the whole crew gets a marker.
2. The captain swings past, within about 12 m.
3. Look a little above it and press **E** to throw the hook. A miss costs nothing: throw again.
4. At the rail, press **E** to pull. When it dives, only the flag stays above boiling white water and the rope goes tight: **wait**. The third pull during a dive lets it off the hook. More hands pull faster.
5. Above 8 knots the rope runs out, and at 30 m the piece is lost.
6. It lands on open deck, clear of everybody's feet and of the fish crate. Press **E** a few times to pry it open.

Beside a rod, both keys show: **E** for the junk and **R** for the rod.

What may be inside: a giant rubber duck, a garden gnome, a disco ball, a plastic flamingo or a trophy. Those stay on the wheelhouse roof, every day, for this company. The duck can be [ridden behind the boat](Water-Skiing.md#the-rubber-duck), and the flamingo can be [trailed as a lure](Trail-A-Lure.md). Or a seal, a boxing glove on a spring, or a smaller box.

### The garden gnome

Once it is on the roof, look up at it from the open deck and press **E** to take it. **Left click** throws it where you look, **G** puts it down. It lies across your arms and looks up at you.

- It knocks a crewmate flat, unless they brace, sit at the wheel, or the host has turned pranks off. Then it is only a bump on the head.
- See it coming? Face it and press **E** to catch it, then throw it back.
- Overboard, or forgotten on deck for 50 seconds, it stands on the roof again. Nobody knows how.
- It never moves while you look at it. But whenever you look back, it is looking at you.

### The disco ball

Look up at it from the open deck and press **E**: music, and spots of coloured light all over the boat. Everybody aboard hears and sees the same. **E** again stops it.

- Everybody with empty hands moves to the music by themselves.
- **Left click on the beat** adds a move, and the ball flares up. Keep the beat and the moves get bolder: two claps, two points to the sky, two twirls and a backflip, then from the start.
- Click out of time and you trip.
- It works anywhere on deck, unless another job wants the click.
- Beside a job that also uses **E**, look right at the ball or the gnome and **E** is for that.
- Two mates who hit the same beat light up the whole deck.
- With **Fewer flashes** in the settings the spots of light stand still, and moves do not make them flare up.
- The music goes quiet under an alarm or a radio call.
- If your connection breaks off for a moment, the party stops on your screen and comes back after two steady seconds, so that it never blinks.

The Northbound has a second party of her own: [a button on the bridge](Rave.md) that should not be pressed.

### The trophy

Whoever has the day's heaviest catch **wears it on their head**, hat and all, until somebody beats that. Everybody hears who took it and with how many kilos.

- Fish count from the rods, grabbed from the water ski, or off a trailed lure. With the flamingo it may be a shark, and then it takes a bigger shark.
- It is only for show. The weight changes nothing about the pay.
- Next day it is back on the roof.

### Good to know

- Nothing in it is worth money or takes up cargo space.
- No junk comes to a boat that is slow or lying still, or during a tutorial. The next piece comes after about 70 seconds of sailing.
- To see one at once: **Sea junk ahead** in the [test menu](Test-Menu.md). **All the finds on the roof** puts the duck, gnome, disco ball, flamingo and trophy there.

## How it works

The host decides everything and sends the piece at each change, once a second, and ten times a second while it is on the rope. Guests send only what they want to do. What is inside stays with the host until it is open. The finds of a company are saved on the host's computer, not in the company save, so a new host starts with an empty roof.

| File | What it does |
| --- | --- |
| [SeaJunk.cs](../Assets/Minnow/Core/SeaJunk.cs) | Rules: drifting, spotting, the hook, the rope and the contents |
| [Gnome.cs](../Assets/Minnow/Core/Gnome.cs) | Rules of the gnome. It flies and slides as the fish crate does: its body is a `Tote` |
| [Party.cs](../Assets/Minnow/Core/Party.cs) | Rules of the disco ball: the switch, the beat and the moves. A player's own computer judges the beat, since only it knows when they heard it, and the host passes the move on |
| [SeaTrial.Party.cs](../Assets/Minnow/Runtime/SeaTrial.Party.cs) | Music, the click and everybody's dancing |
| [PartyView.cs](../Assets/Minnow/Runtime/PartyView.cs) | The spots of light: one lamp that shines through a picture of coloured dots |
| [Cup.cs](../Assets/Minnow/Core/Cup.cs) | Rules of the trophy: what a catch weighs, and who wears it |
| [SeaTrial.Junk.cs](../Assets/Minnow/Runtime/SeaTrial.Junk.cs) | Key, messages, words, sounds and the player's own hands |
| [JunkView.cs](../Assets/Minnow/Runtime/JunkView.cs) | Draws the piece, hook, rope, contents and roof. A detailed model takes the place of the simple shapes when `ShipView.GearNames` and the scene have it: `Junk` with the name of the kind or the find, such as `JunkGnome`. The hook is `GrapnelHook` and the seal is `HarbourSeal`. A container has a child `Lid` |

### Rules, in `SeaJunk`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Least` | 2.5 | Boat speed that brings junk, m/s |
| `First`, `Rest` | 1500, 3500 | Ticks of 1/50 second under way before the first piece, and between two |
| `Ahead`, `Aside` | 110, 28 | Metres in front of the boat that it appears, and at most to either side |
| `Sight` | 100 | Metres from which it can be spotted |
| `Throw`, `Catch` | 20, 1.7 | Metres at which the hook is offered, and from the junk that still hook it |
| `Gone` | 60 | Metres behind the boat at which it is left behind |
| `Reach`, `Beside` | 3.2, 1.8 | Metres from the rope at the rail to pull, and from the piece to pry |
| `Room`, `Dip` | 1.1, 1.4 | Metres it keeps from everybody's feet and from the fish crate when it lands (0.4 more on the side where the lid opens), and that a dive takes it under |
| `JunkView.Lids` | 235, 255, 200, 225 | Degrees the lid of the crate, barrel, suitcase and bathtub opens, so that its far end rests on the deck |
| `Pull`, `Slip` | 0.9, 2.2 | Metres won by a pull, and lost by one during a dive |
| `Fast`, `Longest` | 4, 30 | Boat speed above which the rope runs out, m/s, and metres of rope |
| `Breath`, `Grace` | 9, 20 | Ticks between two pulls of one person, and of a dive that still forgive a pull |
| `Lid` | 6 | Blows that open it |
| `Show`, `Dry` | 1500, 6000 | Ticks the contents stay out, and that a shut piece waits on deck |
| `Keepers` | 5 | Prizes that stay on the roof |
| `Watch.Dive` | 50 | Ticks a dive lasts |

### The piece, in `Junk`

| Variable | Meaning |
| --- | --- |
| `Phase`, `Left` | Adrift, Thrown, Hooked, Aboard or Opened, and the ticks left of it. While hooked, of this calm spell or dive |
| `Kind`, `Small` | Crate, barrel, suitcase or bathtub, and 1 when it came out of another one |
| `Prize` | What came out. Default until it is open |
| `Number` | Rises with every piece |
| `User`, `Spotter` | Who threw the hook or opened it, and who saw it first |
| `Point` | World metres while adrift, then deck metres |
| `Hook`, `Speed` | The flying hook, deck metres, and its speed over the ground, m/s |
| `Rail`, `Rope` | Where the rope crosses the rail, deck metres, and metres of rope from there |
| `Diving`, `Slips` | 1 during a dive, and pulls made during one |
| `Hits`, `Pullers` | Blows on the lid, and the crew places that just pulled, one bit each |
| `Kept` | What stands on the roof, one bit for each `JunkPrize` |

### The gnome, in `Gnome` and `GnomeToss`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Out` | | 1 when it is off the roof |
| `Body` | | Where it is, who holds it and how it moves, see [Tote.cs](../Assets/Minnow/Core/Tote.cs) |
| `Safe`, `Clear` | , 30 | Who it cannot hit just after it left them, and for how many ticks |
| `Struck`, `Hits` | | Who it hit last, and a number that rises with every hit |
| `Idle`, `Swim`, `Alone` | , 100, 2500 | Ticks it has been lying about, and after how many in the water and on deck it goes home |
| `Roof` | 1 | Its place on the roof, and its bit in `Kept` |
| `High`, `Near`, `Coming` | 6.5, 1.5, 7 | Metres from which it can be taken off the roof, picked up from the deck, and caught |
| `Force`, `Loft` | 9.5, 9 | Speed of a throw, m/s, and degrees it goes above where they look |
| `Wide`, `Hurts` | 0.48, 2.5 | Metres from the middle of a person that still hit, and the slowest hit, m/s |
| `Grasp` | 30 | Ticks that pressing the key early still catches it |
| `Watch.grasped`, `Watch.gnomeFlight` | | Host: tick at which each crew place last reached out, and ticks since it left somebody |
| `HandPose.Gnome` | | A crew member's hands are full of gnome |
| `JunkAct.Take`, `JunkAct.Toss` | | What a guest asks the host for |

### The party, in `Party` and `Disco`

| Variable | Value | Meaning |
| --- | --- | --- |
| `On`, `User` | | 1 while the disco ball plays, 2 while [the rave](Rave.md) does, and who switched it last |
| `Since` | | Ticks since the music began, so everybody hears the same beat |
| `Moves` | | One byte for each crew place: the last `DanceMove` in the low 3 bits, and a count above that |
| `Roof` | 2 | Its place on the roof, and its bit in `Kept` |
| `High` | 6.5 | Metres from the eyes to the ball to switch it |
| `Beat` | 0.5 | Seconds from beat to beat. The recording has exactly 120 a minute and starts on one |
| `Early`, `Late` | 0.11, 0.16 | Seconds before and after a beat that still count |
| `Pause` | 2.7 | Seconds without a move after which the row starts over |
| `Again`, `Switch` | 10, 25 | Least ticks between two moves of one person, and between two uses of the switch |
| `Routine` | | The moves in order: Clap, Clap, Point, Point, Twirl, Twirl, Flip |
| `Watch.partySwitch`, `Watch.danced` | | Host: tick of the last use of the switch, and of each crew place's last move |
| `SeaJunk.Aim`, `SeaJunk.Facing` | 0.95 | How straight somebody must look at a find on the roof (within 18 degrees), and how straight they do |
| `SeaJunk.Sure`, `GnomeToss.Meant` | 0.985 | Looking right at a find (within 10 degrees), or down at the gnome on deck. Then E is for it, whatever job they stand at |
| `JunkAct.Party`, `JunkAct.Dance` | | What a guest asks the host for. `JunkAct.Rave` is for [the button](Rave.md) |

### The trophy, in `Cup`

| Variable | Value | Meaning |
| --- | --- | --- |
| `User` | | Who wears it, or 0 while it stands on the roof |
| `Best`, `Kind` | | The day's heaviest catch, in units of 0.1 kg, and how it was caught |
| `Roof` | 4 | Its place on the roof, and its bit in `Kept` |
| `Range` | | Least and most weight, kg: rod 0.6 to 7, grabbed 0.8 to 8.5, lure 0.5 to 6, shark 32 to 115. Heavy ones are rare |
| `CatchKind` | | Rod, Grab, Lure or Shark |
| `Watch.cupLift`, `Watch.cupHeld` | | Host: fish of each crew place in the last tick, and whether they held up something from the lure then |

### Host only, in `Watch`

| Variable | Meaning |
| --- | --- |
| `JunkChange` | Rises when guests must hear something at once |
| `junkWait`, `junkTick` | Ticks under way until the next piece, and ticks counted |
| `inside` | The contents |
| `lastPull`, `gazed` | Tick of each crew place's last pull, and ticks they have looked at the junk |
| `junkLuck` | Where junk drifts and what is in it |

### On screen, in `SeaTrial.Junk.cs` and `JunkView.cs`

| Variable | Meaning |
| --- | --- |
| `JunkPref` | Start of the setting that keeps a company's roof, followed by its save name |
| `JunkCheer`, `Heave` | Seconds that the words about the contents stay (5), and that one pull takes the arms (0.35) |
| `junkSeen`, `junkSince` | The last state received, and when its phase changed |
| `junkShared`, `junkEpoch`, `junkSaved` | Host: the last change sent, the trip it started for, and the roof as last saved |
| `junkOffer`, `junkAct`, `junkPull` | E belongs to the junk now, what it would do, and when this player last pulled |
| `GnomeNow`, `gnomeSince` | The gnome as this player knows it, and when that arrived. Every screen flies it on from there |
| `gnome`, `stare` | Its model off the roof, and which way it looks, degrees from the bow. That only changes while this player looks away |
| `music`, `MusicTime` | The music as this screen plays it, and seconds into it |
| `danceOffer`, `danceRow` | A click is a dance move now, and beats in a row that this player has hit |
| `danceMove`, `danceAt`, `danceSide` | Each crew place's last move, when it began, and which arm leads |
| `flash` | 0 to 1: how much the last moves still light up the ball. Stays 0 with "Fewer flashes" |
| `PartyNow`, `PartyShown` | The party as last heard of, and as this screen plays it |
| `partyGate`, `PartyGate.Settle`, `steady` | Holds the party back after a break in the news from the host, the seconds of steady news it waits for (2), and the seconds since the last break |
| `Hush`, `loud` | Share of the music left under an alarm or a radio call (.2), and the share now. It falls in a tenth of a second and comes back in one |
| `Twirl`, `spin` | How fast the ball turns, degrees a second, and how far it has turned. 40 with no party or with "Fewer flashes" |
| `PartyView.Size`, `Dots` | Pixels across the picture of dots (512), and dots in it (160) |
| `PartyView.Cone`, `Reach` | Degrees across the light (150), and metres at which it ends (26) |
| `PartyView.Day`, `Dark` | Light of a dot 4 m away: times the daylight (1.1), and what it adds to that, lux (7000) |
| `calm`, `share` in `PartyView.Show` | With `calm` the spots stand still. `share` of that light: 1 for the ball and less inside the Northbound's bridge |
| `Champion`, `cup` | Who wears the trophy as this player knows it, and its model off the roof |
| `CrewFigure.Tops`, `crownAt` | How high each hat reaches above the middle of the head, metres, and that point in the head bone's frame |
| `CrewFigure.crown`, `crownTilt` | What stands on that head for one frame, and how it leans |
| `along` | From the boots to the hat of the gnome in this player's own arms |
| `Pieces`, `Swing`, `Grown` | Straight pieces in the rope (8), seconds from the water to the deck (0.7), and times its size that the flag is drawn from 70 m away (1.6) |
| `near`, `from`, `under` | Where the piece is drawn, where its swing aboard began, and how far it is pulled under |
| `flight`, `speed` | The hook as each screen flies it, and its speed |
| `Protocol` | 630, commercial 631, test company 634, practices 632 to 641. Everybody needs the same build |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Junk` plays one piece on each boat, then 200 pieces to see that every find turns up. `only Gnome` throws the gnome about on each boat, `only Disco` dances, and `only Trophy` weighs catches. `JunkSmoke` hooks and opens one with the seal in it in the real scene in Unity, then starts the party and throws the gnome.
