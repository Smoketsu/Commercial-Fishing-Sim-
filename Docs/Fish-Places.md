# Fish places

Every region holds the fish of the real place it is modelled on. Beside the rod fish in this table, twelve more kinds come up on the rods, see [More fish](More-Fish.md).

| Region | Modelled on | Fish for contracts | On the rods |
| --- | --- | --- | --- |
| Gull Inlet | Maine | Mackerel, pollock, herring, cod, halibut, Jonah crab, shrimp, squid, [giant tuna](Tuna.md), [scallops](Scallops.md) | Mackerel near the harbor, pollock farther out |
| Bell Bank | North Iceland (Siglufjörður) | Herring, [scallops](Scallops.md) | Mackerel |
| Needle Sound | Iceland and Scotland | Cod | Mackerel |
| Ice Strait | Kodiak, Alaska | Pollock, herring, cod, halibut | Pollock |
| White Shelf | Unalaska, Alaska | King crab | Pollock |
| The Sounding | Seward, Alaska | Salmon, herring, cod, halibut | Pollock |
| Noio Bay, not open yet | Oʻahu, Hawaii | [Skipjack](Poles.md) | None |

## What is true and what is chosen

- Atlantic mackerel live on both sides of the North Atlantic and not off Alaska. Walleye pollock are the common schooling fish there. The Atlantic has a pollock of its own, a different and greener fish, and the game draws the two apart.
- Red king crab live off Alaska and northern British Columbia. Jonah crab are caught in traps from Maine to Virginia, must be at least 4¾ inches across, and weigh one to two pounds. Females with eggs go back, and so do small ones, by the same sorting as with king crab.
- Iceland closed its halibut fishery in 2012, and a live halibut must go back in the sea. Needle Sound has a few among the cod. They come up on the longline, and the crew lets them go at the rail.
- Bell Bank has what lives off north Iceland. Siglufjörður grew on a [booming herring fishery](https://www.fjallabyggd.is/port/siglufjardarhofn/welcome-to-sigufjordur), and Atlantic mackerel come to [north Iceland in summer](https://pmc.ncbi.nlm.nih.gov/articles/PMC6937200). Its scallops are Iceland scallops, see [Scallops](Scallops.md#what-is-true-and-what-is-chosen). Gull Inlet is the only New England port.
- Seward's boats catch sockeye salmon in Resurrection Bay with a ring net, in the first weeks of summer. No net may be set within 500 yards of a salmon stream.
- Prices, quotas and catches are not from real life. [Size changes the price](Fish-Size.md) and distance the size. A usual pollock pays what a mackerel does, a Jonah crab what a king crab does, and a salmon what a herring does, until prices are balanced.

Sources: NOAA Fisheries on [Atlantic mackerel](https://www.fisheries.noaa.gov/species/atlantic-mackerel), [Alaska pollock](https://www.fisheries.noaa.gov/species/alaska-pollock), [Atlantic pollock](https://www.fisheries.noaa.gov/species/atlantic-pollock), [red king crab](https://www.fisheries.noaa.gov/species/red-king-crab) and [Jonah crab](https://www.fisheries.noaa.gov/species/jonah-crab). Iceland's Marine and Freshwater Research Institute, hafogvatn.is, on halibut.

## Pollock on the rods

A pollock dives instead of running across, and reeling alone hardly moves it. Raise the rod to lift it, then reel while lowering the rod, as the prompt says. In `PollockFight`, a player who follows the prompt lands 220 of 220 in about 10 seconds each. One who only holds and eases the button lands 146 to 174 of 220, in about 33 seconds each. These are scripted players in still water. Nobody has played it yet.

The ring net of Tin Minnow leaves pollock alone. The Blue Heron's net catches them.

A box of rod fish may hold both kinds. The books count the fish in a box and not their kinds, so the pay sheet says "fish".

## Salmon

Salmon are only in The Sounding. Six schools come up the bay in a line, from the open sea to the stream on the mud flats. A school swims for 100 seconds, then mills about in one place for 100. That is when a net fits round it. Fish at the top jump now and then, so the crew can spot a school.

Water within 457 m of the stream is closed to nets, and the chart shows it. A school that gets there is gone for the day. The first one is gone after about nine minutes and three to five of the six by the end of the day, so a crew that sails late has fewer to catch.

Both ring nets take salmon: Tin Minnow's, and the Blue Heron's. Her trawl and the rods leave them. While a net goes round a school, the school stops swimming on and gathers in the middle of the ring, but never more than 20 m off its way and never into the closed water.

| Fact | Source or choice |
| --- | --- |
| Ring net from a boat with a skiff, bottom pursed, fish dipped into the hold | [ADF&G](https://www.adfg.alaska.gov/static/fishing/pdfs/commercial/whatkindofboat_cf.pdf). The game has a marker buoy in place of the skiff |
| Resurrection Bay open to this gear, and closed within 500 yards of a salmon stream | [ADF&G, June 26, 2026](https://www.adfg.alaska.gov/static/applications/dcfnewsrelease/1789937863.pdf) |
| 1.8 to 2.2 km an hour on the way to the river, about .55 m a second | [Groot and Quinn](https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/1987/853/groot.pdf). The game's average over a swim and a rest is the same |
| The rests, jumping fish and 2.7 kg for a usual fish | Choices. No source was found for them. Real sockeye swim on day and night |
| Schools near the top | A choice. Real ones average 13 m down ([Wilson](https://int-res.com/abstracts/meps/v496/p71-84)), and the game's nets reach 4 to 5 m |
| Where the stream and the salmon's way lie | Choices, on the measured depths of the bay |

A salmon is the model `Sockeye`, with `SockeyeFar` for schools and distance. **Generate Sea Trial again**, or schools and the catch look like the old fish.

## Saves and running contracts

A contract that names a fish which has left its region goes on with the fish that took its place. This happens when the company is read, in a save and in what guests receive (`Moved`). Quota, days, weather, and fish already sold stay as they are.

| Region | Was | Is now |
| --- | --- | --- |
| Ice Strait, White Shelf, The Sounding | Mackerel | Pollock |
| Gull Inlet | King crab | Jonah crab |
| Needle Sound | Halibut | Cod |

An older build cannot open a save that has pollock, Jonah crab, salmon, tuna, skipjack or scallops in it, and cannot join a newer one.

## Drawing

The Atlantic pollock is the model `Pollock`, with `PollockFar` for schools and distance (`FishBake.Astra` holds the name and the length in metres of each such model). The Alaska pollock is `AlaskaPollock`, with `AlaskaPollockFar`. `FishBake` cuts each into the three parts of a live mackerel when the scene is generated, so the same movements bend its tail. **Generate Sea Trial again**, or pollock look like mackerel. Jonah crab are their own model, `JonahCrab`, with `JonahCrabFar` for baskets and distance, in a newly generated scene. A female carries `JonahCrabEggs`.

## Names and values

| Name | Where | Value | Meaning |
| --- | --- | --- | --- |
| `Region.Fish` | Region.cs | | Fish its water holds, which the desk offers contracts for |
| `Region.Rod` | Region.cs | Mackerel or Pollock | Fish of its rod schools |
| `Region.Protected` | Region.cs | Halibut at Needle Sound | Fish that must go back alive. 0 is none |
| `Region.RodOf(water)` | Region.Water.cs | | The same, for a water |
| `Banks.PollockBank(i)` | Grounds.cs | 4, 6, 10 | Banks of Gull Inlet with pollock: Long ledge, South drift and Cape edge |
| `Banks.Kind(p)` | Grounds.cs | | Fish of a rod school at a place. Guests are not told it, so every screen works it out |
| `best`, `near` | `Banks.Kind` | | The closest bank so far, and its distance in widths of that bank |
| `RodFish` | ChartedWater.cs, IceStrait.cs | 24 | Fish in a rod school on a new day |
| `Rod.Pollock` | FirstFish.cs | bit 128 of `signals` | The fish on this hook bit in a school of pollock |
| `CatchHold.Packed`, `BoxBits` | FirstFish.cs | 18 bits, then 12, then 1 | Fish in each of six boxes, then three bits for what each rod fish in the tub is, or the one kind of net fish in it. The last bit, `NetBit`, says that they are net fish |
| `CatchHold.Sort(i)` | FirstFish.cs | | Reads those bits, see [More fish](More-Fish.md) |
| `PollockFight` | Grounds.cs | | One tick of its fight. `atlantic` picks the Atlantic fish, `demanding` turns on the pumping, `company` keeps the main game's forgiving line |
| `done`, `touch` | Watch.Fishing.cs | | That tick was a pollock's, and the player's Light touch rank |
| `MarketFish.JonahCrab` | CommercialHold.cs | 9 | New kind, saved by number |
| `MarketFish.Skipjack` | CommercialHold.cs | 12 | New kind, saved by number. $37.50 a fish, as a herring |
| `CommercialHold.Live(kind)` | CommercialHold.cs | | Crab, which are sold alive |
| Price of a pollock, a Jonah crab | CommercialHold.cs | $25, $25 | As a mackerel and a king crab |
| `NorthboundShip.Kind`, `CrabGrams` | NorthboundShip.cs | 600 or 5,000 g | The crab of the water she sails, and the weight of one |
| `PollockGrams` | NetHaul.cs | 1,100 | Weight of a netted pollock |
| `Moved(c)` | PortCodec.Commercial.cs | | The contract with the fish that took the old one's place |
| `MenuWords.RodFish(place)` | MenuWords.cs | | What the pay sheet calls a box of rod fish |
| `Set.Protected`, `Set.Freeing(h)` | Longline/Core/Set.cs | | Fish to let go here, and whether hook `h` holds one |
| `DeckKit.Protected` | DeckKit.cs | | The same for the region the game is in |
| `free` | DeckKit.cs | | This order lets a protected fish go |
| `Contribution.Release` | Training.cs | 64 | Letting one go counts as good work, like landing a fish. No money and no fine |
| `FishView.Skin` | FishView.cs | | The meshes `body`, `stalk` and `fin`, and the material `paint`, that make a live fish one species |
| `near`, `light` | FishView.cs | 4 each | Mackerel, Atlantic pollock, Alaska pollock and salmon: up close, and the simple ones of a school |
| `Look(pollock)`, `Wear(…)`, `Trunk(…)` | FishView.cs | | Place in those lists, the change of species, and the mesh of the front half |
| `look`, `tubLook` | FishView.cs, FishView.Feeding.cs | | Species that a fish on a hook, in a school or in the tub shows now |
| `PollockSize` | FishView.cs | 1.15 | Length against a mackerel's, which makes 48 cm |
| `FishBake.Length`, `Lying`, `Flat` | FishBake.cs | .42, .48, .036 m | A swimming fish, a dead one, and how far its lower fins reach before the deck folds them |
| `FishBake.Read`, `Save`, `Skin` | FishBake.cs | | Read a species file, save a mesh, and make its material |
| `FishBake.Worn`, `Live`, `Still` | FishBake.cs | | The mackerel's own parts, a species cut to fit them, and a dead one for the deck |
| `LoosePollock`, `LooseAlaskaPollock` | BoatBuilder.cs | | Dead pollock for the Blue Heron's deck |
| `NorthboundView.Dress`, `dressed`, `crab` | NorthboundView.cs | | Puts the right crab aboard, which kind it is, and every one of them |
| `NorthboundPotTrial.Fill(name)` | NorthboundPotTrial.cs | 28 | Crab drawn in a hauled pot, in two layers of 14 |
| `MarketFish.Salmon`, `SalmonRun.Kind` | CommercialHold.cs, SoundingSalmon.cs | 10 | New kind, saved by number, and the same for a school |
| Price of a salmon, `SalmonGrams` | CommercialHold.cs, NetHaul.cs | $37.50, 2,700 g | As a herring, and the weight of a usual one |
| `SalmonRun.Stream`, `Closed` | SoundingSalmon.cs | 450 east, 1,230 north; 457 m | The stream, and how far round it nets are closed |
| `Swim`, `Rest`, `Pace` | SoundingSalmon.cs | 100 s, 100 s, 1.1 m/s | One swim, one rest, and the speed of a swim |
| `Waves`, `Stock` | SoundingSalmon.cs | 6, 28 | Schools in a day, and fish in each |
| `Near`, `Apart`, `Loose` | SoundingSalmon.cs | 300, 150, 20 m | From the closed water to the first school at the start, from one to the next, and how much each may differ |
| `Aside` | SoundingSalmon.cs | 20 m | Farthest that nets may draw a school off its way. `School.den` holds how far they have. `NetHaul.Clear` also stops them at the closed water, by the place where the step really ends |
| `lane`, `line`, `Wide` | SoundingSalmon.cs | 30 m for `Wide` | Turns of the salmon's way, metres of its last leg that are open, and how close to it a school counts as salmon |
| `At(left)`, `On(p)`, `Move(s,tick)` | SoundingSalmon.cs | | A place on the way, whether a place is on it, and one tick of a school |
| `Spots` | SoundingSalmon.cs | Flats run, Middle run, Outer run | Places a salmon job names |
| `School.left`, `clocked`, `penned` | Grounds.cs | | Metres to the closed water, seconds into the swim and rest, and the last tick a closing net was round it |
| `NetHaul.Large`, `Big` | NetHaul.cs | Mackerel or salmon | The larger fish of the water the game is in, and how many are iced |
| `Pen(day,group)` | NetHaul.cs, SoundingSalmon.cs | | Keeps a school calm, and salmon from swimming on, while the net shuts |
| `HaulState.Big`, `IcedBig`, `RoomBig` | HaulGuide.cs | | Large fish in the well, on ice, and that the boxes have room for |
| `HaulState.PocketHerring` | HaulGuide.cs | | How many fish in the pocket are herring |
| `big`, `usedBig`, `drawn` | NetCatchView.cs | | Models of the large fish, how many are placed, and the kind they show |
| `Salmon`, `SalmonSize` | FishView.cs | 3, 1.43 | Its place in `near` and `light`, and its length against a mackerel's, which makes 60 cm |
| `Leap(j,point)`, `every`, `air` | FishView.Feeding.cs | 6 s, 1.1 s | The jump of a fish, the time from one to its next, and in the air |
| `LooseSalmon`, `size` | BoatBuilder.cs, FishBake.cs | 1.25 | A dead salmon, and its length against the usual one |
| `MenuFish-Pollock.png`, `MenuFish-JonahCrab.png`, `MenuFish-Salmon.png` | Runtime/Resources | 400 × 200 | Pictures on the job slips |

## Checks

`FishPlaces`, `FishMovedJobs`, `PollockFight`, `PollockTub`, `SalmonDay`, `SalmonNet` and `SalmonHeron` run in `Tools/Checks`, and `HalibutGoBack` in `Tools/Longline`.

## Later

Bluefin tuna next.
