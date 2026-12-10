# Mahjong Soul offline recognition

Stage: awaiting_pc_samples; Android preparation only.

Source SHA256: `282325371d6b8d403a69a04cab750855bb5d633bba1738800878f005bd2db193`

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
| .self.turn_timer | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.self.riichi | unknown | None | stick presence/absence not calibrated |
| .players.self.discards | unknown | 9 visible objects | visible objects only; completeness not established by a single image |
| .players.self.discards.value[0] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[2] | valid | 1m |  |
| .players.self.discards.value[3] | valid | 5z | neutral blank face after physical tile detection |
| .players.self.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[6] | valid | 4p |  |
| .players.self.discards.value[7] | unknown | None | low similarity or ambiguous classes |
| .players.self.discards.value[8] | unknown | None | low similarity or ambiguous classes |
| .players.self.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.right.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.right.riichi | unknown | None | stick presence/absence not calibrated |
| .players.right.discards | unknown | 7 visible objects | visible objects only; completeness not established by a single image |
| .players.right.discards.value[0] | valid | 9m |  |
| .players.right.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[2] | valid | 6z |  |
| .players.right.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[4] | valid | 1m |  |
| .players.right.discards.value[5] | unknown | None | low similarity or ambiguous classes |
| .players.right.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.right.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.opposite.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.opposite.riichi | unknown | None | stick presence/absence not calibrated |
| .players.opposite.discards | unknown | 0 visible objects | visible objects only; completeness not established by a single image |
| .players.opposite.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .players.left.score | unknown | None | OCR absent, ambiguous or format rejected |
| .players.left.wind | unknown | None | OCR absent, ambiguous or format rejected |
| .players.left.riichi | unknown | None | stick presence/absence not calibrated |
| .players.left.discards | unknown | 8 visible objects | visible objects only; completeness not established by a single image |
| .players.left.discards.value[0] | valid | 5z | neutral blank face after physical tile detection |
| .players.left.discards.value[1] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[2] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[3] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[4] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[5] | valid | 2m |  |
| .players.left.discards.value[6] | unknown | None | low similarity or ambiguous classes |
| .players.left.discards.value[7] | valid | 9m |  |
| .players.left.melds | unknown | 0 visible objects | visible tiles retained; group type/source require unambiguous grouping and sideways evidence |
| .actions | unknown | 0 visible objects | no supported sprite; absence not proven without PC calibration |

## Timing

```json
{
  "total": 1.877232599996205,
  "locate": 0.062189099997340236,
  "maa_template": 1.29312870020658,
  "maa_ocr": 0.2922271999923396,
  "including_initialization_and_close": 2.1378681999995024
}
```

## Boundaries

No hidden hands or disappeared discard history inferred. Meld grouping/source and riichi absence remain unknown without reliable evidence. Quads refer to original input pixels; local_box/local_quad use normalized layout; OCR candidate boxes use the explicitly named rotated ROI coordinate space. No click authority is emitted.
