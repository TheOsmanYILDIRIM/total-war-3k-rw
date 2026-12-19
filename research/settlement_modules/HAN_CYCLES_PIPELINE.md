# Han city render pipeline — Blender Cycles 4.5 LTS

Source branch `research/han-lv4-review`. Generates offline transparent Rusted Warfare decal candidates, not live mod updates. No fire/smoke assets or rendered output images committed. Input pack contains the two user atlases, six procedural geometry excerpts, compact layout, ground/grass source textures and previously approved lamp locations; seven binary parts are joined and SHA256-checked before extraction. The source-only archive is also preserved on [Drive](https://drive.google.com/file/d/1TF5Ad1Tm1Lq1LehYGOaXAr4dBKs8y0LY/view). V3 mesh-only build produces the same 394866 triangles; camera, 12 material profiles, UVs and 37-building layout retained.

## Render
The Actions workflow runs four independent phases on CPU workers using Blender Cycles 4.5.3, 64 adaptive samples, denoising, up to eight light bounces, actual tangent normals and roughness materials. Night lights cast physically occluded illumination; locations are inherited estimates, not semantic window placements. Ground is the original projected texture; the renderer outputs transparent architecture, an independent shadow catcher, baseline and lit ground, composited decal and (night only) unlit architecture/emission difference. All four share the same 2240x1840 export canvas and pivot (1120,950). The final artifact includes SHA256 provenance and comparison sheet. Artist-selected sun/sky powers are a new lighting candidate, not a pixel-identical reproduction of the prior software renderer. The original C direction and phase directions are retained. No changes to active RW assets. Game device performance and crossfade still need testing.

Run in Python 3.11 from this directory:

```sh
python -m pip install -r requirements-cycles.txt
python prepare_scene.py --out /tmp/han-inputs
for phase in morning noon evening night; do
  python han_cycles_render.py --inputs /tmp/han-inputs --out /tmp/han-render/$phase --phase "$phase" --samples 64 --resolution 100
  python compose_cycles.py --inputs /tmp/han-inputs --render /tmp/han-render/$phase
done
python verify_cycles.py /tmp/han-render
```

The workflow automatically runs on relevant source changes to the research branch. Default render is full-size; manual workflow dispatch (when available on default branch) permits 8–512 samples and 25–200% render resolution with fixed output canvas. Download `han-daynight-render-<commit>` from the successful workflow run. Individual phase artifacts remain separately available. Avoid committing generated images, mesh, cache or Blender project files. `preview_effects.py` is historical only and is not used by this pipeline.

## Current runtime export (supersedes historical defaults above)
Default workflow tier is approved civic tier 4, not legacy. Internal render resolution 50%, export 25% of source canvas (~2 pixels/world unit), 64 samples. `export_percent=50` optionally doubles runtime resolution; internal resolution must be at least export resolution. Default artifact `han-game-sprites-<commit>` contains exactly morning.png, noon.png, evening.png, night.png, manifest.json. Each sprite includes terrain, architecture, shadow and night lights as applicable. `separate_shadows=true` exports four additional `_shadow.png` files and removes shadow catcher from the city images; draw shadow before city. All phases share a canvas and pivot. Raw passes stay on the runner, verified compact phase transport artifacts expire after one day. No final images are committed. Run `python pack_game.py phase <phase-render-dir> <compact-phase-dir> --percent 25` for each phase, then `python pack_game.py assemble <parent-containing-four-phase-dirs> <final-dir>`. The historical `verify_cycles.py` remains available for debugging full-size passes. Explicit `tier=legacy` remains for regression only.

## Readable lighting v2
Current art profile uses AgX medium-high contrast, per-phase exposure, revised sun/sky power and color, softened shadow edges, material-specific shader adjustments and less saturated terrain. Geometry, UV calibration, textures, camera, directions and export settings remain fixed. `manifest.json` includes lighting profile and `terrain_gain_by_phase` (linear RGB multipliers for a future map-wide tint, not yet implemented in RW). Do not apply these gains again to baked city sprites. Compare actual rendered output at game scale before acceptance.

## Fast Cycles production candidate
Resolution stays exactly 50% internal and 25% game export. `--phase all --runtime-fast --samples 32 --resolution 50` uses one persistent scene, adaptive threshold .04, minimum 8 samples, unchanged lighting, camera, materials, bounce settings, denoising and alpha composition. Only architecture, lit ground and shadow catcher are rendered: 12 passes instead of 17. Full legacy reference mode and diagnostic passes remain available. `fast_game_render.py` verifies PNGs and common geometry metadata; the exact-key GitHub Actions cache includes all transitive input/source hashes, engine dependency versions, tier and settings. Cached output is checked before use, original render commit retained, separate build commit recorded. Cache misses render, valid hits skip Blender installation and scene construction. Source changes conservatively invalidate every affected key; runtime-only edits do not. GitHub cache eviction can require rerender. Benchmark tiers 0/4/11 against original 64-sample outputs, plus actual cache restore, before promoting this isolated candidate. Quality and speed are not assumed until measured.
