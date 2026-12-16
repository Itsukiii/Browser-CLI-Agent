# BCA-lite / LITE-05 架构主会话阶段性转接（2026-12-15）

> **用途**：在当前对话突然达到上限时，供下一架构主会话迅速承接本轮成果、职责、证据及明确的下一步。此文件是截至 2026-12-15 的增量正式交接；长期架构、旧阶段事实仍以已批准的正式设计与主交接书为准。  
> **仓库**：Itsukiii/Browser-CLI-Agent  
> **工作分支**：lite；不得覆盖、强制重置或合并 main。  
> **本文件编写所依据的最新业务代码 HEAD**：77a1e49a4fc0221ef26d9d400f05af2973575958。  
> **上轮真实Edge复验任务书提交**：05f0a3f9d7088e389d91810392e98258749a765d；已由用户实际执行并反馈高DPR数据。  
> **最新当前任务书**：docs/lite/LITE-05_HIGH_DPR_LIVE_VALIDATION_AND_CAPTURE_RPC_TASK_2026-12-16.md（提交670af20e767f0585a3fde3500fa4c7aca1af25ef）。上轮高DPR离线优化任务书已完成。  
> **开工规则**：任何新会话或Codex必须**首先访问远端 lite 最新HEAD**，核实它是否已超越本交接日期；后续状态优先以新提交/源码/实际日志为准，不能从本文倒推最新HEAD。当前阶段没有宣告完整LITE-05.1/1A或Stage3 Accepted。

## 最新追记：2026-12-16 高DPR生产优化及下一步

远端 `lite@f964a768878cf9b8a61c163dd4d1a6eaef0cbf71` 完成高DPR专项。生产修改为：`BrowserCaptureProvider.capture_rgb()` 从原有已验证PNG提取不可变RGB，供Fast/Full同Frame复用；`HandCheck` 对同槽位、同几何、同校正牌面RGB的有效手牌复用分类；左河特定窄框增加合法横牌方向候选。仍保留旧capture/capture_region API、Frame/Geometry/PNG校验、Maa v5.16.1候选复核、拒识与无输入/非侵入合同。

正式报告：`docs/lite/LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md`；脱敏证据：`docs/evidence/LITE-05/high-dpr/`。56张新DPR1.5私图、旧62+78私图、6公开PC图总计202图/6627对象进行回归。高DPR密集离线total中位293→188.7ms、P95 336.9→254.9ms；Job均值103.2→61.9；左河Unknown 56/206→42/206，手牌Unknown 5/281不变；同一左河横牌15次观测人工核对其方向正确。不代表独立整局真值。

定向682 passed、全量1243 passed/111 skipped/1历史xfail，Ruff、现有mypy配置、构建/干净wheel/六图/双Native释放通过。主会话裁决：**生产优化离线技术验证通过，可开展新版真实Edge复验，但真实密集与稀疏五域≥0.5Hz仍未通过验收**。

上一轮真实Edge优化前高DPR密集仅0.318Hz；截图均值1208ms中Page.captureScreenshot RPC约912ms，识别含其它开销约1551ms，Worker重复PNG解码约231ms。这次RGB共享**没有改变CDP截图RPC**。离线188.7ms总耗时无法直接替代旧在线1551ms Fast，需重新测真实Fast/Full/发布差异。

**新正式任务**：`docs/lite/LITE-05_HIGH_DPR_LIVE_VALIDATION_AND_CAPTURE_RPC_TASK_2026-12-16.md`；优先在用户控制的Edge下做稀疏/密集各≥60s五域双频率与P95、完整生命周期和人工视觉抽查；再以独立非侵入短时脚本对照截图RPC及可能的原生clip。旧 `live-river/run.py` 钩子可能依赖capture()接口，须调整成 capture_rgb() 后再复用。私人PNG及账号细节仅在用户Windows本地；该任务未再取得新在线数据。

## 最新追记：2026-12-15 夜间 Live-River 高DPR实测

**晚于本文原交接初稿，优先采用本段更新。** 用户已执行增量Observer真实Edge复验并停止采集，本机私有目录 `.test-artifacts/majsoul-private/live-river/` 已保存56张原始PNG（约116.5MiB，2298×1227、DPR1.5），其中55帧已发布、1帧在退出时处理完毕但未发布；结算画面另已保存。用户报告所有PNG及SHA256校验通过、双Native释放、CDP断开且游戏页面保留。原图和性能日志尚未上传GitHub，**主会话目前没有直接复核这些私有原始文件**。

最新用户提供的现场指标：

|窗口|时长|完成Hz|平均截图|平均识别|平均Maa Job|
|---|---:|---:|---:|---:|---:|
|稀疏|30.72s|0.456Hz|1144ms|827ms|38.1|
|密集|62.84s|0.318Hz|1208ms|1551ms|103.2|

稀疏时长和频率均不满足正式要求，密集频率也未通过。高分辨率下截图约1.2秒、识别约1.55秒，二者合计约2.76秒；按0.318Hz倒数平均约3.14秒周期，差额与尾延迟必须交由本机日志重算。与之前1368×714/DPR1实验的0.343Hz**不是相同分辨率和场景的严格A/B**。用户指出截图、手牌及左家牌河为明显瓶颈，这仍需逐域数据核实。

**下一轮正式任务已发布**：[LITE-05_HIGH_DPR_CAPTURE_FAST_OPTIMIZATION_TASK_2026-12-15.md](LITE-05_HIGH_DPR_CAPTURE_FAST_OPTIMIZATION_TASK_2026-12-15.md)；提交 `ce628beccf658f8e8c8c2b365a2fe995e8d128e1`。Codex应在本机检查live-river的56图/性能日志，优先拆解截图RPC、重复PNG验证/解码、手牌反复全类识别及左河频繁local_recheck/重同步，选择有证据的低风险优化并推送lite。本轮暂不再开启真实牌局。完整Fast五域真实≥0.5Hz、1A/正式Stage3仍待用户验收。

## 0. 一分钟结论（请新会话先看）

BCA-lite 是建立在用户独立运行的 Edge/Chromium 上的 CLI 浏览器智能体；BCA Core 管 CDP/Frame来源/生命周期/授权，MaaFramework v5.16.1 做部分视觉匹配/OCR和Native资源管理，雀魂插件管牌桌识别、麻将规则、业务状态与增量策略。Debug Web默认关闭，仅本机只读展示，最终日常使用仍是CLI。

**当前最重要事实：** 经过一轮 Maa 能力审计、固定模板一次校验、NumPy 矩阵预筛和最新增量牌河生产优化，四家牌河已能**保留稳定前缀，只识别新增后缀，处理最新弃牌撤销，并在异常时重同步**。针对真实截图的离线密集基准 Fast中位285.7→164.8ms，Maa Job/帧180→65.69；**这些结果尚未在优化后的真实Edge页面验证**。

**用户明确目标：** 自家手牌和四家牌河共五域，**每个域各自≥0.5Hz的真实新Frame检查/更新频率**，中后局密集牌河同样成立。每域必须消费真正新的浏览器Frame，可复用经本帧核验的旧牌码，但不得以CLI/Debug刷新或重复旧帧冒充完成扫描。

**当前下一轮**：Codex按已发布任务书准备性能与日志，用户实际开人机局复验，分别采集稀疏和密集≥60秒有效连续窗口，统计每域Hz/P95/Max、Fast/Full/截图、Native Jobs/缓存/重同步/Unknown，并由用户确认游戏无闪烁/卡顿、Debug同源和stop/resume/quit资源释放。未取得真人数据前只标记 awaiting_user_live_session。

## 1. 原项目权威与架构角色

- docs/md/BCA-LITE_MASTER_HANDOFF.md：长期产品路线、安全、Codex协作与验收纪律。
- docs/md/BCA_PROJECT_CONTEXT.md 第0节：BCA-lite已接受架构与旧阶段正式状态。
- AGENTS.md：仓库工作、安全不变量、清理和交接规范。其“Current executable task”文字可能滞后，以本文和最新lite任务书为准。
- docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md：获批的雀魂识别信息模型和多阶段设计。
- docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md：1A离线正常牌桌、1B结算、2多样本、3正式多速率Observer、4授权Executor的阶段条件和用户验收口径。
- docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md：此前主架构交接，记录在线初版大幅性能不足及已有截图安全约束，本文是更新增量。
- docs/lite/LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md：Quiz截图闪烁已解决并由真人复验；后续雀魂不得回归侵入式截图。

**责任划分**：用户决定实际页面/真图与最终验收；Codex实现、测试并提交lite；架构主会话审源码/证据、形成正式裁决、下发详细MD与短前台提示词。新任务书通常直接推送lite，前台提示词仅告诉Codex阅读路径和执行/交接要求。

**安全不变量**：用户自己保有Target与页面；CDP只读采集不得造成窗口缩放、闪烁、焦点跳动或干扰游戏；不更改DPR/设备模拟；保留Frame/page/session/document/generation/geometry/viewport与控制代际来源；未知输入结果不可重试、动作须来自新鲜授权ObservationRef。当前雀魂在线路径只读，尚无输入执行许可。Fast与Full Native任务各有独立拥有者线程与Maa Resource/Tasker，停止、取消与退出按fail-closed释放；Debug是可选回显而不是第二份采集器。用户未跟踪源码素材不能擅删。

## 2. 里程碑与正式状态（请勿混淆）

| 范围 | 已有成果与证据 | 当前裁决 |
| --- | --- | --- |
| LITE-01～03 | 既有正式架构/接口/测试；详见PROJECT_CONTEXT 0节 | 历史 Accepted 基线 |
| LITE-04 Quiz | Demo 已接受；截图闪烁缺陷修正后用户复验关闭 | 相关已验收基线，其他Target边界按正式文档 |
| LITE-05 1A Android准备与PC离线 | Android准备版5249590；PC初版3e79c2b；六张PC真图及可视化三件输出，前期81检出/78自查读出 | 原型与本地证据已具备；1A完整状态未用户Accepted |
| LITE-05 1A语义补全 | b3cb46f；melds.py吃碰杠候选/来源、1s/8p校准；右家西风碰pon/self有依据 | 部分业务视觉已实现；真实杠形态、三家立直与宝牌扫光缺充分证据 |
| LITE-05 Live预验证 | 7dc82fd；20次真实CDP扫描，约0.086Hz，Maa+截图瓶颈 | 实施并取得真数据；性能未通过 |
| Fast Observer第一次优化与人机测试 | dad72c1，190次真实Observer/四局，局部0.505Hz但密集0.222～0.258Hz，78张私有PNG | 稀疏仅初步达到，密集不达标 |
| Maa框架审计与矩阵预筛 | 0991f3a审计；ce04777生产缓存+矩阵，78私+6公开零差异，密集离线704→353ms | 生产局部重构已本地验证 |
| Live-P1 新人机测试（改增量前） | 在Edge 1368×714/DPR1，稀疏24帧39.17秒0.587Hz但窗口不足；密集26帧72.92秒0.343Hz，Avg Capture 611ms、Fast 2056ms、180 Job/帧。另保存62私有帧。 | 真实密集仍未通过 |
| **最新牌河增量生产优化** | **77a1e49**，四家独立稳定前缀/追加/最新尾牌撤销/异常重同步和侧河粘连修复。62帧五轮回放与历史84帧离线回归 | **生产已实施、本地技术验证通过，新的真实Edge性能尚未测** |
| LITE-05 1B、2、正式3、4 | 按正式设计继续分阶段；目前无对应整体接受裁决 | 不因预验证或某项性能局部成功而自动Accepted |

## 3. 最新一轮（77a1e49）真实源证据

**正式交接**：docs/lite/LITE-05_MAJSOUL_LIVE_P1_DENSE_PERFORMANCE_HANDOFF.md  
**脱敏证据**：docs/evidence/LITE-05/live-p1-dense/{inventory,paired,stats,pressure,review,splits,profile}.json  
**关键生产提交**：709c0bccaf71eb02eac4d7cd97a13addd93ffcb0；后续报告提交使综合HEAD成为77a1e49。新会话必须先核对远端是否又前进。

密集实时截图离线回放（**不含真实CDP/Full/Debug上传及落盘**）：

| 指标 | 老完整五域扫描 | 新增量方案 | 说明 |
| --- | ---: | ---: | --- |
| Maa Job/帧 平均 | 180 | 65.69 | 降63.5% |
| Fast中位 | 285.7ms | 164.8ms | 降42.3% |
| Fast P95 | 388.7ms | 259.5ms | 降33.2% |
| CPU中位 | 281.3ms | 156.3ms | 降44.4% |
| 右河Unknown率 | 78.6% | 38.1% | 主要修正1368×714侧河粘连框 |
| 左河Unknown率 | 72.4% | 54.7% | 仍显著偏高、缺完整独立真值 |

数据质量边界：
- 来源是62张新私图 + 78张旧私图 + 6张公开PC图，合计146张、4936检出对象，增量状态与**新版每帧完全重扫**的牌码、状态、坐标、方向一致；不等于真实牌码客观正确率。前述不同轮次的对象统计口径不要混到本轮对象数；本轮以正式报告为准。
- 62帧密集组四河累计沿用533/1098个对象；右河与自/对家有较好沿用，**左河仅42/254约16.5%**。多数余下对象仍因像素变化、分割抖动、Unknown或重同步被局部重检。新Frame检查仍执行区域检测与几何守卫。
- 左右典型实图272和297中，新分割能找出旧漏牌。297左家第二列仍有粘连；初版把284左家的漏检误作尾牌被鸣走，后用旧槽位亮度检查判断tail_still_visible，校正保守重同步。called_away不是已证实事件。
- 真实局截图前次平均611ms，离线Fast新均值177ms/中位164.8ms；Fast+Full并发小样本中位约226ms。由于真实浏览器负载、Full CPU竞争、帧间隔与场景不同，**不能将这些离线数字直接代入真实频率作为通过证明**。
- 历史现场高成本右家双牌粘连框每帧引发76次Maa请求，其中36类全量回退占大头；新侧河局部拆分条件严谨，不修改Maa score0.68/margin0.055、0.003分歧回退、横置/1s/8p拒识规则。
- **本轮工程验证**：定向125 passed；全量1215 passed、111 skipped、1历史Quiz xfail；Ruff、现有mypy文件覆盖、隔离build、干净wheel六图三件输出通过；双Native释放、CDP安全合同证据。没有真人新实机验证，mypy并未覆盖整个雀魂插件。

## 4. 当前生产架构与主要源码

- plugins/majsoul/live.py：CLI在线入口，精确Target/loopback endpoint，CDP capture，Fast与Full两个独立ThreadPool，Frame来源与几何安全检查，控制stop/resume/quit和发布。
- plugins/majsoul/live_worker.py：persistent ImageVision/Recognizer（同owner），解PNG、Fast检查或Full单图识别及Native资源close。
- plugins/majsoul/fast.py：五域真实新Frame检查，新增RiverCheck四家牌河每家独立缓存/稳定前缀/尾撤销/中段重同步、局次与几何守卫、对象字段来源；手牌仍按整块像素变更判别。
- plugins/majsoul/recognition.py：牌面检测、侧河粘连拆分、透视/符号、Maa候选复核、0.003回退、1s/8p重试、字段Unknown。Full/fast共用基础识别。
- plugins/majsoul/candidate_screen.py：Recognizer生命周期内静态模板缓存、NumPy矩阵预筛默认、精确OpenCV fallback。
- plugins/majsoul/native.py：NativeVision/ImageVision，Maa TemplateMatch、OCR、Job计数/线程所有权/释放。
- plugins/majsoul/geometry.py：1600×900规范化、实际游戏rect定位、四河tile_faces/rectify/order_tiles。
- plugins/majsoul/melds.py：麻将业务副露类型与来源确定性规则。
- plugins/majsoul/debug_web.py：本机只读Debug状态+截图历史，非正式日常UI。
- src/bca/core/browser/{capture,geometry,session}.py、src/bca/lite/{vision_resources,_native_vision,observation,bridge}.py：权威CDP/Frame安全与模型资源生命周期；勿因性能修复破坏旧Quiz。
- tests/majsoul/{test_river,dense_probe,dense_bench,dense_pressure}.py、docs/evidence/LITE-05/live-p1-dense/：关键复现入口。脚本运行需私图、本机模型，详见正式HANDOFF命令。

## 5. 上一轮真实Edge复验任务（历史记录；最新任务见顶部追记）

**上一轮任务书（已执行用户测试）**：docs/lite/LITE-05_INCREMENTAL_LIVE_0_5HZ_RETEST_TASK_2026-12-15.md  
**该任务书提交SHA**：05f0a3f9d7088e389d91810392e98258749a765d。

工作方法：
1. Codex先用最新代码准备 Windows CLI、准确Target识别、性能/Frame数据记录，尽量复用已有日志。用户负责打开真实Edge雀魂人机局；用户尚未开局时先交付预检，不伪称实测。
2. Debug关闭进行一段**稀疏牌河≥60秒**和一段**中后局密集牌河≥60秒**真实场景观察。每域统计新Frame检查次数、N/窗口秒数与(N−1)/(末次－首次检查时间)、间隔median/P95/最大、60秒滚动、源Frame、Cache沿用/局部重检/Maa Job/Full/CPU/RSS与Unknown。五域两个频率口径每个都必须≥0.5Hz。
3. 条件合适时打开Debug，确认CLI与网页同源并比较可比牌河密度下的开销；观察左河仍有的粘连/误拒和局次缓存重同步。
4. 真人执行stop→resume→quit，确认无闪烁/缩放/焦点跳动、Target继续存在、双Native released、CDP pending=0、HTTP结束。
5. 若仍未达目标，以真实Frame中的左河角点/复用率、Full worker抢CPU、超过6秒Frame间隔触发重同步、CDP截图或guard误失效为主要候选，先凭实测定位，再做有限修正。
6. Codex交付 docs/lite/LITE-05_MAJSOUL_INCREMENTAL_LIVE_RETEST_HANDOFF.md 及必要脱敏证据，完整SHA、Windows命令、已测/未测与正式窗口指标。下一主会话复核后再宣布专项状态。

建议现有Windows命令（以最新代码和环境复核）：

~~~powershell
$env:PYTHONPATH='src;plugins'
.venv/Scripts/python.exe -m majsoul.live --list-targets --endpoint http://127.0.0.1:9341
.venv/Scripts/python.exe -m majsoul.live --target '<EXACT_TARGET_ID>' --endpoint http://127.0.0.1:9341 --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
# 回显对照运行加 --debug-web --debug-port 8765
# CLI停止/恢复/退出：stop、resume、quit
~~~

## 6. 隐私、仓库和证据管理

- 用户本地私有图包括旧78张(.test-artifacts/majsoul-private/rounds-01、rounds-02、final-points)、新62张(.test-artifacts/majsoul-private/live-p1/)及OCR业务状态/帧来源；**不会出现在GitHub或本交接全文**。实际读取本地图片前确认路径、Hash索引和允许的工作环境；不能因为报告说“62张”就假称自己看过原图。
- 脱敏聚合指标放docs/evidence/LITE-05/，尽量保存可重算数字而非大量原始图；头像昵称、CDP Target具体值/账号信息不得提交远端或第三方图像服务。
- 用户未跟踪的plugins/majsoul/res/example/example.zip属于用户素材，不能强行删除；每轮审视冗余日志、临时构建、模型副本及过期文档，保持最终仓库简洁。
- 每轮交付至少记录远端SHA、当前代码实际运行范围、离线/真实数据来源区分、准确回归范围、已确认与未确认项及下一步。不要把旧的用户点数终局截图当作插件已经识别结算：以前一轮终局点数30900/23100/23000/23000是用户人工核对，而非自动结算识别。

## 7. 新主会话进入时的操作指令

第一步：核对最新远端lite HEAD，而不是只相信本文日期。第二步：按第0、2、3、4节熟悉当前实现，并读取第5节任务书以及`LITE-05_MAJSOUL_LIVE_P1_DENSE_PERFORMANCE_HANDOFF.md`原始证据。第三步：复核近期Codex新输出和是否真实人机测试完成，以用户反馈及原始日志决定实际性能验收。第四步：需要新开发轮次时制定详细Markdown任务书，**直接推送lite**，在聊天中给准确GitHub链接/完整SHA/简短Codex提示词。

**优先级顺序**：真实五域≥0.5Hz与来源/非侵入性 → 左家Unknown及重同步真实问题 → 剩余1A业务正确性（四家立直、宝牌光效、杠形态等） → 按批准的LITE-05阶段计划推进。禁止将低频Full状态、在线快域性能和完整1A业务验收混为一项。

### 新对话推荐前台提示词

“请作为BCA-lite新的架构主会话，读取GitHub仓库Itsukiii/Browser-CLI-Agent的lite最新HEAD，完整阅读docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md以及其中指向的最新任务书/最近Codex性能HANDOFF和关键源码。先核对并整理当前正式状态与证据，承接技术方案审查、架构裁决、正式MD任务书直接推送lite及简短Codex前台提示词职责。当前增量Observer已在生产，但真实密集牌河五域≥0.5Hz仍待复验；不要提前声明Accepted。”