# Mahjong Soul 离线视觉准备版本

运行入口 `bca-majsoul --image INPUT --output NEW_DIRECTORY`，生成原图标注、JSON 和报告。
安装、中文模型及完整示例见 `docs/lite/MAJSOUL_OFFLINE_RECOGNITION.md`。

`res/` 是唯一正式资源；来源与版权见 `ASSETS.md`。已提供 PC 默认牌桌自动定位和独立布局，保留6张脱敏样本与实际输出，正式验收等待用户/架构审阅。存在漏牌、误分类、未标定立直棒/按钮等限制，不能视为完整可信牌局读取器。

`Recognizer.recognize(rgb, source_id, observed_at=None)` 输入 RGB 全图和来源标识，输出字段级语义；`ImageVision` 使用固定 Maa v5.16.1 的 Resource-only Tasker。无 CDP、VisualTarget、ObservationRef 或输入授权；不能将离线 SHA 当成在线授权。
