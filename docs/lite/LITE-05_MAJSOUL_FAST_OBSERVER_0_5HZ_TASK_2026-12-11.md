# LITE-05 · 雀魂在线 Fast Observer ≥0.5Hz 性能收敛正式任务书

> **下发日期**：2026-12-11（Asia/Singapore）  
> **分支**：`Itsukiii/Browser-CLI-Agent` / `lite`，严禁覆盖 `main`。  
> **上游基线**：最新已审查在线源码 `7dc82fd2e5fc3b440ead76c6e696c8854ff71c58`；架构 HANDOFF 已于 `701a77b36e7614bface574fafe5db491b96b26f1` 推送。Codex 开工前必须 `git fetch`，检查本地/远端 HEAD、工作树和该任务书，若已有更新先对照实际代码再实施。  
> **任务性质**：真实浏览器只读 Observer 的下一轮**性能专项开发与用户实机验证**；当前LITE-05.1/1A 尚未正式Accepted、正式Stage3未Accepted，本轮也不开展1B结算或Stage4 Executor。  
> **用户硬目标**：**自家手牌与四家牌河，共五个域，各自实际新截图核验频率必须 ≥0.5Hz**（每个域平均最多2秒获得一次基于新实际浏览器Frame的检查结果），且在中后局牌河密集时仍可持续。Debug网页依然默认关闭，最终CLI为主要使用界面。

## 1. 必读源码、文档和已验证事实

开工首先阅读：

1. `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`；
2. `docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md`、`docs/lite/LITE-05_MAJSOUL_LIVE_OBSERVER_PREVALIDATION_HANDOFF.md`、`docs/lite/LITE-05.1_MAJSOUL_SEMANTIC_COMPLETION_HANDOFF.md`；
3. `docs/evidence/LITE-05/live-preview/{summary.json,real-scans.log,resource-sample.json}` 以及 `docs/evidence/LITE-05/05.1-semantic/accepted-rule/`；
4. `plugins/majsoul/{live,live_worker,native,recognition,geometry,melds,debug_web,cli}.py`；`src/bca/core/browser/{capture,geometry,session}.py`；`src/bca/lite/{_native_vision,vision,observation,bridge}.py`；`pyproject.toml`、对应测试；
5. `docs/lite/LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md`：真实页面观察不得再次产生Quiz曾出现的可见闪烁。

**前轮实际结果，不得改写统计口径**：
- 在线真机完成20次，16次识别normal_table、4次scene未确认。累计扫描完成吞吐 `0.0856686Hz`；端到端均值 `11.662s`、中位 `9.862s`、P95 `21.306s`。
- 逐次均值：截图链路 `1.895s`、PNG→RGB `0.207s`、识别总计 `8.713s`、标注/编码 `0.791s`。识别内含 `Maa TemplateMatch 5.691s`、OCR `0.714s`、定位 `0.828s`，**不能把这些嵌套值再加到识别总计**。
- 第1～5次端到端平均约 `7.67s`；第12～16次约 `19.65s`。第16次最慢 `28.46s`，其中Maa模板匹配 `18.04s`；显示随牌河增多可能发生明显计算膨胀，但缺少逐域Job数和牌数日志，尚不能宣称已完全证明因果。
- 用户真实截图为CDP网页内容 `2582×1349`、DPR1.5/zoom1，游戏有效矩形约 `(93,0,2397,1349)`；已修复最初PC几何定位失败。不存在浏览器地址栏；不得用窗口截图中的ROI偏移替代实际Frame坐标。
- 当前真人无闪烁/卡顿确认、Debug显示复核及实际stop/resume尚未完成正式用户验收；退出native释放/CDP关闭/游戏Target保留已有Codex日志证据。
- 旧回归 `1155 passed / 111 skipped / 1 xfailed`，不等于在线性能通过；后续不得把当前 `plugin/majsoul` 宣称全部纳入strict mypy检查。

## 2. 优先解决的两类主瓶颈

### 2.1 每张牌都做36类逐个Native任务

`plugins/majsoul/recognition.py::classify` 当前对每张非白板牌遍历约36种模板并调用 `self.vision.match`；同一张横置/副露还可能尝试多个旋转方向，1s/8p特定拒识会再做36类回退。
`plugins/majsoul/native.py::ImageVision.match` 对每个候选反复 `resource.override_image` + `tasker.post_recognition("TemplateMatch", ...)` + `wait`。因此可见牌数随对局增长时存在大约 `tile_count × orientation_count × 36` 次原生任务；上次Maa模板时间随牌局增长的趋势与此机制吻合。

必须**减少Native调用次数**，而不是只是更快提交一个同样巨大的队列。建议先根据已有相同尺寸的 `symbol()` 结果，测试NumPy/OpenCV向量化候选排名／低成本筛选，再以少数候选交给Maa核验；也可以研究真实Maa v5.16.1的批量模板能力，但必须先查API与返回语义，不可想当然。可以采用同等可审计的快速图像分类路径，但不可无证据牺牲1s/8p、赤五、白板、横牌和负例的分类安全。候选召回不足时允许Unknown/有界回退并统计回退率，不能让密集牌河重新触发海量Job。

### 2.2 CDP截图本身几乎吃光2秒周期

`plugins/majsoul/live.py` 前后各测量一次 `measure_geometry`，`src/bca/core/browser/capture.py::_capture` 截图前后再各测量一次，单轮大约**4次**几何测量；每次又包含 `Page.getLayoutMetrics` + `Runtime.evaluate`。还有 `Page.captureScreenshot`、base64、PNG验证和解码。

先测量每个RPC/处理步骤真实耗时，并在**保留Target/session/generation/document/geometry/viewport来源安全**的前提下消除被证明冗余的外层测量，优先利用Capture已经验证的Frame/几何来源。不能简单去掉前后安全检查而宣称优化完成。`capture_region` 当前实际上全图CDP截图后本地裁剪，**不能把它算成真实CDP局部采集提速**。

若标准PNG截图仍无法满足预算，可提交对照并尝试安全的图像压缩/传输或采集策略，须核验识别精度、坐标、非侵入显示效果。CDP `clip`、Screencast、改变截图格式均须单独实测并解释来源语义，尤其**禁止设备模拟、修改游戏DPR或自动操控窗口**。必要时可引入有界Capture与识别流水线，最多一个在途CDP Capture，丢弃晚到旧帧，绝不无限排队。

## 3. 五个Fast域、状态与频率的硬性验收定义

Fast域唯一名单：
- `self.hand`（识别手牌与摸牌分离、顺序及Unknown）；
- `players.self.discards`；
- `players.right.discards`；
- `players.opposite.discards`；
- `players.left.discards`。

**五域各自≥0.5Hz**：一次新实际Frame可以服务五域，但每域都要对这一Frame的相应ROI真正进行视觉核验。允许稳定ROI先做像素/对象变化检查：已确认无变化，可复用分类值，记录 `checked_unchanged` 与原分类的来源、时间；若变化，则重分割/识别对应变更对象，更新 `reclassified`；若遮挡或无法确认，使用 `unknown` 并保留原因和来源。**不得把保留旧值、页面轮询、SSE事件、重复发布JSON当作新帧检查。**

每域记录：`capture_frame_id`、`captured_at`、`checked_at`、`classified_at`、`published_at`、`classification_source_frame_id`、`source_generation`、`check_mode`、`status`、`reason`、`changed`，以及上次分类年龄。完整Full/HUD/OCR等低频域有各自来源/时间，不能伪装为同一Frame；帧ID不等于跨帧稳定业务版本。换局、布局变化、场景切换、Target/Session/Generation变化时，缓存必须合理失效，不得沿用过期几何或业务信息。

**实机频率测量**：
1. 同一真实用户Edge雀魂牌局，至少一段**≥60秒稀疏牌河窗口**和一段**≥60秒中后局密集牌河窗口**。若实机无法取得足够时长必须标记 `not_verified`。
2. 两个窗口分别统计**每个域**的 `(N-1)/(t_last_complete-t_first_complete)` 完成频率，并额外报告全窗口 `N/window_seconds`，两种口径皆≥0.5Hz；区分完成检查率、重新分类率和画面显示刷新率，不能靠短期爆发遮蔽长期掉频。输出每域检查间隔平均、median、P95、max及连续60秒窗口吞吐。
3. 目标每域至少0.5Hz；如某域被阻塞、缺失或晚到检查，不能宣称该域Pass。P95间隔若明显超过2秒应列为抖动待改进，尤其要说明连续超过3秒的观察空窗。
4. 刚拍完的Frame检查/分类和UI可见时间分开记录；发生真实摸牌、出牌时统计其新视觉确认延迟与Unknown，不要求所有低频HUD跟随0.5Hz。正确率仅用用户/独立真值统计，不能把自检看作独立标注准确率。
5. 观察中游戏真实可见无闪烁/缩放/焦点跳动/明显卡顿，stop/resume/quit和原生/CDP/HTTP关闭安全；未得到用户口头确认之前，这些仍为待验收项。

## 4. 具体开发顺序

### P0：小成本探针，先把真实Job耗时按域拆开

基于现有20帧结果和六张离线PC图，增加：
- `measure_geometry` 每次调用数、`Page.getLayoutMetrics` 与 `Runtime.evaluate` 各耗时、`Page.captureScreenshot` RPC+传输耗时、PNG验证/裁切、Python PNG解码耗时；
- 每一域的tile检测数、成功分类/Unknown数、旋转重试数、1s/8p二次筛选数、Maa Job数与原生耗时、ROI变化复核耗时；单独列低频Full开销；
- 编码/标注时间、发布与Debug客户端接收/绘制时间（能测的部分）、任务等待、skipped/stale/drop、CPU及RSS的采样口径；
- 具体关联 `scan_seq` / `frame_id`；缺测字段用 `unmeasured`，不能填0。统计探针不能本身显著拖慢运行。先写一份事实驱动的根因诊断摘要，再依测量选择优化实现。

### P0：压缩模板Job与截图链路

先在同一张样本上测 `旧36类逐Maa` vs `候选预选+有限Maa核验或等效方案` 的类别、confidence/Unknown、CPU和Job数，验证全部六张真实PC图片中的1s、8p、赤五、白板、横置牌/副露及负例。如果预选结果不可靠，调整候选方法而不是盲目放宽0.68/0.055门槛；不保真时必须保守Unknown并记录变化。

平行完成CDP截图链路诊断，优先删有证据的重复几何查询，继续在核心Capture保留安全来源检查。若截屏仍逼近2秒则研究更高效且已证实不扰动游戏的方案；不要仅靠改变轮询间隔。

### P1：真正的五域Fast路径与低频Full分离

在 `Recognizer` 内复用既有tile分割、透视、分类和 `order_tiles`，以最小接口提供Fast五域的真实Frame检查/变化重分类，保留 `Recognizer.recognize(rgb,...)` 离线完整接口及语义结构。低频Full保持HUD、副露/宝牌、动作按钮信息，但其慢识别**不得阻塞快域**；如单Native worker会长期执行Full，先测可拆分的低频任务与空闲时间让步，确实有需要时再使用独立Worker，各自持有Maa Tasker/Resource，绝不可跨线程共享Native对象或多个asyncio Task假装并行。

未开Debug时不得为每个Fast帧调用 `render_outputs` 做标注PNG编码。打开Debug时网页展示各域实时帧、检测框/Unknown及来源/年龄：优先由客户端叠加对象quad，或将昂贵编码移到独立低优先级阶段，保持原Frame/标注/JSON一致；网页慢客户端和历史缓存不应反压采集/native线程。CLI主入口不变；`bca-majsoul-live --target ... --debug-web` 应继续能用。

可用对同ROI的轻量视觉指纹减少重复分类，但必须消费**新Frame**检查；不能仅按上次JSON或旧分类值计算频率。精度不能因跳过变更而失真。画面定位的0.828s成本可以考虑缓存上次有证明的区域几何并做轻量边界检查，场景/比例变动必须即时失效。

### P2：真实对局证据与迭代边界

实机应至少覆盖真实摸牌/出牌/他家出牌、前期少牌和后期多牌；同时观察UI截图与视觉框对应关系、场景变化、流畅性。如果出现单次未确认normal_table，不得擅自判为结算，应保存不含个人信息的最小证据与异常原因。源Frame/截图/Capture版本必须准确，不能用离线SHA冒充在线帧授权。

不为了“一阶段解决所有问题”额外实现1B结算、完整阶段3多速率系统或Stage4的任何点击。其他家立直、真实杠形态、动态宝牌扫光、剩余副露未读继续保留Unknown与证据，不要趁性能优化修改业务规则而造成无关退化。

## 5. 必要测试与交付证据

- 使用六张已提交的PC图做**逐对象**前后对照（手牌、四家牌河、横置/红五/白板/1s/8p、完整性/Unknown），列出新增错误、修复、拒识；比较Native Job数、Fast域耗时以及密集场景扩展斜率。用户真值、自查、合成测试必须分别标注。
- 合成或独立测试：新Frame无变化、单个牌河新增、手牌变化、多ROI变化、遮挡、场景换局、几何不一致、Target失效、旧任务晚到、慢Full阻塞、Debug延迟、stop紧接resume、quit、取消/原生关闭失败。验证真实Frame身份和旧结果丢弃；无无界队列。
- 真实浏览器至少两段≥60秒窗口；每域新帧完成频率≥0.5Hz、窗口N、median/P95/max、变更分类延迟，分项耗时/Job数、CPU/RSS、UI和CLI来源、用户肉眼无闪烁确认。样本不满足条件要明确 `not_verified` / `failed`，不许用合成帧声称实机性能通过。
- 保留现有BCA-lite Quiz/fixture安全、`bca-majsoul` 离线、`bca-majsoul-live` 在线命令；定向与全量pytest、Ruff、现有mypy、构建、全新wheel安装、两套CLI入口实际运行。声明mypy范围；native资源 released=true、CDP pending=0、Debug listener关闭、原雀魂Target仍存在。
- 默认不把用户浏览器原始截图/头像昵称/账号及私密内容提交到仓库。报告中保留脱敏、最少量的真实证据；清理多余日志/重复图片/临时资源及环境；用户未跟踪的 `plugins/majsoul/res/example/example.zip` 不删除、不提交。

## 6. 提交、正式Handoff及阶段裁决

在 `docs/lite/LITE-05_MAJSOUL_FAST_OBSERVER_PERFORMANCE_HANDOFF.md` 输出完整Codex交接，至少包括：
- 最新SHA、关键接口和所有权、前后性能表、每域Hz及统计口径、早/晚期窗口与牌河对象数/原生Job数变化；
- Capture/Geometry耗时拆分、Native候选策略、每域缓存与失效/来源模型、Full是否会阻塞Fast、Debug是否有独立渲染成本；
- 实际用户可见测试结果与未验证项目、精度差异/回归、Maa/CDP/HTTP关闭；
- 真实Windows启动命令、必要环境、测试输出、未解决风险与下一步方案。精简证据放在 `docs/evidence/LITE-05/fast-observer/`。

**仅当真实PC Edge雀魂中，稀疏和密集窗口的五域各自≥0.5Hz、状态来源可审计、视觉质量无重大退化、没有游戏显示副作用、真实stop/resume/quit和资源释放通过用户验收**，才可由用户与架构主会话共同裁定本轮专项 `fast_observer_performance_user_accepted`；它不自动令完整1A/Stage3 Accepted。

如真实硬件/截图接口无法达到目标，Codex应带着分项实证、已试过的方案、性能硬下界与安全风险提交报告，**不允许擅自降低0.5Hz目标**。完成所有必要工作后推送 `lite`，报告完整提交SHA；用户或架构主会话下一轮据事实决定继续优化或其他阶段安排。