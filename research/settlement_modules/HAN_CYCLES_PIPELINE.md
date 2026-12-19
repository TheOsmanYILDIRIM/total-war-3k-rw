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

## Resource settlement 3D review
Isolated `research/han-resource-3d` candidate, based on verified runtime v2 (not the rejected food optimization). Existing city geometry and live assets remain untouched. The new resource generator covers 39 existing visual slots: six stages each for farms, livestock, horses and fish; fixed candidates for 14 other county types and one neutral pass. Same V3 construction library, orthographic 60°/10°, 8 px/world source, 64 Cycles samples, 50% internal and 25% export, four phases, physically occluded lanterns, same ground material blend and pivot. New crop, ore, water, cloth and animal materials derive from the existing texture/normal family; resource geometry and site layouts are original procedural proposals. Water basins are bounded preview layouts, not surveyed map coastlines. No changes to city assets, economy, hit areas or controller. Review renders and mesh files are Actions artifacts; no production integration before visual approval.

### Resource review V1 — verified render candidate
Run [50502222313](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/50502222313) passed all 41 jobs at e3d031dbd65a603e2648ca46cb2fa470e12aeb07: 39 geometry preflights, 39 four-phase render jobs and aggregate review. Review artifact [17315074627](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/50502222313/artifacts/17315074627), 3,065,343 bytes; ZIP CRC and four contact sheets opened, manifest records 39 unique scene hashes and 156 RGBA renders. Individual model NPZ, layout, lanterns and four PNGs are separate run artifacts. First run 50501991810 exposed sub-ground animal legs and ore meshes; corrected ground coordinates and added full-library preflight. Visual review: mines and workshops within their families remain too similar at game scale; water is a rectangular basin preview, not map-aware shoreline. These are real 3D candidates, not approved replacements. No active game files changed; preserve verified runtime v2 and all city assets.

## Approved livestock source library — 2026-12-19
User approved the textured, rigged horse, cow, sheep and goat models and explicitly requested permanent Drive and GitHub archival for later use, not scene integration. Each GLB contains 21 joints and five static pose clips (neutral, head_down, look_left, step, tail_swing); source orientation is X forward, Z up. Use the included `bake_pose.py` to produce a textured static mesh per instance; requires NumPy and SciPy. No live game files changed. These approved animals supersede the rough procedural animal proposals only when a later scene revision explicitly imports them; all other resource compositions remain unapproved. Preview scripts may need the earlier textured-source directory; baking does not. Extreme joint angles may stretch locally. This is not an animation-cycle or IK rig.

Exact approved archive: [Han_Animals_Rigged.zip on Drive](https://drive.google.com/file/d/13Lp6-wE6XksKX43x6t8zKP_lhjjj2AQm/view), 33,433,416 bytes, SHA-256 `e77be965434a986cd944ca612ecf6cfad2103e33cf343a8d3497e5647c2a245a`. ZIP CRC passed. Drive metadata returned matching SHA-256 and size. GitHub stores the exact same archive as 43 ordered binary chunks (42 x 786432 bytes + 403272 bytes) in the existing `han_inputs/animals-rigged-00.bin` through `animals-rigged-42.bin`; each Git blob SHA verified against local bytes. Separate filename prefix keeps existing city `part-*.bin` inputs untouched. Restore from `research/settlement_modules`:

```sh
cat han_inputs/animals-rigged-*.bin > /tmp/Han_Animals_Rigged.zip
printf '%s  %s\n' e77be965434a986cd944ca612ecf6cfad2103e33cf343a8d3497e5647c2a245a /tmp/Han_Animals_Rigged.zip | sha256sum -c -
unzip -t /tmp/Han_Animals_Rigged.zip
```
Archive contains the four GLBs, `rig_manifest.json`, `bake_pose.py`, `rig_animals.py`, `preview_poses.py`, README and three visual review PNGs. Do not treat this archival approval as approval of water basins, mine geometry, vegetation or full resource layouts.
