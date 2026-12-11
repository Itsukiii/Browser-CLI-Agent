# Object and group comparison

Codex visual self-check, not independent ground truth. Original quads, candidates,
color deltas, scores and cropped faces are in comparison.json/diagnostics.

| Sample / region | Before | Final | Limitation |
|---|---|---|---|
|05 hand10,08 hand11|unknown|8p|same style, unchanged global thresholds|
|05/08 right river2|unknown|1s|real low-resolution bird glyph|
|12/13/15 right river1|unknown|1s|same game position, correlated examples|
|01 hand6|unknown|unknown highlighted 0p|glare information loss|
|05/08 right meld|pon / unknown source|pon / self|user confirmed caller-left sideways rule|
|08 opposite melds|unknown triplets|three geometry groups, unknown types|7 unread glyphs|
|15 self river last|sideways 3p|unchanged|no removed history inferred|
|15 self riichi|true|true|other seats lack positive samples|

Rows/columns remain the same on these six images. Hand read count 78/81 -> 80/81;
all previously known tile labels unchanged. Rivers still have 9 rejected objects.
Dark blank rejection and dora blank/glare ambiguity are conservative; no authentic
sweep-light peak or kan example was available. No online fusion was implemented.
