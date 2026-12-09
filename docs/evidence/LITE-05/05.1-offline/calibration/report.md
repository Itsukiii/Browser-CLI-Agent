# Mahjong Soul offline recognition

Stage: awaiting_pc_samples; Android preparation only.

Source SHA256: `c9429edf29c9ed5fcca528eb60498df0d160659905d7bc4468a1f8104317591c`

Scores are algorithm similarity, not calibrated probabilities.

| Field | Status | Value | Reason |
| --- | --- | --- | --- |
| .scene | valid | normal_table | hand and round visual evidence |
| .match_class | valid | 金之间·四人南 |  |
| .round.name | valid | 东1局 |  |
| .round.honba | valid | 0 |  |
| .round.dealer | unknown | None | dealer requires reliable seat-wind evidence |
| .dora_indicators | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .dora_indicators.value[0] | valid | 7m |  |
| .remaining_tiles | valid | 余39 |  |
| .self.hand | unknown | 11 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 3m |  |
| .self.hand.value[1] | valid | 3m |  |
| .self.hand.value[2] | valid | 0m |  |
| .self.hand.value[3] | valid | 6m |  |
| .self.hand.value[4] | valid | 8m |  |
| .self.hand.value[5] | valid | 9m |  |
| .self.hand.value[6] | valid | 3p |  |
| .self.hand.value[7] | valid | 4p |  |
| .self.hand.value[8] | valid | 5s |  |
| .self.hand.value[9] | valid | 5s |  |
| .self.hand.value[10] | valid | 1m |  |
| .self.turn_timer | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 東 |  |
| .players.self.riichi | unknown | None | stick presence/absence not calibrated |
| .players.self.discards | unknown | 8 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 7z |  |
| .players.self.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[3] | valid | 3s |  |
| .players.self.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[5] | valid | 4p |  |
| .players.self.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[7] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.melds | unknown | 3 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.self.melds.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.self.melds.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.self.melds.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.right.score | valid | 25000 |  |
| .players.right.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 6 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 4z |  |
| .players.right.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.right.discards.value[2] | valid | 1z |  |
| .players.right.discards.value[3] | valid | 1m |  |
| .players.right.discards.value[4] | valid | 1m |  |
| .players.right.discards.value[5] | valid | 4m |  |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | valid | 25000 |  |
| .players.opposite.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 8 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 4z |  |
| .players.opposite.discards.value[1] | valid | 7z |  |
| .players.opposite.discards.value[2] | valid | 1z |  |
| .players.opposite.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[5] | valid | 7s |  |
| .players.opposite.discards.value[6] | valid | 4m |  |
| .players.opposite.discards.value[7] | valid | 6z |  |
| .players.opposite.melds | unknown | 6 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.melds.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[3] | valid | 2z |  |
| .players.opposite.melds.value[4] | valid | 2z |  |
| .players.opposite.melds.value[5] | valid | 2z |  |
| .players.left.score | valid | 25000 |  |
| .players.left.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 8 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[1] | valid | 2z |  |
| .players.left.discards.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[3] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.discards.value[4] | valid | 1z |  |
| .players.left.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.left.melds | unknown | 3 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.melds.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.left.melds.value[1] | valid | 3z |  |
| .players.left.melds.value[2] | unknown | None | low similarity or ambiguous classes |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 5.454695700027514,
  "locate": 0.23203970002941787,
  "maa_template": 3.815487600688357,
  "maa_ocr": 0.4338984001078643,
  "including_initialization_and_close": 5.919856799999252
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
