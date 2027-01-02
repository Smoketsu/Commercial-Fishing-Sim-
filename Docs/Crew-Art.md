# Crew characters and the creation screen

Three bodies share one skeleton. Every face, hat and outfit is a separate piece, modelled once, and any mix fits any body.
Players choose their own on the main menu under **Your crew member**. Everyone aboard sees the choice.

## What can be swapped

| Slot | Choices |
|---|---|
| Body | Fisherman, Beanpole, Nugget |
| Outfit, for each body | Oilskins, life vest and flippers, raincoat, aloha shirt |
| Eyes with brows and lids | Wonky, worried, wide, sleepy, fierce |
| Nose | Bulb, droop, button, hook, spud |
| Mouth with chin and teeth | Grin, beam, buck, grump, whistle, blep |
| Facial hair | None, beard, walrus, handlebar, goatee, chops |
| Hair | None, fringe, shaggy |
| Headgear | None, souwester, beanie, goggles, captain, mackerel, duck |
| Colours | Six skin tones, seven hair colours |

## How it fits together

| Part | What it does |
|---|---|
| `Tools/Crew/sdf.py`, `sculpt.py` | Sculpting kit: blended shapes, hair locks, folds, stitches, hands, sleeves, boots |
| `Tools/Crew/heads.py` | Every head part, sculpted round one shared head |
| `Tools/Crew/bodies.py` | The three bodies, their skeleton and measurements, and the four outfits |
| `Tools/Crew/paint.py` | Painted surfaces |
| `Tools/Crew/build.py` | Sculpts, makes game models, bakes textures, exports |
| `Tools/Crew/ladies.py` | The women outside Madam Pearl's, made with the same kit but kept apart. See [The women outside Madam Pearl's](#the-women-outside-madam-pearls) |
| `Tools/Crew/sheet.py` | Quick contact sheet of head parts |
| `Tools/Crew/fit.py` | Measures where any choice runs into another, in the game's own poses |
| `Editor/CrewArt.cs` | Import settings, materials, the closet asset and the creation screen's camera and light |
| `Runtime/CrewCloset.cs` | One asset holding every model and material. The boat and the menu use the same one. Its `ladies` is a second closet, for the women outside Madam Pearl's |
| `Runtime/CrewWardrobe.cs` | Reads `Wardrobe.json` and keeps this player's own look |
| `Runtime/CrewCreator.cs` | The character creation screen |
| `Runtime/CrewFigure.cs` | One crew member: worn pieces, tints, joints, hands, face, wet and ice |
| `Core/CrewMotion.cs` | How a body walks, balances, looks around and steers. Tested without Unity |
| `Core/Stance.cs` | How the boots stand, step round and keep their heading. Tested without Unity |
| `Core/CrewLook.cs` | Packs a look into one number for saving and sending. Tested without Unity |

**Head parts.** The mouth brings the whole lower face and the eyes bring the upper one. They overlap along a line under the eyes and
above the ears. `Heads.fbx` holds all of them. The game hangs it on the body's head bone, stretched by that body's `Stretch`.

**Outfits.** Each outfit is one function that uses the fisherman's measurements. `Body.z()` and `Body.x()` carry a height or width over to
the other bodies, so a new outfit is written once and comes out for all three.

**Movement.** The old box crew is still there, unseen, and still takes every pose. After each frame's posing the figure reads the boxes and
bends real joints to match. Movement, collision and reach did not change. With no crew models in the project the box crew is drawn.
On top of that pose the figure walks, balances and looks around by itself. See [How a body moves](#how-a-body-moves).

**Online.** `CrewPeer.Look` holds the player's look. It changes nothing but appearance.
Each player sends their look to the host once, on joining. The host keeps the first one until they leave, so everyone sees the same clothes
and a tampered game cannot make every PC rebuild figures nonstop. A number that asks
for an item that does not exist gets the first item in that slot. The network version numbers in `SeaTrial.cs` went up with it.

**Saving.** The look is kept in PlayerPrefs under `minnow.crewLook`. Company saves are not touched, and nothing costs money.

**Using the screen elsewhere.** `CrewCreator` needs only `closet` (`ShipView.closet` in Sea Trial) and `eye`, the camera. The crew member stands
at the component's own transform and faces its forward, so it can be a child of a boat. The studio light in `CrewArt.Studio` is only for the
menu scene, which has none of its own. Its shadows reach only 6 m (`maxShadowDistance`), with a map of their own for the first 2.4 m (`cascadeShadowSplit0`), so faces get
no specks. In Unity, `Minnow/Make the main menu scene` puts that in.

| Call | What it does |
|---|---|
| `Show()` | Opens the screen. `Open` stays true until Save or Cancel, and then the camera goes back where it was |
| `Greet()` | Stands the saved crew member there, waving, with the screen closed. They come back after the screen closes |
| `Leave()` | Puts them away. Call it before a trip starts |

## How a body moves

`SeaTrial.Gait.cs` works out what each crew member is doing and hands it to the figure with `Move`, every frame. `Core/CrewMotion.cs` turns it
into bends of the hips, back, chest and head. It is only for show: speed, collision and the player's own view did not change. Sounds changed in one place: sprinting on the Northbound's bridge and engine-room stairs makes footsteps now.

| Value of `CrewMotion.State` | Meaning |
|---|---|
| `Phase` | Of the steps, 0 to 2. The left boot lands at 0 and the right one at 1 |
| `Weight` | How much of the walk shows: 0 standing, 1 from 4.1 m/s |
| `Ahead` | 1 walking the way they face, 0 sideways, -1 backward |
| `Hold` | How long each boot stays on the deck, in steps |
| `Turn` | Degrees the body has turned to the right of its boots |
| `Dip` | Metres the knees give after a landing |
| `Drop` | Metres the hips go down so that the lower boot reaches a stair. Below 0 they go up. `CrewFigure` applies it itself |
| `Glance`, `Sway` | How much they look around, and shift their weight, 0 to 1 |
| `Swing` | True with empty hands, so the arms swing |
| `Balance` | True on both boots: the body leans to stay upright while the deck tilts |

| Number | File | What it does |
|---|---|---|
| `.046`, `.026` in `Body` | `CrewMotion.cs` | How far the hips drop in a walk, and the bounce with each step, metres. Lower the second one for less bounce |
| `breath` | `CrewFigure.cs` | How far the chest tips with each breath, degrees either way. It was .6 before and is 1 now, so that it shows |
| `working` | `CrewFigure.cs` | True while a hand holds or reaches for anything but the wheel. Nobody looks around then |
| `MostLean` | `CrewMotion.cs` | Most the body leans against the deck, 13 degrees. Clothes fold into themselves beyond it |
| `GripAngle`, `Regrip` | `CrewMotion.cs` | Hands hold the wheel 62 degrees from its top and take a new hold every 50 degrees, never both at once |
| `Front`, `Back` | `BootContact.cs` | How far ahead of the hip a boot lands, .23, and behind it leaves the deck, .36 metre. Leg length scales both |
| `Tilt` | `BootContact.cs` | How far a boot's toe points down, degrees. It lands on the heel and leaves over the toe |
| `Roll(sine, cosine, toe, heel, ankle)` | `CrewMotion.cs` | How far the ankle moves up and ahead while the boot tilts, so that the toe or heel on the deck stays put. `sine`, `cosine` of the tilt, the rest are sizes of the sole |
| `Legs` | `CrewFigure.cs` | Leg length against the Fisherman's, .7 to 1.3 |
| `Ankle(place, down, turn, fins)` | `CrewMotion.cs` | Where the ankle of the drawn boot goes. `place` how far the boot moved, metres, `down` and `turn` its toe down and to the right, degrees, `fins` true for a flipper |
| `Hop`, `Togo`, `Sweep` | `Stance.cs` | How far a boot had to make up when a walk started or stopped, metres, and the share still to go. A turn counts as `Sweep` metres a degree. It lifts up to 5 cm on the way, so that it never slides or twists on the deck |
| `aside`, `stair` | `Stance.cs` | On a stair standing boots point up or down it, so that both find one tread. `aside` is how far the body is turned to the right of that, degrees. They change ends once it passes 100, but never halfway through a step |
| `Most`, `MostOnStair`, `limit` | `Stance.cs` | Farthest a boot points away from the body, 55 degrees, or 100 for someone who stands on a stair. Past it the boot hops round. `limit` is the one in use: it goes back to 55 once the boots have come round |
| `Late`, `Past`, `Give`, `Catch` | `Stance.cs` | `Late` is how far the body is turned away from a standing boot, in degrees. When the body spins past that limit, `Past` is the part of `Late` beyond it, at most `Give`, 45. It shrinks by `Catch`, 20 per second, and is gone once the boot lands. It alone lifts a waiting boot, by up to 5 cm at 20 degrees. On a stair the boot is drawn that much later, or it would jump up or down the stair |
| `Slopes(way)` | `Stance.cs` | Whether the deck slopes on that side, `way` 1 fore and -1 aft, within 30 cm. It tells a stair from a sill or a ledge, which rises all at once |
| `High`, `Ease`, `Level` | `Stance.cs` | How high the deck was below a boot in the last frame, metres, how much of a jump up or down a ledge is left to ease away, and whether they stood off the stairs then |
| `Ground` | `Stance.cs` | How high the deck is below a boot, against the body's feet, metres. A standing boot uses it on a stair and on a sill of less than 15 cm. `f.Ground` keeps it for `Drop` |
| `Apart` | `CrewFigure.cs` | How far each boot is from the middle of the body as drawn, metres. The deck is measured there |
| `knee` | `CrewFigure.cs` | The way a knee bends: three quarters of the way from ahead to where its boot points |
| `reach` in `Arm` | `CrewFigure.cs` | The way a finger points, flat with the palm. The gloves are modelled with the fingers spread, up to 25 degrees for the little one. They come together as the hand closes |
| `Press(index, middle, facing, palm)` | `ShipView.cs` | Lays both palms flat on the sides of a carried crate, for crew slot `index`. `middle` is the crate's, in the world, and `facing` the way it is carried. `palm` is from there to where the right palm touches it, metres to the right, up and forward: tote .281, .02, -.16, up to .1 forward when it is hugged, and .281, -.12, -.16 when it is held up .2 or more over a rail, with places between for less (`ToteLook.Palm`); fish tray .33, .03, -.06; Blue Heron crate .245, .09, -.06; crab basket .318, .24, -.02. It does nothing for a body that is not in the picture, because that one never clears its hands |
| `flat`, `open` | `CrewFigure.cs` | True for a hand that `Press` laid flat. Its fingers stay together and bend by 7 degrees a joint, 4.9 at the tip, not into a fist, and its thumb lies 10 degrees back, so that its tip stays out of the tote. The palm's middle is 9 cm along the hand from the wrist and 5.2 cm out of it |
| `Tote.Rest(s, cargo, shoulder, out lift)` | `Core/Tote.cs` | Where a carried tote is drawn, in deck metres. `s` carries it, `cargo` is the side of the shifted weight, and `shoulder` is how high that body's shoulders are. With room for a full reach (`Steps` 10 of `Stride` .074 m) it is where the host has it, `Tote.Hand`. Over a rail it is up to `High` .25 m higher, at full reach, and `lift` is how much, in metres. At anything taller its rim is no higher than the shoulders and its middle at least `Close` .24 m ahead, so part of it is inside the wall when they press against one |
| `ToteLook` | `Core/ToteLook.cs` | How the tote is drawn from frame to frame. Only the picture: where it is and what it hits did not change. `Middle` and `Turn` are where its middle is and how it is turned, in the world. `Palm` is what `Press` takes. `Clear` makes the next frame start fresh |
| `ToteLook.Step(box, hull, s, seen, shoulder, cargo, voyage, left, dt)` | `Core/ToteLook.cs` | One frame. `box` is the tote as the host has it, `hull` the boat as drawn, `s` whoever carries it, `voyage` is `Snapshot.Epoch`, `left` comes from `Tote.Blend`, and `dt` is the seconds since the last frame. `seen` is false in the carrier's own view, which shows it at `box.Point`: that is `Tote.Hand` of their own feet, which a guest's PC predicts ahead of the host's last word. `shoulder` and `cargo` are those of `Tote.Rest` |
| `held`, `lift` | `Core/ToteLook.cs` | In somebody's hands: from their feet to its middle, metres up and forward, and how much higher than usual they hold it over a rail, metres. Both ease at `Speed` 2.5 m/s, so that it does not jump when they turn to a wall or crouch. A new carry starts at `Tote.Rest` at once. The palms go lower with `lift` alone |
| `slip` | `Core/ToteLook.cs` | After it is let go: from the way it flies to where it is drawn, world metres. On that way it holds what sets the drawn hands apart from the place on its flight where the line starts: a hug at a wall, or a turn or a step they made after the host let go. Once the tote is down or in the water it is 0 at once. It shrinks at `Speed`, or faster if the tote comes down sooner: `soon` is the seconds until then, `left` and then `Fall` less `Early`, .04 s, a margin of one update, because `Fall` can't know what it bumps into. A frame closes `dt` / (`soon` + `dt` / 2) of it, or all of it when `soon` is under half a frame. So next to nothing is left to jump when it comes down. The tote is never drawn below its resting height on the deck or stair under it, or below the host's tote where that is lower: `least` is that height, deck metres. That also holds on the straight line from the hands, which could cut 14 cm into a stair. Held low and dropped, the drawn tote does not close the gap upward: the height closes only as fast as the host's tote falls toward the boat. If that one bumps into a wall and hops, the drawn one still moves up with it, but the gap stays. The gap closes on the way up only while `up` is true and the host's tote rises. `up` is decided once, by the host's tote when it is first seen in flight, which can be up to six updates after the let-go: true if it goes up from the boat faster than `Throw`, .5 m/s, or goes up at all and is by then more than `Climb`, .1 m, above the hands. That second part catches a throw a little upward that is already past most of its rise. `high` is the height it eased to in the last frame, that is of the tote between the updates without `slip`, metres above the boat's origin, and `height` the same in this frame. When it is first seen in flight at an update (`left` 0), more than `Far` 1.5 m is dropped at once. Let go between two updates it always glides, also when somebody stood up and turned round, which takes the hands 1.55 m away |
| `Fall(p, drawn, rise)`, `Rest(p)` | `Core/ToteLook.cs` | `Fall`: seconds until the tote at `p`, which goes up from the boat at `rise`, m/s, is as low as it would lie on the deck there, or where it was `drawn` in the last frame if that floor is higher and still below it. `Rest`: how high its middle is when it lies on the deck at `p`. Both places are deck metres. Over the side `Rest` takes the height of the main deck, so a tote thrown over the stern or the rail is drawn clear of the boat before it sinks past the deck. `ToteLetGo` compares about 2,000 releases on the three boats with version 33: half at an update and half between two, half on a boat that rolls, also on stairs and at rails. About 1 in 8 has a largest step at least 20 cm smaller, and fewer than 1 in 100 has one 20 cm larger, or more than 30 cm left when it comes down: mostly after a turn in one 50th of a second, or a tote that bounces onto a stair |
| `Tote.Blend(a, b, hull, later, share, seconds, out left)` | `Core/Tote.cs` | The tote between two updates `a` and `b`. `hull` is the boat as drawn, `later` the boat of `b`, `share` how far from `a` to `b`, above 1 while the next update is late, and `seconds` the time from `a` to `b`. With the same revision its place goes evenly from the one to the other. When it was let go between the two (`b` in flight, one revision further) it is already at `b`'s place on the drawn boat, and `left` is the seconds until `b` is on screen. Otherwise `left` is 0. Past share 1 it waits at `b` in the world while the boat sails on: at 7.2 m/s a drop then falls back up to about 40 cm. When it comes down on the deck or in the water between the two (`a` in flight, `b` one revision further), it stays in flight and goes evenly from `a`'s place to where `b` has it, and is down once `b` is on screen. Until version 39 it was shown at `b`'s place at once and skipped the last 5 to 20 cm. Any other change shows `b` at once. That includes a tote put back home (F9), which `Tote.Restore` marks by adding 3 to the revision instead of 1, so nothing takes it for a landing. `Snapshot.Blend` hands `left` on to `ShipView.Show`, where it is 0 if left out, as in the practice trips, which have no updates |
| `left`, `from`, `hands` | `Core/ToteLook.cs` | The way from the hands to `b`'s place, a straight line on the drawn boat, there in time for `b`. `from` is where the tote was last held, or lay before it slid off, deck metres; for a guest's own tote these are the hands as their PC predicts them, about .2 s ahead of the host. When somebody lets it go, the line does not start there, but at the place nearest to it that the tote can have passed in the time that is left: its flight followed back from `b`, in 64 steps. One that wasn't thrown up is not followed back below the highest place it had: before its fall somebody carried it at that height (`fall`, seconds). The rest goes to `slip`. So a guest who drops it while they walk, or somebody who turns fast and lets go, no longer sees it snap to the host's hands in three frames. After that `from` is where it is on the line. A tote that is seen for the first time in the air starts at `b`'s place. Each frame covers `dt` / (`left` + `dt`) of what remains, so the tote moves in the first one too, and `hands` is where the line was before that, world metres. The updates don't say when it was let go or what it hit on the way, so the drawn tote can be beside its flight. Measured in `ToteDrawn` at 60 and 30 frames a second and with frames of 10 and 40 ms by turns, with updates on time: up to 12 cm for somebody who stands still in the open, 41 cm when they walk at 2.4 m/s, 31 cm when they turned a quarter in the last .1 s before it, 50 cm when they hugged it at a wall and 1 m when they turned the quarter in the last 20 ms. With 1 to 6 updates lost: up to 1.2 m. All of it is gone when it lands. A drop moves at most 4 cm in each of its first three frames at 60 frames a second and 10 cm in one of 40 ms, and with updates lost 7 and 14 cm. The largest step in a frame is at most 4 cm larger than in version 31 at 60 frames a second, and up to 14 cm larger at the other rates. With updates on time, the frame in which it comes down moves it at most 7 cm farther than its speed in the frame before, also when they stood up, turned and threw it down at once. In version 39 that was up to 29 cm. When the picture has already passed `b`, `left` is 0 and there is no line: `slip` then also holds what it flew until `b` |
| `askedRevision`, `askedYaw`, `askedAt`, `LettingGo`, `AskTote(action)` | `SeaTrial.Crew.cs` | `AskTote` asks the host to take, drop or throw the tote. The way this player faced in their newest move, `move`, goes along. For a guest who drops or throws it keeps the `Tote.Revision`, that `Yaw`, degrees, and the time, seconds, -9 for nothing asked. Until the host's answer is on screen, for at most a second (`LettingGo`), their own tote stays that way instead of turning on with them. It still goes along when they walk. If the host refuses, it turns with them again after that second, or stays the new way when they ask again. An answer that comes later than a second still counts, but the tote has turned on by then. A new voyage, a rescue or a new connection forgets it |
| `facing` in `ShipView.Show` | `ShipView.cs` | `askedYaw` as long as that holds, or null |
| `aim` in `Watch.HandleTote`, `yaw` and `pitch` in `CrewPeer.ToteRpc` | `Core/Watch.cs`, `CrewPeer.cs` | The way the player faced when they asked, degrees. The host drops or throws the tote that way, from where it has their feet and hands. Their moves travel apart from the request, so the last one played can be older or newer. `Yaw` past 360 or `Pitch` past 90 either way is refused. A pickup goes by the last move played |
| `Turn` | `Core/ToteLook.cs` | It turns with whoever carries it. Once they let go it turns to lie along the boat at `Spin` 360 degrees a second, in the air and on deck. In the water it levels out and keeps its heading, to within about a degree on a boat that heels up to 20 degrees and pitches up to 10 |
| `known`, `owner`, `revision`, `mode`, `epoch`, `body`, `local` | `Core/ToteLook.cs` | From the last frame: whether there was one, the carrier's player id or 0, `Tote.Revision`, `Tote.Mode`, the voyage, whether the carrier's body was in the picture, and its middle in deck metres. Nothing of an earlier carry stays when somebody else holds it, or the same person at another revision, on a new voyage, when the body comes into or leaves the picture, or when `Follows` says that what the tote does now cannot come straight from what it did: every change of mode adds 1 to the revision, so a tote let go is 1 further in flight and 2 further once it is down. One put back home is 3 further |
| `Swerved` | `BootContact.cs` | True in the frame where a boot leaves the deck early, or where the walk turns off with it in the air. Its place goes on from where it was, and `Stance` eases its tilt over |
| `from`, `aim`, `start` | `BootContact.cs` | Where a swing began and where it goes, metres from the resting boot, and how far through its two steps the boot was then. If the aim moves by 3 cm, the boot sets out again from where it is |
| `body` | `BootContact.cs` | Where someone is on a boat with stairs, metres in the deck's frame. A boot lands on the deck there and swings just above it, see `Deck.Under` |
| `Deck.Under(feet, p)` | `Deck.cs` | How high the deck is under a boot at `p`, metres, for a body at `feet`. On the Northbound's stairs it is the slope of the stair itself (`NorthboundHull.Stair`), because her map only knows where the middle of a body can be |
| `Renew(rests, revision)` | `Stance.cs` | True when the walk began anew without a frame that showed it: a stop of one tick, lost updates, or someone put elsewhere as on a ladder. The boots then ease over (`Anew`) |
| `Walking` | `Presence.cs` | Whether to draw someone walking. It needs a pace above .2 m/s, because a guest hears of a stop a moment before the picture shows it |
| `Stride`, `Rests` | `Presence.cs` | The walk's phase for the bodies, and how many updates found them not walking or came .12 s or more after the last. If that number has changed, a new walk began, and the phase is taken over at once |
| `up`, `before` | `BootContact.cs` | How far through its two steps a boot was when it left the deck, and in the last frame. A boot lands once for every two steps, whatever the frame rate does |
| `outward` in `HoldWheel` | `SeaTrial.Gait.cs` | How far the fingers on the wheel point away from its middle, against forward: .8, 0 on the short body, whose cuffs would tear, and -.25 beside the Northbound's wheel |
| `FinTilt` | `CrewFigure.cs` | A flipper takes .3 of a boot's tilt on deck, and all of its turn |
| `Settle` | `Stance.cs` | How fast a boot eases between a stride and standing, 13 per second |
| `TurnFeet`, `StepRound` | `Stance.cs` | Standing, the boots stay put until the body has turned 30 degrees, then step round in .36 second |
| `Wheel`, `WheelRim` | `Deck.cs` | Middle of each boat's wheel and the radius the hands hold, metres. Only Tin Minnow's wheel turns |

## Wardrobe.json

| Field | Meaning |
|---|---|
| `Slots` | `Key` name in code, `Title` name on screen, `Items` the choices. `none` leaves the slot bare |
| `Shapes` | `Key` the body's FBX, `Face` middle of its head in metres, `Stretch` how the shared head is stretched to fit. `Beard` and `Mane` degrees a beard is lifted off the chest, and long hair off the shoulders, with the head level. Below 0 there is room to spare |
| `Skins`, `Dyes` | Hex colours the skin and hair textures are multiplied by |
| `Looks` | `Worn`: one item index per slot. These six are used until a player chooses |

A mesh is named `slot_item~Set`. `Set` is the group of textures and the material it uses.

## Add a piece

1. Head part: write a function in `heads.py` and add it to its list at the bottom. Outfit: write a function in `bodies.py`, add it to
   `OUTFITS`, and give each body its colours in `DYES`. Add new items at the end, so saved looks keep their meaning. A slot holds 32.
2. Run the steps below. They need `pip install bpy==5.3.1 numpy scipy scikit-image pillow`.

       cd Tools/Crew
       python build.py sculpt duck          # only the parts named; no names means everything
       python build.py low
       python build.py bake Gear            # python build.py sets lists the sets
       python build.py export

3. In Unity: **Minnow/1  Generate and open Sea Trial**, then **Minnow/Make the main menu scene**.
   Generate Sea Trial again before **Build all trials in one player** too. That command uses the boat already saved in the scene, so
   skipping this leaves the old box crew aboard.

A new head part shares textures with the others in its set, so bake that whole set again.

## The women outside Madam Pearl's

`ladies.py` makes one body, three dresses, and their own faces, hair and hats, and writes them to `Art/Crew/Ladies`. They have their own
closet with their own `Wardrobe.json`, so no player can pick their clothes and the crew's textures never need baking again for them.
The body has the crew's bones, so `CrewFigure` moves it. It has ordinary grown-up proportions with a belted waist: the fun is in the hair, hats, lashes and poses.

       cd Tools/Crew
       python ladies.py sculpt && python ladies.py low
       python ladies.py bake Lady-dots     # also Lady-sailor, Lady-boa, Skin, Hair and Gear
       python ladies.py export

| Name in `ladies.py` | What it is |
|---|---|
| `SHAPE` | The body's measurements, in the order that `Body` in `bodies.py` explains |
| `WAIST`, `HEM` | Heights of the belt and of the skirt's edge, metres |
| `TRIM` | How far the belt is from the middle of the waist, metres. Smaller is a narrower waist. The skirt and the bodice follow it |
| `flare(z, out)` | Radius of the full skirt at height `z`, `out` metres outside it |
| `skirt(low, high, out, folds, deep, thick)` | A skirt between two heights. `folds`: how many pleats, `deep`: of how many metres, `thick`: of the cloth |
| `dotted(out, key, size, gap, seed)` | Polka dots on part `key`. `size`: radius, `gap`: least distance apart, `seed`: which layout |
| `bow(L, c, size, tilt, k)` | A ribbon bow on solid `L`. `c`: its knot, `size`: half its width, `tilt`: how far its left end is up, `k`: how softly it joins |
| `limbs`, `puffs`, `dress`, `collar` | Arms, stockings and shoes; the sleeves; everything all three wear; a collar cut from the bodice |
| `dots`, `sailor`, `boa` | The three outfits |
| `look(out, left, right, brow)` | Eyes as `eyes` in `heads.py`, with painted lids and seven long lashes each. `rim`: points along the lid's edge |
| `lips(out, w, h, z, top, arch, smile, teeth, gold, mole)` | A mouth as in `heads.py`, with lipstick. `mole`: a beauty spot |
| `ROW(w, n, hh, z)` | `n` even teeth over a width of 2 `w`. `hh`: half their height, `z`: their middle |
| `cap(B, off)`, `roll(B, c, axis, R, r, turns, wide, n)` | Hair drawn back from the face, `off` metres off the skin. A curl: `c` its middle, `axis` through it, `R` its radius, `r` the strand, `wide` its length, `n` its steps |
| `rolls`, `waves`, `beehive`, `scarf`, `dixie`, `ribbon` | The three hairdos, and what goes on top of each |
| `SHOES`, `bodies.DYES`, `paint.DYES` | Colours all three share, colours of each dress, and colours on the head |
| `on_head`, `on_body` | Which bones move each part. Lashes close with the lid, and the skirt hangs from the hips |

| Name in `build.py` | What it is |
|---|---|
| `SIZE` | Pixels across the textures of a set. Sets that aren't named get 2048 |
| `CLEAN` | Files whose parts gather no dirt towards the deck |
| `LOOKS` | What the usual crew places wear, one item for each slot. For the women, who wears what |
| `first()` | The outfit whose hands give a body its finger bones |

## Keeping every choice to one standard

| Setting | Where | What it does |
|---|---|---|
| `eye_uv` | `build.py` | Lays each eyeball out as two discs so no seam crosses the pupil. `grow`: how much sharper the seen disc is painted than other parts, 2.4 times |
| `root` in `eyes` | `heads.py` | Where an eyebrow lock starts, 15 mm in front of the skin, so it rests on the forehead. Neighbouring locks differ by at most 12 mm in depth, so a brow stays in one piece over an eyelid. `CrewFigure` slides a raised brow back 0.7 mm for each mm it rises, and keeps brows down under the souwester, captain's cap and goggles |
| `mid` in `walrus` | `heads.py` | 1 over the front teeth, where the locks are up to 30 mm shorter and part to the sides |
| `gap` in `lids` | `sculpt.py` | The eye opening. Its corners are rounded over 24 mm |
| `tache` | `heads.py` | Moustache of the beard, goatee and handlebar. Its second number in each point is how far in front of the head it lies, close to the upper lip |
| `scalp(a, up, off)` | `heads.py` | Point on the head to root hair at. `a` degrees round from the front, `up` degrees above the middle, `off` metres off the skin |
| `hang(B, rng, a, up, l, flick, th)` | `heads.py` | One hanging lock: `B` the hair being built, `rng` its random numbers, `l` length, `flick` how far the end kicks out, `th` thickness |
| `mid` in `souwester`, `.030` in `goggles` | `heads.py` | Room left under those hats for the fullest hair. Hair that stands further off the head than `shaggy` will poke through |
| `base(x, y)` in `captain` | `heads.py` | Lower edge of the cap. Raise it if new eyebrows disappear under the peak |
| `scatter(v, f, gap, seed)`, `print_on(v, flowers, size)` | `sculpt.py` | Shirt flowers, laid flat on the cloth. `v`, `f` the mesh, `gap` least distance apart, `seed` which layout, `size` half a flower in metres |
| `rear(b, out, L, up)` | `bodies.py` | Back pockets and seam. `b` the body, `out` its parts, `L` the trousers, `up` top of the seam |
| `mend(bad, ids)` | `build.py` | Fills pixels the bake missed. `bad` those pixels, `ids` which part owns each one, so colours never leak between parts. `python build.py check` tests it |
| `SEAT` | `bodies.py` | Folds on the back of trousers and shorts, as `LEGS` is for the front |
| `cuff` in `boots` | `sculpt.py` | How far the pale band sits below the boot's top, in metres |
| `worn_low` in `surface` | `paint.py` | False on headgear, which stays clean. Clothes get dirtier towards the deck |

After changing hair, eyes or a hat, look at the pairs together, from the front and the back:

       python sheet.py parts.pkl pairs.png eyes=fierce,nose=bulb,mouth=grin,hair=shaggy,hat=goggles --turn 150

`parts.pkl` holds a dictionary from (slot, item) to that function's `out`.

## Keeping every choice from clipping

Run this after `low`. It prints the worst case of each kind and fails past the numbers in `LIMITS`, or if it had nothing to measure:

       python fit.py

It poses all three bodies in all four outfits like the game: six postures, each with the six faces. Head parts share one head, so
checking them pair by pair covers every mix.

| Kind | What is measured |
|---|---|
| `brow` | Percent of an eyebrow tucked behind a hat, seen from the front |
| `tongue` | Millimetres a tongue is inside a beard, at every angle the beard is held |
| `thatch` | Millimetres of hair outside a hat that should cover it. Locks that curl over the bathing cap's rim make up all of it |
| `hair` | Millimetres long hair or the souwester's back brim is inside any layer of the clothes |
| `layer` | Millimetres a sweater, shorts or bib comes through the shirt, vest or bib over it in a crouch. `s` in `weights`, `bodies.py`, makes the belly of both fold together |
| `teeth` | Millimetres a tooth stands in front of its lips, so below 0 is behind them. `mouth` in `heads.py` places each tooth `back` metres (17 mm unless given) behind the front of the lip it grows from; `upper` is the upper lip's thickness, and `under` puts every tooth in the lower jaw |
| `beard`, `mouth` | Percent hidden behind the clothes, from in front, either side or above, whichever is worst. The root of a full beard does sink up to 72 mm into a collar, under its own locks |

| Setting | Where | What it does |
|---|---|---|
| `swing` | `bodies.py`, exported as `Beard` and `Mane` | How much room a body leaves under the chin and behind the neck |
| Bone `whiskers` | `heads.py` | Carries the part of a beard below the chin, and the tongue that hangs over it. The game lifts it as the head tips down or the jaw opens, so the beard rests on the chest |
| Bone `mane` | `heads.py` | Carries long hair and the souwester's back brim. The game lifts it, up to 40 degrees, as the head tips up |
| `nod`, `asked`, `down` | `CrewFigure.cs` | `nod`: how far the head tips down against the chest, degrees. `asked`: the same with room to spare. `down`: how far the eyes roll down to make up for it. Bodies whose `Beard` is above 0 have little neck. They keep the head level when they look down, tip it back to open the mouth, and stop at 46 degrees back so that long hair stays out of the clothes |
| `rest.y` in `Arm` | `CrewFigure.cs` | Lowest a hanging wrist goes, .29 metre, so gloves stay above the deck in a crouch |
| `squat` | `CrewFigure.cs` | How deep a body crouches: hip height against .8 metre, times .7 for bodies whose hips are lower than that. Short legs that go deeper fold their knees above the hips and turn shorts and hems inside out. The back then leans 26 degrees in all; further, and vests and bibs fold into themselves |
| `pit` in `weights` | `bodies.py` | Way from an arm to the ribs. Cloth on that side of the armpit stays with the chest, so a raised arm doesn't push it out through a life vest |
| `k` for `shorts`, `johns`, `patches` | `bodies.py` | On the two short bodies shorts and long johns follow the shin, which the boot is on too, so a boot never comes up through them. Nugget's knee patches follow the thigh, up under the belly |
| `seat` for `shorts` and `johns`, `leg` for coats | `bodies.py` | `seat` is the share that hangs from the hips: about a third in front, over three quarters behind. A coat's `leg` drops to a quarter behind. Otherwise leg holes gape and a coat's corners swing out in a crouch |
| `playReach`, `Waving` in `Arm` | `CrewFigure.cs` | Where the hand goes. A wave is .64 of the arm's length out and .58 up, and `swing` is .14 of it either way. That stays clear of long hair on the widest head, and within reach |
| `left`, `d` in `blep` | `heads.py` | Metres from each piece of the tongue to its tip. The last 85 mm narrow to a round end, which has to look round when it points at you |
| `.15 * np.maximum(y, 0)` in `goggles` | `heads.py` | How much lower the bathing cap reaches behind, so it meets the short hair |
| `brim` | `CrewFigure.cs` | True under the souwester and the captain's cap, which sit low in front. Eyebrows never rise or tilt there |
| `leg`, `k`, `left` in `weights` | `bodies.py` | Share of a thigh, of a shin, and of the left leg in cloth below the waist. A coat has its own, so its tail neither splits on a step nor goes through the deck |

The numbers marked CrewFigure in `fit.py` are copies of the ones in the game. Change them in both.
Legs bend in `fit.py` as they do in the game. Boots, hems and arms are not measured, so after changing them look at pictures of a crouch and a wave from all sides. The `CrewFit` play test takes
them in the game itself, in an editor with a graphics device. Run `Minnow.Editor.CrewFitScene.Make` first, then each of:

| Test | What it photographs |
|---|---|
| `Minnow.CrewFit.EveryPair` | 90 looks in which every item meets every other, 30 shouting, 60 looking down shouting and 12 crouching |
| `Minnow.CrewFit.Closer` | Crouched legs from four sides, looking down with the mouth closed, and arms waving or held out, for every body and outfit |

Each writes sheets of pictures and `fit.txt` to the folder it logs as "Crew fit captures in". `fit.txt` says who is on each sheet and
counts where two pieces cut through each other. It can't see an outfit that cuts itself, so look at the pictures too.

## Known limits

- First-person hands are still the old gloves and sleeves.
- Each worn piece is its own skinned mesh, about sixteen for one crew member. Merge them if six crew cost too much.
- Arms stretch up to 1.4 times to reach a grip, as the box sleeves do.
- `Freeze` exists on the figure, but no weather calls it yet.
