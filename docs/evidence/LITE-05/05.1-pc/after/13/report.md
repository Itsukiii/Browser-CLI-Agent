# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `1ee8510846aba7dd358eb660b352204fbd4784c5b3db754e14bcbb9a1d2cf1f8`

Scores are algorithm similarity, not calibrated probabilities.

| Field | Status | Value | Reason |
| --- | --- | --- | --- |
| .scene | valid | normal_table | hand and round visual evidence |
| .match_class | valid | 友人场·四人人机 |  |
| .round.name | valid | 东2局 |  |
| .round.honba | valid | 1 |  |
| .round.dealer | valid | self | four seat wind OCR results |
| .dora_indicators | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .dora_indicators.value[0] | valid | 5m |  |
| .remaining_tiles | valid | 余49 |  |
| .self.hand | unknown | 14 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 4m |  |
| .self.hand.value[1] | valid | 5m |  |
| .self.hand.value[2] | valid | 6m |  |
| .self.hand.value[3] | valid | 7m |  |
| .self.hand.value[4] | valid | 3p |  |
| .self.hand.value[5] | valid | 5p |  |
| .self.hand.value[6] | valid | 6p |  |
| .self.hand.value[7] | valid | 7p |  |
| .self.hand.value[8] | valid | 7s |  |
| .self.hand.value[9] | valid | 7s |  |
| .self.hand.value[10] | valid | 8s |  |
| .self.hand.value[11] | valid | 9s |  |
| .self.hand.value[12] | valid | 9s |  |
| .self.hand.value[13] | valid | 8s |  |
| .self.turn_timer | valid | 3+20 |  |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 東 |  |
| .players.self.riichi | valid | False | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 2z |  |
| .players.self.discards.value[1] | valid | 6z |  |
| .players.self.discards.value[2] | valid | 7z |  |
| .players.self.discards.value[3] | valid | 1z |  |
| .players.self.discards.value[4] | valid | 9p |  |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | valid | 26000 |  |
| .players.right.wind | valid | 南 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 1z |  |
| .players.right.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[2] | valid | 7z |  |
| .players.right.discards.value[3] | valid | 4z |  |
| .players.right.discards.value[4] | valid | 1z |  |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | valid | 26000 |  |
| .players.opposite.wind | valid | 西 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 4z |  |
| .players.opposite.discards.value[1] | valid | 9s |  |
| .players.opposite.discards.value[2] | valid | 2z |  |
| .players.opposite.discards.value[3] | valid | 1m |  |
| .players.opposite.discards.value[4] | valid | 1z |  |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | valid | 22000 |  |
| .players.left.wind | valid | 北 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 3z |  |
| .players.left.discards.value[1] | valid | 6z |  |
| .players.left.discards.value[2] | valid | 3z |  |
| .players.left.discards.value[3] | valid | 7z |  |
| .players.left.discards.value[4] | valid | 2m |  |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | valid | 2 visible objects |  |
| .actions.value[0] | valid | riichi |  |
| .actions.value[1] | valid | pass |  |

## Timing

```json
{
  "total": 1.870830300002126,
  "locate": 0.14641149999806657,
  "maa_template": 1.0663868996780366,
  "maa_ocr": 0.3083782000030624,
  "including_initialization_and_close": 2.193589999995311
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
