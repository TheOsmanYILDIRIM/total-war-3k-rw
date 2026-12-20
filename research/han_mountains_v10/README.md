# Han mountain and tree library — V10 (approved)

User-approved local visual design on 2026-12-20. Four procedural mountain families, six textured independent vegetation prototypes and 465 placements. Exact source archive preserved without modification. Includes GLBs, NPZ geometry, albedo/normal textures, preview images and Blender/Python scripts. The tree normal map is approximate; software previews are not Cycles renders. Real Cycles and in-game integration remain pending. Original 2D terrain, game files and main branch are unchanged.

## Restore

From the repository root, run:

```sh
python research/han_mountains_v10/restore.py --extract han_v10_source
````

The restore script validates every Git blob SHA1, exact archive SHA256, byte count and ZIP CRC before extraction. Archive: 19,861,062 bytes, 93 files, 35 parts.

SHA256: `3b5debf1bd09b03a9a70ce872378264d2b7ed18bb83f7e5c0e19909b31e9b36c`

The archive contains the original `dag_v10/README_TR.txt` with workflow instructions and limitations.
