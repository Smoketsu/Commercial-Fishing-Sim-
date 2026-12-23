# Astra requests waiting to be built

Nate approved these on the prop review page on 21 December 2026. Each block below is the exact text to give `astra.py`. Sizes come from the shapes the models replace, in metres, so hands and moving parts still line up.

Every request ends with the same **finish** paragraph, so separately built pieces look like one machine.

## How to run one

```
python Tools/Astra/astra.py <Name> "<request> <finish>" --tris <budget> --size 2048 --rounds 4 --effort high
```

| Word | Meaning |
| --- | --- |
| `<Name>` | Model name in the tables below |
| `<request>` | Text from the table |
| `<finish>` | The shared paragraph for that group |
| `--tris` | Triangle budget: how much shape detail the model may use |
| `--size` | Texture width in pixels |
| `--rounds` | How many times Astra checks its own pictures |
| `--effort` | How hard Astra thinks |

## Net winch, control stand and boom

Asking for "a net winch" in one go gives one solid lump that cannot turn, and Astra guesses the size. So each moving part is its own request. Build **NetControlStand** first and show it to Nate. Once its paint and wear are right, build the rest with the same finish.

**Finish:** "Part of one set of hydraulic net gear bolted to the deck of a worn aluminium inshore fishing boat. Photorealistic. Heavy welded steel with visible weld beads, bolted flanges and grease fittings. Dark green marine enamel, faded and chalky, chipped through grey primer to rust at edges, bolts and wherever net and hands rub. Moving or dangerous edges have worn safety yellow. Bare steel where rope runs is polished bright. Salt streaks run down from joints. Wet lower surfaces. No lettering, no rope, no net."

| Name | Budget | Request |
| --- | --- | --- |
| NetControlStand | 12000 | Winch control stand, 0.27 m wide, 0.32 m deep, 1.08 m high. A folded steel cabinet on a bolted foot plate, sloped drip lip round the top plate, side access cover with four screws, two hydraulic hoses with crimped fittings entering low at the back, a red mushroom stop button with a steel guard ring at the right of the top, and a slot in the centre of the top where a separate lever will fit. Do not make the lever. |
| NetLever | 3000 | Hydraulic control lever only, 0.235 m high and 0.08 m wide. A 36 mm steel shaft rising from a rubber boot at the base to a worn black grip with a yellow collar. Upright, centred on its base. The square mounting plate and its bolts stay still. The boot, shaft, collar and grip are one moving object named Move_Stick, its origin at the centre of the base, and the boot's skirt reaches 1 cm down inside the plate so no gap opens when it tilts 27 degrees either way. |
| NetDrum | 20000 | Net winch drum only, lying on its side with its axle left to right. 0.74 m along the axle, 0.73 m across the end plates. Two round end plates about 0.55 m apart, each with eight welded spokes and a rolled rim, on a hollow core 0.27 m across. Everything except the axle stays within 0.292 m of the middle, so it turns inside the frame. Axle stubs 0.13 m across sticking out each end. Empty, no net. |
| NetWinchFrame | 15000 | Frame that holds a net winch drum, without the drum. Base 0.96 m wide, 0.74 m deep, 0.18 m high, with two upright side plates 0.27 m wide and 0.08 m thick, their inner faces 0.62 m apart front to back, rising to 1.0 m overall, each with an open round bearing housing 0.136 m across inside, centred 0.84 m above the ground. A hydraulic motor with hoses on the back plate. |
| NetRoller | 5000 | Outboard net roller only, lying with its axle left to right. 0.52 m long, 0.19 m across, steel core with worn black rubber sleeve and one raised rubber rib along its length, short axle stubs. |
| NetBoom | 12000 | Small deck boom. A round post 0.19 m across and 2.61 m high on a bolted foot, with an arm 0.15 m across reaching 0.78 m forward from the top, a diagonal brace below it, a sheave block at the tip and four faded yellow warning bands on the post. No rope or hook. |

**Source pictures for the net gear:** add `--picture Tools/Astra/Sources/TinMinnow.jpg --picture Tools/Astra/Sources/NetWinch.jpg`, and put this before the request: "Picture 1 is our boat: match how its paint has faded, chipped and streaked. Picture 2 is the simple stand-in now in the game: keep its layout and proportions, not its plain surfaces."

The tool centres every model on its base. The later scene step has to move the drum and roller up by half their height, so they turn about their axles.

## Arms

**Finish:** "Photorealistic commercial fishing oilskins, seen from half a metre away in first person. Heavy yellow PVC-coated fabric, wet and slightly glossy, with creases, fish slime, salt marks and grey scuffs on the outer edge."

| Name | Budget | Request |
| --- | --- | --- |
| OilskinSleeve | 10000 | One empty forearm sleeve of an oilskin jacket, standing upright on its wide elbow end. 0.42 m high, 0.19 m across at the elbow, narrowing to 0.14 m at the wrist. Soft compression folds near the elbow, one welded seam along the underside, a white reflective band 25 mm wide near the wrist, and an elastic storm cuff. Open at both ends with real fabric thickness. No hand, no glove. |

The main game's gloves stay. The arm is one stiff piece, as it is now.

## Longline gear

**Finish:** "Part of one commercial longline station on a steel fishing boat. Photorealistic. Marine blue enamel worn to bare galvanised steel on working edges, rust at welds and feet, dried bait and fish scales in corners, salt staining, wet surfaces. No lettering, no rope, no hooks."

| Name | Budget | Request |
| --- | --- | --- |
| LineHaulerWheel | 12000 | Hydraulic line hauler wheel only, lying with its axle left to right, 0.456 m across and 0.49 m along the axle. Two pressed steel discs either side of a shallow rubber-lined drum of 0.198 m radius, with no deep groove, because the game lays the line at 0.221 m, bolted hub, polished where line runs. |
| BaitTable | 15000 | Baiting table, 0.89 m wide, 1.44 m deep, 0.98 m high. Folded stainless top with raised edges, a dark rubber hook rail along the right side with brass slot plates every 0.1 m, four square legs with bolted feet. No lower shelf, because the line tubs stand there. |
| BaitTray | 5000 | Open bait tray, 0.404 m wide, 0.324 m deep, 0.09 m high, with its floor 0.022 m up. Orange fish-box plastic, scratched and stained, with moulded handles and drain holes. Empty. |
| LineControlBox | 8000 | Small hydraulic control box that bolts to the side of the bait table, 0.33 m wide, 0.13 m deep, 0.22 m high. No post. Weatherproof steel box with a sloped face carrying red, yellow and green push buttons with metal guards, with a conduit fitting underneath. A slot on top for a separate lever. No lever. |

## Fish-packing gear

**Finish:** "Part of one fish-processing line on a working boat. Photorealistic food-grade stainless steel with brushed grain, swirling scratches, dents, ground welds and water beads. Blue-green plastic parts are scratched and stained. Fish scales in corners. No lettering, no fish, no ice."

| Name | Budget | Request |
| --- | --- | --- |
| SortingTable | 12000 | Fish sorting table, 0.79 m wide, 0.78 m deep, 1.0 m high to the top of its raised side rails, working surface at 0.9 m. Blue-green cutting-board top, folded stainless side rails, round legs with adjustable feet, cross braces, drain gutter and spout. |
| LiftBasket | 12000 | Round lifting basket for wet fish, 0.46 m across and 0.42 m high. Galvanised steel rings and uprights wrapped with worn rope, yellow-painted top ring, hinged solid base with a trip catch, three lifting eyes on the top ring. No pole. |
| StopPost | 6000 | Emergency stop post, 0.18 m wide, 0.21 m deep, 1.1 m high. Yellow cast enclosure with a red mushroom button on its front face, on a square steel post with conduit and a bolted foot. |

## Lobster trap

This changes the existing model, so it uses `--change` in place of a new request:

```
python Tools/Astra/astra.py LobsterTrap --size 2048 --rounds 4 --effort high --change "Make it look fished hard for years. Vary each slat in width, height and tone. Split and splinter several slat ends, and leave one cracked. Replace the clean nail heads with rusted ones that streak down the wood. Add dried weed caught in the lower gaps, a few barnacles near the base and frayed twine at the entrance. Dull the hinges to stained bronze. Keep the size, the shape and the working parts."
```

## Fish for the packing trays

Nate asked for a realism check on these. Up close the species practice fish fail it: button eyes with a painted white dot, a gill cover drawn as a raised hook, a plank for a mouth, flat card fins that stick out, and coarse stripes for fin rays. They were made to be seen swimming, not held. These two replace them in the trays only.

**Finish:** "Photorealistic freshly caught dead fish, seen from half a metre away in first person. Lying flat on its right side on the ground plane, head toward -Y, back (dorsal side) toward -X, belly toward +X, relaxed and very slightly curved, not swimming. One continuous sculpted body, with no parts that look stuck on. The eye is a flat disc set flush in the socket, clear and slightly domed, black pupil, thin metallic iris, no painted highlight. The gill cover is a thin overlapping plate with a soft shadowed edge, part of the head surface, not a line or a wire. The mouth is a natural closed seam with a thin upper lip and jaw bone. Fins are thin and translucent-looking with fine uneven rays, partly folded against the body, edges slightly ragged, the ones underneath pressed flat. Fine small scales in the bump detail only. Wet film of slime, sharp highlights, natural blotchy colour with soft edges, no hard drawn lines. No tray, no ice, no blood, no hook."

| Name | Budget | Request |
| --- | --- | --- |
| PackingCod | 14000 | Atlantic cod, 0.48 m from snout to tail. Heavy head, upper jaw overhanging the lower, one short thin chin barbel no longer than the eye is wide, plump belly tapering to a narrow tail stalk. Three separate rounded dorsal fins, two anal fins, tail edge almost straight. Small slender pelvic fins on the throat, just ahead of the pectoral fins. Olive to grey-brown back densely freckled with small darker brown spots that fade out down the side, creamy white belly. A pale lateral line, slightly raised, arching over the pectoral fin then running straight to the tail. |
| PackingMackerel | 14000 | Atlantic mackerel, 0.36 m from snout to tail. Firm, slim, spindle-shaped body with a pointed snout and a very narrow tail stalk. Two dorsal fins far apart, the first folded down into its groove, the second small, then five tiny finlets above and five below, and a deeply forked stiff tail. Short pectoral fin set high behind the gill cover. Steel blue-green back with about 25 to 30 irregular wavy near-black bars that stop near the middle of the side, no dark line along the body, pearly silver sides with faint pink and gold iridescence, clean white belly. Skin looks smooth and metallic, scales almost invisible. |

These models already lie flat. When they replace the practice fish, `ProcessingBuilder` must not turn or fold them again.

The mackerel is shorter than today's 48 cm because that is closer to a usual one. These sizes and markings come from general knowledge of the species. Check them against photographs when the models are reviewed.

## No model needed

| Item | Plan |
| --- | --- |
| Fish in packing practice | Uses the detailed cod and mackerel already in species practice |
| Blue Heron surfaces | Worn paint and rust textures on the existing shapes, after its frame rate is measured |

## Shark for Bell Bank

Run with `--size 1024`. The tail is a moving part, so it needs a `build.py` that knows `Move_` names.

| Name | Triangles | Request |
| --- | --- | --- |
| Porbeagle | 3000 | One adult porbeagle shark, 3.0 m from nose to upper tail tip, swimming pose, straight along its length, nose toward -Y, back up. True proportions: stout spindle body, pointed cone snout, five gill slits, large dark eye, mouth closed, long pectoral fins held slightly down, small second dorsal and anal fins, a flat keel each side of the tail stalk, and a crescent tail with the upper lobe a little longer. The first dorsal fin is tall and upright, starts above the pectoral fins, and has a pale patch at its lower rear edge. Players mostly see that fin and the upper tail tip above the water from 5 to 40 m away, and a dark back just below the surface, so spend triangles on those outlines and on a smooth back. Dark blue-grey back, ragged edge to a white belly, wet skin, a few old pale scratches and nicks in the fin edges. No blood, no wounds. The tail is a moving part: one object named Move_Tail with the rear 0.75 m of the body and the tail fin, its origin on the middle line of the body at its front end. Round off its front end and let it reach 5 cm inside the body, so no gap opens when it swings 25 degrees either way. |

## Second round: what is still a simple shape beside the new gear

Once the approved models are in the scenes, these are the plain shapes left next to them. Fish use the packing-tray fish finish above, with their own colours. Everything else uses this one.

**Finish:** "Part of the working deck of a small Atlantic fishing boat. Photorealistic. Marine green enamel worn to bare galvanised steel on working edges, rust streaks at welds and bolts, salt stains, fish scales in corners, wet surfaces. No lettering."

For HaulerStand, HaulerSheave, BrailScoop and LandingWell add `--picture Tools/Astra/Sources/TinMinnow.jpg` and put this first: "The picture is our boat: match how its paint has faded, chipped and streaked."

| Name | Budget | Texture | Request |
| --- | --- | --- | --- |
| PackingHerring | 8000 | 1024 | Atlantic herring, 0.26 m from snout to tail. Slim, deep-sided body pressed flat from side to side, lower jaw jutting past the upper, one small soft dorsal fin at mid length, small pelvic fins directly below it, no finlets, deeply forked tail. Large loose silver scales, a few missing. Blue-green back fading to bright silver sides with a pink sheen, silver-white belly. No spots, no bars, no side line. |
| LandedHalibut | 12000 | 2048 | Atlantic halibut, 1.10 m from snout to tail, 0.48 m wide across the fins, 0.09 m thick. A flatfish lying on its white blind side with both eyes up on the right side of the body, large mouth reaching below the eye, side line arching over the pectoral fin, long fringing fins that are widest at the middle, tail with a slightly hollow edge. Mottled olive to dark chocolate brown, smooth wet skin. Head toward -Y. |
| FishBox | 8000 | 2048 | Closed insulated fish box, 0.64 m wide, 0.42 m deep, 0.33 m high. Scuffed blue-green moulded body with ribs and a recessed hand grip at each end, thick off-white lid 0.04 m high overhanging by 0.01 m, two black rubber latches on the front, a drain plug low at one end. |
| LineTub | 10000 | 2048 | Open longline tub, 0.55 m wide, 0.55 m deep, 0.55 m high. Scuffed blue-green plastic with a thick rolled rim, two rope handles, drain holes. A loosely flaked coil of tan tarred ground line, 8 mm thick, fills it to 0.35 m. The rim is bare because hooks are added separately. No hooks. |
| HaulerStand | 14000 | 2048 | Stand of a small rail-mounted line hauler, without its wheel or lever. The crew stands at the front and the sea is at the back. A bolted foot plate 0.45 m wide and 0.50 m deep, a round post 0.15 m across, and on top a hydraulic motor box 0.36 m wide, 0.2 m high, its top 1.0 m up, reaching from 0.17 m behind the centre to 0.27 m in front of it. On the box top: a slot 0.2 m in front of the centre where a separate lever will fit, and a red stop button in line with it, 0.13 m to the right. A horn cleat on a bracket, 0.26 m to the right of the centre, 1.02 m up, horns pointing left and right. A clamp reaching 0.35 m behind the centre at 1.01 m up, to grip a rail. A braced arm rising from the box to a two-sided fork 0.59 m behind the centre, whose axle hole is 1.23 m up. The fork has a clear gap 0.12 m wide and 0.30 m across for a separate wheel. Two hydraulic hoses. |
| HaulerSheave | 6000 | 1024 | Wheel of a line hauler only, lying with its axle left to right. 0.274 m across, 0.10 m along the axle. Two pressed steel discs with five lightening holes each, and a deep V groove between them lined with black ribbed rubber worn smooth at the bottom. One yellow paint mark on a disc so turning shows. |
| BrailScoop | 12000 | 2048 | Brailing scoop for lifting small fish out of a net, hanging as if from a crane. A round hoop 0.62 m across of 0.036 m yellow-painted steel pipe, 0.42 m above the lowest point. A deep bag of dark green knotted twine below it, modelled as real strands with a mesh about 0.06 m, gathered at the bottom by a rope purse ring. Three ropes rise from the hoop to one steel ring 0.75 m above the lowest point. Empty. |
| LineWeight | 3000 | 1024 | Longline end weight, 0.12 m across and 0.34 m high. A cast iron cylinder with rounded edges, rough rusty casting, chipped yellow paint, and a welded steel eye on top. |
| LandingWell | 12000 | 2048 | Receiving hopper for wet fish, 0.76 m wide, 0.71 m deep, 0.87 m high, open at the top. Folded steel sides on four short legs with bolted feet, a rolled galvanised rim, a smooth floor inside that slopes down to the front. In the front, two outlet openings side by side, each 0.24 m wide and 0.24 m high, centred 0.17 m left and right of the middle and 0.56 m up, with guide rails for separate sliding gates and one shared drip lip. No gates, no fish. |
| FilletKnife | 3000 | 1024 | Fish filleting knife lying flat, 0.39 m long, point toward -Y. Slim flexible stainless blade 0.25 m long with sharpening marks, worn black textured plastic handle. Clean, no blood. |
| CodLoin | 4000 | 1024 | One raw skinless cod loin lying flat, 0.385 m long, 0.12 m wide, 0.044 m thick, thick end toward -Y. Pearly white translucent flesh with soft natural flakes, a faint pink centre line and wet highlights. No blood, no bones. |
| WorkGlove | 8000 | 1024 | One left-hand commercial fishing glove with a hand inside, 0.12 m across the knuckles and 0.25 m long. Orange PVC with a rough textured palm, creases at the joints, scuffed fingertips, slime and scales, short knitted cuff. Fingers toward -Y, slightly curled as if about to grip, palm down. The cuff is closed by a dark disc so nothing hollow shows. |

Herring lie in tens in the well, so theirs is the small budget.

## Blue Heron trawl deck

Four pieces that the trawling work still draws with simple shapes. Forward is -Y in Blender. Use the net gear finish for the first three and the packing fish finish for the last.

| Name | Budget | Request |
| --- | --- | --- |
| DeckPusher | 4000 | Deck pusher for sliding fish across a steel deck, held with both hands. The origin is on the ground between the holder's feet. The blade is 1.5 m wide, 0.22 m high and 0.06 m thick, 0.83 m in front of the origin, and stands on the ground on a dark rubber edge. A braced tube handle rises 1.19 m to a grip bar 0.54 m wide, 0.30 m in front of the origin and 1.15 m high, with worn rubber grips. |
| CodEnd | 12000 | Full trawl cod end lying on deck, 1.7 m wide, 1.9 m long, 0.9 m high, base at 0. A bulging bag of knotted green netting packed with silver fish that press through the meshes, with chafed orange hide rope underneath. The forward end is tied off. The tie is one moving object named Move_Tie. |
| FishHatch | 5000 | Flush barred fish hatch, 1.24 m wide, 1.6 m long, at most 0.04 m high. Heavy steel grating polished by boots in the middle, a chipped yellow edge frame with bolts, darkness below the bars, scales caught in the corners. |
| LooseMackerel | 300 | Very light version of the approved PackingMackerel, 0.31 m long, for up to 48 fish on deck at once. Lying on its side, head toward -Y, origin at the middle of the body, one material. |
| LooseHerring | 300 | The same for an Atlantic herring, 0.26 m long, silver with a blue-green back. |

## Third round: animals still made of plain balls

Not approved by Nate yet. For after Astra's allowance resets on 26 December 2026. Animals only: gear, buildings and boats of simple parts are made by the scripts in `Tools/Quay`, without Astra. Listed by how close the crew gets to them. Sizes are in metres, forward is -Y, and up is +Z.

**Finish:** "Photorealistic wild North Atlantic or Bering Sea animal, wet, with natural colour variation. One continuous sculpted body, with no parts that look stuck on. No blood."

| Name | Budget | Texture | Request | Replaces |
| --- | --- | --- | --- | --- |
| KingCrab | 1500 | 1024 | Live red king crab for a crew to sort by hand, shell 0.19 m wide and 0.17 m long. Spiny domed dark red shell, paler underneath, three pairs of walking legs and one pair of claws, the right claw larger. Legs folded in close, so that the whole crab fits in 0.36 m wide, 0.30 m long and 0.14 m high. Base at 0, one material. | The red balls on the Northbound's sorting table and in her crab baskets (`NorthboundView.cs`), and in the live crab practice (`TankDeck.View.cs`). Up to nine show in each basket, so the budget is small. |
| HarbourSeal | 6000 | 1024 | Harbour seal hauled out on a ledge, 1.5 m from nose to hind flippers, 0.57 m across. Plump body, short front flippers, hind flippers together, grey-brown coat with dark spots and pale rings, large dark eyes, V-shaped nostrils, whiskers. The head and neck are one moving object named Move_Head, its origin 0.45 m ahead of the middle of the body, overlapping the body so no gap shows when it turns. | Harbour seals in `InletArt.Animals.cs`, body and head made of balls. |
| HarbourPorpoise | 4000 | 1024 | Harbour porpoise, 1.7 m from snout to flukes. Stout body, blunt head without a beak, small triangular back fin, dark grey back fading to pale belly. The tail flukes are one moving object named Move_Flukes, its origin at the narrow end of the body, overlapping it. | The two porpoises in `InletArt.Animals.cs`. |
| MinkeWhale | 5000 | 2048 | Common minke whale, 8.5 m from snout to flukes. Slim body, pointed flat head with one ridge, small hooked back fin two thirds of the way back, white band on each flipper, throat grooves. Move_Flukes as for the porpoise. | The minke in `InletArt.Animals.cs`. It is about 13.6 m long today, too long for a minke, so its motion scale changes with it. |
