# LITE-04.2 · 限定场景验收与 LITE-04.3 原型放行（2026-12-07）

> 审核基线：`lite@9111987833ac06bf95560e74a9d1bc75142b68bc`；本轮实现/原始证据 `4c208c7`。
>
> **裁决：R0 Monitor 的既有 Accepted 保持；R1/R2 在自有 Quiz、DPR2 raw/nonraw 的受控真实点击链路获得限定场景验收；80% normal-window B 的只读视觉/时效证据认可，但其真实点击仍待补证。正式授权进入 LITE-04.3「Quiz CLI 最小完整可用原型」开发。LITE-04 整阶段验收仍以正式 CLI 真实闭环为准。**

## 1. 复核依据与确认事实

核对远端 `docs/lite/LITE-04.2_ZOOM80_CONTROLLED_HANDOFF.md`、`tests/lite/quiz_controlled_probe.py`、`quiz_controlled_guard.py`、`quiz_scoped_click_probe.py` 和 `docs/evidence/LITE-04/04.2-zoom80-controlled/` 原始记录/派生索引；同时沿用既往 `LITE-04.2_OWNED_CLICK_ARCH_REVIEW_2026-12-04.md` 中已复核的 DPR2 实测。此处为 GitHub 代码与日志复核，未重新在 Windows/Edge/Maa 本机执行，不把派生分析等同于独立真实点击。

- 在预先限制的两个候选中，A 因非 owned 前台拒绝，未调整窗口；B 的 `normal` 外框 `1060×1152` 实测 CSS `1297×1326`、Capture `1557×1590`、Maa nonraw `720×735`、zoom≈0.8、DPR≈1.2。
- B 的首轮只读 12 帧中 3 个 settlement 被拒绝，原因是测试探针向不解析选中态的 settlement 错传 `expected_selected`；保留错误记录，修正后相同几何 **12/12**；新 seed 的独立视觉场景 **20/20**，最大来源年龄约 **0.7201 秒**，均在 2 秒内。66 文件独立哈希清单与新配置 gate 交付。
- 20 场景包含 12 条正常正例、7 条必须拒绝的负例，以及 `off_roi_duplicate` 合法 ROI 外重复的正面对照；不是 8 个负例全部拒绝。真实点击尝试中 `focus_only` 成功，但首个 Ctrl+0 的重新前台确认失败，`sent=false`，因此 **0 次 Quiz 点击**；没有结果结算。这是守卫正确停止的证据，不是 80% 业务点击完成的证据。未确认 Windows 前台变化根因。
- 既有 DPR2 raw/nonraw 四条正确/错误端到端流程、八次 native succeeded + CDP confirmed、视觉结算/新题由先前证据独立建立；当前 80% 实验不改变该结论。
- 本轮回归 `176 passed / 1 historical xfailed`，静态检查和构建通过，完整资源/Target/CDP 清理证据保存；未做本轮全量离线和公开 Quiz CLI。新代码主要在测试层，产品 CLI 目前仍注册 fixture，需要单独完成集成。

## 2. 限定场景与安全边界

**允许用于首个完整原型的组合：** 自建隔离 Quiz 页面、DPR2、固定 CSS `960×640`、Capture raw `1920×1280`、Maa nonraw `1080×720`。这是已有真实点击成功的受控配置；产品入口应从实际截图和绑定/几何读回确认配置及来源，而非仅信任启动参数。

保留现有安全协议：精确 Target/session/generation/document/geometry、FrameID 和当前业务回合、2 秒动作级来源期限、一次性观察授权、候选唯一、Maa native 与 CDP 双确认、操作前后新帧核验、unknown 不自动重发、原生关闭和 CDP 清理。历史错误测试、配置不符拒绝与失败证据照常保留。

**阶段放行方式：** LITE-04.2 已建立足以推进**上述固定场景原型**的视觉/动作安全技术基础；04.3 可直接实现正式 Quiz CLI 闭环，无须以 80% 缩放或其他几何回归矩阵作为开工先决条件。04.2 的跨配置兼容性和持久稳定性在原型可运行后逐步扩展，作为独立后续工作管理；不把尚未验证的配置写入已支持范围。

## 3. 长期开发原则（适用于后续所有阶段）

**先完成一种明确场景的可安装、可操作、可验证的端到端原型，再从真实使用反馈逐步扩大回归、压力与性能覆盖。**

阶段验收依靠明确支持场景内的功能闭环、实际运行证据与必要的安全/资源验证。支持范围外的性能/兼容性问题记录真实阻断并安排后续；只有直接危及当前场景安全或正确性的缺陷才阻断该原型交付。测试矩阵的数量不是产品可用性的替代指标。

## 4. 下一轮

执行 `docs/lite/LITE-04.3_QUIZ_CLI_PROTOTYPE_TASK.md`。优先在实际 `bca-lite` CLI 上实现 Quiz Monitor→用户命令→新图 Action→原生/CDP选择+确认→视觉结算与新题的完整纵向链路，先验收真实 Windows/Edge 的一个受控配置。正式 LITE-04 整阶段与发布仍按后续证据裁决。
