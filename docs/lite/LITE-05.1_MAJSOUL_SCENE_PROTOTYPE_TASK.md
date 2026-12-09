# LITE-05.1 · 历史入口迁移说明

> 2026-12-09 资源迁移：本文 `mjs-res-1/` 路径仅为历史交接来源，已清理。当前运行资源见 `plugins/majsoul/res/`，来源结论见 `plugins/majsoul/ASSETS.md`，脱敏样本见 `tests/majsoul/data/`，运行见 [离线说明](MAJSOUL_OFFLINE_RECOGNITION.md)。正式 PC 验收仍待样本。

> 本文件原先用于「真实友人房场景原型」的开发任务，已由用户在 2026-12-09 审批的新「先离线单张 PC 图片完整识别」路线更新。此路径保留以兼容先前子会话、旧提示词和已有链接。

**当前正式文档（阅读顺序）：**

1. [雀魂视觉插件技术设计](LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md)
2. [完整阶段与用户可见验收计划](LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md)
3. [阶段 1A · 静态 PC 图片完整识别任务书](LITE-05.1_MAJSOUL_OFFLINE_RECOGNITION_TASK.md)

实际当前阶段为 **1A**：Codex 先复用 `mjs-res-1/` 资源实现独立的离线图片识别入口、标注图、结构化 JSON、识别报告，用户稍后提供正式的 PC 正常对局截图来验收。和牌/结算阶段为 **1B**，在用户另行确认结算识别字段后开发。阶段 2 为批量离线验证，阶段 3 为多速率浏览器 Observer，阶段 4 为 Executor 操作。

**后续 Codex 工作以以上新文档为准；本旧路径仅负责文档导航，不再单独规定开发范围或验收条件。**
