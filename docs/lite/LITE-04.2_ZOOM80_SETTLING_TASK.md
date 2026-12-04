# LITE-04.2 · Zoom80 阶段读回、窗口复现与受限补证任务

> 日期：2026-12-05。仅在 `lite` 实施。
> 先读 `docs/lite/LITE-04.2_ZOOM80_PREFLIGHT_REVIEW_2026-12-05.md`、`docs/lite/LITE-04.2_ZOOM80_CLICK_HANDOFF.md` 和此前 `LITE-04.2_ZOOM80_GEOMETRY_TASK.md`。现有 DPR2 正/负四条真实闭环已经作为技术证据认可，本轮聚焦 80% nonraw 的缺失链路。

## 目标

排除实际桌面缩放按键与浏览器状态读回之间的时序不确定性，记录可重现的 80% 窗口及截图几何，并在通过严格准入的配置上完成 correct/wrong 两条 Quiz 真实点击、结算闭环。

## 1. 先使缩放准备可观测

在实验测试层精简修改 `quiz_scoped_click_probe.py` 和 `quiz_zoom80_geometry.py`：

1. 记录 owned Target ID、WindowID、操作前 window bounds 及初始浏览器 metrics；保留已有 gate 在 BrowserSession/Input 对象创建之前执行的顺序。
2. 在当前 owned 前台窗口依次执行 `Ctrl+0`（预期100%）、第一下 `Ctrl+-`（90%）、第二下 `Ctrl+-`（80%）。每条按键**仅派发一次**；按键后用有界、只读的 `metrics(session)` 周期采样确认绝对 `cssVisualViewport.zoom` 及 `devicePixelRatio` 比例达到本步目标，记录每次采样值、时间、前台身份和观测到的状态稳定性。有限等待不构成再次发送输入；不得根据睡眠时间直接认定成功。
3. 验证最终绝对 zoom≈0.8、相对 100% DPR≈0.8；记录中间 100%、90%、80% 状态，误差口径保持与现有真实 Edge 测试一致。任何阶段超时或不一致，**不进入最大化或 Quiz 行为**，立即保留本轮诊断并清理。
4. `desktop_key()` 会对 owned 窗口执行 `SW_RESTORE`；为复现尺寸，将 `restore_baseline_window()` 安排在全部快捷键成功后。记录 Browser.getWindowForTarget / Browser.setWindowBounds 请求与实测回读的 bounds，核对 WindowID、当前绑定及 owned 页面。可观察的窗口布局差异应进入报告，而不是推定已有窗口外框尺寸。

优先小幅提炼一处仅用于测试的「发送单次快捷键 + 有界被动读回」序列，避免将同样逻辑复制进多个入口。验证应区分：按键被发送、浏览器确认缩放、窗口几何恢复、Maa 新帧准入，这四个不同层次。

## 2. 先做独立 geometry-only 实验

使用新的唯一输出目录执行一次 `--zoom80-baseline --geometry-only` 真实 Edge/Maa 预检，保存完整中间缩放与窗口读回、实际 screenshot/Capture/Maa 尺寸、FrameID、新帧当前来源和 guard 结果。

- 已许可基线：100% CSS 1915×1637；真实80% CSS 2394×2046、Capture raw 2873×2454、Maa nonraw 843×720（实际捕获结果为准）。
- 执行当前 `check_capture()` 全量约束（图像大小、raw、viewport、DPR/zoom、scroll/crop、owned document、Target/session/generation、来源时效）。不要用 window bounds 或配置标签取代新截图准入。
- 记录所有关键读取，包括校验失败前的读取；失败可中止本次实验，原始失败目录原样留存。

## 3. 条件满足后的真实闭环

仅当**独立 geometry-only** 结果已验证属于许可组合时，再以新的输出目录运行 `correct` 和 `wrong` 两条受控真实答题。每条要求新帧来源和回合约束、Maa 正确候选、选项和确认双输入 confirmed、选中态、`±1` 视觉计分、新题回合、实际网页10秒限制。现有 `ObservationCoordinator._gate`、2秒来源时效、ObservationRef一次性授权、native/CDP双确认和严格资源释放继续使用。若任何真实环节失败，停止剩余用例，不因失败而重发点击；保留完整错误及清理记录。

如果绝对缩放有效但最大化后仍不能达到旧基线尺寸，请交付完整实际几何与未许可拒绝证明，下一步才考虑旧任务书中的**路线 B**（该真实尺寸独立20场景矩阵、原始哈希及新许可）；本轮先确保缩放阶段可测、窗口复现成败有明确数值。

## 4. 测试与交付

- 增加/修改离线单测：逐步100→90→80读回成功；缺一步、读回超时、非有限值、比例/绝对量不一致、WindowID/Target漂移和尺寸拒绝；使用可控模拟 readback，断言每个快捷键最多执行一次、失败前诊断已经保留。测试允许的被动采样次数应有界。
- 运行相关 pytest（含模型的 Vision 和 Quiz guard）、Ruff/format/mypy、构建，记录真实执行命令及结果。Edge/Maa 实验串行；保持旧242文件准入证据及原始失败目录不变。
- 原始只读预检、按键/metrics时间序列、窗口及图像几何、失败栈、资源清理、成功时的8层关联点击与结算记录：`docs/evidence/LITE-04/04.2-zoom80-settling/`（独立子目录，禁止覆盖）。
- 交接报告：`docs/lite/LITE-04.2_ZOOM80_SETTLING_HANDOFF.md`。区分本轮真实运行版本与可能的事后离线修正，给出是否达到80%、最大化前后窗口、是否通过独立 geometry-only、是否完成两条真实闭环；不能把仅离线测试通过写成 Edge 实证。
- 提交推送 `lite`，核对远端 SHA/工作树，简短前台汇报实际结果、测试数及文档路径；由架构主会话继续判定阶段。

优先得到**可诊断、可重复的真实缩放读回**。按阶段条件推进，不为扩大测试范围提前改动产品 Vision、Bridge、Coordinator 或授权时间阈值。
