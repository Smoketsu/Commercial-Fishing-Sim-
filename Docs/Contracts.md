# Generated contracts

Contract one is always the same. From contract two, the game writes three offers for the crew to choose from. This page is for anyone adding a region, a fish or a threat.

**Status:** a company that clears contract one goes on, and its captain signs one of three offers at the desk each time. The first six regions are open: Gull Inlet from contract one, then Bell Bank, Needle Sound, [Ice Strait](Ice-Strait.md), the White Shelf and [The Sounding](Sounding.md), one more with each contract up to six. The White Shelf is offered only to a company that owns the Northbound or can buy her. The campaign has no end. Bell Bank herring jobs for Tin Minnow's net can have [sharks](Sharks.md). Ice Strait contracts have freezing weather, which puts ice on the boat.

**Turn it off:** set `Career` to false in [Payday.cs](../Assets/Minnow/Core/Payday.cs). Ordinary companies then stop after contract one, as before. A company already past it still opens and goes on.

## How an offer is made

`Contracts.Offers` uses the company's saved id and the contract number as its seed. Every computer gets the same offers, and they are the same after a reload.

1. List every open region with every catch it holds, and drop those the company has no gear for and cannot buy gear for.
2. Pick three. The first needs no purchase. The second prefers a new region, and both prefer a new fish.
3. Give each one 2 to 4 days, weather from the region's list, and at most one threat.
4. Set the quota from the design's curve: $1,200, $1,600, $2,300, $3,200 and $4,400 for four crew and three days, then 10% more each time. Crew size changes it as before, and so does the number of days. Crab contracts ask three times the curve (`CatchPlan.Ask`), because crab pays far more a day than what the curve was drawn for.
5. Lower the quota if it is above seven eighths of what the gear brings on good days in that region. Contract one asks up to 87% of a full Tin Minnow, so no offer asks for a larger share than that. This changes no price.

Only the fish the buyer asked for counts toward the quota. Everything else is still paid, and the money is the company's. So pollock from the rods earn cash on a herring job, but bring its quota no nearer. Three places say so:

- The card of the job: "Herring: sell $1,120 in 3 days", and "Only herring counts" beside it between the days.
- The summary at sea, while Tab is held: "Target: only herring counts".
- The PAY tab after a sale: "Other fish, not counted", with the dollars.

In contract one every fish counts, so a new crew can't go wrong with its first catch, and its card says "Any fish". A contract signed before this rule keeps the old one to its end, because a signed contract never changes. Its card says "Any fish" too.

`Day` in `CatchPlan.All` is therefore the money one good day brings **in that fish**. It went down for the gear that needed other fish beside it, and the quotas with it:

| Gear | Day before | Day now | Why |
| --- | ---: | ---: | --- |
| Rods, mackerel or pollock | $600 | $450 | About a quarter of what a rod lands is another kind, see [More fish](More-Fish.md) |
| Longline, cod or halibut | $640 | $320 | Two boxes. The other $320 were rod fish |
| Gillnet, cod | $640 | $400 | The middle of [what a script catches](Gillnets.md) |
| Gillnet, pollock | $600 | $450 | Nets and rods together |

These are estimates, not measured with players. The quota is never above seven eighths of them.

A player who sails alone with the [hired deckhand](Deckhand.md) gets the same offers and quotas as a crew of two.

The desk keeps the offers made when the last contract was cleared, so buying gear does not reshuffle them. An offer the company can no longer fish, for example after spending the money it needed, gives way to a new one. The new one then stays too, with its days, weather and quota, while the crew goes on shopping.

### Pay for new offers

The captain can press **New offers** under the large card to replace all three. It costs company money: $100 for the first time on a desk, then $100 more each time ($200, $300 and so on). The next contract starts at $100 again. It can't be undone.

Jobs the crew has seen least often on this desk come first, so paying brings other jobs while there are any. The first one still needs no purchase, and the rules for regions, quotas, weather and threats are the same as for the free offers. A company that only owns the Northbound can only fish crab, so one of its three jobs may come straight back.

| Name | Where | What it means |
| --- | --- | --- |
| `Reroll` | Commercial.cs | Number 255 in place of an item, so the fee is saved like an order of gear. It is not in the list of gear, and no shop shows it. `Purchase.Reroll` is true for such an order |
| `RerollStep` | Commercial.cs | $100: the first price, and how much each further one adds. Change the price here. Saves are checked against it, as they are against the price of gear. So once players have this button, a change must also let `ValidateOrders` take the old price |
| `MostRerolls` | Commercial.cs | 240 in a whole career, because the save counts all orders in one byte. After that the button is gray |
| `RerollPrice(day)` | Commercial.cs | The next price. `day`: days fished when the last contract was cleared |
| `RerollCost`, `CanReroll` | Payday.cs | The price now, 0 when there is nothing to replace, and whether the button works |
| `Reroll(actor, revision, quoted)` | Commercial.cs | The host's check. `actor`: who asked, who must be the captain. `revision`: the books they saw. `quoted`: the price they saw, in dollars |
| `Offered(b)`, `offered`, `offeredTo` | SeaTrial.Jobs.cs | The offers the desk draws, kept until the next report instead of worked out several times a frame. `b`, `offeredTo`: the books they are for |
| `PortAction.Reroll` | Payday.cs | The order a guest sends when they are captain. `A` is the price |
| `seen` | Contracts.cs | Offers of this contract that were paid to be replaced. `past` is how many, and mixes up the shuffle. `Shown` counts how many of them were the same fish in the same region |
| `ValidateOrders`, `gear`, `fees`, `desks` | PortCodec.Commercial.cs | Checks the orders of a save, and of the books a guest gets. `gear`: everything that is no fee. Each must be known to the shop, and bought only once. `fees`: all of them, at most 240. `desks`: the days on which offers lay on the desk, because a fee is only allowed then |

Some offers need gear the company does not own yet. The captain buys it first and signs then. The host refuses the signature until the gear is there.

Between the days of a signed contract, the shop does not sell a boat that would leave the company without gear for it. For example, both big boats leave Tin Minnow's tuna rods ashore, so they wait until a tuna job is done. The shop then says "Finish this contract first".

A company keeps its gear, money, crew and training from one contract to the next. Missing a quota still ends it.

## Saves

- A company that clears contract one gets commercial books: its shop, its orders and its past contracts. Until then its save has none of these.
- Older saves open, including finished companies, which can now go on. Nothing in the file changes until the crew acts.
- An older build cannot open a company that is past contract one. Back up saves before trying an older build.
- Every contract is saved whole, so changing the generator later never changes a signed one.
- Paying for new offers is saved as an order with the number 255 and changes no mark. A build from before it opens every save in which nobody has paid, and refuses the others.
- Saves past contract one have new marks since only the contract's fish counts, `CFYD` and `CFYZ`. Saves with the older marks open as before. Builds up to version 49 refuse the new ones, because they would count every sale.

## Add a region

1. Add a number at the end of `RegionId` in [Region.cs](../Assets/Minnow/Core/Region.cs).
2. Add its row to `Region.All`. Leave `Open` false until a crew can sail there.
3. Write its water as an `IPracticeWater`, as [BellWater.cs](../Assets/Minnow/Core/BellWater.cs) does. Keep the pier at `Harbor.Berth`.
4. Add its line to `Fill` in [Region.Water.cs](../Assets/Minnow/Core/Region.Water.cs).
5. If the water file uses types from `Grounds.cs` or `BellWater.cs`, exclude it in `Tools/Operations/Operations.csproj`, which builds an older `Grounds.cs`.

`Region.Use(id)` moves the main game there. Depth, coast, swimmers, schools and the chart follow it.

In the company game the contract picks the region. The host switches as the trip starts, and guests switch when they get the news. When the trip is over, everyone is back in Gull Inlet, where the crew walks the quay and shops (`SeaTrial.Waters`). Leaving the game also goes back there. A guest can see the wrong coast for a moment as a trip starts or ends, when that news arrives just before the boat's new place. It corrects itself and changes no rule.

6. Give the region its scenery in [SeaTrial.Region.cs](../Assets/Minnow/Runtime/SeaTrial.Region.cs), next to Bell Bank's. Land needs collision shapes there. Reefs, buoys and the map's edge do not: the host turns the boat away before any part of the hull reaches them, as long as the water's `Bare` counts them.
7. Set `Share` from the sailing time, so quotas fit the shorter day.

## Bell Bank

- Herring only, so it is offered to companies that own a net or the Blue Heron, or can buy one.
- Three herring schools of 32 lie on the way out: Quay reach, Middle sound and Pair approach, about 50 seconds, 1 minute 40 and 2 minutes from the quay at 4.6 m/s. The two big grounds, West lip and Outer rib, are 5 minutes 40 and 6 minutes 20 out. Middle lip and Outer edge, added later, are about 4 and 6 minutes out. This is worked out from the chart, not measured with players. `Share` is still 50, from when only the far grounds held feeding herring.
- In `BellWater.Open`, `Far` is the number of herring grounds the practice already had, and `first` is the number of the first school near the quay. The practice does not get the near schools.
- Its feeding herring stay within 23 m of their charted grounds. In the separate practice they roam further and swim too fast for Tin Minnow's net. The practice is unchanged.
- `BellArt` draws the land, town, sea stacks, lighthouse and buoys, here and in the practice. `BellPort.Gear` keeps the quay's working surface, crane and yard. Shores and depths still come from `BellWater`, so routes and fishing grounds are unchanged. The lighthouse beam in the night practice still stops at the older hills. The practice's sky, fog and night return are not used.
- Open **Minnow → 1 Generate and open Sea Trial** again to give the coast and quay their textures. An older scene shows flat colours.

## Needle Sound

- Cod only, so it is offered from contract three to companies that own the longline kit or can buy it. The Blue Heron's net cannot catch them, so her crews are not sent here.
- Eight cod grounds. The nearest is 190 m from the quay. Three of them also have a few halibut, which are protected here and go back alive, see [Fish places](Fish-Places.md). Mackerel for the rods sit beside them. `Share` is 90, worked out from the chart, not measured with players.
- A scripted crew sets and hauls one line on every ground in `Tools/Longline`.
- The map is data: [NeedleSound.cs](../Assets/Minnow/Core/NeedleSound.cs) lists coasts, needles and grounds, and [ChartedWater.cs](../Assets/Minnow/Core/ChartedWater.cs) turns any such list into water. A new region can use it instead of writing its own water.
- [NeedleArt.cs](../Assets/Minnow/Core/NeedleArt.cs) builds the cliffs, needles, lighthouse and works from the same map, so scenery and shore cannot drift apart. Dark columns that lean, curve and break off fill the lower half of the two harbor walls. Heavy rough rock hangs over them, with bays, three sea caves and grass on top. Farther out, columns form a lower band, as on Staffa. Other stretches and the island are steep, bare brown rock, broken into slabs and ledges under a grass cap, as on Heimaey. On the mainland that rock steps back in bays with beaches or low rock at the foot, and three deep gullies cut it from top to bottom. The charted shore stays where it was, and every loose stone lies fully inside it. The needles have ledges, clefts and bird stains, after Stac Lee and Súlnasker, and the birds around them are still scenery. The whole coast is 398,000 triangles; keep it under 400,000. The columns have a fixed share, and loose rocks fill whatever is left, so detail added elsewhere leaves fewer of them. The same file paints its 32 surfaces, which are baked when the scene is generated, so **generate the scene again** or the coast stays plain grey. Astra designed the coast, working from photos of both places.

## White Shelf

- Open. Its pier stands where Gull Inlet's quay does, 5 cm lower, so `showHarbor` in [SeaTrial.cs](../Assets/Minnow/Runtime/SeaTrial.cs) hides that quay here, as in Ice Strait and The Sounding.
- King crab only, from contract five, for companies that own the Northbound. Every trip has the rough weather. A steady swell outside the harbor is not built.
- The map is data in [WhiteShelf.cs](../Assets/Minnow/Core/WhiteShelf.cs), on top of [ChartedWater.cs](../Assets/Minnow/Core/ChartedWater.cs). The three crab grounds are about 700, 1,210 and 1,490 m from the quay in a straight line. `Share` is 80, estimated from those distances, not measured with players.
- A circle of 250 m around `WhiteShelf.Lantern` stays empty for a drifting light that comes later.
- [WhiteShelfArt.cs](../Assets/Minnow/Core/WhiteShelfArt.cs) builds the snowy hills, cliffs, sea stacks and the working harbor from the same map. [WhiteShelfScans.cs](../Assets/Minnow/Core/WhiteShelfScans.cs) puts scanned rock on the cliffs and shores: seven free models from Poly Haven, named in [scans.txt](../Assets/Minnow/Art/WhiteShelf/scans.txt). The whole coast is 391,998 triangles; keep it under 400,000.
- Snow on the scanned rock is HDRP's own LayeredLit shader, set up in [ShelfSurfaceBake.cs](../Assets/Minnow/Editor/ShelfSurfaceBake.cs). Each corner says how much snow lies there, cracks get a little more, and noise frays the edge. Fine rock grain is the same material's detail map.
- Four lights without shadows stand for the sixteen lamps on the masts.
- Open **Minnow → 1 Generate and open Sea Trial** again to get the scenery's textures and scans. An older scene shows flat colours and plain rock.

## Kit for the contract

The herring grounds of Gull Inlet are stocked on trips with Tin Minnow's net and on every trip of the Blue Heron.

Signing a contract fits the kit its fish needs, when the company owns it: the net for herring, the longline for halibut, the [gillnet](Gillnets.md) for pollock, and for cod the gillnet or the longline, whichever was bought last. The captain can change it at the desk between days, and that pick lasts until the contract ends. A reload forgets the pick, so the desk also offers the change before a day is replayed.

A [squid](Squid.md) contract always goes out at night on Tin Minnow with the jigging gear, and a [tuna](Tuna.md) contract by day with the heavy rods, so there is no kit to pick (`OwnGear`). Neither is offered to a company with a bigger boat. [Skipjack](Poles.md) is for the Blue Heron only, which brings her poles. No desk offers it until Noio Bay opens.

## Add a catch

Add a row to `CatchPlan.All` in [Contracts.cs](../Assets/Minnow/Core/Contracts.cs), and the fish to each region that holds it. `Day` must be what a normal crew can really bring home, because quotas are set from it.

[Shrimp](Shrimp.md) and [scallops](Scallops.md) came in this way. A new row changes which three offers a company finds on its desk, because offers are drawn from the whole list. A contract already signed does not change. A build from before shrimp cannot open a save with a shrimp contract or shrimp in the hold.

## Add a threat

Add a number at the end of `ThreatKind`, and a `ThreatRule` to the regions the design gives it. Leave `Ready` false until it works in the main game. If only some gear can meet it, say so where `Contracts.Offers` picks the threat, as it does for sharks. `PortTransition` in SeaTrial.Payday.cs starts it at departure.

## Names and values

| Name | Where | Meaning |
| --- | --- | --- |
| `Region.Id`, `Code`, `Name` | Region.cs | Number used in saves, fixed text name, and the name players see |
| `Region.From` | Region.cs | First contract that may go there |
| `Region.Open` | Region.cs | False keeps the region out of the offers |
| `Region.Fish`, `Weather`, `Threats` | Region.cs | What its contracts can ask for or meet |
| `Region.Share` | Region.cs | Percent of a Gull Inlet day's catch left after the longer run |
| `Region.Fend`, `Shoal` | Region.cs | Turns the boat away from shores and hazards, and when to warn on screen |
| `Region.Bare`, `BellWater.Bare` | Region.cs, BellWater.cs | Metres to the nearest reef, buoy or map edge, which have no collision shape. The boat's middle stays 6.3 m off them in Tin Minnow and 10 m in the Blue Heron, so no part of the hull reaches them |
| `BellPractice.Visit`, `Present` | BellPractice.Visit.cs | Builds Bell Bank's coast for the main game, and moves its buoys, bells and quay |
| `BellPractice.Prepare`, `drawing`, `Forget` | BellPractice.Visit.cs | Works `BellArt` out on another thread when a job there is on the desk, the work under way, and dropping it unused |
| `BellSurfaceBake.FadeShine` | BellSurfaceBake.cs | Turns on HDRP's Specular Fade for the whole project when the scene is generated, so grass with a black `_SpecularColor` has no shine |
| `BellArt.Surfaces`, `Lamp` | BellArt.cs | Names of the coast's textures, and the one that glows |
| `BellArt.Pieces`, `Lighthouse`, `Buoys` | BellArt.cs | Triangles of the coast, the tower and the two buoys, one piece for each surface. Points in metres, three for each triangle |
| `BellArt.Maps` | BellArt.cs | Draws one surface's colour, normal and mask pictures, `Size` pixels wide |
| `BellPort.Gear` | BellPort.cs | The quay's working surface and yard, without the hills and buildings. The crane comes from `BellBuilder.Yard` |
| `BellPractice.Draw`, `walls` | BellScenery.cs | Turns `BellArt` pieces into meshes, and the unseen walls that stop boats at the shores |
| `NeedleSound.Map`, `Pier` | NeedleSound.cs | The region's water, and its pier outline |
| `WhiteShelf.Map`, `Crab` | WhiteShelf.cs | The region's water, and its three crab grounds |
| `WhiteShelf.Lantern`, `LanternRoom` | WhiteShelf.cs | Middle and radius, in metres, of the water kept free for a light that comes later |
| `Region.Crab`, `CrabGround.All` | Region.cs, NorthboundShip.cs | Crab grounds of the region, null in Gull Inlet, and the list in use. Every region with crab has exactly three |
| `ChartedWater.Land`, `Stacks` | ChartedWater.cs | Coast outlines, and round rocks with `Radius` at the waterline and `Tall` above it, in metres |
| `ChartedWater.Bottom`, `Herring`, `Banks` | ChartedWater.cs | Longline, net and rod grounds. The first of each list is the easiest |
| `ChartedWater.Floor` | ChartedWater.cs | Depth away from the shores, metres |
| `ChartedWater.Clearance`, `Shore` | ChartedWater.cs | Metres to the nearest coast, rock or chart edge, and the same without the edges |
| `NeedleArt.Pieces` | NeedleArt.cs | Scenery meshes. Each has a `Surface`, and `Points`, `Normals` and `Uv` with three entries for every triangle |
| `NeedleArt.Surfaces`, `Maps`, `Lamp` | NeedleArt.cs | Names of the 32 textured surfaces, the maker of one surface's colour, normal and mask maps, and the colour that glows |
| `NeedleArt.Rim` | NeedleArt.cs | A needle's outline for its wall |
| `SeaTrial.needleSurfaces` | SeaTrial.Region.cs | The baked materials, in the order of `NeedleArt.Surfaces` |
| `NeedleView.Visit` | NeedleView.cs | Builds the coast in the game, with walls that stop boats and swimmers |
| `SeaTrial.needle` | SeaTrial.Region.cs | Needle Sound's coast once it is built. Hidden between trips and shown again, so only the first trip there builds the meshes |
| `CoastView.Paint`, `Part`, `Shape`, `Wall` | CoastView.cs | What both coasts share: lamp and plain materials, one piece of scenery, a mesh from triangle corners, and an unseen wall round an outline |
| `WhiteShelfArt.Pieces` | WhiteShelfArt.cs | Scenery meshes, as in `NeedleArt.Pieces`. Scanned rock also has `Cover`, the snow on each corner from 0 to 1 |
| `WhiteShelfArt.Surfaces`, `Scan`, `Maps`, `Lamp` | WhiteShelfArt.cs, WhiteShelfScans.cs | Names of the 29 generated surfaces, the name of the scanned rock's, the maker of one surface's three maps, and the colour that glows |
| `WhiteShelfArt.StackWall`, `StackFace` | WhiteShelfArt.cs | Shape of a sea stack: the wall's distance from its axis by bearing and height, and one triangle of it with its rock and snow |
| `WhiteShelfArt.LampPoints` | WhiteShelfArt.cs | Middles of the floodlights' glass, four for each mast in turn |
| `new WhiteShelfArt(scans)` | WhiteShelfArt.cs | `scans` is Scans.bytes as numbers, or null for plain rock |
| `CoastSurfaces.materials`, `scans` | CoastSurfaces.cs | The White Shelf's baked materials, in the order of `WhiteShelfArt.Surfaces` with the scanned rock's last, and the scans' shapes. The Sounding and Bell Bank have kits like it, without scans. Bell Bank's holds `BellFinish.Kinds` first, then `BellArt.Surfaces` |
| `CoastSurfaces.pier`, `BellPractice.pier` | CoastSurfaces.cs, BellYard.cs | Prefab with the detailed front of Bell Bank's pier, made by `BellBuilder.Pier` from Gull Inlet's quay models. It also holds the port's decals: sign lettering, painted lines, rust, cracks and dirt. `Tools/BellDecals/draw.py` makes their pictures. Beyond about 250 m `BellArt`'s simpler front shows instead. The laid-up seiner in the yard, `LaidUpSeiner`, is part of it too and stays visible from afar |
| `DockHand` | DockHand.cs | A harbor worker drawn with the crew models: `Hire` dresses one, `Close` says when to draw it, and `Take` puts hips, feet and hands where the harbor's motion wants them. Farther than 45 m, or 20 m on Low graphics, the simple shapes stand in. A model on show stays for 2 m more |
| `RopeTube`, `InletMotionSet.Rope` | RopeTube.cs, InletShift.cs | A round rope drawn through moving points, with a surface that runs along with it. `Rope` lays Mac's line from the water over the roller, through both fists and onto the coil. `ShipView.Hang` uses the same tube for the mooring lines and the anchor rope. `ShipView.Mooring` runs from the boat's own cleats or bitts and ends in a loop round the bollard or post; `eye` in `Hang` is that loop's radius in metres. |
| `BellBuilder.Yard`, `BellShift.Tub` | BellBuilder.cs, BellShift.cs | The detailed gear on Bell Bank's concrete, part of the pier prefab, and how high its lifted tub `FishTubSling` hangs when it is down. The prefab's `IceCart` is rolled along `BellShift.Cart` by `BellPractice.PoseShift`, with wheels of radius `BellShift.Wheel` |
| `BellShift.Body`, `Piece.Who` | BellShift.cs | Where each Bell Bank worker's joints are, and which simple shapes are theirs |
| `InletView.closet`, `InletView.Outdated`, `InletMotionSet.Flesh` | InletView.cs, InletShift.cs | Crew models for Sol and Mac, whether the scene is too old for them, and which of their simple shapes hide while the models show |
| `CoastSurfaces.Folder` | CoastSurfaces.cs | Where the kits lie inside a Resources folder, each named after its `RegionId`. They are not part of the scene, because a scene loads all its textures at the main menu |
| `SeaTrial.Kit`, `Ask`, `kits` | SeaTrial.Region.cs | A region's kit, which waits until it is loaded, the start of loading it in the background, and the kits asked for so far |
| `TrialBuilder.CoastKit`, `KitPath` | TrialBuilder.cs | Saves a kit when Sea Trial is generated, and where it lies |
| `SceneAgeCheck.Painted` | SceneAgeCheck.cs | Whether a region's kit is complete. A build stops when it isn't |
| `ShelfView.Visit` | ShelfView.cs | Builds the coast in the game, with walls and four floodlights |
| `ShelfView.Grain` | ShelfView.cs | Width of one repeat of the fine rock grain, metres |
| `WhiteShelfArt.Maps.Ripple` | WhiteShelfArt.cs | Height of the wind ripples in every snow surface, as a part of the full field |
| `ShelfSurfaceBake.Shade` | ShelfSurfaceBake.cs | Tint of all snow, set for the game's midday sun |
| `ShelfSurfaceBake.SnowWidth` | ShelfSurfaceBake.cs | Width of one repeat of the snow on scanned rock, metres |
| `CoastView.Shard` | CoastView.cs | One mesh to be, made on another thread: `Surface`, `Points`, `Normals`, `Uv` and the tangents `Along`. Unity took seconds of the arrival frame to work the tangents out at Needle Sound and Ice Strait |
| `[NEEDLE]`, `[ICE]` log lines | NeedleView.cs, IceScenery.cs | In development builds and the Editor: seconds that the first arrival waited for the shapes, and then took to build the coast |
| `NeedleArt.Washed`, `wash`, `washSplits` | NeedleArt.cs | Draws a face with its part below the wet band's top (`wash`, metres at a point) in wet rock. `washSplits` counts the triangles this adds, which the fallen rocks' allowances leave out |
| `CoastView.Raise` | CoastView.cs | Makes a coast (`title`: its name, `build`: fills it in), and removes it again if that fails |
| `NeedleView.Forget`, `ShelfView.Forget`, `SoundingView.Forget`, `IceScenery.Forget` | NeedleView.cs, ShelfView.cs, SoundingView.cs, IceScenery.cs | Drops scenery that was worked out but never built, when the game scene closes |
| `NeedleView.Prepare`, `ShelfView.Prepare`, `drawing` | NeedleView.cs, ShelfView.cs | Starts working the scenery out on another thread, and that work until the coast is built |
| `SeaTrial.Expect` | SeaTrial.Region.cs | Calls `Prepare` for a region on the desk or in the contract, unless its coast is already there |
| `SeaTrial.shelf` | SeaTrial.Region.cs | The White Shelf's coast once it is built, kept like `needle` |
| `SeaTrial.coast`, `coastOf` | SeaTrial.Region.cs | The coast on show, and the region it was built for |
| `SeaTrial.coastRetry` | SeaTrial.Region.cs | When a coast that failed to build may be tried again, 5 s later. 0 otherwise |
| `Commercial.KitFor` | Commercial.cs | The kit for a contract's fish, or the captain's last pick |
| `SeaTrial.railChoice`, `NextRail` | SeaTrial.Payday.cs | The captain's pick, null until there is one, and the kit that will be fitted next. With both big boats it stands for the boat: `Drum` is the Blue Heron and `None` the Northbound. Host only |
| `SeaTrial.KitPick` | SeaTrial.Desk.cs | The captain's button to change the kit |
| `Contracts.Most` | Contracts.cs | The most a contract may ask for one gear, place and length |
| `Contract.Strict` | Contracts.cs | True when only the contract's own fish counts toward the quota. False for contract one and for contracts signed before this rule |
| `CatchPlan.Day` | Contracts.cs | Dollars one good day brings in the plan's own fish at fresh prices |
| `Receipt.Other`, `Credit` | Payday.cs | Dollars of a day's sale from other fish, 0 where every sale counts, and the dollars that count toward the quota |
| `Receipt.Sort(fish,hold)` | Payday.cs | Works out `Other` at the sale. `fish`: what the contract asks for. `hold`: the rod fish that were sold. Every box, and the tub, is rounded to whole dollars by itself, as in `Gross`, so fish in one box never change what another counts |
| `CatchHold.Worth(kind,i)`, `InTub(sort)` | FirstFish.cs | Cents that the rod fish of one kind bring in latched box `i`, or in the tub with `i` equal to `Slots`, and those of one sort in the tub |
| `CatchHold.batches`, `mackerel`, `pollock` | FirstFish.cs | What each latched box brings with all its fish, with its mackerel and with its pollock: six amounts of ten bits, in half dollars. A pelican's theft only touches the box it comes from. With several kinds in that box each loses its share, rounded down to half a dollar |
| `CatchHold.StoredCents`, `Cents(amounts,i)`, `With(amounts,i,cents)` | FirstFish.cs | The worth of all latched boxes, worked out from `batches`. Reads amount `i` of one of the three fields, and returns the field with a new amount |
| `CFYD`, `CFYZ`, `strict` | PortCodec.Commercial.cs, PortCodec.cs | Marks of saves and reports that hold `Strict` and `Other`: an ordinary company past contract one, and a test company. `strict`: whether the file being read has one |
| `TestFill(pollock)` | TestCompany.cs | The test menu and the scripted campaign fill the chest with mackerel, or with pollock for a pollock job |
| `LooseSave`, `AnyFish` | ContractScenarios.cs, CareerScenarios.cs | A save of version 49 in the middle of a herring job, and the helper that gives a job the old rule in checks about money and days |
| `Region.Now` | Region.cs | Region the main game is in |
| `Region.Coast` | Region.cs | Metres to the nearest shore. Null in Gull Inlet |
| `Region.Water` | Region.Water.cs | The region's water. Null in Gull Inlet |
| `ThreatRule.Kind`, `Fish`, `Ready` | Region.cs | The threat, the only contracts that meet it, and whether it is finished |
| `CatchPlan.Fish`, `Gear` | Contracts.cs | The fish, and the gear's name |
| `CatchPlan.Day` | Contracts.cs | Dollars from one good day at fresh prices |
| `CatchPlan.Ask` | Contracts.cs | How many times the curve a contract asks: 3 for crab, 1 for everything else. `Day` still limits it |
| `CatchPlan.Buy`, `Heron` | Contracts.cs | Gear or boat to buy first, and whether it needs the Blue Heron |
| `Contract.Region`, `Fish`, `Days`, `Target`, `Weather`, `Threat` | Contracts.cs | What the crew signs |
| `Contracts.Desk`, `PlanFor` | Contracts.cs | Offers as the crew sees them after shopping, and the gear this company would use for one |
| `Commercial.Strands(b, item)` | Commercial.cs | Buying `item` now would leave company `b` without gear for the fish of its signed contract, while money is still owed on its quota. `Offered`, which the host and the shop both ask, is then false |
| `Company.LockerOpen` | Payday.cs | Crew may train and buy their own gear: before the first trip, between days, and between contracts |
| `Company.Equipped(offer)` | Payday.cs | The company owns gear that can reach this offer's quota, so it can sign |
| `Payday.MaxWage` | Payday.cs | 10,000, the most dollars one person can be paid for a day |
| `Payday.TestStartLimit` | TestCompany.cs | 2,000,000, the most dollars a test company may have begun with, counting money added later |
| `Company.Contract`, `Offers()` | Payday.cs | The job being worked, and the ones on the desk once it is cleared |
| `Payday.Career` | Payday.cs | The one switch. False ends ordinary companies after contract one |
| `Payday.Depart(offer)` | Payday.cs | Which offer to sign, counted from 0. The desk sends it in `PortOrder.Seat` |
| `Commercial.signed`, `Archived` | Commercial.cs | Contracts finished so far, and the days they took |
| `Commercial.LastPeriod` | Commercial.cs | 255, the last contract a save has room for |
| `PortCodec.OpenBooks`, `BooksId` | PortCodec.Commercial.cs | Gives an ordinary company its books, and works out their id so the offers stay the same |
| `CFY6`, `CFYU` | PortCodec.Commercial.cs | File marks of saves that hold whole contracts, for ordinary and test companies. Newer ones also say [who was hired](Deckhand.md) |
| `Contracts.Offered`, `Shortest`, `Longest` | Contracts.cs | Offers on the desk, and fewest and most days |
| `Contracts.DaySeed` | Contracts.cs | Picks a day's seed so its squall suits the weather |
| `IPracticeWater.Clearance`, `Open`, `Banks`, `Bottom`, `Herring` | BellWater.cs | Distance to shore, the day's schools, chart names, and longline and net grounds |

| `CatchPlan` | Dollars a day | From |
| --- | --- | --- |
| Rods, mackerel | 600 | Six boxes of four at $25 |
| Rods, pollock | 600 | The same boxes and price as mackerel. An estimate, because a pollock takes longer |
| Net, herring | 900 | Two full sets of 12 at $37.50 |
| Longline kit, cod or halibut | 640 | An estimate. The scripted crew landed 15 fish in six sets, so two boxes of cod and four of rod fish |
| Gillnet, cod | 640 | The longline's number, until prices are balanced. One scripted person lands $520 to $880 a day in Gull Inlet |
| Gillnet, pollock | 600 | The rods' number. The net alone lands $75 to $350 a day in Gull Inlet, so the rods make up for it |
| Blue Heron, mackerel | 1,200 | Twelve boxes, from when her hold took no more. It now takes 96, and the contracts stayed as they were |
| Blue Heron, pollock | 1,200 | The same |
| Blue Heron, herring | 1,800 | The same |
| Northbound, king crab or Jonah crab | 6,000 | Three baskets of 80 at $25. An estimate: [two scripted players](Northbound-Working-Boat.md#what-a-day-brings) who never miss land three or four on the White Shelf and six or seven in Gull Inlet. It was 1,000 while four baskets at $250 were all she could bring |
| Blue Heron, shrimp | 1,200 | An estimate: eight boxes at $150. Sorting takes time, so not the full twelve |
| Blue Heron dredge, scallops | 1,200 | Eight boxes at $150. Two scripted players land a full hold of twelve in one landing of 6.8 minutes, walking not counted |
| Blue Heron poles, skipjack | 900 | Six boxes at $150. Two scripted players land $676 to $938 a day |
| Tuna rods and harpoon, tuna | 600 | One fish. A scripted crew of four lands $720 a day in 14 minutes |
| Jig lines at night, squid | 600 | A scripted crew of four lands $900 in 14 minutes and never misses, so a real one is given less |

| `TripWeather` | Meaning |
| --- | --- |
| Unsettled | As before: a squall on four days in five |
| Fair | No squall |
| Rough | A strong squall every day |
| Freezing | Unsettled, and spray freezes to the boat |

## Checks

`dotnet run -c Release --project Tools/Checks -- only Contract`, `only Region` and `only Career`. The last one opens four real saves from the version before this, plays 30 contracts in a row, and runs `CareerWhole`.

`CareerWhole` plays one ordinary company with two, four and six crew from its first day until it has cleared a contract in both the White Shelf and The Sounding. It buys the net, the Blue Heron and the Northbound, and the crew of four also the longline kit. Together the three crews work all six regions. Each company pays everyone $25 a day, uses the lockers, and reopens the save after every step. On the first day of each job a scripted crew really catches fish of the kind the contract asks for. Tin Minnow's rods and longline use a ready-filled chest instead. The rest of each day is topped up to seven eighths of `CatchPlan.Day`, the most any contract asks. It does not test sailing time, or anything drawn by Unity.

| Name in `CareerRun` | Meaning |
| --- | --- |
| `cleared` | Regions where this company has finished a contract |
| `line` | True while the crew of four still has to work Needle Sound with the longline, so it buys no boat the kit does not fit |
| `152` in `crew` | Part of every scripted player's profile, which decides the offers. If the offers change and a job is never worked, try other numbers |
| `least` in `HeronShipScenarios.Work` | Fish the Blue Heron's net must take from the school. 8 in her own checks, 6 in a career, where the school of the day may be a loose one |

### The campaign in Unity

`CampaignSmoke` in the Play Mode tests plays the whole campaign in the real game, about ten minutes. One player starts a test company at contract one with $200 and gets nothing for free. It sails, sells, pays, shops and signs through the same orders as the desk, until every region, every boat and every kind of job has been worked, and then three contracts more. It closes and opens the save after every contract, and once at sea in each region. Only the fishing is skipped: the day's catch is put in the hold. It does not test a second player ([the campaign case](CrewTests.md) does), or whether the fishing itself is fun or fair. It needs the walkable Northbound and a freshly generated Sea Trial scene. Look for `[CAMPAIGN]` in the log.

| Name | File | Meaning |
| --- | --- | --- |
| `Wage`, `Most`, `Beyond` | CampaignSmoke.cs | Dollars paid a day (25), contracts before the test gives up (20), and contracts after everything has been worked (3) |
| `Outside` | CampaignSmoke.cs | From the berth to open water, 100 m east, clear of the shore in every region |
| `29` in the company's id | CampaignSmoke.cs | Decides the offers. With it everything is worked in fourteen contracts and the test ends after seventeen. `dotnet run -c Release --project Tools/CampaignTrial -- captain` checks that without Unity, and names other good numbers |
| `took` | CampaignSmoke.cs | How long the game stood still when the boat left, seconds. In the log as `departure` |
| `Gear`, `Places`, `Boats` | CampaignCaptain.cs | Kinds of job, regions and boats finished so far |
| `Everything` | CampaignCaptain.cs | All of them are done |
| `Plan`, `BoatOf` | CampaignCaptain.cs | How the company fishes a job with the gear it owns, and in which boat. On Tin Minnow it is the kit that `Commercial.KitFor` fits. So cod is for the gillnet or the longline, whichever was bought last, and halibut keeps the longline in the test |
| `Buy`, `Sign` | CampaignCaptain.cs | The next thing to buy, and which offer to take: new gear first, then a new region, then a new boat |
| `small` in `Buy` | CampaignCaptain.cs | Tin Minnow has done every kind of job she can, so a bigger boat may be bought |
| `Catch` | CampaignCaptain.cs | The day's boxes or baskets: seven eighths of a good day. `goal` and `price` are cents, `left` the animals still to stow |
