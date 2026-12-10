# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `0ba8e04903549a2af38063cedd3d2a51958401efbeecb02baf5ca3379cbf4027`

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
| .remaining_tiles | unknown | None | OCR absent, ambiguous or format rejected |
| .self.hand | unknown | 13 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 4m |  |
| .self.hand.value[1] | valid | 5m |  |
| .self.hand.value[2] | valid | 6m |  |
| .self.hand.value[3] | valid | 7m |  |
| .self.hand.value[4] | valid | 5p |  |
| .self.hand.value[5] | valid | 6p |  |
| .self.hand.value[6] | valid | 7p |  |
| .self.hand.value[7] | valid | 7s |  |
| .self.hand.value[8] | valid | 7s |  |
| .self.hand.value[9] | valid | 8s |  |
| .self.hand.value[10] | valid | 8s |  |
| .self.hand.value[11] | valid | 9s |  |
| .self.hand.value[12] | valid | 9s |  |
| .self.turn_timer | valid | 4+12 |  |
| .players.self.score | valid | 24000 |  |
| .players.self.wind | valid | 東 |  |
| .players.self.riichi | valid | True | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 6 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 2z |  |
| .players.self.discards.value[1] | valid | 6z |  |
| .players.self.discards.value[2] | valid | 7z |  |
| .players.self.discards.value[3] | valid | 1z |  |
| .players.self.discards.value[4] | valid | 9p |  |
| .players.self.discards.value[5] | valid | 3p |  |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | valid | 26000 |  |
| .players.right.wind | valid | 南 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 6 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 1z |  |
| .players.right.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[2] | valid | 7z |  |
| .players.right.discards.value[3] | valid | 4z |  |
| .players.right.discards.value[4] | valid | 1z |  |
| .players.right.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | valid | 26000 |  |
| .players.opposite.wind | valid | 西 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 6 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 4z |  |
| .players.opposite.discards.value[1] | valid | 9s |  |
| .players.opposite.discards.value[2] | valid | 2z |  |
| .players.opposite.discards.value[3] | valid | 1m |  |
| .players.opposite.discards.value[4] | valid | 1z |  |
| .players.opposite.discards.value[5] | unknown | None | low similarity or ambiguous classes |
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
| .actions.value[0] | valid | ron |  |
| .actions.value[1] | valid | pass |  |

## Timing

```json
{
  "total": 2.106476400003885,
  "locate": 0.13952100000460632,
  "maa_template": 1.23656789996312,
  "maa_ocr": 0.32713039998634486,
  "including_initialization_and_close": 2.3919050000040443
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
