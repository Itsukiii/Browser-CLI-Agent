# LITE-04.2 R0 · QuizMonitor 正式验收与 R1/R2 放行

> **2026-12-02｜架构主会话**
> 证据基线：`lite@75e413c24e7d012037e1f7384fc2dc1e6219bf23`；实现/原始证据 `5509371`，交接 `75e413c`。
> **决议：R0 Accepted；允许继续 R1/R2 受控视觉验证；04.2 整阶段与 04.3 写操作尚未 Accepted/解锁。**

## 1. 实际审查及可接受的证据

审查 `LITE-04.2_MONITOR_FEASIBILITY_HANDOFF.md`、`src/bca/lite/quiz_monitor.py`、相关单测/真实Edge采样脚本、`04.2-monitor-feasibility/summary.json` 与原始数据索引；未在用户 Windows/Edge 环境另行运行。

- **准确率：** 独立新seed × DPR1/1.5/2 × raw/nonraw ×10个题目数字：**180/180正确、0错误MATCHED、0过期**；真实80%/100%/125%桌面缩放 × raw/nonraw **60/60正确**。
- **有效实时观察：** 6组DPR/raw+2组DPR2独立进程重复+6组真实缩放，合计**14组各≥60秒**，均**≥1Hz**，最低1.383092Hz。DPR2 raw重测2.670Hz，nonraw重测3.682Hz。至少一组旧DPR2诊断发生跨题及tuple/list比较误报，原始失败记录保留，后续检查器回归支持总结；没有篡改原始状态。
- **接口与授权：** 每张真实CDP新图执行50个Maa native TemplateMatch；选项和题目独立识别，自洽、候选唯一、竞争margin、来源时效/ROI/计划键验证。只读 `QuizMonitorResult` 无VisualTarget、ObservationRef、交互revision或坐标，不能直接用于授权写操作；正常未加载OCR模型。
- **质量：** 离线967 passed/74 deselected、真实Edge/fixture CLI 10 passed/1 skipped；mypy/Ruff、构建、clean wheel路径/模型检查及真实Edge native关闭有记录。wheel本身的探针不是独立native性能实测。低对比失败和前台窗口守卫/夹具失败日志均保留。

## 2. 低对比测试契约：修正，不再阻断 R0

原额外实验断言要求 `opacity=.03` 一律拒绝，但模板独立Monitor与混合Monitor的这些样本均可从真实图像读出与DOM测试oracle一致的五个数字。**对于只读Monitor，正确且唯一的读数可以MATCHED，光学低对比本身不是错误。**

业务硬条件仍是：支持配置的完整读数正确率≥95%、0错误数字MATCHED、错误/歧义/缺字必须拒绝、来源有效且未过期、只读结果不发布可执行target。未来断言应区分**可读但低对比（允许正确读）**与**实际错读/歧义（拒绝）**。不得删除或改写此前实验的失败记录；新增修正后的判定契约即可。

**此修正仅针对只读Monitor，绝不扩展为确认按钮的宽松规则。** 过去confirm的弱重复、遮挡、视觉不可用却发布targets依旧属于必须解决的写操作风险。

## 3. 立即推进的有限 R1/R2

**R1 · 确认按钮可操作性**：批准优化自制Quiz页面的视觉身份标记、激活样式和明确选中态；在**同一真实新截图**中需要独立地确认已经选中选项、确认按钮当前可操作、位置唯一且属于当前页面。禁止只凭单一模板best/分数发布confirm target。冻结场景并用新seed、Edge DPR/raw/缩放实测：正常已选可确认是正例；无选中/disabled、hidden、多个可操作候选、错位/过期为必须拒绝的负例。轻微blur/低对比若视觉身份和操作条件仍可靠，不必人为强制拒绝；真实错误目标/歧义才是硬失败。最终**0错误可执行确认目标**，正常条件可用≥95%。

**R2 · 分步骤按需视觉观察**：批准对 `pre_select`、`post_select`、`pre_confirm`、`settlement`、`?` 分别制定步骤级Maa请求计划。每一步使用真实新图，读取该步骤必需的可见round、题目/选项、选中/激活态、确认位置或score；不复用旧ROI坐标、来源授权或缓存分数。动作前各步保持原**2秒来源时效**。在真实10秒换题前提下分别测量耗时，保证输入前后轮次一致、正负/零/多位分数真实可读、delta0待定、结算需新题可见。R2先做读数及安全验证，不做正式自动点击。

**已认可R0性能不等于整个Action性能通过。** 若R1/R2关键动作识别仍过期或存在可执行错目标，应提交具体失败及最小改进，而不是降低时效或重复大规模盲目调参；避免因无关实验断言而长期停滞。

## 4. 交接与正式阶段状态

- R0接受，现有`QuizMonitor`作为纯只读底座保留；目前尚未注册Quiz CLI。
- R1/R2允许进入实现/视觉验证；04.2整阶段在动作安全与按需新图读数过线后再整体审查。04.3的`LockedVisualPort`/`QuizAnswerFlow`写操作仍需后续正式解锁。
- Codex 交付 `docs/lite/LITE-04.2_ACTION_VISION_HANDOFF.md` 与 `docs/evidence/LITE-04/04.2-action-vision/`，包含页面变更、独立真机状态矩阵、来源/时效、每步成本及兼容回归。`AGENTS.md`/主交接§16继续适用；不强制启用子Agent、共享Edge/Maa测试串行。
- 本次只更新裁决和索引，`README`/`BCA_PROJECT_CONTEXT`的LITE-04整阶段状态不提前写Accepted，`main`不变。

**最终裁决：R0 正式 Accepted，立即推进 R1/R2。**
