# Northbound 2.1 · R6 Unity review

This isolated art package contains the 34 m A2 crabber. The models live outside Assets so the standard Sea Trial scene and project setup stay unchanged.

## Start here

From the repository root, run the following with Python 3.10 or newer. Windows users can substitute py -3 for python.

```sh
python Tools/Northbound/R6/Unpack.py
```

The script joins the compressed parts in order, checks both SHA-256 digests and writes the original GLBs beside the script. It accepts full or exterior as an optional argument. Git ignores the reconstructed files. The unpacker uses only the standard library.

See the [model notes](../../../Tools/Northbound/R6/README.md) for materials, axes and scene setup. Run Verify.py, RouteCheck.py and SightCheck.py with NumPy for the geometry and static checks. [Camera positions](../../../Tools/Northbound/R6/ReviewCameras.json) reproduce the seven review viewpoints. Download the [offline comparison](Northbound-R6-Review.html) and open it locally to compare R5 and R6.

## Requested Unity results

- Import each model separately into a disposable HDRP review scene. Confirm dimensions, hull tint, bridge glass, relief direction and markings. Hide the six scale figures for player views.
- Capture the same angles with texture streaming on. Check frame timing, memory, batches and exterior transitions at sea.
- Inspect the helm sightlines. Carry a tote past the lower bow turn and aft cabin exit with moving crew, then repeat under roll when player collision and vessel motion are available.
- Record the tested commit, importer, Unity version, hardware and any unavailable tests with the captures. The Blender comparisons below are offline references.

![R5 and R6 side by side](Northbound-R6-Details.jpg)
