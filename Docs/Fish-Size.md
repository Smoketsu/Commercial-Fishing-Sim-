# Fish size and freshness

Every caught fish has its own size, from half to one and a half times the usual length of its kind. Look at a fish to read it: **Large mackerel · 45 cm · Fading, pays 80%**.

## In the game

| Kind | Usual length | Smallest | Largest | Usual weight |
| --- | --- | --- | --- | --- |
| Mackerel | 36 cm | 18 cm | 54 cm | 0.38 kg |
| Herring | 26 cm | 13 cm | 39 cm | 0.135 kg |
| Pollock | 48 cm | 24 cm | 72 cm | 1.1 kg |
| Salmon | 60 cm | 30 cm | 90 cm | 2.7 kg |
| Cod | 72 cm | 36 cm | 108 cm | 3.55 kg |
| Halibut | 110 cm | 55 cm | 165 cm | 16.3 kg |

- Most fish are near the usual length. Almost two in three are within a fifth of it, and one in twenty is under 0.6 or over 1.4.
- **Size does not change the pay.** A small mackerel sells for what a large one does. The words only say what freshness pays: fresh 100%, fading 80% after four minutes out of the water, stale 50% after eight. Ice stops the clock.
- Weight grows with the cube of the length, so a boat with big halibut sits a little deeper.
- The words show over the fish at the crosshair, up to 3 m away. When the crosshair is on none, they show the fish that **R** would pick up, and then the ones in your own hands. An armful shows how many, the shortest and longest, and the worst freshness.
- A fish in the water has no words, so nobody can choose it by size before it is landed. In the closed ice chest it has none either.
- Not scaled: crab, because a legal crab has a set least width, and scoops of shrimp and bundles of squid, which are many animals. A giant tuna already weighs 150 to 330 kg, and its model keeps one length.

The ice chest's tray is larger to hold four of the largest pollock under its cover: 0.64 by 0.84 m and 17 cm deep, before 0.56 by 0.68 m and 9 cm. The ice under it lies 8 cm lower, so the lid still shuts. Fish in it move up for a big neighbour. Four fish still make a box.

## How everybody sees the same

The size of a fish comes from which fish it is: its school and its place there, or for a rod the trip and the fish's number. Nothing is rolled and nothing new is saved, so old saves load as before. Freshness comes from the host.

| Where the fish is | What travels |
| --- | --- |
| On a rod, on deck or in hands | Size: nothing, every screen works it out. Freshness: `SwimYaw`, which is unused out of the water |
| In the tray | Size in the top bits of the four stamps the snapshot already had. The snapshot is as long as before |
| Tin Minnow's net | One byte for each fish in `HaulState`, at most 108 more in a message |
| Longline | One byte for each hook |
| Blue Heron | One byte for each loose fish, and the kind and one byte each for the next box on the benches. Layout number 148 |

## Settings

| Name | File | Value | What it is |
| --- | --- | --- | --- |
| `Least`, `Most` | FishMark.cs | 0.5, 1.5 | Smallest and largest length against the usual one |
| `Steps`, `Usual` | FishMark.cs | 62, 31 | Number of the largest size, and of the usual one |
| `GradeTicks` | FishMark.cs | 12000 | Ticks out of the water that cost one grade, 50 a second |
| `Bits` | FishMark.cs | | The byte that is sent: size number in the low 6 bits, grade in the high 2 |
| `Roll` | FishMark.cs | | Size number of one fish. Two dice of 0 to 31 added up |
| `Percent` | FishMark.cs | 100, 80, 50 | Share of the price each grade pays. The hold and the buyer use it too |
| `Length` | FishMark.cs | table above | Usual length, centimetres. 0 for a kind that is not scaled |
| `StampBits` | FirstFish.cs | 25 | Bits of a stamp in the tray that hold the tick. The size is above them |
| `Freeze`, `Settled` | FirstFish.cs | | Ices the tray. The stamps then hold the grade, which can't change any more |
| `MostMarks` | HaulGuide.cs | 48 | Most fish the net can have anywhere but on deck |
| `Told`, `Unknown` | Set.cs | 255 | What a guest was told about the fish on a hook, and the number for nothing |
| `BenchKind`, `Bench` | HeronTrawl.cs | | Kind and marks of the next box to sort, gut or ice |
| `Seat` | IceStation.cs | 0.5035 | Height of the runners the tray stands on, metres. It was 0.5815 |
| `Inside`, `deep`, `floor` | IceStation.cs | 0.60, 0.80, -0.0415 | Clear width and length of the tray, and the top of its bottom from its origin, metres |
| `wide`, `thick` | IceStation.cs | 0.29, 0.1165 | Width of a fish on its side and half its thickness, as shares of its length |
| `Reach` | FishSights.cs | 3 | Farthest a fish can be read, metres |
| `Near`, `Thick` | FishSights.cs | 0.05, 0.14 | How far beside a fish the look may pass: metres, and a share of its length more |
| `Mackerel` | FishView.cs | 0.42 | Length of the swimming mackerel model with its tail, metres |
| `size` | FishView.cs | | Drawn size of a hooked fish. It grows from the usual size to its own within half a second of the bite |
| `pickFish` | SeaTrial.DeckHud.cs | | Rod whose fish **R** would pick up now, -1 for none |

## Checks

`FishSizes`, `FishFreshness`, `FishTub` and `FishLook` in Tests/FishMarkScenarios.cs, and `NetHands` for the guest's copy. `Tools/Loft` lays four of the painted mackerel and pollock in the tray, in four mixes of sizes up to the largest, and closes the lid over them.

**Generate Sea Trial again**, because the tray and the ice chest are new.
