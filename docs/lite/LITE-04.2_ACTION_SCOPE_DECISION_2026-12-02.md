# LITE-04.2 · R1/R2 务实范围收敛与动作视觉计划裁决

> **2026-12-02 · 架构主会话**
> **审查基线：** `lite@41dd3e627f94ebf7a76190e40588ede91b18d837`；实现与证据 `1112924`；正式交接 `docs/lite/LITE-04.2_ACTION_VISION_HANDOFF.md`。
> **结论：** R0继续Accepted；R1/R2当前实现属于有价值的实验成果，尚未整体Accepted。**批准简化动作识别计划，收敛自有Quiz页面的确认目标唯一性契约，并在通过最小安全/时效闸门后开展受限端到端点击实验。**

## 1. 事实复核

- 本会话核对了当前实际 `quiz_action.py`、`page.html`、`test_quiz_action.py`、R1/R2交接与原始`zoom-guards/0007.json`和`0008.json`、`summary.json`。未在用户Win/Edge主机亲自重跑。
- 新受控页面呈现可见`identity`+`ready/blocked`标记，选中时显示已选择字母；十秒/回合与分数业务未改。Action为未注册的测试用分层计划，不直接接入CLI或Coordinator；既有R0 Monitor不受影响。
- 真实80%缩放nonraw的重复确认样本：合法按钮位于约`(618,594)`/`(782,594)`的identity/ready标记，第二组候选位于上方约`y=287`；原始`all_candidates`含第二组但分数`0.870514/0.865173`被0.9成功门槛排除，解析器仍发布合法区域的confirm target。另一个弱重复也是离区域候选。**无实际点击证据，不能称为已经点错或证明会安全点击。**
- `validation`中DPR2 raw `pre_select`平均约2.987秒、`pre_confirm`约2.722秒；全行时效为截图时间起2秒，故即便业务字段正确也不可执行。pre_select现有65个native请求含7 OCR；pre_confirm14个请求中2次整页template搜索是已测大头。
- 真实Edge 10 passed/1 skipped，离线990 passed/74 deselected/1 strict xfailed，mypy、Ruff、构建、干净wheel与原生查分通过；**xfail保留真实已知失败，不代表通过。**

## 2. R1测试契约从全屏绝对唯一性，收敛为自有页面合法目标可执行性

### 2.1 哪些问题可以暂放

在**固定、自有且版式已受控的 Quiz Demo**中，允许将`confirm`身份/激活标记的定位**限定在已知合法按钮ROI内**；ROI是本次截图中的查找范围，不是硬编码点击坐标。真实点击中心必须来自**该帧Maa原生唯一候选**，并通过现有ObservationRef一次性授权及native+本次CDP输入确认。显示状态、当前可见round及用户已选字母同帧一致。

外部远端重复标记若不与合法按钮ROI重叠、不遮挡原按钮、不改变当前原按钮的可操作状态/被点击事件对象，**本Quiz演示范围内不再作为独立阻断条件**。这里认可的是受控页面固定合法目标的定义，**不是**认可未知网页可存在多个可用确认目标却任意点击其中一个；更不是允许通过DOM读取实际按钮作为业务捷径。

### 2.2 不可放宽的底线

- 合法ROI内**候选不唯一、重叠/遮挡、认错目标或位置漂移、无selected/ready、轮次变化、非本次新图、source expired、Target身份不一致**时立即拒绝；任何能使当前帧点击落到错误UI对象的情况属于真正阻断。
- 另保留原`zoom-guards/0007`/`0008`远端重复反例与strict xfail供未来一般页面适配审计，**但不再要求为了通过Quiz受控页面验收而做两次整页搜索**。测试契约需新增明确的`in-ROI duplicate/overlay`拒绝用例及`off-ROI duplicate with unchanged legitimate button`非阻断用例；原失败记录不可删除或改成过去已通过。
- 当前交接中合法confirm目标**尚未经过实际点击**；不能仅凭视觉候选正确就宣称已完成端到端安全性验证。

## 3. R2立即准许的动作计划精简

**3.1 `pre_select` 优先：** 使用**每一步自己重新获取的真实Maa截图**，复用R0已验收的五字段数字独立模板识别/几何竞争规则及当帧选项selected状态；保留可见round新帧OCR、选项唯一定位。删除该步骤多余的5个`only_rec`和`score` OCR（原65Job拟降至59Job，具体以真正plan计数为准）。这不是把R0旧截图直接用于写操作。用户本次选择的选项需与新观察的A/B/C/D对应，点击使用当前帧选项原生候选定位；新的Action模板单路径仍须针对**动作真实新帧**验证0错误值和唯一/当前状态，不能只引用R0过去的180个样本宣称安全。

**3.2 `post_select`：** 仅当步新截图读取可见round及四项selected/neutral状态以验证确实选中了期望字母；前一帧分数并非该步必需。得分基线在真正确认前的`pre_confirm`独立读取，并在`settlement`新图读取用于归属。

**3.3 `pre_confirm`：** 保留本帧round、score、四项selected/neutral及当前合法确认区域的独立`identity+ready`依据；优先以**窄ROI定位**替代两次整页搜索，且两种标记的位置关系、合法按钮几何/可操作状态与选中字母必须成立。若使用两次局部TemplateMatch与2OCR+8状态模板，计划可从14Job降至12Job（实际值以测试为准）。算法选用实际本机表现可行的Maa method3/5，不因单个样本再调全局阈值。所有目标均来自同一新截图真实候选，禁止凭CSS/DOM坐标点击。

**3.4 `settlement`及`?`：** 每次新截图读取真实分数（允许负号、多位、0）和应有的可见round/新题信息。`delta=0`表示pending/无法判定，不能当错误答案；不凭input ack宣称结算。原Quiz页面10秒时钟、换题清空及失效选择保护不变。

### 3.5 验收与性能口径

- 每一个有写入授权的**实际观察**继续遵守源图片至使用时**2秒deadline**；保持新Frame、同Target、current、精确候选和点击前重验证。精简计划后的实测目标：`pre_select`及`pre_confirm`在DPR2 raw/nonraw、真实缩放中有≥95%正常可执行有效帧且零错误目标；附每步mean/p50/p95及独立新Frame信息，不以均值低于2s替代实际过期计数。
- R0长时Monitor仍独立≥1Hz，不将其用于写操作授权；**Action按需执行，不要求每步独立≥1Hz**，但必须符合2秒授权时效并能在真实10秒回合中完成有界流程。
- 先小矩阵（DPR1/1.5/2 × raw/nonraw与80/100/125%桌面缩放中的关键组合、各选项A-D、同区域候选/遮挡、round竞态），不要重复做上百条无关人工模糊实验。保留正常/拒绝原始结果和模型/资源关闭报告。旧R1实验失败原样存档。

## 4. 推进节奏：不再建立无意义的额外阶段墙

**批准 Codex 在精简计划达到上述安全及时效闸门后，于隔离、自有Quiz页面启动有限、可回滚的真实点击集成验证**（测试入口/受控feature gate，不提前开放公共CLI产品接口）：A/B/C/D正确/错误各有限次数，明确记录每次新的FrameID、可见round、selected、confirm、score before/after、native+CDP确认和发生换题的中断/拒绝。严格采用当前已验收Coordinator独占门/ObservationRef/native线程释放约束，不能由实验`QuizActionResult`自己创建授权。

此许可只是**受限端到端技术验证**，不是宣布LITE-04.3 Accepted或允许对未知网页写入。若重新发现真实可执行错误目标、输入unknown或关键步骤expired，立即停止点击、保存日志并退回视觉检查。若安全与时效闸门未通过，则只交付有界失败分析，不开始真实点击。

最终正式合入Quiz CLI及LITE-04.3/04.4功能验收仍要有受控页面真实10秒结算、同回合保护、`?`查分、分数+1/-1/0待定、old-frame拒绝与完整恢复退出证据。

## 5. 交付与协作

- 建议本轮交付 `docs/lite/LITE-04.2_ACTION_STREAMLINING_HANDOFF.md` + `docs/evidence/LITE-04/04.2-action-streamlining/`（在其中清楚区分计划速度、受控点击与旧xfail）；更新阶段索引。源码只改Quiz页面/Action计划/最低必要的测试与受控集成入口。
- 遵守repo `AGENTS.md`和主交接§16。本轮建议**单主Agent**节约额度；共享Edge/Maa真实实验串行；不扩展MaaFramework、Bridge/Coordinator公开协议或主仓库main。
- 结束时提交实际代码与原始证据、固定测试命令、wheel/模型/原生释放、实际成功/失败、未覆盖的输入风险。**R1/R2未整体Accepted，04.3正式产品接口尚待整体复核。**

**最终决定：认可R1/R2现有实验价值，容许固定合法ROI外的人工重复标记暂缓全屏查重；集中精简两个具体性能瓶颈，达到安全与时效闸门即可推进有界真实点击测试。**
