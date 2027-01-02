# On-screen prompts

How every prompt and readout looks at sea and on the quay, and how to write a new one. Status: the look, the prompt in the middle, the danger lines and the top left corner are in. The next step on the right is in for the net and the rods. The other jobs come next.

## The rules

1. **Two actions at most** in the middle of the view. A short note may stand beside them. Only the short lesson at the wheel shows three: steering, the horn and leaving.
2. **Up to 5 words after a key, up to 8 in a tip.** If it needs more, it is two steps.
3. **Say what to do,** not only what is wrong. Leave out a line that tells the player nothing they need, such as what a crewmate is doing.
4. **One name for each thing:**

| Use | Instead of |
| --- | --- |
| Put down (G) | Drop, Put away, Put back, Return, Park, Rack |
| Haul | Recover |
| Winch lever | Gold lever, striped lever |
| Ice chest | Ice box, ice station |
| Left, right | Port, starboard (the chart and gauges keep these) |
| kn | Knots |
| Wheel | Helm |

5. **E first.** See [one key first](#one-key-first).
6. **Never say it twice.** Each place has one job:

| Place | What it is for |
| --- | --- |
| Middle | What your keys do now |
| Top middle | Danger: two lines at most, the worst first |
| Top left | The clock, the way home when it is time to go, and the net |
| Top right | The next step of your job. In a [tutorial](Tutorials.md), its step |
| While Tab is held | Money, weights and counts |

## One key first

E does almost everything. Nate asked for this after the playtest of 1 January 2027: E for every action, unless two prompts overlap.

- If a prompt offers an action on R, F, B, T, P or N and nothing on E, the screen shows **E** and E does it. `PromptLine.OnUse` decides this from the words of the prompt, so a new prompt gets it by itself. Write it with the action's own key.
- If the prompt already has something on E, both keep their keys: `E  Water ski     B  Trail a lure`.
- The old key still works everywhere, also where the screen shows E. The one change is the open ice chest: E puts the fish in, ices, seals and lifts the box, and R closes the lid.
- G puts down, X cuts or stops, M ties up and H sells. These never move to E, so that nobody does them by accident.
- At the wheel E always leaves it, so nothing moves there. Hold a course with P.
- The screen says in every frame which key E stands in for, or that it stands in for none. So when the prompt changes to a real E, such as `E  Catch Mate now`, the next press is that E.
- At the open ice chest E does the one job on the box that the prompt shows, and R closes the lid only if the prompt shows that. If a crewmate was faster, the press does nothing and the next prompt says what is left.
- In the buyer's berth that job, or a loose fish, stands first and the buyer's words beside it: `E  Add ice to this batch     Hold H  Sell $225, end day`. While H is held only the sale shows.
- What a press of E means is settled when it goes down and stays so until it is released.
- With a crewmate right in front of you E grabs them, so a rod or a loose fish stays on R for that moment. In the buyer's berth there is no room to show the grab beside it, but the fish stays on R there too.

On the Blue Heron R used to do E's job at every station, so it also climbed the ladders. Now it only throws fish and rocks off the deck, changes the gear on the winch, works the spray and the rack gates. R climbs in one case: a loose crate lies at the foot of the ladder and has E. The prompt then says so.

| Variable | Where | Meaning |
| --- | --- | --- |
| `text`, `key` in `OnUse` | PromptLine.cs | The prompt as written, and the key that E stands in for, or null |
| `lone` | PromptLine.cs | Finds the first action on a key that may move |
| `lent` | Keys.cs | The key that E stands in for while the prompt says so. `None` when E is itself |
| `lentAt` | Keys.cs | Last frame the deck's display said so. After three frames without it E is itself again |
| `game` in `Lend` | Keys.cs | The key that the prompt offers on E in this frame, or null for none |
| `second` | SeaTrial.DeckHud.cs | The key that E would stand in for, before a crewmate in front claims E |
| `text`, `key`, `words` in `Offers` | PromptLine.cs | The prompt, the key and the exact words of the action that is looked for among the two drawn |
| `standIn` | Keys.cs | The key that the E held now is pressing instead. `None` when E is itself |
| `used` | Keys.cs | E was down at the last keyboard event |
| `lent`, `shown` | SeaTrial.DeckHud.cs | The same key for this frame, and the prompt as drawn |
| `clear` in `WorkHud` | SeaTrial.Outfit.cs | The key that clears the intake now, E or B |
| `BoxWork`, `LidKey`, `LidWords` | SeaTrial.Fishing.cs | Whether the box at the open chest can be worked on, and the prompt's end and words for closing the lid |
| `boxJobs` | SeaTrial.Fishing.cs | The three jobs on the box, in the order of `Pack`, each with the prompt's words |
| `boxOffer`, `lidOffer` | SeaTrial.Fishing.cs | Which of those jobs the prompt shows now, -1 for none, and whether it shows R for the lid |
| `boxRevision` | SeaTrial.Fishing.cs | The version of the box that the prompt was about. After any change to the box E no longer ices, seals or lifts it. Shutting the lid and latching a carried box go by the box as it is |
| `grab` | SeaTrial.DeckHud.cs | E grabs the crewmate in front, so a rod or a loose fish is on R |
| `CatchWork`, `first` | SeaTrial.Fishing.cs | The part of a prompt about the catch that stays in sight beside the buyer's words |
| `catchWork` | SeaTrial.DeckHud.cs | That part for this frame, or null |
| `work`, `use`, `drop` in `FishInput` | SeaTrial.Fishing.cs | The job on the box that E was pressed for, R or E standing in for it, and G |
| `alternate` in `Context` | HeronWatch.cs, HeronTrawl.cs, PoleRig.cs | R instead of E on the Blue Heron |

## Danger lines

`DangerHud` adds everything that is wrong to `DangerLines`, which keeps the worst two. Red comes before orange, and orange before teal. Two lines equally urgent follow the order of `DangerKind`. A new danger needs one `Add` call, and a place in `DangerKind` if it is a new sort.

| Line | When |
| --- | --- |
| Swim to the stern ladder, or Hold on to the line | You are in the water. The seconds are until you are put back on deck |
| Sinking in 9s, with what to do | 100 points of water aboard |
| Mate overboard, left: throw the ring | A crewmate is in the water. The ring is named only while it hangs on its rack |
| Squall in 17s: turn left or slow down | At the wheel. On deck it says to hold Q, and turns red for the last 10 seconds |
| Shore ahead: turn or stop, Shallow ahead: slow down | Less than 1 or 3 m under the keel on this course |
| Flooding: start the pump, patch both sides, free power for the pump, patch the left side | A leak. The bar is the water, full when she starts to sink. A red leak comes before a crewmate in the water |
| Weed in the intake: open the hatch, clear it at the hatch, 2 strands left | Weed blocks the cooling water. The words follow the work: hatch shut, hatch open, somebody has the hook (`open`, `busy` and `left` in `DangerLines.Intake`) |
| Sharks, power, engine, close to shore, the launch | As they come |
| Autopilot, course, anchor | Teal, only when there is room |

The way home is one line under the clock: `Head home: 640 m   210°   39 s spare`. It shows close to the buyer, in the last three minutes, when the way home under engine takes all the time that is left, while the tip on the right says to go home, or while Tab is held. In the berth it shows only while you are too fast: `Slow down: 4.2 of 3 kn`.

## Next steps

One line at the top right names the next step of your job. The prompt in the middle names the keys, so a tip has none. After you have done a step on three trips, its tip stays away, until **Settings → Tips** is turned off and on again. The words for the rods and the day are in [FirstTrip.cs](../Assets/Minnow/Core/FirstTrip.cs), and those for the net in `HaulGuide.cs`.

| Variable | Meaning |
| --- | --- |
| `crew` in `Own` | The step the whole crew is on. With a line out you stay on Catch while a crewmate ices |
| `pilot`, `helmed` in `Tip` | You have the wheel. Anyone has it |
| `rod` | Phase of the rod you hold, or null |
| `hold`, `mine` | The box being filled. You carry it |
| `ice`, `loose`, `tied` | The chest is open, fish lying on deck, lines on at the pier |
| `TripLessons.Marks` | How often you finished each step, two bits for each |
| `done` | The steps already counted on this trip, one bit for each |
| `last`, `epoch`, `company`, `generation`, `boxes` | What it saw last: the step, trial, company, its checkpoint and latched boxes |
| `Enough` | 3, after which a tip stays away |

The longline's line is in [KitGuide.cs](../Assets/Minnow/Longline/Core/KitGuide.cs). After three finished sets only trouble and the soaking time still show. A line that was given up is not a finished set. Its counts are under Tab.

| Variable | Meaning |
| --- | --- |
| `steers`, `known` in `KitGuide.Step` | You have the wheel. You need no more lessons |
| `full` | No box has room for the fish on the ice chest |
| `alarm` | Something is wrong, so the line is orange |
| `PullWarning.Heavy`, `Eased`, `Hold` | Above 3,500 N of pull the line warns and the number under Tab turns orange. It stops after 100 ticks (two seconds) below 3,300 N, so it does not flicker as the boat rolls |
| `heavy` in `KitGuide.Step`, `linePull` | That warning is on. Each screen keeps its own and updates it with every new state of the line, also while the chart or the wheel hides it |
| `Set.TubBusy` | Someone has a hook of the next tub in hand, so the line can't run out |
| `KitGuide.Finished` | True when a set was coiled since the last look |
| `KitGuide.Enough` | 60 s of soaking before the tip says to fetch the line |
| `LinePref` | `minnow.linesets`, how many sets you have seen finished, kept on this computer |
| `lineStage`, `lineCounted` | Stage of the line when last drawn, and the last set counted |

## Writing a prompt

A prompt is plain text, and the screen draws its keys as pictures. `PromptLine` finds them by the spaces:

| Write | Result |
| --- | --- |
| `E  Close hatch` | Two or three spaces after a key: the key as a picture, then the words |
| `RMB  Brake     E  Leave` | Four or more spaces, or ` / ` or ` · `, between two actions |
| `Hold LMB + RMB  Tip the pot` | `Hold` or `Release` in front, `+` between keys pressed together |
| `Carry to pad 3     G  Put down` | An action without a key is a note |

`LMB`, `RMB` and `MMB` become a mouse with that button lit. `WASD` becomes four keys. Always write the game's own keys: each player's changed keys are put in when it is drawn. A key inside a sentence stays text.

## The look

- Words are in Lilita One, the menu's lettering, with a dark outline and no box behind them. **Settings → Text outline** sets how strong the outline is.
- Icons sit on a round disc. Its colour says how urgent the line is: teal for calm, orange for soon, red for now.
- Everything is drawn by `Tile`, `Panel`, `PinWorld`, `ActionHint`, `Centred` and `Print` in `SeaTrial.Panels.cs`. A new readout that uses them gets the look by itself.
- At the wheel, the keys show for 10 seconds, the first three times. Turning **Settings → Tips** off and on again brings them back.

## Files and variables

| File | What it does |
| --- | --- |
| [PromptLine.cs](../Assets/Minnow/Core/PromptLine.cs) | Splits a text into actions |
| [DangerLines.cs](../Assets/Minnow/Core/DangerLines.cs) | Words of the danger lines and the way home, and which two dangers to show |
| [KeyArt.cs](../Assets/Minnow/Core/KeyArt.cs) | Paints the key and the three mouse pictures when the scene loads |
| [DeckGlyphs.cs](../Assets/Minnow/Core/DeckGlyphs.cs) | Paints the icons |
| [SeaTrial.Panels.cs](../Assets/Minnow/Runtime/SeaTrial.Panels.cs) | Draws everything |

| Variable | Value | Meaning |
| --- | --- | --- |
| `PromptPart.Before` | text | `Hold`, `Release` or empty, drawn in front of the keys |
| `PromptPart.Keys` | list | Keys to draw, by the game's own names. Empty for a note |
| `PromptPart.Words` | text | What the keys do |
| `DangerLines.Most` | 2 | Danger lines shown at once |
| `DangerLine.Kind`, `Level` | `DangerKind`, `Urgency` | What the line is about, and how soon to act: `Calm` teal, `Soon` orange, `Now` red |
| `DangerLine.Text`, `Fill` | text, 0 to 1 | What to do, and the bar under it. -1 draws no bar |
| `waiting` in `Flood` | true or false | The pump is switched on but has no power |
| `helm`, `safe` in `Squall` | true or false | The player steers. The player is braced or indoors |
| `knots`, `turn` in `Squall` | kn, degrees | Speed of the boat, and the angle from the bow to the wind, negative to the left |
| `under`, `ahead` in `Depth` | metres | Water under the keel here, and the least on this course |
| `spare` in `WayHome` | seconds | Left on arrival, negative when late, empty while the boat is not getting closer |
| `clear`, `hurry` in `WayHome` | true or false | No land in between. It is time to go |
| `NetImage.MotorLabel`, `Trouble` | text | What the winch does, and what is wrong with the net |
| `KeyArt.Scale` | 3 | Pixels for one readout unit |
| `KeyArt.High` | 40 | Height of each picture, readout units |
| `KeyArt.CapWide`, `MouseWide` | 40, 30 | Width of a key and of a mouse |
| `KeyArt.CapEnd` | 16 | Part at each end of a key that keeps its shape when the key is wide. The middle reaches two screen pixels (`under`) below both ends, so no line shows where they meet |
| `Ring`, `Cream`, `Lip`, `Lit` | colours | Outline, face, lower edge of a key, and the mouse button to press |
| `keyArt`, `disc` | textures | The pictures of `KeyArt`, and the white circle behind the icons |
| `KeyRoom` | 6 | Space inside a key beside its letters |
| `contrast` | 0.72 to 1 | Strength of the outline, from Settings |
| `rim` in `Outlined` | 2 or 2.6 | Width of the outline. The wider one is for text of size 16 and up |
| `size` in `ActionHint` | 27, down to 16 | Text size. It shrinks only when a prompt is wider than 640 |
| `WheelLessons`, `WheelSeconds` | 3, 10 | How often and how long the wheel's keys show |
| `WheelPref` | `minnow.wheeltaught` | Where the number of times shown is kept on this computer |
| `wheelSince` | seconds, or -1 | When this time at the wheel first showed its keys. Only a time they were really shown counts |

## Tests

`PromptPictures` checks the splitting, which action moves to E and the pictures, `PanelIcons` the icons, and `DangerWords` the danger lines and the way home: `dotnet run -c Release --project Tools/Checks -- only P`, or `only DangerWords`.

Still to check in the game: how the words read over bright fog, foam and snow, and the time the nine draws for each text take on a slow computer.
