# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `b8e253f2f2d22195c72fa3c2e9f9b68c55d692f458aa9870d1f367775d89e830`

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
| .remaining_tiles | valid | 余53 |  |
| .self.hand | unknown | 14 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 4m |  |
| .self.hand.value[1] | valid | 5m |  |
| .self.hand.value[2] | valid | 6m |  |
| .self.hand.value[3] | valid | 7m |  |
| .self.hand.value[4] | valid | 3p |  |
| .self.hand.value[5] | valid | 5p |  |
| .self.hand.value[6] | valid | 6p |  |
| .self.hand.value[7] | valid | 7p |  |
| .self.hand.value[8] | valid | 9p |  |
| .self.hand.value[9] | valid | 7s |  |
| .self.hand.value[10] | valid | 7s |  |
| .self.hand.value[11] | valid | 8s |  |
| .self.hand.value[12] | valid | 9s |  |
| .self.hand.value[13] | valid | 9s |  |
| .self.turn_timer | valid | 5+20 |  |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 東 |  |
| .players.self.riichi | valid | False | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 4 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 2z |  |
| .players.self.discards.value[1] | valid | 6z |  |
| .players.self.discards.value[2] | valid | 7z |  |
| .players.self.discards.value[3] | valid | 1z |  |
| .players.self.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .players.right.score | valid | 26000 |  |
| .players.right.wind | valid | 南 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 4 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 1z |  |
| .players.right.discards.value[1] | valid | 1s |  |
| .players.right.discards.value[2] | valid | 7z |  |
| .players.right.discards.value[3] | valid | 4z |  |
| .players.right.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .players.opposite.score | valid | 26000 |  |
| .players.opposite.wind | valid | 西 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 4 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 4z |  |
| .players.opposite.discards.value[1] | valid | 9s |  |
| .players.opposite.discards.value[2] | valid | 2z |  |
| .players.opposite.discards.value[3] | valid | 1m |  |
| .players.opposite.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .players.left.score | valid | 22000 |  |
| .players.left.wind | valid | 北 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 4 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 3z |  |
| .players.left.discards.value[1] | valid | 6z |  |
| .players.left.discards.value[2] | valid | 3z |  |
| .players.left.discards.value[3] | valid | 7z |  |
| .players.left.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 2.141717799997423,
  "locate": 0.17769379999663215,
  "maa_template": 1.2237044998328201,
  "maa_ocr": 0.35240669999620877,
  "including_initialization_and_close": 2.4492841999890516
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
