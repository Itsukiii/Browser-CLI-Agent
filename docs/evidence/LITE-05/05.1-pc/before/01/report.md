# Mahjong Soul offline recognition

Stage: awaiting_pc_samples; Android preparation only.

Source SHA256: `c006509d047e34f14d7aefa842ff3eead24602ffadf376971478699c0d430ceb`

Scores are algorithm similarity, not calibrated probabilities.

| Field | Status | Value | Reason |
| --- | --- | --- | --- |
| .scene | unknown | None | hand and round visual evidence |
| .match_class | unknown | None | OCR absent, ambiguous or format rejected |
| .round.name | unknown | None | OCR absent, ambiguous or format rejected |
| .round.honba | unknown | None | OCR absent, ambiguous or format rejected |
| .round.dealer | unknown | None | dealer requires reliable seat-wind evidence |
| .dora_indicators | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .remaining_tiles | unknown | None | OCR absent, ambiguous or format rejected |
| .self.hand | unknown | 12 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 6m |  |
| .self.hand.value[1] | valid | 6m |  |
| .self.hand.value[2] | valid | 7m |  |
| .self.hand.value[3] | valid | 7m |  |
| .self.hand.value[4] | valid | 1p |  |
| .self.hand.value[5] | valid | 2p |  |
| .self.hand.value[6] | unknown | None | low similarity or ambiguous classes |
| .self.hand.value[7] | valid | 6p |  |
| .self.hand.value[8] | valid | 8p |  |
| .self.hand.value[9] | valid | 2s |  |
| .self.hand.value[10] | unknown | None | low similarity or ambiguous classes |
| .self.hand.value[11] | valid | 3z |  |
| .self.turn_timer | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.riichi | unknown | None | stick presence/absence not calibrated |
| .players.self.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.left.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 1.3832185999999638,
  "locate": 0.0601643000045442,
  "maa_template": 0.888099499992677,
  "maa_ocr": 0.32253299999865703,
  "including_initialization_and_close": 1.7157791999998153
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
