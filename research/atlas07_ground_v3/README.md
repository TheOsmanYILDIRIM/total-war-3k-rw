# Atlas 7 — V3 settlement ground reproducibility

Approved runtime sprites are in `Campaign/settlement_*_fixed.png`. This directory retains the exact inputs, processing code, manifest and validation from the approved V3 build; it does not change game logic or add runtime work.

## Rebuild

Tested with Python 3.13.5, Pillow 12.3.0, NumPy 2.3.5 and SciPy 1.17.0, with DejaVu Sans installed at the path in build.py (used only for previews).

```sh
python -m pip install Pillow==12.3.0 numpy==2.3.5 scipy==1.17.0
python research/atlas07_ground_v3/build.py
```

The script writes four fixed sprites, calibrated architecture, ground masks, preview sheets and manifest beside itself. Compare the SHA256 values of the four output PNG files with the committed manifest and Campaign files. Rebuild from the archive inputs was independently rerun: all four output PNG SHA256 values matched exactly.

## Sources and algorithm

- inputs/ground_atlas_original.webp: original four-cell village ground atlas (all four texture variants preserved).
- inputs/grass.png: normal grass; inputs/village.png: selected lower-left cell, resampled to 480×480.
- inputs/terrain.png: actual terrain preview sample; inputs/source.png: original AI architecture atlas.
- inputs/compact_plan.json and framing.json: native-scale geometry and camera framing.
- build.py: exact color/alpha cleanup, 50/50 base texture blend, three-scale seeded noise, 19px smoothstep ground boundary, path/yard masks, contact shadows, centered sprite export.
- manifest.json and validation.json: original output checksums, dimensions and V2–V3 validation.

Full V3 source archive including generated masks, comparisons, previews and runtime sprites: https://drive.google.com/file/d/1QT9dW4oyxzaiuChki_xthTS4n0G_589o/view
SHA256: 689576c7f82c24852d8e6c9b4ca199bee05ac3ea5b03d0da4767fee0c358a2b5

Validated game commit: 5751d663c771145a26f79b5f3998ae88e5698e5f
RWX CI: https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49896729092
Actual map alignment and Android test remain open. No merge to main.
