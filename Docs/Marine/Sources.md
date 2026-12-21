# Marine reference and asset register

## Field references

Consulted 19 December 2026. These sources informed shapes, habitat, food and gear context. No photographs, article text, commercial textures, audio or third-party fish meshes are bundled. All silhouettes, original parametric surfaces, skin atlases, rigs and review poses were authored for this project. Use the project’s existing rights terms. No new external asset license is required for these original assets.

| Reference | What informed the design |
|---|---|
| [NOAA Pacific mackerel](https://www.fisheries.noaa.gov/species/pacific-mackerel) | Streamlined body, dark dorsal markings and four to six finlets. Feeding on plankton and young fish, schooling and surface fishing informed the fast feeding edge. |
| [NOAA Alaska pollock](https://www.fisheries.noaa.gov/species/alaska-pollock) and [NOAA vessel response study](https://apps-afsc.fisheries.noaa.gov/Quarterly/ond2008/OND08featurelead.htm) | Semipelagic schools, diet shift from small zooplankton to larger prey, trawl fishery and vessel response. The shallow teaching edge compresses real depth ranges. |
| [NOAA Pacific herring](https://www.fisheries.noaa.gov/species/pacific-herring) and [Fisheries and Oceans Canada](https://www.dfo-mpo.gc.ca/species-especes/profiles-profils/herring-hareng-eng.html) | Silver countershading and compact coastal forage schools feeding on plankton. |
| [NOAA Pacific cod](https://www.fisheries.noaa.gov/species/pacific-cod) | Heavy head, chin barbel, mottling and light fin margins, seasonal shelf movement, bottom prey and hook-and-line fishing. |
| [NOAA Pacific halibut](https://www.fisheries.noaa.gov/species/pacific-halibut) and [Kaimmer, direct hook observations](https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/fish-bull/11kaimme.pdf) | Flat asymmetric upper face, pale underside, benthic camouflage and an approach to bait influenced by current. The game’s lateral loading and cradle timings are authored. |
| [ICES seine observations](https://academic.oup.com/icesjms/article/74/1/359/2670305) | Atlantic herring and mackerel provide comparative evidence about changes in school distribution during enclosure. This is an analogy for the Pacific drill. The three trial retention rates are simulation outputs only. |

## Atlantic update • 20 December 2026

The [regional art notes](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/design/1.5-bell-bank/Docs/BellBank/Field-References.md) informed the laboratory pairings. NOAA reference features are summarized below. Bank speed, timing, skin hues, typical sizes, hook displacement, force curves and escape preferences are design choices. The side-by-side drill is a recognition study. It cannot establish real comparative catch rates.

| Reference | Art direction |
| --- | --- |
| [Atlantic mackerel](https://www.fisheries.noaa.gov/species/atlantic-mackerel) | Fine wavy dorsal bars and a dark streak on a tapered body. |
| [Atlantic herring](https://www.fisheries.noaa.gov/species/atlantic-herring) | Green-blue back, silver flank and muted gold in the fins. The two herrings deliberately resemble one another. |
| [Atlantic pollock](https://www.fisheries.noaa.gov/species/atlantic-pollock) | Olive cast, light lateral stripe and small barbel. |
| [Atlantic cod](https://www.fisheries.noaa.gov/species/atlantic-cod) | The warmer gold morph, blunt head, speckling and bright lateral line. |
| [Atlantic halibut](https://www.fisheries.noaa.gov/species/atlantic-halibut) | Right-eyed upper side, arched lateral line and concave tail. |

## Implementation lineage

- The project’s GDD Revision 3, 1.8 handoff and ten-clue HTML guide supplied the approved gameplay goals. The guide plate was used as a visual reference only. All dimensions and motion curves remain proposed gameplay settings.
- Main, [Dynamic Grounds](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/6af5af2e3666e3f1c6b25481bbe42def5e5efde3/Docs/DynamicGrounds-0.9.10.md), FirstFish, FishFight, FishGrip, FishHands, DeckCatch, Navigation, FightDial and the 1.1 net documentation supplied the existing API and interaction baseline.
- The private 1.1 Underwater trial provided Net.cs, adapted as Curtain.cs. The private 1.2 Processing review supplied the receiving half of Processing.cs. The 1.6 dca0e32 portable core supplies the isolated Hauler adaptation. Unused line packet and practice bank code remain for comparison with 1.6. The new scene sends only the narrower Display payload. Bell Bank reserves type 2 for herring. All these materials belong to the same game project.
- Stable prefab construction uses the project’s existing Unity 6 HDRP and NGO packages. [HDRP material validation API](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/api/UnityEngine.Rendering.HighDefinition.HDMaterial.html) is used on generated materials.

## Rebuilding

Run the tools from Tools/Marine. The Python utilities use NumPy, SciPy and Pillow. Film rendering also requires ModernGL, EGL, DejaVu Sans on the Linux fonts path and FFmpeg with libx264. The review exporter uses uncompressed float vertex data, 32-bit indices and normalized metre-space profiles. The Unity editor reads the ten .bytes files directly.

1. `python specimens.py` rebuilds the original mesh and texture assets. `python validate_meshes.py` checks all buffers.
2. `python export_rigs.py /path/to/Rigged` creates standalone glTF 2.0 review files. Blender 4.3.2 imported all ten, with one armature and nine actions per file. Use the Action Editor to switch among Cruise, Bank, Startle, Burst, Tire, Recover, Land, Carry and Settle.
3. `dotnet run -c Release` regenerates net, hands, rod and lead traces. The console summary is the acceptance log. `python chart.py` draws the mounted guide and `python plates.py` draws comparison plates.
4. `python review.py models`, `python review.py action` and `python review.py blind` reproduce offline material. The scripts write review videos one directory above the checkout. Run them in a temporary copy. The procedural preview bends the meshes independently of Unity's bone evaluation.

5. Run `python regional.py test` to test skinned vertices against the flat offline bed, `python regional.py stills` for the paired plate and guide, and `python regional.py` for the 49-second reel. Run the .NET runner first to write the traces. The top panels show independent host observation tracks. The lower charts replay different exercises with the same region and summer preset. Rod pull is signed, hook depth is in metres and the herring counter records individuals leaving under a slow-sinking curtain. The longline charts plot the fish force term in newtons before cable and vessel loads. The swim render omits Unity smoothing, uses a custom light and seabed, and adds projected shadows.
