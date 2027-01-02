# Boat horn

Hold **H** at the wheel to sound the horn, and let go to stop it. Every boat has one: Tin Minnow's is the highest and the Northbound's the deepest. The whole crew hears it, from up to 700 m away.

While the boat is tied up, H at the wheel still sells the catch, so the horn stays silent there.

The recording is the tug's horn that the game already had, cut into a loop without a seam by [horn.py](../Tools/Sound/horn.py). Nobody has judged it by ear yet.

The key travels as `Buttons.Work` in the captain's normal input. That button did nothing at the wheel before. Older versions don't know it, so everybody in a crew needs the same version, as always.

| Variable | File | Meaning |
| --- | --- | --- |
| `Watch.Horn` | Core/BoatAnchor.cs | True on the host while the captain holds H at the wheel |
| `Snapshot.LampLit`, `HornOn` | Runtime/CrewPeer.cs | Bits 1 and 2 of `Lamp`. The byte had room, so the message keeps its size |
| `Snapshot.Horn` | Runtime/CrewPeer.cs | The horn sounds, as every player receives it |
| `boatHorn` | Runtime/SeaTrial.DeckSound.cs | The loudspeaker, on the wheelhouse roof |
| `HornReach` | Runtime/SeaTrial.DeckSound.cs | 700 m, where it can no longer be heard |
| `SoundHorn` | Runtime/SeaTrial.DeckSound.cs | Fades it in and out. `power`: loudness of the machinery, 0 to 1. `dt`: seconds since the last frame |
| `Deck.Pick(2,1.5f,1)` | Runtime/SeaTrial.DeckSound.cs | Its pitch on Tin Minnow, the Blue Heron and the Northbound |
| `R`, `FADE`, `START`, `N` | Tools/Sound/horn.py | Samples a second, and the blend, start and length of the loop in samples |
