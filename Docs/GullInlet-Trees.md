# Gull Inlet tree credits

[Quaternius, Textured Stylized Trees, May 2020](https://opengameart.org/content/lowpoly-textured-trees) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The author allows commercial use and modifications. No external download is required to build the game.

- The [original archive](https://opengameart.org/sites/default/files/textured_stylized_trees_-_may_2020.zip) has SHA-256 `795469732f7ce424c0f132ccb8e8f92a73b0b18d070c40f0928afe62c10bd132`.
- Source meshes are Pine 1, 3, 4 and 5, Birch 2 and 4, and Tree 1 and 8 from the OBJ folder. The bark, pine needles, green and yellow birch leaves and broad leaves come from the same pack.
- The conversion normalizes height, adjusts crown width, triangulates faces, remaps UVs and grades the foliage for coastal light. The model bank contains indexed full geometry and crossed cutouts baked from those meshes. InletCanopy.bytes contains the corresponding PNG atlas. Both files are inputs to the editor generation step.
- To regenerate, install NumPy, Pillow and ModernGL with EGL support. Run `python Tools/Inlet/pack_trees.py "/path/to/Textured Stylized Trees - May 2020"` from the repository root, then rerun the inlet checks and generate Sea Trial. A GPU or driver change can affect the rasterized silhouettes.
