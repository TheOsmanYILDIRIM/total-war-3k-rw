# Han V11 mines — approved design, integration candidate

User approved V11 jade, iron, copper and salt compositions. This branch includes exact V11 render inputs (203 files) and the previously approved V10 mountain/tree library. Full original archive including GLBs and previews is in Drive: https://drive.google.com/file/d/12WB6mLgUA_YkrZV3RNwdL6ak8XtzWEub/view. Its SHA256 is 4c88e10cb1971fdc77893b6b27edf148c823ffd3d22ff26c164eaf066518830d. No game assets or economy modified yet.

Workflow restores and verifies both input archives, runs Cycles 4.5.3 with 64 samples and 4x oversampling at 12 pixels/unit, then produces centered candidate sprites with the existing game filenames and a V65 map overlay report for all 23 relevant sites. Existing mine dimensions are smaller; water/road/bridge overlap and nameplate clearance must be reviewed before any replacement. Overlay reports are conservative, not collision validation. Morning/evening/night are supported by the preserved renderer but this pilot runs noon only. Do not activate replacement assets until reviewed.

Source restore: `python research/han_mountains_v10/restore.py --extract han_source`; `python research/han_mines_v11/restore.py han_source`.
