# LITE-05 · 视觉匹配技术路线与双人协作公共协议

> 更新日期：2026-12-16；仓库 `Itsukiii/Browser-CLI-Agent`；正式目标分支 `lite`。
>
> 编制时源码基线：`eb59fee566470340e51b7b1a11b21e18d4146526`；首次发布文档提交：`cbb9f2f17e63722a70e38f7bd2dcadb72e8481ea`。任何开发或集成均须先核对远端最新HEAD、已有PR与实际工作树，以更新后的源码和真实证据为准。
>
> **本文件仅决定共同架构、技术路线、实验对照及交流契约，不预先指定任何人的工作内容、文件所有权、具体分支名或开发顺序。** 两位开发者自行讨论分工和并行节奏，各自均可使用Codex。用户已确认可以分享自行挑选、整理和脱敏的一部分真实截图。现有仓库资源与本地多批截图作为输入，无需另行获取牌谱。

## 1. 依据、边界与基线

必读：`AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md` 第3/12/13/16节、`docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md`、`LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`、`LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md`、`LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md`。

现行生产识别链：
1. Core通过CDP只读截图，已验证PNG，`CapturedRGB`共享不可变RGB与Frame来源；
2. `FastRecognizer`的手牌`HandCheck`和四家河`RiverCheck`复用未变对象，检测新物体；`Full`负责更广的HUD/OCR/按钮等状态；
3. `geometry.py`及`recognition.py`用OpenCV做牌体轮廓/几何分割、四角透视校正、`symbol()`牌面提取；
4. `candidate_screen.py`对36类非白板固定模板，用归一化RGB相关性矩阵对81种平移评分；`recognition.py::classify()`选择前二候选交`native.py::ImageVision.match()`的Maa v5.16.1 TemplateMatch(method=5)复核；
5. `classify()`执行0.68相似度、0.055竞争间距、0.23颜色差、与预筛0.003分歧回退、1s/8p模糊特殊路径、5z白板特殊证据、方向与Unknown决策。Full还调用Maa OCR和部分按钮匹配。

本协议要优化的是**新出现/实际变化的牌面识别成本、席位透视与视觉准确性**；保留既有每个新Frame核验和来源/时效、浏览器非侵入性、Native owner/关闭与安全业务输出。当前另外有 `docs/lite/LITE-05_HIGH_DPR_LIVE_VALIDATION_AND_CAPTURE_RPC_TASK_2026-12-16.md` 负责真实截图RPC与五域≥0.5Hz复验；其正式验收不由本协议的离线数据替代。

## 2. 总体目标架构

建议把视觉识别概念上拆为五层，而不是绑定任一具体库：

- **区域与几何**：ROI、座位/行/槽位与牌体四边形；可选现有反向透视校正，或将标准牌面**正向投影**成该区域模板。
- **候选资源**：标准牌面库、模板变体生成器和清晰的版本/来源/颜色/坐标空间元数据，属于插件可复用素材。
- **相似度计算**：使用OpenCV或NumPy计算可审计的TM_CCOEFF_NORMED分数、峰值位置和各类竞争；Maa TemplateMatch作为旧实现对照，不是下一代牌码分类必须途经的层。
- **类别与拒识仲裁**：牌码、方向、赤五颜色、白板、模糊重试、分数间距、Unknown与错误传播，由插件规则统一执行，不把计算后端的Job ID当作判决真值。
- **状态与应用**：Fast增量缓存、Full OCR/HUD、CLI/Debug、Frame/Target/geometry provenance与生命周期；视觉算法可替换但这些语义稳定。

设计追求**拆除无实际收益的重复相似度计算、提高区域透视匹配的准确率，并尽量避免工作量随模板变体数爆炸**。后端可以按区域选择最有效路径，不要求一次性全系统迁移。

## 3. 技术方向一：OpenCV精确匹配替换Maa牌码复核

朋友提供的P4同输入微基准：1,330组完全相同的候选图与模板，Maa完整调用1,029ms，OpenCV直接189ms，最大峰值分数差约0.000003；此结果足以启动替换，但尚未证明整条分类/页面Fast的耗时和边界判断等价。

**拟议目标**：以NumPy矩阵进行36类预筛，使用OpenCV `cv2.matchTemplate(..., cv2.TM_CCOEFF_NORMED)` 精确复核前二候选，复核确证后按既有规则输出牌码或Unknown；评估在远离阈值的安全样本上是否能直接复用矩阵分数、减少第二次匹配。优先给出可生产合入的替代方案，而非仅做理论分析。

需要单独检查：
- Maa与OpenCV真正相同的输入像素、填充、RGB/BGR、模板shape、method=5、分数峰值位置及负/零分相关；mask与按钮`green_mask`不是普通牌面匹配的自动等价情况。
- 0.68、0.055、0.23、0.003及1s/8p边界竞争、5z物理白板、赤五、横置多方向、错误/无匹配、非有限分数、近似同分和错误模板输入；现有0.003异常回退在OpenCV路径应被转换为可解释的精确回算/局部保守拒识机制。
- `job_id`与`status`属于Maa后端的诊断属性；新后端需单独表达“匹配计算完成且结果有效”的证据，不能伪造Maa Job。保留上层牌码及来源/时间/Unknown可读性。
- Fast是否可真正减少原生资源初始化；Full若仍依赖Maa OCR与按钮验证，可单独保留对应资源与线程生命周期。
- 比较现行`matrix+Maa`、`matrix+OpenCV exact`、可选`matrix+按风险精确复核`三种完整算法，含CPU/P95/Unknown/错误类与资源管理成本，不只重复P4微基准。

## 4. 技术方向二：按座位/牌位正向生成透视模板库

**核心决定**：利用现有标准模板和已掌握的几何/席位规则，将牌面**离线正向透视变换**，生成面向实际目标座位、牌河行/槽位、横置与鸣牌方向的模板变体，研究能否省略部分在线反向透视校正或改善侧河Unknown。

具体实验：
1. 从当前`res`模板、`geometry.tile_faces/rectify/symbol`及PC布局/席位方向逻辑提取坐标变换；按照`seat`、`region`、`row`、`slot`、`orientation`建立有限的变体索引。先研究左右两家牌河这种已暴露粘连与方向问题的区域，再判断对家、自家及四家鸣牌区是否有同类收益。
2. 以已知72×48标准牌面为起点建立`H`单应变换或可解释的透视/旋转/缩放参数，对图案生成对应目标ROI模板，明确插值、padding、有效mask、背景和坐标系统；同时保留原`rectify→symbol→统一模板`路径作对照。
3. 从已有真实截图的四边形/检测结果估计需要的位姿分布，检验同一行不同槽位及不同横牌方向的变换差异。Unity 3D的厚度、阴影、光效及遮挡未必能由单张二维牌面投影完整模拟；对偏差进行量化，必要时引入少量姿态模板或局部光照补偿。
4. **必须把“识别一张牌的总成本”作为指标**：节省warpPerspective耗时多少、模板变体检索/匹配增加多少、是否减少错误分割与Unknown、是否显著增加误接受或类别混淆；生成离线模板数/存储/维护成本也计入。只省了一次透视却把模板候选数变成十倍，不构成自动提速。
5. 建议生成器以可复现的代码、配置、来源Hash和变换参数为权威，批量合成的PNG为可再生成的缓存；区域与牌面真值均可匿名关联，生成模型不得从原算法预测值自动获得“人工真值”资格。

此方向是独立区域实验，待证明好处后按最小适配接口接入主识别器，不预先规定一定替代全部座位或全部图像检测。

## 5. 共用实验输入/输出与路线对照

供各自Codex对接的**最小共享约定**（可以在PR设计中提出版本升级）：
- 图像：`np.uint8 RGB H×W×3`，明确物理像素/CSS坐标/`normalized_1600x900`/`local_tile_roi`/`rectified_glyph`等`coordinate_space`；记录`source_frame_sha256`、`layout_version`、`seat`、`region`、`row/slot`、`direction`。
- 模板：`tile_code`、`variant_id`、`source_template_sha256`、`generator_version`、`homography`（3×3）、`interpolation`、`padding/mask`、`template_shape`、`template_sha256`。应明确模板属于图案、完整牌面或牌体像素层。
- 候选：类别`tile_code`、`score`、`peak_box`、`backend`、`coordinate_space`、`valid/error_reason`、`elapsed_ms`，保留各竞争类别和真实来源而非只上报top1。地面真值标`human_verified`或`unverified`；不知道时不猜。
- 对照矩阵：R0现行NumPy+Maa；R1 NumPy+OpenCV精确复核；R2区域正向模板+统一精确匹配；R3两种优化组合。可选Sobel/HOG/DCT低维预筛作为未来独立研究，只有在前二召回、实际误识与完整成本胜出时才纳入主路线。
- 六张公开脱敏PC样本：`tests/majsoul/data/pc/{01,05,08,12,13,15}.png`，早期带框图`docs/evidence/LITE-05/05.1-pc/after/`；其输出为历史标注，不等于人工真值。用户本地已有额外78+62+56私图，实际使用与数据选择以本机SHA索引为准。

对相同输入与硬件交错≥5轮，分别统计候选分数/Top2召回、实际牌码与Unknown、方向/四边形/错检/漏检、CPU/RSS和micro/单牌/完整Fast/Full耗时P50/P95/max；把离线匹配与真实浏览器RPC分开。重视人工核对错误牌、混淆类与不同DPR。技术实验可挑战现有阈值，但生产改变必须以独立真值及回归证据支持。

## 6. 自由分工下的协作与Git

**本协议不指定任务负责人、文件唯一owner或分支名称。** 双方在各自Codex开工前自行协调将修改哪些现有文件、避免同时编辑同一路径；可以使用独立clone或worktree。双方现均可采用Collaborator权限直接推送各自功能分支，并通过指向lite的PR审核与合流。统一交接入口见`docs/lite/collab/README.md`和根目录`AGENTS.md`。

GitHub公开仓库的贡献者可以读取、Fork、在自己的Fork上Push并向`Itsukiii/Browser-CLI-Agent:lite`创建PR，**无需仓库所有者预先授予原仓库写权限**。若要直接`git push`到原仓库的新分支，则需要GitHub赋予对应Write权限。任何分支最终合并进入lite要遵守仓库本身合并权限与主项目代码审查；不改写main。

每份PR/HANDOFF最低交接字段：
- `base_sha`、`head_sha`、`branch/PR_url`、实际可用素材类别与匿名索引；
- 方案与输入输出`contract_version`，是否有对其它方案的接口依赖；
- 实际变更文件/函数与运行命令、数据准备/标注过程；
- 对照样本数量、性能P50/P95、CPU/RSS、分类/Unknown及几何差异，已知失败/没有真值的项；
- `integration_request`：希望另一方消费的模块/接口/数据、完成条件与可重现最小示例；
- `review_reply`：接收方核对的具体SHA、通过/有问题的证据、需调整的接口版本。

若两边都想调整同一个`recognition.py`或模板组，先通过PR中的接口建议/短HANDOFF决定兼容边界，再做集成，避免相互拷贝覆盖。若已有PR后续同步lite应明确检查diff/合并冲突。只读证据可并行；共享真实CDP Target、Maa native对象、用户私有数据或集成性能机须协调避免互相干扰。

## 7. 数据共享、验收与后续选择

- 公开6图及仓库已有测试为共同基础；用户可自主挑选既有私图，脱敏头像、昵称、账号、会话Target并检查不破坏麻将牌研究ROI，经用户实际同意后共享具体子集。推荐把可共享包放双方本地受控目录或私有传输渠道；原始私图与真实账户信息保持本地。`example.zip`等用户未跟踪文件原样保护。
- 提交仓库优先为生成器源码、变换配置、模板资源引用、测试、匿名统计和可重算hash。批量生成的派生模板可再生成，存储与分发应可控。
- 出现有优势的后端/模板方案时，按原有CLI、Fast/Full/Quiz、Native生命周期、Unknown、来源与实机非侵入合同完整回归；主项目根据各自PR证据裁决R1/R2/R3以及进入lite的顺序。已有真实五域≥0.5Hz门槛仍由用户后续真实Edge有效窗口确认。
- **近期结果以一份能跑的通用实验对照与至少一条有证据的生产候选为目标**。双方可自由分工，按各自可用时间推进。发现算法并不比现状好也照实记录，避免为框架名称而保留冗余识别计算。