# Mahjong Soul offline recognition

Stage: awaiting_user_review; layout: pc-browser-default-v1. Not user accepted.

Source SHA256: `99e011d6e253fa54951586a5d4465d8c787df909847cdf968974c309d488f98e`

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
| .remaining_tiles | valid | 余26 |  |
| .self.hand | unknown | 13 visible objects | visible objects only; completeness not established by a single image |
| .self.hand.value[0] | valid | 0m |  |
| .self.hand.value[1] | valid | 5m |  |
| .self.hand.value[2] | valid | 6m |  |
| .self.hand.value[3] | valid | 6m |  |
| .self.hand.value[4] | valid | 7m |  |
| .self.hand.value[5] | valid | 7m |  |
| .self.hand.value[6] | valid | 1p |  |
| .self.hand.value[7] | valid | 2p |  |
| .self.hand.value[8] | valid | 0p |  |
| .self.hand.value[9] | valid | 6p |  |
| .self.hand.value[10] | valid | 7p |  |
| .self.hand.value[11] | valid | 8p |  |
| .self.hand.value[12] | valid | 9p |  |
| .self.turn_timer | valid | 2 |  |
| .players.self.score | valid | 25000 |  |
| .players.self.wind | valid | 南 |  |
| .players.self.riichi | valid | False | calibrated self HUD glasses/empty appearance only; not deposit counter |
| .players.self.discards | unknown | 11 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | valid | 2s |  |
| .players.self.discards.value[1] | valid | 1m |  |
| .players.self.discards.value[2] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[3] | valid | 2s |  |
| .players.self.discards.value[4] | valid | 2s |  |
| .players.self.discards.value[5] | valid | 4p |  |
| .players.self.discards.value[6] | valid | 9s |  |
| .players.self.discards.value[7] | valid | 0s |  |
| .players.self.discards.value[8] | valid | 6s |  |
| .players.self.discards.value[9] | valid | 5p |  |
| .players.self.discards.value[10] | valid | 8m |  |
| .players.self.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .players.right.score | valid | 25000 |  |
| .players.right.wind | valid | 西 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 9 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 4z |  |
| .players.right.discards.value[1] | valid | 9m |  |
| .players.right.discards.value[2] | valid | 1s |  |
| .players.right.discards.value[3] | valid | 6z |  |
| .players.right.discards.value[4] | valid | 6z |  |
| .players.right.discards.value[5] | valid | 1m |  |
| .players.right.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[8] | valid | 2p |  |
| .players.right.melds | unknown | 3 visible objects | per-group evidence below; whole area completeness unproven |
| .players.right.melds.value[0] | valid | 3z |  |
| .players.right.melds.value[1] | valid | 3z |  |
| .players.right.melds.value[2] | valid | 3z |  |
| .players.right.melds.groups[0] | unknown | pon/unknown | visible adjacent tiles, sideways/back evidence and tile-code relation; source display convention not verified or position ambiguous |
| .players.opposite.score | valid | 25000 |  |
| .players.opposite.wind | valid | 北 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 10 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 1z |  |
| .players.opposite.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.opposite.discards.value[2] | valid | 7z |  |
| .players.opposite.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[4] | valid | 8m |  |
| .players.opposite.discards.value[5] | valid | 3s |  |
| .players.opposite.discards.value[6] | valid | 7z |  |
| .players.opposite.discards.value[7] | valid | 4z |  |
| .players.opposite.discards.value[8] | valid | 3p |  |
| .players.opposite.discards.value[9] | valid | 8m |  |
| .players.opposite.melds | unknown | 9 visible objects | per-group evidence below; whole area completeness unproven |
| .players.opposite.melds.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[2] | valid | 7p |  |
| .players.opposite.melds.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[5] | valid | 4s |  |
| .players.opposite.melds.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.value[8] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.melds.groups[0] | unknown | unknown/unknown | incomplete, unreadable or ambiguous visible meld; no missing tile inferred |
| .players.opposite.melds.groups[1] | unknown | unknown/unknown | horizontal flag conflicts with seat-relative classified orientation |
| .players.opposite.melds.groups[2] | unknown | unknown/unknown | incomplete, unreadable or ambiguous visible meld; no missing tile inferred |
| .players.left.score | valid | 25000 |  |
| .players.left.wind | valid | 東 |  |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 12 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.discards.value[1] | valid | 1m |  |
| .players.left.discards.value[2] | valid | 6z |  |
| .players.left.discards.value[3] | valid | 3m |  |
| .players.left.discards.value[4] | valid | 4m |  |
| .players.left.discards.value[5] | valid | 7m |  |
| .players.left.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[8] | valid | 2m |  |
| .players.left.discards.value[9] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[10] | valid | 9m |  |
| .players.left.discards.value[11] | valid | 9m |  |
| .players.left.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .actions | valid | 2 visible objects |  |
| .actions.value[0] | valid | pon |  |
| .actions.value[1] | valid | pass |  |

## Timing

```json
{
  "total": 5.925656899999012,
  "locate": 0.19441270000243094,
  "maa_template": 3.958613799593877,
  "maa_ocr": 0.3888114000001224,
  "including_initialization_and_close": 6.254287400006433
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
