# Textured land at Gull Inlet

The hills, mountains, beaches, rocks and the village's ground at Gull Inlet now have real materials (PBR): color, bumps, shade in the cracks and their own shine for rock, grass, sand and far forest. Before, every triangle had one plain color. Shapes, collisions and the tree places did not change.

**Medium and High** draw the textures. **Low** keeps the plain paint, so it costs no more there. One thing differs on Low too: bends of up to 50° are now shaded round, so the far hills look less like folded paper.

**Status:** run in Unity on January 2, 2027 (commit 56de9a32). It looks right and costs 0.1 to 1.7 ms a frame on an RTX 3060. Since then the rim at the waterline got its texture, and sand and grass no longer stretch on steep ground. Those two were looked at in Blender only.

## How it works

`InletArt` writes down what each triangle is made of. `InletArt.Dress` turns that into shares of grass, sand and forest at each corner, averaged over the triangles that meet there. `InletBuilder` saves the shares as vertex colors. HDRP's own LayeredLit material lays the textures on in world metres and blends them by those shares plus a noise map, so that they meet in patches and not along straight edges. Steep ground is always bare rock.

The textures are Needle Sound's, which the game already holds, so this adds only the noise map.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `Soil` | `Editor/InletArt.Ground.cs` | What a triangle is made of: `Plain` keeps its single color (buildings, trees, the wet foot of the rocks). `Rock`, `Heath` (between rock and grass), `Turf`, `Sand`, `Woods`, `Fell` (far ranges, forest and rock mixed) |
| `soil` | the same | The kind that `Tri` gives to the next triangles |
| `Part.Soil` | `Editor/InletArt.cs` | One `Soil` for each triangle, in the order of `Part.Paint` |
| `Share(kind)` | `Editor/InletArt.Ground.cs` | How much grass (X), sand (Y) and forest (Z) lies on that kind, 0 to 1. The rest is rock. Near 0.5 the noise decides |
| `Crease` | the same | Cosine of the sharpest bend that is shaded round, 0.64 for 50° |
| `Dress(part)` | the same | Returns `Normals` (shading directions) and `Shares`, one for each corner |
| `flat`, `held` | the same | 0 on a cliff, 1 on a gentle slope: how well grass and sand stay there, and how well trees do |
| `edge` | the same | 1 up to 0.9 m above the water, 0 from 1.5 m. A beach stays sand there, however steep its rim is drawn |
| `Patches(size)` | the same | The noise map, `size` pixels wide. `Waves`: bumps across the map. `Weight`: how much each size counts |
| `Bed(z,d)` | the same | What the mainland is made of `d` metres inland from the shore at `z` |
| `Land(needle)` | `Editor/InletBuilder.cs` | Makes the material. `needle`: Needle Sound's materials |
| `patches` | the same | Width of one repeat of the noise map, 700 m |
| `layers` | the same | The four textures, lowest first. `Surface`: which of Needle Sound's. `Width`: metres in one repeat. `Tint`: brings it to the land's old color. `Bump`: strength of the bumps. `Gloss`: share of its shine that is left |
| `painted`, `textured` | the same | Corners of the triangles in one plain color, and of the land's |
| `land`, `flat`, `flattened` | `Runtime/InletView.cs` | The textured material, the plain one for Low, and whether the plain one shows now |
| `Piece.land` | the same | The renderer of a part that has land, or null |
| `Flatten(low)` | the same | Changes between the two materials |

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Inlet`. `LandChecks` looks at every corner's shading direction and shares.
- **In Unity, Play Mode:** generate Sea Trial, then run `InletSmoke` and `GraphicsSmoke.GullInletLandHasTextures`. The second saves five views twice to `Graphics` in the program's temporary folder, `0` in plain paint and `1` with textures, and logs the milliseconds a frame of both.
