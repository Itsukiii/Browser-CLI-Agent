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
| .self.hand.value[10] | valid | 8p |  |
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
| .players.self.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .players.right.score | valid | 25000 |  |
| .players.right.wind | valid | 西 |  |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 4z |  |
| .players.right.discards.value[1] | valid | 9m |  |
| .players.right.discards.value[2] | valid | 1s |  |
| .players.right.discards.value[3] | valid | 6z |  |
| .players.right.discards.value[4] | valid | 6z |  |
| .players.right.melds | unknown | 3 visible objects | per-group evidence below; whole area completeness unproven |
| .players.right.melds.value[0] | valid | 3z |  |
| .players.right.melds.value[1] | valid | 3z |  |
| .players.right.melds.value[2] | valid | 3z |  |
| .players.right.melds.groups[0] | unknown | pon/unknown | visible adjacent tiles, sideways/back evidence and tile-code relation; source display convention not verified or position ambiguous |
| .players.opposite.score | valid | 25000 |  |
| .players.opposite.wind | valid | 北 |  |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 5 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.discards.value[0] | valid | 1z |  |
| .players.opposite.discards.value[1] | valid | 5z | neutral blank face after physical tile detection |
| .players.opposite.discards.value[2] | valid | 7z |  |
| .players.opposite.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.opposite.discards.value[4] | valid | 8m |  |
| .players.opposite.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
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
| .players.left.melds | unknown | 0 visible objects | per-group evidence below; whole area completeness unproven |
| .actions | valid | 3 visible objects |  |
| .actions.value[0] | valid | pon |  |
| .actions.value[1] | valid | chi |  |
| .actions.value[2] | valid | pass |  |

## Timing

```json
{
  "total": 2.464397999996436,
  "locate": 0.18208189999859314,
  "maa_template": 1.4689390997955343,
  "maa_ocr": 0.3498729999992065,
  "including_initialization_and_close": 2.7189145000011194
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
