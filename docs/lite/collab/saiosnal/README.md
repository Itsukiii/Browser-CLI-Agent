# Saiosnal · 雀魂开发进度与计划

**2026-12-19 · 待联合评审**　[固定开发分支](https://github.com/Itsukiii/Browser-CLI-Agent/tree/dev/saiosnal) · [相对 lite 的变更](https://github.com/Itsukiii/Browser-CLI-Agent/compare/lite...dev/saiosnal) · [本批验证与复现](../handoffs/2026-12-19_saiosnal-integration_HANDOFF.md)

本分支汇总 Saiosnal 一侧的连续开发成果。当前版本包含 [PR #2](https://github.com/Itsukiii/Browser-CLI-Agent/pull/2) 的 R1、[PR #3](https://github.com/Itsukiii/Browser-CLI-Agent/pull/3) 的 R2-G 和 R4 采集工具。**此前两个 PR 的原始提交已保留在分支历史中。** 如果先审理旧 PR，合入本分支前请重新核对与 `lite` 的剩余差异，尤其留意压缩合并后的重复改动。

当前目标是把局内信息可靠地送到 CLI，让玩家从 CLI 发出操作，并由项目在浏览器中执行（「摸鱼」）。手动交互闭环稳定后，再推进规则或 AI 托管（「挂机」）。

## 本批更新

| 模块 | 可用能力和默认行为 | 评审重点 |
| --- | --- | --- |
| [R1 · 牌面复核](../handoffs/2026-12-17_R1-opencv_HANDOFF.md) | `--opencv` 切换精确复核，默认 Maa。六图五轮 Fast 中位耗时从 374 降至 320 ms | 复查赤五索低分候选、白板和拒识边界 |
| [R2-G · 左右牌河](../handoffs/2026-12-17_R2-G_HANDOFF.md) | `--edges` 启用 PC 侧河四角精修，默认关闭。回放器可显示两侧梯度 | 复查横置牌拆分、粘连与暗边内缩。既有开发样本未独立标注 |
| [R4 · 采集台](../../../../tools/r4_capture/README.md) | 一键启动、暂停、事件标记、容量预估。图形版默认 JPEG 95，CLI 默认标准 PNG | JPEG 95 在一批 140 帧中节省约 73% 容量，124 帧的手牌和四河牌码序列与 PNG 相同。标注及精度回归请选 PNG |
| [快速无损 PNG](../handoffs/2026-12-18_R4-collector_HANDOFF.md) | `--fast-png` 显式启用。16 对隔离回放 RGB 一致，单帧均值从 710 降至 205 ms，文件约增大 32% | 实战卡顿、有效帧率、大画面的单帧限制 |

上述结果来自离线或隔离回放。真实对局中的表现仍待验证。识别实验、截图方式均未替换线上默认路径。

## 如何复核

在干净的检出目录安装项目的 `majsoul` 与 `dev` 依赖。以下命令在仓库根目录执行，使用已脱敏的公开样本，无需登录游戏。

~~~powershell
python tools/majsoul_visualizer/run.py --check
python tools/majsoul_visualizer/run.py --edges --opencv --check
python tools/majsoul_visualizer/run.py --edges --opencv
~~~

在[回放器](../../../../tools/majsoul_visualizer/README.md)选择 PC 样本 08，打开「侧河梯度」，检查左右牌河的四角、候选与拒识结果。去掉任一开关可单独核对另一项改动。联合回归通过 428 项，另有 4 项外部浏览器测试未选。三种图片后缀在四种开关组合下均完成回放。

## 接下来

1. **独立复核 R1 与 R2-G。** 用新牌局和不同分辨率核对敏感牌型、漏检与误拆，记录识别耗时分布，保留默认后端对照。
2. **验证 R4 实战采集。** 同分辨率比较标准 PNG、快速 PNG 与 JPEG 95 的有效频率、前台流畅度和每分钟用量。按[采样实验章程](../handoffs/2026-12-17_R4-adaptive-sampling_HANDOFF.md)标注舍牌动画、宝牌翻开、遮挡消退及操作期限。
3. **推进「摸鱼」。** 先核对五域新帧、状态时效及安全输入链路，再做整局交互验证。CLI 展示样式待开发者会议确定。

## 协作方式

后续成果统一更新到 `dev/saiosnal`，以 `lite` 为合入目标。每次交付同步本页的变更、证据和下一步。独立任务保留对应的 [HANDOFF](../handoffs/)，评审意见请标明所核对的提交。分享复核材料时只提交脱敏样本或汇总数据。
