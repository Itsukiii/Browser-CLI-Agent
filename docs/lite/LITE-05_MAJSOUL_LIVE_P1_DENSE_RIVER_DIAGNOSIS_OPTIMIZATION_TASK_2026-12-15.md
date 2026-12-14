# LITE-05 · Live-P1 密集牌河性能与拒识专项任务书

> 日期：2026-12-15；仓库 `Itsukiii/Browser-CLI-Agent`，仅 `lite` 分支。  
> 基线 `ce0477711cd7b008f6207a53c3ac7219515cbddd`，Codex 开工先核对 `origin/lite`、工作树和本机私有素材，以最新事实为准。  
> **本轮目标**：利用刚采集的 **62 张真实 Edge 截图**，查清密集场景的 180 次 Maa Job、左右牌河 Unknown 和 2056ms Fast 识别耗时，基于证据实现可验证的进一步提速。**不需重新开局。** 用户长期硬要求仍是自家手牌＋四家牌河，每域真实新Frame核验≥0.5Hz，密集牌河也要达标；离线优化不能冒充真人现场验收。

## 一、必读与数据界限

先阅读 `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md`、`LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`、`LITE-05_MAA_CAPABILITY_AUDIT_HANDOFF.md`、`LITE-05_MAJSOUL_FAST_OBSERVER_PERFORMANCE_HANDOFF.md`、`LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md`。

源码优先核查 `plugins/majsoul/{recognition,candidate_screen,fast,geometry,native,live,live_worker,debug_web}.py`、`src/bca/core/browser/{capture,geometry}.py`、`tests/majsoul/{screening_probe,screening_stress,audit_adjacent}.py` 与上轮脱敏证据。

**用户本机权威输入**：`.test-artifacts/majsoul-private/live-p1/REPORT.md` 及同目录62张原始PNG、逐帧识别/性能JSON、SHA256索引。该目录属于本机被Git忽略的隐私数据，远端没有。首先实际列举文件，确认报告记录的总数、对应Frame/时间、分辨率、SHA与图片完整性。若不可访问，明确标记并仅用仓库已有六张脱敏PC样本开展有边界的分析，**不要虚称已检查62张**。

用户本轮现场报告（请从本地日志独立复算，不混淆样本数和窗口数）：
- 新截图 `1368×714`，DPR `1`；之前的2054×1071、DPR1.5不具同一视觉尺度。
- 稀疏窗口：24有效新帧、39.17秒、0.587Hz，**不满60秒，暂不判达标**。
- 密集窗口：26有效新帧、72.92秒、0.343Hz；截图平均611ms，Fast识别平均2056ms；平均180 Maa Job/帧，Native模板846ms/帧。Native约占识别41.1%，剩余约1210ms仍待细分。截图+Fast平均约2667ms，还没算全部调度/发布长尾。
- 左右牌河Unknown明显偏多；用户确认游戏窗口稳定；双Native已释放、CDP pending=0、原Target保留；Debug关闭时已结算，**没有可比的同场景关闭Debug样本**。
- 本轮真实密集≥0.5Hz未通过；P0+P1矩阵预筛生产重构已通过离线回归；完整LITE-05.1/正式Stage3尚未Accepted。

## 二、P0 — 用真实62帧重建逐域／逐牌耗时与Maa请求归因

先产生详细但隐私安全的可重算分析，再决定具体优化。

1. 对每个Frame，按 `self.hand`、`players.{self,right,opposite,left}.discards` 分开输出：真实检出牌数、有效牌/Unknown数量与比例、横置/方向尝试、每域总耗时、Maa Job数和native_ms、Fast未归入Native的处理时间，按早/中/晚密集程度汇总median/P95/max。每个Job关联到安全索引 `frame_hash + seat + visible_index/quad + candidate/orientation + request_phase`，识别候选内容与原始牌码仅在本地。
2. 将`180 Job/Frame`进一步拆成：初次候选前二验证、横置多角度验证、1s/8p模糊重试、`0.003` Native/预筛不一致导致的全类回退、异常错误/无命中、其它。对每个原因同时统计帧数/涉及对象数/Job数/毫秒/Unknown比例，找出最贵的五类对象及实际样本索引。请留意“失败”不等于“没匹配到模板”。
3. 明确计时的包含关系，按PNG解码、定位与缩放、轮廓分割、透视/符号、ScreeningBank、颜色/候选仲裁、Maa `override/post/wait/normalize`、对象排序及Fast状态构造拆分。单独核对Full worker CPU抢占和Debug发布；当前未采到的浏览器CDP子耗时只可引用现场原始日志，不在离线模拟中捏造。
4. 量化密集牌数增长和native Job增长的关系、左右Unknown与Job暴涨的对应帧，以及DPR1.0分辨率下透视后的裁片、旋转、检测阈值、Game rect是否有系统性变化。
5. 交付根因优先级表：每项列“实际耗时或Job比例、证据帧、可采取的最小措施、能否预计在2秒预算内达标”。如果无法确定原因，请明确待验证，不要把180次自动归因于全量回退。

## 三、P0 — 左右家牌河视觉拒识与误检诊断

- 本地选择左右Unknown高的代表帧，以**原图独立视觉观察**核对检测框。分别区分：真实牌没检出、背景/特效误当牌、检测正确但透视牌面错误、方向/横置判断错误、类别竞争/颜色差导致Unknown、Native缺结果、光效/遮挡/低分辨率。保留无真值/难以辨认的unknown，不用算法自己的猜测补标签。
- 分析 `geometry.tile_faces()/rectify()` 和 `recognition.tiles()` 对 `right`、`left` 的`directions`、多角度尝试及布局边界；有针对性地检查归一化后牌体的宽高和黑白/赤色特征、邻牌重叠、横置与透视。
- 如果需要优化定位或模板，建立少量独立正负例并执行可重复前后对照；同时报告已正确牌误识数、真实Unknown下降数、变化的Job数和耗时。性能不能靠降低0.68/0.055等现有安全门槛和强制填补Unknown获得。
- 最终报告明确左右家“检出率问题”与“检出后分类问题”的占比，不把所有Unknown笼统称为分类器不够好。

## 四、P1 — 从证据中选至多3个有效局部提速措施

**重点候选 A：对象级新帧变化核验和复用。** 当前`fast.py`只有整段ROI像素逐一相等才沿用分类，动画/背景等容易让旧牌重新计算。用62张真实相邻帧试验在新Frame里仍做检测、配准和对象关联，对同一位置/方向且**透视后的完整牌面像素、色彩/白板判据与几何身份均可验证相同**的对象复用原分类；其余对象重新跑原完整仲裁。绝不按仅有牌码相同、顺序编号相同、近似符号或牌河“只会增长”来宣称同一张牌。换局/场景/geometry/Target/generation变化、牌被鸣走、遮挡、对象插入/移位或Unknown状态冲突时必须正确失效并保守识别。复用时保留 `classification_source_frame_id`、`classified_at`，新的Frame记录 `capture_frame_id`、`checked_at`和对象检查方式。不要拿旧JSON重复发布冒充新Frame核验。

**候选 B：同次请求去重与精确回退收敛。** 对同一帧、同一裁片像素、同一朝向/模板/预处理变体/参数的Native Job可局部去重。用实测解释全量回退触发原因与成本，并在不改变分类置信分和Unknown规则下消除真正的重复工作。其他Maa top2竞争者仍须有足够的可信证据，不能随意改成top1并删掉原生校验。

**候选 C：左右座位局部识别正确性与速度协同。** 若确认具体朝向多次尝试或ROI检测造成无效Job，可在保留横置/错判负例的前提下做针对性修正；有证据的先验候选可减少无效旋转，但任何本来正确的横牌/Unknown输出不得因改动被误识。Full独立worker的CPU竞争和Debug仅通过实际对照才调整，尽量保持原有运行契约。

各候选先在隔离实验中执行，满足以下门槛才集成正式路径：
1. 固定相同的输入和环境，用原始`ce047771`生产基线与新路径做逐帧、逐对象对照（座位、顺序、数量、牌码/Unknown、框、横置、方向、置信度、来源与时效）。有差异需逐项给原图证据及原因，不能擅自把“Unknown减少”当正确。
2. 密集的**完整五域Fast**耗时、Maa Job和CPU有可重复改进；median/P95/max、Full争用场景与多种牌河密度分别测量，说明若P95恶化是否需要回退。使用至少5轮交错对照与冷/热分开计量。
3. 对同一组真实图片按Frame时间顺序重放，测真正跨帧命中率及失效原因，不把“所有帧预加载到缓存并预知未来结果”算作优化。私图之间时间间隔较大，不能捏造漏掉的游戏事件。
4. 保留项目默认只读CDP、非侵入式截图、正确Frame/Observation provenance、Maa线程所有权、Debug同源和stop/resume/quit；旧分类/原生精确路径在异常与不可证实时可回退。实机前仅可标 `offline_verified`，不能宣布0.5Hz Accepted。
5. 基于本次平均截图611ms，给出下轮在线单次≤2秒的**实测预算及余量**，写明还有哪些开销没有覆盖；离线计算不会自动换算在线Hz。若证据不足，保留有价值的隔离实验，先提交明确方案而不是冒险修改生产。

## 五、必要回归、保密与正式交付

- 用户原图与OCR业务内容继续只放 `.test-artifacts/majsoul-private/`，不上传Git、插件输出目录、第三方云端图像服务；公布仅去标识化聚合、Frame SHA/序号、原因编码及必要脱敏座位统计。外部展示裁片须先征得用户许可。
- 本轮62图是主要实验材料；之前78张私图和六张公开PC图用于回归和对照，须明确实际可访问样本、分辨率、是否调参以及与人工真值的关系。保留用户`example.zip`，整理临时产物并记录工作树状态。
- 验证新增/删牌、异常移动、横置、断帧、换局/终局、DPR/geometry变化、CPU/Native错误、迟到结果、Full并发、Debug慢客户端、关闭及资源释放；运行定向/全量pytest、Ruff、现有mypy真实覆盖、build、干净wheel、六张PC离线完整识别与原有Quiz安全回归。
- 源码尽量限定`plugins/majsoul/{recognition,fast,geometry,native}.py`及最小诊断/测试；不做Core大重构和重新引入完整Maa Pipeline。不破坏既有`bca-majsoul-live`和Debug Web。
- **正式交接文档**：`docs/lite/LITE-05_MAJSOUL_LIVE_P1_DENSE_PERFORMANCE_HANDOFF.md`，包括当前完整Git SHA、62帧原始报告复核、逐域Native Job分解、左右Unknown原因和独立可确认真值、最终选定优化及未采用方案、旧/新耗时CPU/P95/Job/Unknown差异、跨帧缓存与失效证据、下一轮实机推荐方案。
- **脱敏证据目录**：`docs/evidence/LITE-05/live-p1-dense/`；保留足够重算的数字和失败案例，不交原始图片。完成后清理本轮构建/日志冗余，提交并推送`lite`，报告最终完整SHA、实跑命令、测试结果、未验证事项。
- **阶段边界**：密集五域≥0.5Hz、完整1A、正式Stage3均待用户与架构主会话以真实浏览器数据确认，项目质量和安全门槛不因速度期望而降低。

## 六、Codex实施次序

核对HEAD与本地62图 → **诊断180 Job来源及左右Unknown** → 量化各性能子项 → 单牌级新帧复用/重复Job去重等最有希望的两三项实验 → 同一序列严格对照并选择生产安全实现 → 构建与全量回归 → 脱敏证据归档和正式交接 → 提交推送。

本轮最重要的交付不是只得到一串更高的离线Hz，而是**证明哪些计算可以不再重做，同时不丢失任何应当重新检查的牌面变化**。