# Sculpted crew

Python scripts that build the clay-and-caricature crew. Needs `pip install bpy numpy scipy scikit-image pillow`.
Set `SCULPT` to the folder for work files. The default is `/tmp/crew-sculpt`.

| File | What it does |
| --- | --- |
| `sdf.py` | Sculpting kit: rounded shapes blended in a grid, then turned into a mesh. |
| `hero.py` | The fisherman, plus the arms, hands, boots, hair, cloth folds and stitching the others share. |
| `bean.py`, `nug.py` | The beanpole and the nugget. |
| `look.py` | Paint. `CAST` holds one list of dyes per character. |
| `scene.py` | Draws a sculpt on a wet deck: `python scene.py out.png face-bean`. |
| `bake.py` | Makes the game model: about 45,000 triangles and six 2048 maps. |
| `fill.py` | Fills the empty space between the painted patches, so edges do not go dark at a distance. |
| `low.py` | Draws the finished game model, to compare with the sculpt. |

One character from start to finish:

    python hero.py                          # or: python hero.py hat arms, to redo only those parts
    python bake.py hero $SCULPT/g-hero 2048 # about 5 minutes
    python fill.py $SCULPT/g-hero
    python low.py check.png face-hero

Change a character by editing the numbers in its file. Lengths are metres, Z is up, they face -Y, and their left is +X.
They are posed models. They have no skeleton yet.
