# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `dcdd743c8b17b6a54d0ee91caa4d87a6ba5a247f9be1b199d29b4656a5163b45`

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
| .remaining_tiles | valid | 余68 |  |
| .self.hand | unknown | 14 visible objects | visible objects only; completeness not established by a single image |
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
| .self.hand.value[10] | valid | 0s |  |
| .self.hand.value[11] | valid | 3z |  |
| .self.hand.value[12] | valid | 5z | neutral blank face after physical tile detection |
| .self.hand.value[13] | valid | 8m |  |
| .self.turn_timer | valid | 4+20 |  |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 南 |  |
| .players.self.riichi | valid | False | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | valid | 25000 |  |
| .players.right.wind | valid | 西 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | valid | 25000 |  |
| .players.opposite.wind | valid | 北 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | valid | 25000 |  |
| .players.left.wind | valid | 東 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 1 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 1.2665099000005284,
  "locate": 0.15582269999868004,
  "maa_template": 0.6438005999661982,
  "maa_ocr": 0.2992519000035827,
  "including_initialization_and_close": 1.5542315000056988
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
