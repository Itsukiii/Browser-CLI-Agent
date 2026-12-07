# LITE-04 阶段索引 · 正式 Accepted（2026-12-07，首版固定场景）

> **当前权威状态：** LITE-04 首版受控 Quiz/DPR2 nonraw 正式 Accepted，见 [LITE-04_ACCEPTANCE_2026-12-07.md](LITE-04_ACCEPTANCE_2026-12-07.md)。已安装 CLI 真实答题/新帧查分、自动换题、正确错误结算及安全退出通过，详细原始证据见 [04.3-quiz-cli-prototype](../evidence/LITE-04/04.3-quiz-cli-prototype/)。
> 实现与交接基线：`lite@8b0ebc8e962da6997ad34274d2a6175627197f14`，报告 [LITE-04.3_QUIZ_CLI_PROTOTYPE_HANDOFF.md](LITE-04.3_QUIZ_CLI_PROTOTYPE_HANDOFF.md)。进入 LITE-05，首轮任务 [LITE-05.1_MAJSOUL_SCENE_PROTOTYPE_TASK.md](LITE-05.1_MAJSOUL_SCENE_PROTOTYPE_TASK.md)。

## 既往开发与实验裁决记录（以下仅保留时间顺序，不代表最新状态）

**历史状态快照：** 2026-12-02 前期阶段尚未完成，以下描述按原实验时点保留供追溯。

> 2026-12-02 Action精简交付：按`f62543c`裁决完成59/9/12请求计划，源码/证据`cfe0156`。DPR2 raw/nonraw等80帧小矩阵通过；80%真实缩放raw在2873×2454图像下仍超龄，故未启动受限Quiz点击。见[LITE-04.2_ACTION_STREAMLINING_HANDOFF.md](LITE-04.2_ACTION_STREAMLINING_HANDOFF.md)。旧xfail保留，整体验收仍待主会话。

按主会话正式方案实施，已同步lite@5547468；全部变更仅在lite。

- 04.1实现、原始证据与报告已提交 `21ea28b`，见LITE-04.1_HANDOFF.md。
- 04.2纯视觉插件/模板资源草案及真实Maa实验已归档，**存在OCR阻断，未通过**。
  见LITE-04.2_HANDOFF.md和LITE-04_DESIGN_DEVIATION.md。
- 04.3与04.4尚未实施。请先裁决数字OCR验证方案，再恢复按子阶段提交与验收。

没有更改已验收的单图单次授权、输入双确认、native关闭或fixture CLI语义。
本文件是中间断点索引，不能替代最终LITE-04全部验收证据。

## 04.2a～c执行更新

已按lite@16f2119完成补充实验：a提交6cf43b4、b提交a2e3a94。独立准确性矩阵180/180，
真实缩放30/30，负例6/6拒绝；但四轮60秒完整有效频率均未达到1Hz，故04.2仍未通过。
干净wheel原生资源校验通过，全量离线933通过，页面/fixture CLI回归10通过。
详见[LITE-04.2_VALIDATION_HANDOFF.md](LITE-04.2_VALIDATION_HANDOFF.md)及偏差报告新增性能章节。
04.3/04.4未实施，等待主会话复核及下一步性能实验裁决。

## 2026-11-27 主会话架构裁决

- **04.1 页面与受控资产：子阶段 Accepted**（仅涵盖页内规则、时间边界、资源与测试，不视为完整 Quiz 视觉操作）。
- **04.2：原 OCR 实现未 Accepted。** 审核原始 `6→空` 与 `1→7` 证据，批准 Maa JTemplateMatch 自制数字字形与 JOCR/only_rec 的补充验证方案；独立准确性/有效频率通过后再复核。
- 裁决文件：[`LITE-04.2_ARCH_DECISION_2026-11-27.md`](LITE-04.2_ARCH_DECISION_2026-11-27.md)。04.3 保持等待；LITE-04 整阶段仍未 Accepted。

## 2026-11-27 主会话第二次性能裁决

独立数字识别180/180、真实缩放30/30、六项负例拒绝认可；四轮真实持续观察依然未满足有效1Hz，故04.2整体仍未Accepted，04.3继续等待。主会话对性能脚本发现统计口径扰动：逐帧DOM oracle/双PNG/完整JSONL写盘影响elapsed但不计入单帧total。裁决先做lean/全证据配对，再逐请求profile、实验性合并模板（仅在完整候选归属可证时）；nonraw确认模板另做独立校准及盲测。详见 [`LITE-04.2_PERFORMANCE_DECISION_2026-11-27.md`](LITE-04.2_PERFORMANCE_DECISION_2026-11-27.md)。


## 2026-11-30 P0～P3性能诊断交付

已完成配对测量、67请求profile、宽ROI合并及确认模板对照。DPR2持续性能仍未稳定达到1Hz，宽ROI更慢且不保留全部竞争峰；固定相位模板存在回归。新重复/低对比确认标记暴露拒绝边界，method=3仅为待验证技术候选。没有生产算法变更，没有进入04.3。详见[LITE-04.2_PERFORMANCE_HANDOFF.md](LITE-04.2_PERFORMANCE_HANDOFF.md)及04.2-performance原始证据，交架构主会话复核。

## 2026-11-30 主会话复核与后续裁决

基于 `lite@4166f6d` 的正式审查：P0～P3诊断成果认可，04.2仍未Accepted。除DPR2性能不能稳定达到≥1Hz外，完整QuizPlugin在新确认标记重复/低对比负例分别出现3/8、7/8次错误MATCHED（没有实际点击）。原生`method=3`已知32张图仅为候选，不视为独立安全验证。批准仅confirm配置method3的独立blind，以及有界native/OCR持续性能复查；宽ROI数字模板合并与固定相位资产均不采用。04.3/04.4仍冻结。正式裁决：[LITE-04.2_ARCH_REVIEW_2026-11-30.md](LITE-04.2_ARCH_REVIEW_2026-11-30.md)。


## 2026-12-01 confirm method3与性能交付

按4942595裁决增加默认5的兼容method参数，confirm=3仅进入测试实验插件。旧32开发样本改善，但117条新Edge盲测仍有12条预设负例发布targets，153条含真实缩放样本均过期；四轮DPR2持续观察有效Hz均0。未将method3合入生产Quiz，未解锁04.3；OCR裁剪同图结果无稳定收益。详见[LITE-04.2_METHOD3_AND_PERFORMANCE_HANDOFF.md](LITE-04.2_METHOD3_AND_PERFORMANCE_HANDOFF.md)，保留全部失败，交主会话裁决。

## 2026-12-01 主会话结构性修订

审查`lite@aa24e50`：117新Edge样本的method3仅confirm实验出现12条负例发布targets、全部expired；四轮DPR2实测0Hz、OCR耗时占Native约64%～65%；旧模板匹配方法与裁剪均无可验收收益。接口兼容字段可保留，但正式Quiz不能合入method3。

主会话重新核对总纲§9.2后批准**Quiz Monitor（每秒读题目与A/B/C/D，不可授权）/ Quiz Action（按需新截图读round、选中态、确认守卫、score及结算）分层**；采用可见激活态与独立视觉依据强化确认按钮，先R0监控可行性验证、再R1/R2受控视觉证明。04.2/04.3状态不变，严禁以轻量Monitor替代写操作强观察。详见[`LITE-04.2_LAYERED_VISION_DECISION_2026-12-01.md`](LITE-04.2_LAYERED_VISION_DECISION_2026-12-01.md)。


## 2026-12-02 R0监控可行性交付

独立模板读五数字180/180、真实缩放60/60，零错误数字MATCHED；14轮持续监控最低1.383Hz，DPR2独立进程复测。低对比仍正确读出，未满足实验预设必须拒绝断言，保留失败交主会话明确只读契约；未进入R1/R2或04.3。详见LITE-04.2_MONITOR_FEASIBILITY_HANDOFF.md及04.2-monitor-feasibility原始证据。

## 2026-12-02 R0 正式验收

依据`lite@75e413c`的实际代码及原始统计，R0只读Monitor **Accepted**：180/180独立正确、60/60真实缩放正确、14轮长时≥1Hz（最低1.383Hz）；不发布targets或授权引用。低对比度若数字仍唯一且正确识别，允许只读MATCHED；原额外必须拒绝断言的失败记录保留，不阻断R0。**R1确认目标视觉契约、R2按需新截图验证批准推进；04.2整阶段未Accepted，04.3写操作仍待放行。** 详见[`LITE-04.2_R0_ACCEPTANCE_2026-12-02.md`](LITE-04.2_R0_ACCEPTANCE_2026-12-02.md)。

## 2026-12-02 R1/R2务实范围收敛

主会话复核`lite@41dd3e6`后确认：原实验R1/R2仍未Accepted；DPR2 raw的pre_select/pre_confirm平均约2.99/2.72秒不满足2秒时效，现有14Job确认计划两次整页搜索和65Job选择计划额外OCR成本过高。真实80%非raw出现两个**合法按钮ROI以外**的人工重复标记（原all_candidates可见、.9过滤），当前合法目标位于正确按钮区域，尚无实际错误点击证据。对固定自有Quiz页面允许将唯一性判定收敛在合法可执行ROI内，保留重叠/遮挡/来源无效拒绝与所有旧xfail，先精简动作计划。通过小范围真实安全/时效矩阵后可在隔离自有页面开展**受限、真实点击端到端技术实验**，正式CLI与04.3验收仍须后续证据。详见[`LITE-04.2_ACTION_SCOPE_DECISION_2026-12-02.md`](./LITE-04.2_ACTION_SCOPE_DECISION_2026-12-02.md)。

## 2026-12-04 主会话受限真实点击实验裁决

审查`lite@bb98804`及原始matrix/zoom80：精简Action59/9/12请求；DPR2等80/80通过、80%真实缩放nonraw20/20通过；80% raw图2873×2454时15/20因2秒时效过期。现有click-gate因此拒绝，尚无Quiz真实点击。批准仅DPR2 raw/nonraw和80% nonraw三个已测组合进行**隔离自有页面的受限真实点击技术实验**，gate可明确按配置验证原始报告且实际新帧尺寸必须符合白名单；原大raw失败与未达支持仍保留。04.2整阶段/04.3正式CLI仍未Accepted。详见[`LITE-04.2_OWNED_CLICK_SCOPE_DECISION_2026-12-04.md`](./LITE-04.2_OWNED_CLICK_SCOPE_DECISION_2026-12-04.md)。
