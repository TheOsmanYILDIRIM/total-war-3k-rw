# Han Lv4 review (2026-12-18)
Isolated preview; no live game assets changed. Awaiting visual approval.

[Source and preview archive](https://drive.google.com/file/d/1UIVoy2Y7WSP0srK9cUcg_Waecde3Xy5L/view) SHA256 `ef030735af09ad56a26666edd82df385362d9fa08cb253dd4cbb42fbc5a58aac`.
Original inputs remain in [Drive](https://drive.google.com/drive/folders/1MQWD6T70XnkLaCIHABZ6UWPUgSpAterh).

Install numpy, Pillow, opencv-python-headless, scipy, shapely. Run `python research/settlement_modules/han_lv4_review.py --sources /path/to/zips --out ./review`.

37 buildings, 9 outside, 4 gates, 6 towers; 44 candidates audited. Local deterministic rerender matched output files and manifests byte-for-byte. 32.71458-degree projected shadow, 50/50 grass/soil, common continuous masonry. Admin silhouette ratio deviation +25.25%; baked sprite lighting and exact anchors unverified, cardinal angle approximation and proxy depth, existing matte retained, roof extraction manual. Wall section scaled 1.5x. Actual RW screenshot used as offline background, not live engine validation. No density or active asset changes; do not deploy before visual acceptance.

## Compact street variant (user requested)
Separate candidate, not the canonical plan. Same 37 buildings (9 outside) and functional types, 4 gates and 6 towers; wall plan dimensions 70% x 60% of previous, area 42%. Main streets 5.5, lanes 2.8 world units; compact residential rows, no sprite deformation. Courtyard compounds replaced by rows. Geometry checks for road, wall and building overlap passed; offline rendering only. Prior variant preserved. [Compact sources and preview ZIP](https://drive.google.com/file/d/11jrW1A0k4XUa2H7wLIJaw4bEb77yvc1m/view) SHA256 `e2b17c45fc782e76e7e75ecf3db80afd21ce2443159960d9c2722af23dea9a08`. Awaiting visual approval.

## Common-light experiment
Same compact placements, neutral procedural geometry (76,006 triangles), high-pass roof/wall texture samples, one directional shadow map (2700²) and three ambient/key ratios. Separate existing-sprite contrast/color grade is not inverse lighting. Local render and PNG/ZIP verification passed; no live engine test, photorealism or acceptance. Simplified roofs and materials remain below original CGI quality. [Experiment archive](https://drive.google.com/file/d/1-9DVq-z51gTNR1DNXAl53cjO62420y1P/view) SHA256 `7e31d82169b23af84a4bf586ef7013ce009bde57c11b1143e7d7d6237cca9014`. Use extracted original ZIPs in --work and previous compact output in --compact; --out selects output directory. Dependencies: numpy, scipy, Pillow, opencv-python-headless, numba. Run prototype then regrade with same arguments. No active asset changes.
