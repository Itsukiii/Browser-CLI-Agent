# LITE-04.2 · 动作精简复核与受限真实点击放行

> 日期：2026-12-04；架构主会话复核
> 证据基线：`lite@bb9880497e7ce63f29a9f87fe3d854586d677413`；实现/证据 `cfe0156`，交接 `docs/lite/LITE-04.2_ACTION_STREAMLINING_HANDOFF.md`。
> **决定：R0继续Accepted；认可动作精简和本轮通过的视觉小矩阵。批准在已验证配置下的隔离自有Quiz真实点击技术实验。04.2整阶段尚未Accepted，04.3正式CLI未解锁。**

## 1. 证据审查

查阅实际`quiz_action.py`、`quiz_scoped_click_probe.py`、`test_quiz_click_gate.py`、`matrix/report.json`、`zoom80/report.json`及交接报告。架构会话未在Windows机器重复运行。

- Action步骤目前为 **59 / 9 / 12** 次native请求（pre_select / post_select / pre_confirm）。本轮移除了pre_select的5次only_rec及score OCR、post_select的score OCR；确认只在本帧合法按钮ROI搜索identity/ready，保留真实Maa候选与2秒时效及可见轮次检查。
- 常规`matrix` **80/80帧通过**（DPR2 raw/nonraw、DPR1 raw、DPR1.5 raw）；DPR2 raw 1920×1280正常pre_select均值**1.298s**、pre_confirm **1.078s**；nonraw 1080×720分别**1.165s /0.927s**。样本数很小，不是长期稳定性证明。
- 80%真实桌面缩放下，**nonraw 20/20通过**（Maa 843×720；pre_select/pre_confirm均值1.463/1.402s）。raw测试的图像为**2873×2454**（约705万像素）；在20帧中15帧超龄，包括全部4个正常pre_select和4个正常pre_confirm，故该大图配置不具备当前2秒写操作可用性。它既不是DPR2 raw图1920×1280，也不能推论80%缩放整体不可用。
- `click-gate.json`真实结果是`allowed=false`、`native_clicks=0`，由于原测试门禁要求整个zoom80报告全部通过。当前尚无Quiz真实选择/确认/计分链路的执行证据。已有fixture点击不能替代。
- 离线994 passed、74 deselected、1个历史xfail；Edge页端首轮1 failed/9 passed/1 skipped，页端不改源码的独立复测1 passed，失败日志完整保留；mypy/Ruff、构建、干净wheel的原生读分与关闭证明通过。旧OpenCV异常仍无已证根因。

## 2. 限定配置的点击实验：批准

本阶段需要先证明真实**选项点击→确认点击→新题与得分**闭环，而不是把一个超大raw窗口的耗时问题作为所有场景的统一拦截。

**首轮仅开放下列已验证组合**：

- DPR2 raw，截图1920×1280；
- DPR2 nonraw，Maa图1080×720；
- 80%实际浏览器缩放nonraw，Maa图843×720（由真实前台自有窗口完成）。

以上是**受限端到端技术实验的准入组合**，不代表永久缩减LITE-04支持矩阵。2873×2454的80% raw大图仍作为独立性能问题保留；后续可以控制自有窗口尺寸对80% raw重新测，但必须当成新的配置再验证每步新帧与2秒授权。任何实际大图raw超龄都必须拒绝写操作。

## 3. 明确批准的测试门禁最小改动

1. `quiz_scoped_click_probe.gate()`可以根据**明确的配置白名单**复核原始证据：`matrix`全部80帧通过、`zoom80`中**nonraw 20帧全部通过**，并检查分组、帧数、source_current/expired、正确/拒绝最终BusinessState、close released、CDP pending=0/reader=false、原Target保留。`zoom80 raw`原来20帧失败记录原样保留并明确标为未许可，不能删行、改`passed`或将全zoom80写为passed。
2. 测试入口必须继续要求显式`BCA_QUIZ_OWNED_CLICK_EXPERIMENT=1`，**在连接Edge或创建任何输入对象前验证上述证据及hash**。缺文件、行数不完整、类型/分组不符、超龄或违规负例不得进入点击。不得只用`all(r.passed)`但不验场景归属。
3. 每个实际新帧再检查**目标身份、实际Maa像素尺寸/原始Capture尺寸、DPR/raw、窗口几何**与所批准组合一致；尺寸漂移到未证范围，立即停止下一次点击。不能因为配置标记写着DPR2或80%就绕过实际截屏尺寸检查。
4. 保持现有Coordinator独占`_gate`、每步独立新Frame且当前round/selected/ready一致、真实candidate唯一和ROI正确、2秒source截止、精确一次ObservationRef、native+CDP双确认、unknown不重试和安全释放。任一失败停止整个测试，保存所有已发生输入和没有输入的证据。
5. 测试先按**DPR2 raw→DPR2 nonraw→80% nonraw**串行跑有限正确和错误选择。输出每次FrameID、真实选择/确认原生Job及CDP结果、题号/分数前后、score delta、elapsed、轮次更新或中止原因。若首次真实点击链路失败，停止后续case，提交可复现报告，严禁靠自动重试吞掉问题。

## 4. 验收边界

- **R0已Accepted**，≥1Hz真实题目和四选项只读监控成果不变。当前通过的Action小矩阵足够**启动严格受控真实点击实验**，还不足以宣布R1/R2长期稳定或者完整LITE-04产品验收。
- 04.2整阶段当前仍Not Accepted；04.3正式CLI自动答题写入仍需真实点击/结算与竞态证据后由架构主会话正式解锁。不能将仅测试入口推广到不受控网页。
- 单独保留超大raw窗口性能、历史OpenCV异常与页端偶发首轮失败；对超大raw窗口并非必须在第一批点击演示前解决，但未来对外声称支持该图像组合前必须补证。
- 交付`docs/lite/LITE-04.2_OWNED_CLICK_HANDOFF.md`，原始轨迹入`docs/evidence/LITE-04/04.2-owned-click/`；单主Agent为主、避免不必要子Agent额度，所有Maa/Edge实例测试串行。只更新lite，不碰main。

**正式裁决：允许通过的配置先验证真实答题闭环；从不降低真实写操作的来源和授权安全标准。**
