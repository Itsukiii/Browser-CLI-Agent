# LITE-04.2 · Zoom80 预检失败架构复核（2026-12-05）

> 复核对象：`lite@60ecc01942ffcd817d297f1dc444fd952b3ccc0e`，实现与证据 `fed3c4b`。
> **裁决：本轮缩放预检未通过，安全停止与证据保留认可；旧 DPR2 raw/nonraw 四条真实闭环认可状态不变。80% nonraw 仍未补证，LITE-04.2 整阶段仍未 Accepted。**

## 复核依据

直接读取远端源码与 `docs/lite/LITE-04.2_ZOOM80_CLICK_HANDOFF.md`、`docs/evidence/LITE-04/04.2-zoom80-click/` 中原始 `geometry/report.json`、`geometry-process/stderr.txt`、实际执行版本快照、历史几何对照、回归记录。本次架构会话没有 Windows/Edge/Maa 实测环境，复核结论不等于二次执行。

## 事实与判断

1. 唯一一次真实 Edge 预检通过原有 242 文件证据 gate，在 owned Target 上发送了 Ctrl+0、Ctrl+-、Ctrl+-，随即执行旧断言 `abs(actual.runtime.dpr / baseline.runtime.dpr - 0.8) < .01` 并抛出 `AssertionError`。运行中没有最大化窗口、Maa 新帧、Quiz 选择或确认点击，因此没有新的 80% 合法几何或点击闭环证据。
2. 原执行源码在断言**之后**才保存 `flow.zoom`，也未记录 window bounds。失败时 baseline/actual 数值未知；不能认定实际停在何种 zoom，亦无法将失败归因为丢失快捷键、系统焦点或者浏览器异步更新。
3. 当前最新代码已在断言前保留缩放读数、在快捷键前记录窗口信息，增加绝对 zoom 与 DPR 相对比例联合验证，且 `restore_baseline_window()` 会记录 owned window 最大化前后尺寸并检查 WindowID。**这些最终修复仅经过离线测试**，当前失败不是以最终代码执行的。
4. 值得下一轮优先排查的时序点：当前 `desktop_key(0x30)` 后立即采集 baseline，连续发送两个 `desktop_key(0xBD)` 之间未逐步确认 zoom 状态。此为源码可见的潜在竞态，而非已证根因。`desktop_key()` 自带窗口聚焦与 `SW_RESTORE`，最大化应安排于快捷键完成之后，届时还需实际重新测量几何。
5. 原始日志证实 native stop/released、Tasker/Controller/Resource 释放、CDP pending=0/reader=false/connected=false、owned Target 清理且原 Target 保留。专项回归 150 passed / 1 historical xfail，Ruff、格式、mypy 和构建通过。本轮未执行全量离线及干净 wheel 验证。
6. 历史验证配置为 100% viewport 1915×1637，80% viewport 2394×2046、Capture 2873×2454、Maa nonraw 843×720；上一轮拒绝配置则为 80% viewport 1747×1326、Capture 2097×1590、Maa 950×720。两份历史记录都没有 outer window bounds，不能伪造该尺寸或仅按百分比推算最终 capture。

## 裁决与后续

- 优先将**缩放准备**拆成可观察的 Ctrl+0→100%，第一次 Ctrl+-→90%，第二次 Ctrl+-→80% 三个步骤。每个步骤只发送一次真实按键，通过 bounded passive readback 等待状态稳定并完整记录读数；若任一步未达到预期，按实际失败停止并清理，保留前后读数。无需改写已稳定的 BCA 产品协议。
- 在得到实测 80% 且浏览器 absolute/relative zoom 一致后执行 owned window 的可控最大化，再用**新帧真实几何及完整 guard**验证是否恢复旧许可组合。先 geometry-only 输出成功，再单独运行 correct/wrong 两条受控真实点击，原始输出各自留存；真实失败不自动重试。
- 若窗口最大化后仍不匹配旧许可组合，记录实际新几何，依既有路线 B 重新建立独立 20 场景安全矩阵与固定哈希门禁后才允许新组合技术点击。
- 下一轮执行说明：`docs/lite/LITE-04.2_ZOOM80_SETTLING_TASK.md`。04.3 正式 CLI 仍由后续架构裁决决定。

**本轮不因一次缺数值的预检失败而改变图像白名单，也不把未经实机复现的模拟单测当作几何通过。**
