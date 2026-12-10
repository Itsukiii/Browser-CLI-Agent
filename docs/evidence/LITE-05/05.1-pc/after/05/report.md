# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `e253a981ccedc3dcb92c17c2892f5e1a23c5b55b0371b8176f6a951f5e1e1826`

Scores are algorithm similarity, not calibrated probabilities.

| Field | Status | Value | Reason |
| --- | --- | --- | --- |
| .scene | valid | normal_table | hand and round visual evidence |
| .match_class | valid | 友人场·四人人机 |  |
| .round.name | valid | 东1局 |  |
| .round.honba | valid | 0 |  |
| .round.dealer | valid | left | four seat wind OCR results |
| .dora_indicators | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .dora_indicators.value[0] | valid | 5s |  |
| .remaining_tiles | valid | 余50 |  |
| .self.hand | unknown | 13 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 6m |  |
| .self.hand.value[1] | valid | 6m |  |
| .self.hand.value[2] | valid | 7m |  |
| .self.hand.value[3] | valid | 7m |  |
| .self.hand.value[4] | valid | 8m |  |
| .self.hand.value[5] | valid | 1p |  |
| .self.hand.value[6] | valid | 2p |  |
| .self.hand.value[7] | valid | 0p |  |
| .self.hand.value[8] | valid | 6p |  |
| .self.hand.value[9] | valid | 7p |  |
| .self.hand.value[10] | unknown | None | low similarity or ambiguous classes |
| .self.hand.value[11] | valid | 9p |  |
| .self.hand.value[12] | valid | 0s |  |
| .self.turn_timer | valid | 5+6 |  |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 南 |  |
| .players.self.riichi | valid | False | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 4 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 2s |  |
| .players.self.discards.value[1] | valid | 1m |  |
| .players.self.discards.value[2] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[3] | valid | 2s |  |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | valid | 25000 |  |
| .players.right.wind | valid | 西 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 4z |  |
| .players.right.discards.value[1] | valid | 9m |  |
| .players.right.discards.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[3] | valid | 6z |  |
| .players.right.discards.value[4] | valid | 6z |  |
| .players.right.melds | unknown | 3 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.melds.value[0] | valid | 3z |  |
| .players.right.melds.value[1] | valid | 3z |  |
| .players.right.melds.value[2] | valid | 3z |  |
| .players.opposite.score | valid | 25000 |  |
| .players.opposite.wind | valid | 北 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 1z |  |
| .players.opposite.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.opposite.discards.value[2] | valid | 7z |  |
| .players.opposite.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[4] | valid | 8m |  |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | valid | 25000 |  |
| .players.left.wind | valid | 東 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 6 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.discards.value[1] | valid | 1m |  |
| .players.left.discards.value[2] | valid | 6z |  |
| .players.left.discards.value[3] | valid | 3m |  |
| .players.left.discards.value[4] | valid | 4m |  |
| .players.left.discards.value[5] | valid | 7m |  |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | valid | 3 visible objects |  |
| .actions.value[0] | valid | pon |  |
| .actions.value[1] | valid | chi |  |
| .actions.value[2] | valid | pass |  |

## Timing

```json
{
  "total": 2.2444590000013704,
  "locate": 0.1661480999973719,
  "maa_template": 1.3107103000729694,
  "maa_ocr": 0.31638010001188377,
  "including_initialization_and_close": 2.521749399995315
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
