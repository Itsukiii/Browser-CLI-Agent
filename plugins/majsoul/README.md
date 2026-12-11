# Mahjong Soul 离线视觉准备版本

运行入口 `bca-majsoul --image INPUT --output NEW_DIRECTORY`，生成原图标注、JSON 和报告。
安装、中文模型及完整示例见 `docs/lite/MAJSOUL_OFFLINE_RECOGNITION.md`。

`res/` 是唯一正式资源；来源与版权见 `ASSETS.md`。已提供 PC 默认牌桌自动定位和独立布局，保留6张脱敏样本与实际输出，正式验收等待用户/架构审阅。存在漏牌、误分类、未标定立直棒/按钮等限制，不能视为完整可信牌局读取器。

`Recognizer.recognize(rgb, source_id, observed_at=None)` 输入 RGB 全图和来源标识，输出字段级语义；`ImageVision` 使用固定 Maa v5.16.1 的 Resource-only Tasker。无 CDP、VisualTarget、ObservationRef 或输入授权；不能将离线 SHA 当成在线授权。


## PC semantic continuation (2026-12-11)

Meld groups retain tile indices, original red-five codes, seat-relative order,
sideways evidence and individually unknown type/source. Chi uses the upstream
rule. Pon source mapping uses the user-confirmed left/middle/right sideways rule, converted from the calling seat to global relative seats. Kan source is not inferred from this rule.
Kan subtypes require explicit four-face/back/stack evidence; real kan images are
still missing. Group annotations and report values come from the same JSON.

PC 1s/8p have a bounded sigma=1 antialias retry only after a strong baseline lead;
all 36 nonblank classes still compete at unchanged 0.68 similarity / 0.055 margin.
Original and retry scores remain in candidates. Highlighted red 0p stays unknown.
A blank dora face cannot distinguish a white dragon from complete glare erasure,
so it is unknown. There is no cross-frame cache in this offline stage.

Hand collection validity additionally requires an unfiltered, bounded, regular
13/14-body row without unexplained gaps. It describes currently visible row
coverage, not hidden or historically missing cards. Rivers and whole meld/dora
areas remain unknown where independent completeness evidence is absent.
Other-seat riichi needs real positive/negative samples; lack of a match is not false.
See `docs/lite/LITE-05.1_MAJSOUL_SEMANTIC_COMPLETION_HANDOFF.md` for evidence and limits.
