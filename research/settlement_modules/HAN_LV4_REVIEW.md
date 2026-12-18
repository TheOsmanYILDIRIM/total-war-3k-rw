# Han Lv4 review (2026-12-18)
Isolated preview; no live game assets changed. Awaiting visual approval.

[Source and preview archive](https://drive.google.com/file/d/1UIVoy2Y7WSP0srK9cUcg_Waecde3Xy5L/view) SHA256 `ef030735af09ad56a26666edd82df385362d9fa08cb253dd4cbb42fbc5a58aac`.
Original inputs remain in [Drive](https://drive.google.com/drive/folders/1MQWD6T70XnkLaCIHABZ6UWPUgSpAterh).

Install numpy, Pillow, opencv-python-headless, scipy, shapely. Run `python research/settlement_modules/han_lv4_review.py --sources /path/to/zips --out ./review`.

37 buildings, 9 outside, 4 gates, 6 towers; 44 candidates audited. Local deterministic rerender matched output files and manifests byte-for-byte. 32.71458-degree projected shadow, 50/50 grass/soil, common continuous masonry. Admin silhouette ratio deviation +25.25%; baked sprite lighting and exact anchors unverified, cardinal angle approximation and proxy depth, existing matte retained, roof extraction manual. Wall section scaled 1.5x. Actual RW screenshot used as offline background, not live engine validation. No density or active asset changes; do not deploy before visual acceptance.
