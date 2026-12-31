# More fish

Twelve more kinds live in the six open regions. They take a rod's hook beside the mackerel or pollock of the school, and most of them can be seen swimming among it. Some sell. Nobody buys the others, and the crew throws them back.

![The twelve kinds](MoreFish/Kinds.jpg)

## In the game

| Region | Sells | Nobody buys it |
| --- | --- | --- |
| Gull Inlet | Haddock 14, redfish 8 | Striped bass 5, sculpin 5 |
| Bell Bank | Black sea bass 14, haddock 8 | Striped bass 5, sculpin 4 |
| Needle Sound | Haddock 12, redfish 8, wolffish 6 | Cuckoo wrasse 6 |
| Ice Strait | Black rockfish 18 | Kelp greenling 6, Irish lord 4 |
| White Shelf | Atka mackerel 16, black rockfish 8 | Irish lord 5 |
| The Sounding | Black rockfish 18 | Kelp greenling 5, lingcod 4 |

The number is how many of 100 rod fish are of that kind, on average. The rest are the mackerel or pollock of the school.

- The first four fish of a trip are always of the school. They fill the first box, and the first trip's tips are about them.
- A kind that sells pays what a mackerel does, by [size](Fish-Size.md#what-size-pays) and freshness: $25 for a fresh one of its usual length, and double for a trophy. The label over it shows the dollars. Over a fish nobody buys it shows none. It goes in the ice chest and in the same boxes. The pay sheet calls all of them "fish", because the books count fish and not kinds.
- The ice chest refuses a fish nobody buys, also when it is thrown in. With one in your hands the prompt says **R  Throw it back**, anywhere on deck. It flies over the nearer side. Inside the wheelhouse it lands on the floor. It does not count under "Got away" on the pay sheet. The hired deckhand throws them back too.
- Haddock, redfish, black sea bass, wolffish, black rockfish, lingcod and the two sculpins dive on the hook, so the rod has to be pumped as for a [pollock](Fish-Places.md#pollock-on-the-rods). Striped bass, cuckoo wrasse and Atka mackerel run across, as mackerel do. In Alaska every rod fish dives, as before.
- Contracts, nets, the longline and the gillnet do not know these kinds. No fishing ground is new.
- White Shelf is mostly fished with the Northbound, which has no rods. There a crew sees its new fish in the schools.
- Noio Bay is not open and has no rod fish, so it got none.

## What is true and what is chosen

| Kind | Why it is there | How it looks |
| --- | --- | --- |
| Haddock | Fished off Maine ([Maine DMR](https://www.maine.gov/dmr/sites/maine.gov.dmr/files/docs/anglerguide.pdf)) and one of Iceland's main catches ([hafogvatn.is](https://www.hafogvatn.is/static/files/fisheriesoverview_en.html)) | Dark grey above, silver sides, black side line, and the "devil's thumbprint" behind the side fin (Maine DMR) |
| Redfish | From Iceland to the mid-Atlantic, common in the deep Gulf of Maine ([NOAA](https://www.fisheries.noaa.gov/species/acadian-redfish/seafood)), and fished in Iceland ([government.is](https://government.is/topics/business-and-industry/fisheries-in-iceland/the-main-species)) | Orange to flame red, paler below |
| Striped bass | Maine lets people take them only for personal use ([statute 6556](https://legislature.maine.gov/statutes/12/title12sec6556.html)). That is why nobody buys them here | Seven dark stripes |
| Longhorn sculpin, "Sculpin" in the game | Anglers in Maine call it a nuisance ([Maine DMR](https://www1.maine.gov/dmr/sites/maine.gov.dmr/files/docs/longhornsculpin.pdf)). 25 to 36 cm, rarely more | Olive to green brown, three or four dark uneven bars, white below |
| Black sea bass | In Maine's own angler guide | Blue-black, with pale spots or bands on the back fin |
| Atlantic wolffish | "Of significant commercial importance" in Iceland (government.is) | Blue-grey with dark bars, and teeth that show |
| Cuckoo wrasse | Rocky shores round most of Britain and Ireland ([MarLIN](https://marlin.ac.uk/species/detail/1670)), little wanted by fishermen ([Wikipedia](https://en.wikipedia.org/wiki/Cuckoo_wrasse)). Not known from Iceland: Needle Sound is part Scotland | A male: orange with a blue head and lines, up to 35 cm |
| Black rockfish | A jig fishery round Kodiak ([ADF&G](https://www.adfg.alaska.gov/FedAidPDFs/RIR.4K.2025.07.pdf)). Seward's sport rules name rockfish too | Black to grey, mottled |
| Kelp greenling | From the Aleutians to California, taken by hook and line ([Wikipedia](https://en.wikipedia.org/wiki/Kelp_greenling)). No source was found for a commercial fishery | A male: grey to olive brown, with blue spots on the front half |
| Yellow Irish lord, "Irish lord" in the game | The most common sculpin of the Gulf of Alaska. Nobody fishes for it, and under 2% of those caught are kept ([NOAA](https://apps-afsc.fisheries.noaa.gov/REFM/Docs/2015/GOAsculpin.pdf)). Grown ones are 34 to 38 cm ([Wikipedia](https://en.wikipedia.org/wiki/Yellow_Irish_lord)) | Yellow and brown |
| Atka mackerel | The Aleutians' own trawl fishery ([NOAA](https://apps-afsc.fisheries.noaa.gov/refm/docs/2021/BSAIatka.pdf)) | Yellowish with broad black bars ([Wikipedia](https://en.wikipedia.org/wiki/Atka_mackerel)). That page says five. Ours has six with the one at the tail |
| Lingcod | Closed all year in Resurrection Bay, where one must be let go at once ([ADF&G, 2026](https://www.adfg.alaska.gov/static/regulations/fishregulations/PDFs/southcentral/2026sc_sfregs_north_gulf_coast.pdf)) | Mottled brown and green |

Chosen, without a source: how common each kind is, one price for all, which of them dive, and that bottom fish such as wolffish and redfish bite this near the top. Usual lengths are choices within what these pages say. Those that sell are 48 cm at most, because four fish half as long again must fit the ice chest's tray.

## The models

`Tools/Fish` makes the shapes and skins from the measurements in `species.py`, so a fish is changed there and not by hand. They are not Astra models.

```
python3 Tools/Fish/species.py            all twelve, or name the ones to make
python3 Tools/Fish/preview.py picture.png Haddock Redfish [--close] [--light]
```

Each kind has four files in `Assets/Minnow/Marine/Art`: `<Name>.bytes` (about 4,500 to 5,100 triangles), `<Name>Shoal.bytes` for schools (about 300), the skin `<Name>.png`, and `<Name>-Normal.png` with the scales, gill covers and fin rays. `FishBake` cuts them into the three parts of a live mackerel, as it does with pollock. **Generate Sea Trial again**, or every new kind looks like the fish it replaced.

## How everybody sees the same

Nothing is sent. The kind of a fish follows from the region, the trip's seed, the fish's number and whether it bit in a school of pollock. Only the ice chest's tub needs its own record: three bits for each of its four fish, in bits of `CatchHold.Packed` that already travelled.

## Names and values

| Name | Where | Value | Meaning |
| --- | --- | --- | --- |
| `MarketFish.Haddock` to `IrishLord` | CommercialHold.cs | 14 to 25 | The new kinds, in the order of their models. Never in a contract or a commercial hold, which still ends at 13 |
| `RodFish.Lesson` | RodFish.cs | 4 | The first fish of a trip that are always of the school |
| `gull`, `bell`, `needle`, `strait`, `shelf`, `sounding`, `none` | RodFish.cs | the table above | Kinds of one region, each with `Kind` and `Share` (of 100 fish). Six at most |
| `RodFish.In(place)` | RodFish.cs | | The table of a region |
| `RodFish.Sort(place, trip, fish, pollock)` | RodFish.cs | 0 to 7 | What a fish is: 0 mackerel, 1 pollock, from 2 on the region's table. `trip`: the trip's seed. `fish`: its number on the trip. `pollock`: it bit in a school of pollock |
| `school`, `n`, `draw`, `kinds` | `RodFish.Sort` | | The school's own sort, the scrambled identity of the fish, its place from 0 to 99 in the shares, and the region's table |
| `RodFish.Kind(place, sort)` | RodFish.cs | | The kind behind a sort |
| `RodFish.Sells(kind)` | RodFish.cs | | False for the six that nobody buys |
| `RodFish.Dives(kind)` | RodFish.cs | | It has the pollock's fight |
| `RodFish.Mingles(kind)` | RodFish.cs | | It is drawn in the schools. False for the two sculpins, wolffish and lingcod, which keep to the bottom |
| `Fishery.Sort(r)`, `Fishery.Kind(r)` | RodFish.cs | | The same for the fish on rod or in hands `r` |
| `Rod.Pollock` | FirstFish.cs | | The fish bit in a school of pollock. What it is itself is `Fishery.Kind` |
| `CatchHold.Sort(i)` | FirstFish.cs | bits 18 to 29 of `Packed` | What fish `i` in the tub is |
| `sort` in `CatchHold.Land` | FirstFish.cs | 0 | What the landed fish is |
| `ThrowBack`, `from`, `over` | DeckCatch.cs | | Throws a fish back: from the crewmate's chest, toward the nearer side. Beside the ice chest it goes to the other side, because the open lid is in the way |
| `Lose` | DeckCatch.cs | | A fish is back in the sea. Counts it as lost only if it sells |
| `sells` in `Surfaces` | FishFlight.cs | true | False makes the ice chest's opening solid for this fish |
| `FishMark.Length` | FishMark.cs | 28 to 55 cm | Usual lengths of the new kinds |
| `price`, `worth` in `FishMark.Label` | FishMark.cs | 2500 | Cents for a fresh one of the usual size, and the dollars at the end of the label, empty for a kind nobody buys. `CommercialHold.Price` still refuses the new kinds, so no box can hold one |
| `Look(kind)`, `Long(look)` | FishView.cs | | Place of a kind in `near` and `light`, and its usual length against a mackerel's |
| `stray`, `own` | FishView.Feeding.cs | | The kind a school member would be by the same draw, and what it is drawn as. The three leaders at the top are always of the school |
| `100000+i*Members+j` | FishView.Feeding.cs | | The number that member `j` of the drawn school `i` uses for that draw, far above any number on a rod |
| `more` | BoatBuilder.Inlet.cs | | Names of the new kinds' files |
| `bumps` | FishBake.cs | | The normal map of a species that has one |

The measurements and painters of `Tools/Fish` are explained in its files.

## Tests

`RodFishTable`: three to six kinds in each open region, their shares over 20,000 fish, the first four fish, and that each kind has a size, a place, no contract, and a price on its label only if it sells. `RodFishThrownBack`: a sculpin goes over the side from every free spot tried on the open deck, the chest keeps a haddock, and the hired deckhand throws a sculpin back. `PollockTub`: the tub keeps the sort of each fish and the books do not.

Not checked: the fish in Unity, and a day played by hand.
