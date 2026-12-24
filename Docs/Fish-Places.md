# Fish places

Every region holds the fish of the real place it is modelled on.

| Region | Modelled on | Fish for contracts | On the rods |
| --- | --- | --- | --- |
| Gull Inlet | Maine | Mackerel, pollock, herring, cod, halibut, Jonah crab, shrimp, squid | Mackerel near the harbor, pollock farther out |
| Bell Bank | New England | Herring | Mackerel |
| Needle Sound | Iceland and Scotland | Cod | Mackerel |
| Ice Strait | Kodiak, Alaska | Pollock, herring, cod, halibut | Pollock |
| White Shelf | Unalaska, Alaska | King crab | Pollock |
| The Sounding | Seward, Alaska | Herring, cod, halibut | Pollock |

## What is true and what is chosen

- Atlantic mackerel live on both sides of the North Atlantic and not off Alaska. Walleye pollock are the common schooling fish there. The Atlantic has a pollock of its own, a different and greener fish, and the game draws the two apart.
- Red king crab live off Alaska and northern British Columbia. Jonah crab are caught in traps from Maine to Virginia, must be at least 4¾ inches across, and weigh one to two pounds. Females with eggs go back, and so do small ones, by the same sorting as with king crab.
- Iceland closed its halibut fishery in 2012, and a live halibut must go back in the sea. Needle Sound has a few among the cod. They come up on the longline, and the crew lets them go at the rail.
- Prices, quotas and catches are not from real life. A pollock pays what a mackerel does and a Jonah crab what a king crab does, until prices are balanced.

Sources: NOAA Fisheries on [Atlantic mackerel](https://www.fisheries.noaa.gov/species/atlantic-mackerel), [Alaska pollock](https://www.fisheries.noaa.gov/species/alaska-pollock), [Atlantic pollock](https://www.fisheries.noaa.gov/species/atlantic-pollock), [red king crab](https://www.fisheries.noaa.gov/species/red-king-crab) and [Jonah crab](https://www.fisheries.noaa.gov/species/jonah-crab). Iceland's Marine and Freshwater Research Institute, hafogvatn.is, on halibut.

## Pollock on the rods

A pollock dives instead of running across, and reeling alone hardly moves it. Raise the rod to lift it, then reel while lowering the rod, as the prompt says. In `PollockFight`, a player who follows the prompt lands 220 of 220 in about 10 seconds each. One who only holds and eases the button lands 146 to 174 of 220, in about 33 seconds each. These are scripted players in still water. Nobody has played it yet.

The ring net of Tin Minnow leaves pollock alone. The Blue Heron's net catches them.

A box of rod fish may hold both kinds. The books count the fish in a box and not their kinds, so the pay sheet says "fish" in Gull Inlet and names the kind everywhere else.

## Saves and running contracts

A contract that names a fish which has left its region goes on with the fish that took its place. This happens when the company is read, in a save and in what guests receive (`Moved`). Quota, days, weather, and fish already sold stay as they are.

| Region | Was | Is now |
| --- | --- | --- |
| Ice Strait, White Shelf, The Sounding | Mackerel | Pollock |
| Gull Inlet | King crab | Jonah crab |
| Needle Sound | Halibut | Cod |

An older build cannot open a save that has pollock or Jonah crab in it, and cannot join a newer one.

## Drawing

Both pollock are the painted species in `Assets/Minnow/Marine/Art`. `FishBake` cuts each into the three parts of a live mackerel when the scene is generated, so the same movements bend its tail. **Generate Sea Trial again**, or pollock look like mackerel. Jonah crab are the brown `TableCrab` from the shrimp table. The finished models are ordered: `Pollock`, `AlaskaPollock`, `JonahCrab`, each with a `Far` one, and `JonahCrabEggs`.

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
| `Rod.Pollock` | FirstFish.cs | bit 128 of `signals` | The fish on this hook is a pollock |
| `CatchHold.Packed`, `BoxBits` | FirstFish.cs | 18 bits, then 4 | Fish in each of six boxes, then one bit for each fish in the tub that is a pollock |
| `CatchHold.Pollock(i)` | FirstFish.cs | | Reads that bit |
| `PollockFight` | Grounds.cs | | One tick of its fight. `atlantic` picks the Atlantic fish, `demanding` turns on the pumping, `company` keeps the main game's forgiving line |
| `done`, `touch` | Watch.Fishing.cs | | That tick was a pollock's, and the player's Light touch rank |
| `MarketFish.JonahCrab` | CommercialHold.cs | 9 | New kind, saved by number |
| `CommercialHold.Live(kind)` | CommercialHold.cs | | Crab, which are sold alive |
| Price of a pollock, a Jonah crab | CommercialHold.cs | $25, $12.50 | As a mackerel and a king crab |
| `NorthboundShip.Kind`, `CrabGrams` | NorthboundShip.cs | 600 or 5,000 g | The crab of the water she sails, and the weight of one |
| `PollockGrams` | NetHaul.cs | 1,100 | Weight of a netted pollock |
| `Moved(c)` | PortCodec.Commercial.cs | | The contract with the fish that took the old one's place |
| `MenuWords.RodFish(place)` | MenuWords.cs | | What the pay sheet calls a box of rod fish |
| `Set.Protected`, `Set.Freeing(h)` | Longline/Core/Set.cs | | Fish to let go here, and whether hook `h` holds one |
| `DeckKit.Protected` | DeckKit.cs | | The same for the region the game is in |
| `free` | DeckKit.cs | | This order lets a protected fish go |
| `Contribution.Release` | Training.cs | 64 | Letting one go counts as good work, like landing a fish. No money and no fine |
| `FishView.Skin` | FishView.cs | | The meshes `body`, `stalk` and `fin`, and the material `paint`, that make a live fish one species |
| `near`, `light` | FishView.cs | 3 each | Mackerel, Atlantic pollock and Alaska pollock: up close, and the simple ones of a school |
| `Look(pollock)`, `Wear(…)`, `Trunk(…)` | FishView.cs | | Place in those lists, the change of species, and the mesh of the front half |
| `look`, `tubLook` | FishView.cs, FishView.Feeding.cs | | Species that a fish on a hook, in a school or in the tub shows now |
| `PollockSize` | FishView.cs | 1.15 | Length against a mackerel's, which makes 48 cm |
| `FishBake.Length`, `Lying`, `Flat` | FishBake.cs | .42, .48, .036 m | A swimming fish, a dead one, and how far its lower fins reach before the deck folds them |
| `FishBake.Read`, `Save`, `Skin` | FishBake.cs | | Read a species file, save a mesh, and make its material |
| `FishBake.Worn`, `Live`, `Still` | FishBake.cs | | The mackerel's own parts, a species cut to fit them, and a dead one for the deck |
| `LoosePollock`, `LooseAlaskaPollock` | BoatBuilder.cs | | Dead pollock for the Blue Heron's deck |
| `NorthboundView.Dress`, `dressed`, `crab` | NorthboundView.cs | | Puts the right crab aboard, which kind it is, and every one of them |
| `NorthboundPotTrial.Fill(name)` | NorthboundPotTrial.cs | 14 | Crab in a hauled pot |
| `MenuFish-Pollock.png`, `MenuFish-JonahCrab.png` | Runtime/Resources | 400 × 200 | Pictures on the job slips |

## Checks

`FishPlaces`, `FishMovedJobs`, `PollockFight` and `PollockTub` run in `Tools/Checks`, and `HalibutGoBack` in `Tools/Longline`.

## Later

Salmon next, once The Sounding opens. Then bluefin tuna.
