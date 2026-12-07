# LITE-04.2 · Zoom80 可控窗口、时效初筛与独立准入补证

> 任务日期：2026-12-07；仅在 `lite` 开发。
> 必读：`AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/lite/LITE-04.2_ZOOM80_SETTLING_ARCH_REVIEW_2026-12-07.md`、`docs/lite/LITE-04.2_ZOOM80_SETTLING_HANDOFF.md`、`docs/lite/LITE-04.2_ZOOM80_GEOMETRY_TASK.md`。
> **目标：** 用有限成本决定真实桌面80%缩放nonraw是否可在当前设备上完成2秒动作级观察，并且只有通过完整独立证据后才尝试受限真实Quiz选择/确认/结算。

## 1. 可控窗口的只读几何试验

1. 延续上轮已实机证明的 `settle_zoom80()`：owned Target/WindowID/document/foreground固定、100→90→80依次单次快捷键和有界被动读回。将窗口恢复到 `normal` 状态后，用 `Browser.setWindowBounds` 在自有窗口上**显式设置宽高**，再完整读取回传 bounds、CSS viewport、DPR/zoom、Capture原图与Maa nonraw尺寸。
2. 基于本机最大化时实测 CSS `2390×1335`、raw `2868×1602`、Maa `1289×720`，优先选择**缩窄窗口宽度、维持足够的可视高度**的配置，把Maa输入的长边降至约 `900` 像素或更低、短边接近 `720`，同时让自有Quiz完整可见。目标只是减少视觉成本，不代表放行条件。
3. 最多实验**两个**预先说明的 normal-window 候选几何（每个只读、独立日志目录、可清楚区分）。用实际 WindowID、bounds、viewport 和图片大小决定是否达到目标；不要推断CSS视口等于外框、或仅凭预设数值认定正确。每个候选均记录窗口稳定性、业务页面布局是否完整、实际截图与图像缩放、来源身份、资源释放及整个读帧时效。
4. 纯几何/性能探索与可授权场景分开：新候选尚不在 `PROFILES` 中，只允许走**只读试验入口**，代码上明确保证 `native_clicks=0`、`CDP click confirmations=0`。现有证据gate仍于连接Edge和构建输入对象前执行。不可用既有843/950/1289等尺寸标签代替新几何证据。

## 2. 动作级来源时效初筛

对选定的一个候选真实窗口，在不点击的情况下分别采集 `settlement`、`pre_select` 和有明确正确选中态的 `post_select/pre_confirm` 所需测试场景。可以使用自有测试页的可控场景设置仅用于**验证素材**，不得混入实际点击闭环的业务答案来源。复用现有 Action 计划、Maa原生模型与完整截图链。

- 每个主要step至少三次新的、独立 FrameID 的真实采样；逐次记录从Capture来源开始至识别结束的有效age、native请求数、Maa耗时、识别正确性和是否 `expired`。记录独立于结果的原始图像与截图尺寸。结果以每帧 **2秒硬截止**为准，不用均值覆盖过期帧。
- 视觉应正确提供对应step的 round/selected/ready 和唯一ROI目标，负面状态需拒绝；若任一核心步骤过期、候选歧义或自有页面不能完整显示，将该候选视为不可授权。
- 两个只读候选都不可用时，**就此停止本轮实机研究**，提交量化结论、失败证据和资源清理；由架构会话评估独立性能课题与后续阶段安排。既有2秒安全时效保持不变。

## 3. 如初筛通过：Route B 独立视觉安全矩阵

1. 在最终实际几何**固定不变**的受控窗口上，用既有 Quiz Action/streamlining 测试方法生成**20个独立新帧场景**：四个选项 A/B/C/D 的 `pre_select/post_select/pre_confirm` 正例共12个，以及既有8个确认负例。完整保留每帧截图、raw/Maa尺寸、实际zoom+DPR、window bounds、FrameID、binding/document、原生候选/最终状态、耗时、过期与清理记录。
2. 必须 `20/20` 场景通过，且所有可授权正例真实来源age<=2s、业务值/round/选中态正确、执行目标唯一，所有不安全负例都不发布可点击目标；另保留通过/失败的原始报告和SHA256。为**这套新窗口组合**建立独立且固定的证据清单以及精确准入配置，不改写历史 `matrix`、`zoom80`、旧242文件manifest与旧失败证据。
3. 扩展仅用于自有Quiz实验的 `gate`，要求已有基线和新场景证据完整且hash匹配；新实际帧每步继续核对实际截图与Maa尺寸、viewport、DPR/zoom、绑定/文档、WindowID/几何、滚动/裁剪、2秒时效，匹配新许可配置后才进入点击。缺文件、分组变动、窗口漂移、过期或负例错误均提前拒绝。

## 4. 如准入全部通过：两条受限真实闭环

在新的独立运行目录中，按 `correct` → `wrong` 串行运行真实页面倒计时下的 **选项点击→fresh post_select→fresh pre_confirm→确认点击→fresh settlement**，每次都重新核验本帧候选、round及实际几何。Maa native Job 与 CDP 输入均需confirmed，事后视觉得分为 `0→+1` 或 `0→−1`、新回合和题目变化符合预期，整条流程须处于真实10秒页面窗口内。

统一沿用 `ObservationCoordinator._gate`、一次性 `ObservationRef`、2秒来源截止与 native/CDP 双确认。真实首次异常后停止后续case，保留已经发生及尚未发生的输入证据，安全释放资源。

## 5. 回归、证据与交接

- 修改范围优先限制于 `tests/lite/` 的测试probe、专用geometry/guard、单元测试与原始证据；保留既有 DPR2 接受的点击链路行为。测试模拟至少覆盖窗口调整、变化/漂移、只读零点击、候选几何准入和各种拒绝。
- 对探测成本设置硬边界：最多两个窗口候选；合格候选才进行一份20场景矩阵；矩阵通过后才进行两条点击流程。每一关单独存档，成功与失败不能覆盖。
- 完成相关pytest含模型专项、Ruff/format、mypy和构建；保持 Edge/Maa 串行并完整记录native/Target/CDP清理。
- 原始证据根：`docs/evidence/LITE-04/04.2-zoom80-controlled/`，按候选、矩阵、点击和测试日志区分；包含 SHA256 校验和可执行命令。
- 交接：`docs/lite/LITE-04.2_ZOOM80_CONTROLLED_HANDOFF.md`，明确实际验证了几种窗口、窗口尺寸及图像、来源时效逐帧结果、20场景是否启动/通过、真实点击结果与清理、停止原因、推荐下一步。
- 只推送 `lite`，核对远端HEAD与工作树，汇报SHA及报告路径供架构主会话复核。

本次以**可行性闭环或有边界的明确失败结论**为交付目标；即使候选窗口不能成功，也应保留可复核证据，不再为了凑成许可配置无界迭代。
