# Mahjong Soul offline recognition

Stage: awaiting_pc_samples; Android preparation only.

Source SHA256: `2dbf80e8504ba58c4570e42304c0ba5ecabd9ace9b1ee706f072312575a02783`

Scores are algorithm similarity, not calibrated probabilities.

| Field | Status | Value | Reason |
| --- | --- | --- | --- |
| .scene | valid | normal_table | hand and round visual evidence |
| .match_class | valid | 金之间·四人南 |  |
| .round.name | valid | 东2局 |  |
| .round.honba | valid | 0 |  |
| .round.dealer | unknown | None | dealer requires reliable seat-wind evidence |
| .dora_indicators | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .dora_indicators.value[0] | valid | 2p |  |
| .remaining_tiles | valid | 余26 |  |
| .self.hand | unknown | 12 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 6m |  |
| .self.hand.value[1] | valid | 6m |  |
| .self.hand.value[2] | valid | 6p |  |
| .self.hand.value[3] | valid | 7p |  |
| .self.hand.value[4] | valid | 8p |  |
| .self.hand.value[5] | valid | 4s |  |
| .self.hand.value[6] | valid | 5s |  |
| .self.hand.value[7] | valid | 6s |  |
| .self.hand.value[8] | valid | 7s |  |
| .self.hand.value[9] | valid | 7s |  |
| .self.hand.value[10] | valid | 8s |  |
| .self.hand.value[11] | valid | 9s |  |
| .self.turn_timer | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.score | valid | 23000 |  |
| .players.self.wind | valid | 北 |  |
| .players.self.riichi | unknown | None | stick presence/absence not calibrated |
| .players.self.discards | unknown | 11 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 4z |  |
| .players.self.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[2] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[4] | valid | 4p |  |
| .players.self.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[8] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[9] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[10] | unknown | None | low similarity or ambiguous classes |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | valid | 21100 |  |
| .players.right.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 10 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 1z |  |
| .players.right.discards.value[1] | valid | 1m |  |
| .players.right.discards.value[2] | valid | 4z |  |
| .players.right.discards.value[3] | valid | 7z |  |
| .players.right.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[8] | valid | 5z | neutral blank face after physical tile detection |
| .players.right.discards.value[9] | unknown | None | low similarity or ambiguous classes |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | valid | 31900 |  |
| .players.opposite.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 11 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 2z |  |
| .players.opposite.discards.value[1] | valid | 4z |  |
| .players.opposite.discards.value[2] | valid | 6z |  |
| .players.opposite.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[6] | valid | 8m |  |
| .players.opposite.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[8] | valid | 1z |  |
| .players.opposite.discards.value[9] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[10] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | valid | 23000 |  |
| .players.left.wind | valid | 西 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 11 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 6z |  |
| .players.left.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[2] | valid | 8m |  |
| .players.left.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[4] | valid | 8m |  |
| .players.left.discards.value[5] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[7] | valid | 4m |  |
| .players.left.discards.value[8] | valid | 4z |  |
| .players.left.discards.value[9] | valid | 7z |  |
| .players.left.discards.value[10] | valid | 3m |  |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 3.91967840003781,
  "locate": 0.23094020003918558,
  "maa_template": 2.659944599494338,
  "maa_ocr": 0.44135450007161126,
  "including_initialization_and_close": 4.322067399974912
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
