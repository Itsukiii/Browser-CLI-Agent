# BCA-lite / LITE-05 架构主会话正式交接书

> **日期：** 2026-12-11（Asia/Singapore）  
> **仓库：** https://github.com/Itsukiii/Browser-CLI-Agent  
> **唯一开发分支：** `lite`，不得合并/改动 `main`  
> **本报告审查的源码 HEAD：** `7dc82fd2e5fc3b440ead76c6e696c8854ff71c58`（2026-12-11）  
> **定位：** 新架构主会话正式接手依据；包含已核实事实、未通过的验收、性能根因与下一轮工程目标。**不是**阶段 Accepted 声明、也不是已实施的性能优化报告。新会话首先重新 fetch 远端 HEAD，以最新远端为准。

## 0. 当前最重要的用户决策

**2026-12-11 晚最新要求：现有完整扫描约 0.086 Hz 完全不可接受。必须让「自家手牌 + 四家牌河」五个信息域在真实浏览器中的获取/核验频率各自至少达到 0.5 Hz，即平均每 2 秒获得一次基于新 Frame 的可信检查结果。** 不能用 Debug 网页刷新频率、复制上次缓存、反复显示旧 JSON 来冒充工作频率。

最终产品依然使用 CLI；Debug Web 是默认关闭的本地只读回显和性能诊断界面。用户愿意在 1–2 次真实雀魂人机对局中检查视觉质量、动态性能和非侵入性。下一步优先解决这个实时需求，不再把全部资源花在离线少数 Unknown 上。

用户此前还明确表示：后续正式任务书可以由架构主会话**直接提交推送 `lite`**，交付 GitHub 路径、准确 SHA 与简短 Codex 提示词；Codex 负责实际实现和实机测试。

## 1. 产品、角色与必须保留的安全契约

- **产品定位：** BCA-lite 是 MaaFramework v5.16.1 + OpenCV 驱动、面向用户已经打开的 Chromium/Edge Target 的视觉观察与人工授权执行 CLI。Core 管浏览器/Frame/来源、原生和调度；业务插件管区域、牌面识别及麻将规则；Debug Web 仅展示同源状态。
- **角色：** Codex 在用户本地仓库开发、执行测试、记录原始证据、提交推送；架构主会话负责设计、跨层方案与源码复核、正式阶段裁决和下一轮 MD 任务书；用户提供真实对局并亲自验收效果。
- **输入安全：** 精确 Target ID，Target/session/generation/document/geometry/viewport/Frame 来源。未来 Executor 仍须 ObservationRef 一次性授权、2s 动作来源、执行前后核验和未知执行不重试。**当前雀魂在线模式只读，不能出现点击、DOM/游戏内部状态作为识别依据或伪造输入授权。**
- **不扰动用户页面：** 不修改网页、缩放、DPR、可见窗口尺寸或焦点，不导航、置前或关闭游戏 Target。Quiz 旧周期截图闪烁在 `lite@5be02b0` 修复且用户复验关闭，**不能直接外推 WebGL 雀魂无闪烁**；必须真人再次确认。
- **原生资源安全：** Maa Tasker/Resource 和识别器属于单一线程。stop/cancel 后排空在途任务，随后安全释放，再关闭 CDP/Debug；若释放不确定则隔离并终止进程，不靠析构器盲目重试。共享原生对象、同一 Target 的需要协同的真实测试不得并行乱跑。
- **阶段原则：** `implemented`、`locally_verified`、`user_accepted`、正式 `Accepted` 是不同的状态。只有源码和可复核真证据、用户可见验收及架构裁决共同满足条件时，才能通过阶段。
- **仓库收尾：** 清理冗余临时/解包/实验素材与过期日志；保留必要脱敏样本、结果和来源索引。不得擅删尚未跟踪的用户 `plugins/majsoul/res/example/example.zip`。

## 2. 历史里程碑、分支和真实状态

| 里程碑 | 已知事实 | 当前裁决 |
|---|---|---|
| LITE-01～03 | 原有接受的基础组件、生命周期和 CLI 能力，详见历史交接 | Accepted（历史） |
| LITE-04 Quiz | Quiz Demo 已 Accepted；闪烁已修复/用户复验；普通已有 Quiz Target 绑定有独立未验证边界 | 保留既有验收边界 |
| LITE-05.1 Android 准备版 `5249590` | `bca-majsoul` 离线三件输出；正式资源迁入 `plugins/majsoul/res/`，删除旧 `mjs-res-1/`；1095 passed/111 skipped/1 xfailed | Android 仅准备，不是 PC 通过 |
| LITE-05.1 PC 开发版 `3e79c2b` | 17 张 PC 样本检查、六张真图实跑；81 手牌检出、78 自查一致、3 拒识；1098 passed | 原型 locally_verified，非独立准确率 |
| LITE-05.1 语义版 `b3cb46f` | `melds.py` 就地推断吃碰杠候选与来源；05/08 右家西风碰 `pon/self`；1s/8p 局部重试，六图 81 张手牌读出 80，自查；1130 passed | 用户初步肯定视觉效果，**1A 未正式 Accepted** |
| 在线 Preview **`7dc82fd2e5fc3b440ead76c6e696c8854ff71c58`** | `bca-majsoul-live` 绑定真实游戏 CDP，20 次扫描，Debug 页面、资源关闭证据；1155 passed/111 skipped/1 xfailed | 部分 locally_verified；**工作频率严重不足**，非侵入性/Debug 真人验收未完成 |
| LITE-05 1B/阶段2/正式阶段3/阶段4 | 结算 schema、批量独立真值、完整多速率 Observer、Executor 尚未正式完成 | 不宣布 Accepted，不提前实现点击 |

**当前三种入口（见 `pyproject.toml`）：** `bca-lite`（fixture/quiz）、`bca-majsoul`（离线图片）、`bca-majsoul-live`（只读在线实验）。在线入口暂未合流通用 `BusinessPlugin.plan()/observe()`：后者目前偏静态视觉请求，不适合直接承载逐牌几何分割与动态模板序列；不要为形式统一而破坏 Quiz/Core 安全。

## 3. 本轮已确认的在线实现

1. **`plugins/majsoul/live.py`：** 显式绑定现存 Edge Target、`BrowserCaptureProvider.capture()`、单持久 `ThreadPoolExecutor(max_workers=1)` 识别、stop/resume/quit，CDP/HTTP 有序关闭；无 InputProvider、点击或窗口模拟。每次捕获后等待全图识别完成才进入下一轮，无快/慢分域调度，也无截图队列。
2. **`plugins/majsoul/live_worker.py`：** NativeVision 资源只在同一持久线程初始化/使用/销毁；每帧 PNG 解码为 RGB，调用完整 `Recognizer.recognize()`，**不论是否启用 Debug 都重新生成并编码 annotated.png**，耗时计入主扫描。
3. **`plugins/majsoul/debug_web.py`：** 默认不开启；仅 `127.0.0.1` HTTP、只读资源、本地页面轮询，原图、标注、状态以 `scan_seq` 同帧发布，10 帧/32MiB 内存限制；慢 HTTP 客户端不长期占发布锁。网页读取同一 recognizer 结果，不私自再截图。
4. **来源：** snapshot 包含 Frame ID、Target/session/generation、viewport/geometry、捕获/识别/发布时间；业务 `scene_revision` 只是 Frame 来源，不是跨帧稳定的牌局业务版本，不构成点击授权。
5. **PC CDP 几何：** 实际 2582×1349，DPR 1.5、zoom 1，游戏区域源像素 `x=93..2490, y=0..1349`。首次旧定位失败，此版修复仅接受可靠的强边界与 16:9 像素容差；不会更改用户网页。
6. **上一轮真人现场：** 用户在正常打牌期间提供 20 次采集，最后已确认停止截图；原生 `released=true`, `stop_status=succeeded`, tasker/resource 销毁，CDP pending=0，Debug 8765 关闭，原 Target 保留。用户**尚未**明确验收无闪烁/卡顿、Debug 肉眼显示、真实 stop/resume 的全部行为。

### 现有业务识别边界

- PC 默认桌面、无辅助牌标记；37 类（含 0m/0p/0s）模板、Maa OCR/TemplateMatch，四家河、手牌顺序、局/本场/庄家、宝牌指示、点数、立直/副露及简体按钮等按 `majsoul-state-1A-v1` 以 status、confidence、source、quad 输出。
- `melds.py` 已做座位投影、相邻几何分组、吃碰杠的规则推断；05/08 右家碰来源 `self`（用户确认横牌显示方向）。暗杠、明杠、加杠在纯逻辑测试中有支持，但当前视觉检测器不产生真实 `face_down/stacked_on` 证据，不能宣称实图杠识别通过。
- 1s/8p 限定条件回退用 sigma=1 的高斯抗锯齿；维持全局相似度 0.68、差分 0.055，未任意降低错误准入。高亮赤 0p、复杂副露若无证据保持 unknown；其他三家立直样本不足，宝牌扫光缺多帧对照。单图不得编造被鸣走的历史牌河。

## 4. 20 次实际扫描：权威性能证据

原始资料：
- `docs/evidence/LITE-05/live-preview/summary.json`
- `docs/evidence/LITE-05/live-preview/real-scans.log`
- `docs/evidence/LITE-05/live-preview/resource-sample.json`
- `docs/lite/LITE-05_MAJSOUL_LIVE_OBSERVER_PREVALIDATION_HANDOFF.md`

**20 次已完成**，其中 16 次 `scene=normal_table`、4 次 `scene=null`。后者是正常牌桌无法确认，**不是**四次程序崩溃；没有对应保留的脱敏逐帧图，不能妄断为结算/动画/切页。

| 指标 | 真实结果 |
|---|---:|
| 完成扫描吞吐 | **0.0856686 Hz**（约每 11.67 秒一次） |
| 平均 / 中位 / P95 端到端 | **11.662 / 9.862 / 21.306 秒** |
| 最慢第16次 | **28.455 秒**，其中模板 18.039 秒 |
| CDP 截图链路均值 | **1.895 秒** |
| PNG RGB 解码均值 | **0.207 秒** |
| **整个 Recognizer 均值** | **8.713 秒**（包含下面三项） |
| ├ Maa 模板匹配均值 | **5.691 秒，占总耗时约 48.8%** |
| ├ 画面定位均值 | **0.828 秒** |
| ├ Maa OCR 均值 | **0.714 秒** |
| └ 其他识别开销估算 | **1.481 秒**（尚未精确细分） |
| 标注生成/PNG 编码均值 | **0.791 秒** |
| `publish_ms` / 网页绘制 | **null / 未测量** |
| CPU/RSS | 仅单次样本约 **323% 单核 CPU、259MiB RSS**；不是全程均值 |

**口径：** `locate`/`maa_template`/`maa_ocr` 均包含在 `recognition` 内，不能重复加到端到端；`capture_ms` 包含外层前置几何测量和 `capture.capture`；完成 Hz 是从启动起的**累计完成吞吐**，不能拿 Web 1 秒轮询作为有效 1Hz。

### 对局后半程明显变慢

| 扫描窗口 | 平均端到端 | 平均 Maa 模板 |
|---|---:|---:|
| 第1–5次 | **7.67s** | **2.89s** |
| 第12–16次 | **19.65s** | **11.69s** |

模板耗时从第1次 2.740s 增至第16次 18.039s；同期截图耗时没有同等幅度增长。这与牌河逐渐积累、每帧重新读取全河以及方向多候选的源码机制高度一致。**但当前日志缺少每帧各域牌数、Job 数与重试次数，故“牌河增长是主因”仍属强推断，下一轮须以域级计数证实，而非仅凭曲线认定唯一原因。**

## 5. 源码级根因与优化优先级

### P0：每张牌串行匹配全部类别（已有源码实证）

- `plugins/majsoul/recognition.py::classify()` 对每个非白板牌面逐一调用约 36 种牌面模板；早期 NumPy/MSE 排序**只是排序**，并没有减少实际 Maa 模板调用次数。
- `plugins/majsoul/native.py::ImageVision.match()` 每次进行 `resource.override_image("offline.png", ...)`、单项 `tasker.post_recognition(...).wait()`、normalize；持续在 Python↔native 边界提交数千个小任务。
- 副露和横置牌可能多角度重跑，符合条件的 1s/8p 会追加约 36 个 Maa 回退候选；大牌河导致工作量近似 `对象数 × 角度数 × 36`。单一持久 worker 保证生命周期安全，但不会自动加速这类计算。
- **优先实验：** 依据真实图离线验证向量化/OpenCV 批量初筛、候选 shortlist + 少量 Maa 确认，或 Maa v5.16.1 经实际核实支持的批量多模板机制。不得假定批量 API 的类别/分数语义；要保存与原算法的逐牌差异、误判/拒识，维护赤五、白板、横牌、1s/8p 和强高亮安全边界。绝不靠全局降阈值“优化”。

### P0：截图开销已接近完整的 2 秒预算（已有源码实证）

- `live.py` 在 `capture.capture()` 前和识别后各显式调用一次 `measure_geometry(session)`；`src/bca/core/browser/capture.py::_capture` 内又在拍照前后各测一次：**每帧共四次几何测量**。每次 `measure_geometry()` 要做 `Page.getLayoutMetrics` 与 `Runtime.evaluate` 两次 CDP RPC。
- 当前 1.895s 的截图链路包括第一轮外部测量、`Page.captureScreenshot`、完整 PNG/base64 校验解码、本地裁切及 Capture 内两轮测量；最后一轮额外测量也在端到端中。尚不清楚多少时间真正花在 CDP 截图 RPC、图片传输和重复几何上，必须分阶段计时。
- **现有 `capture_region` 并不会减少 CDP 工作量**：它仍调用整屏截图后在 Python 本地裁切。不能仅换成这个 API 就声称快域可达到 0.5Hz。
- 不能直接删除安全来源校验；应在保持 Frame/document/geometry 一致性和页面非侵入性的前提下，优化重复 RPC / 大图编码传输，必要时比较其他安全截图手段。CDP `clip`/JPEG/Screencast 的准确性、WebGL 显示影响、原图坐标/来源都需先实证，不能直接上线。

### P1：每帧无条件定位、整图识别、标注编码

- `geometry.locate()` 每帧在 2582×1349 上生成整图 float32 边缘统计、几何定位/缩放，平均 0.828s。可在同一可证的几何/场景条件下复用标定并轻量复核，遇到变化立即失效重建。
- `LiveWorker.scan()` 在 Debug **关闭**时仍跑 `render_outputs` 和完整 PNG 编码，平均 0.791s；优先移出关键路径。Debug 可以客户端叠框或异步渲染，但截图+结构化 state+注释的帧归属必须严格一致。
- 现在全部 HUD、宝牌、副露、手牌、四河、按钮每轮都重跑；即使牌河未变化也完整逐牌分类，无 ROI 变化检查、缓存合法性/时效、快慢任务隔离。

### P1：调度与状态来源限制

- `live.py` 单轮严格 `capture → scan → render → publish → 下轮 capture`，根本没有实际 0.5Hz 高频路径。简单调小 `interval`、多开 asyncio Task 但共用一个同步 Tasker、放任长全图任务阻塞快任务均无效。
- 源当前 `scene_revision=frame_id` **不是业务版本**。可以保留来自旧帧的 last-known 宝牌并标记旧时间，但只有在可证明同一局/同一本场/同一宝牌槽位等条件下才能融合；出现换局、翻宝牌或结算需重新失效。输入授权完全不使用这些缓存。
- GUI 真正显示的延迟现在没量化；`published_at` ≠ `painted_at`；需在下一轮端到端测量中单列 UI 传输/呈现。

## 6. 下一阶段工程目标与正式验收定义

**正式目标：** 在用户已有的默认 PC 雀魂游戏上，**自家手牌与四个座位牌河，各自至少 0.5Hz 的新 Frame 视觉检查/可信更新频率**。不要求四家点数、宝牌、整个副露、OCR 和全图都同步 0.5Hz，但**不能让低频全图任务阻塞这五个快域**。

**测量口径：**
1. 五个域分别输出 `region, capture_frame_id, captured_at, checked_at, classified_at, published_at, status, value`，并记录 ROI 是否与新帧中的画面一致。未变化也必须**真实读取新截图并校验**才能算一次 checked；只重复发布旧 JSON 不算。
2. 缓存必须分清“本次检查新帧视觉无变化”和“分类仍沿用旧 Frame”，不得虚构新的分类 timestamp；ROI 变化时必须重新识别，遮挡时 Unknown 或明确来源的 last-known，不覆盖新业务状态。
3. 量测每个域**实际新帧检查 Hz**、状态重新分类 Hz、更新间隔 P50/P95/最大值、变化帧到发布的延迟、漏帧/丢帧数、误识/Unknown 与帧来源；只给一个合并 throughput 不足以验收。
4. 至少覆盖**游戏开局稀疏牌河与中后期密集牌河**的真实测试窗口。必须有持续时间和样本数可复核的数据，**目标为每域稳定 ≥0.5Hz**，不接受开局短暂 burst 或网页刷新率替代。
5. 同时让用户核对 CDP 截图无可见闪烁/缩放/焦点改变/游戏明显卡顿，Debug 与 CLI 来源一致，真实 stop/resume/quit 有序，资源释放并保留游戏 Target。
6. 若目前硬件/截图管线事实上无法维持这一频率，出具已量化的阻塞证据和架构备选方案，不伪称性能通过、不擅自下调目标。

**建议的 Codex 实施顺序（未开展，不能当成果）：**

- **A. 精确探针：** 按 Frame、域和 Obj 记录牌体数量、分类次数、方向数、native Job 总数、回退次数、native/预处理分项；分别计 `Page.getLayoutMetrics`、`Runtime.evaluate`、`Page.captureScreenshot`、图片解码/PNG 校验、定位、ROI/类别、标注、发布和 UI 显示。建立原 20 次测量的复现基线。
- **B. 快域识别：** 在原 `Recognizer` 基础上分出可单独处理手牌+四河的 fast path；复用已核准游戏几何，不再强制全图 OCR/副露/按钮；严格保留各牌来源与 Unknown/朝向。不能复制一套相互矛盾的牌种语义。
- **C. 算法复杂度：** 实测新旧模板分类器速度、误报/拒识；让昂贵的 36×每牌 Native 调用显著下降。优先保证密集牌河仍高频，避免只优化空牌桌。
- **D. 截图路径：** 找出 1.9s 中的各项，移除可证明重复且不损害来源安全的工作，必要时在受控网页上实验更快且不扰动游戏的采集方式；不能将本地裁切当作 CDP 局部截屏优化。
- **E. 关键路径：** Debug 关闭时绝不生成标注 PNG；Debug 开启时也不阻塞 fast publish。允许最多一个在途 CDP 捕获和有界最新帧，禁止积压；检测 Frame/Target/几何新鲜度；低频 full task 不得占据快域原生 worker 数秒。确实需要独立 worker 时必须各自拥有 Resource/Tasker，不共享原生对象。
- **F. 真人性能与安全：** 对比改造前后 0.086Hz 基线与五域新 Hz/延迟/CPU/RSS/Unknown；实机演示网页实时回显、stop/resume/quit、页面保留和 native/CDP/HTTP 关闭。重跑离线六图、Quiz/Core 安全回归、Ruff、现有 mypy、构建和干净 wheel 安装。

### 验收中的常见误区（禁止）

- 改 Debug 页面 `setInterval(500)` 或让 CLI 每秒重复打印旧结果 ≠ 真实视觉扫描。
- 新截图未获取、只复用旧 `state.json`，哪怕 `observed_at` 改新时间也不算 0.5Hz。
- “全部牌河同时扫描但随场次越后越慢”不算持续达标；必须测试密集牌河。
- `capture_region` 仍走完整 `Page.captureScreenshot`，未经性能实测不可作为优化成果。
- 降低分类阈值、丢弃 Unknown 或做无证据的错位跨帧融合，不能换取数字达标。
- 多个 asyncio 任务共用一个 Tasker 不等于 native 并行，不得破坏线程所有权。
- 不开展任何点击或后续 Executor；不要因为预验证在线可用就自动宣告 Stage 3 Accepted。

## 7. 新会话必读路径

### 架构规范与阶段界线

- `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/md/BCA_PROJECT_CONTEXT.md` 第0节。
- `docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`。
- `docs/lite/LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md`。

### 按时间顺序的正式实现报告

- `docs/lite/LITE-05.1_MAJSOUL_OFFLINE_HANDOFF.md`
- `docs/lite/LITE-05.1_MAJSOUL_PC_RECOGNITION_HANDOFF.md`
- `docs/lite/LITE-05.1_MAJSOUL_SEMANTIC_COMPLETION_HANDOFF.md`
- `docs/lite/LITE-05_MAJSOUL_LIVE_OBSERVER_PREVALIDATION_HANDOFF.md`
- `docs/lite/LITE-05_MAJSOUL_LIVE_OBSERVER_DEBUG_PREVALIDATION_TASK_2026-12-11.md`

### 本轮诊断用的证据、源码

- `docs/evidence/LITE-05/live-preview/{summary.json,real-scans.log,resource-sample.json,first-failure.log,final-pytest.log}`。
- `plugins/majsoul/{live.py,live_worker.py,recognition.py,native.py,geometry.py,melds.py,debug_web.py,cli.py}`。
- `src/bca/core/browser/{capture.py,geometry.py,session.py}`。
- `src/bca/lite/{cli.py,cli_config.py,cli_session.py,observation.py,vision.py,_native_vision.py,bridge.py,plugin.py}`。
- `tests/majsoul/`、`pyproject.toml`。

**额外审计提醒：** `AGENTS.md` 的 Current Mahjong Soul milestone 仍指向较旧的 PC 续开发任务。新会话以本报告与远端最新证据为事实入口；下一轮正式任务书推送后需同步更新其“当前执行任务”指向，避免 Codex 误读阶段。

## 8. 当前 Windows 运行方式和现场条件

用户的 Edge 需以独立 CDP Profile 开启监听端口 `9341`，从已打开的页面取得**精确 Target ID**。需本地显式安装并校验中文 OCR 模型；不下载、不上传私人截图。最新已实施命令如下（具体可用路径以本机 `--help` 为准）：

```powershell
bca-majsoul-live --list-targets --endpoint http://127.0.0.1:9341
bca-majsoul-live --target EXACT_TARGET_ID `
  --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn `
  --manifest docs/lite/models/ppocr-v3-zh.json `
  --debug-web --debug-port 8765
# CLI 中 stop / resume / quit
# Debug 仅程序运行期间可访问 http://127.0.0.1:8765
```

当前用户已经停止截图、原生资源已释放、CDP 与 Debug 已关闭，页面保留；**不要暗示后台扫描仍在继续或 Debug 端口仍可访问。**

在线预验证测试数字是 **Codex 提交的证据**：定向 65 passed，全量 1155 passed / 111 skipped / 1 xfailed，Ruff、原有 mypy 范围（113 files）、构建、干净 wheel 入口和离线回归通过。尚未通过用户手工完整验证。`plugins/majsoul` 当前不在 `pyproject.toml` 的 strict mypy 文件范围内，不得误称插件已经全部 strict 类型检查通过。

## 9. 未完成事项与正式接手顺序

**立刻处理：** 完整剖析 native 模板调用和 CDP 截图成本，设计并下发新的 **0.5Hz 五域高速观察专项任务书**；要求在同一真实 Edge 牌局中测定自家手牌+四家牌河的更新频率和非侵入性。不得仅要求「把 interval 设成 2 秒」。

**随后处理：** 用户实机验收 Debug 回显、真实 stop/resume、断连与资源释放；补全四家立直、宝牌扫光跨帧补扫、真实杠形态与部分副露；再就 1A、正式 Stage 3 的验收做裁决。1B 结算字段与阶段 4 点击功能继续锁定。

**新会话开场建议：** 用户在新会话上传本文件后，先要求新架构主会话读取全篇、核对最新 HEAD 和正式交接，确认五域至少 0.5Hz 的性能目标、采集/识别瓶颈及先后实施策略；再在此基础上生成可交给 Codex 的正式专项任务书，并直接推送 `lite`。

---

**最后裁决：** `lite@7dc82fd` 的只读在线闭环是有价值的可运行原型，但**当前视觉链路性能显著不合格**，不能基于 20 次扫描、网页轮询或资源释放证据宣布在线目标通过。下一阶段最优先的交付，是在不牺牲业务正确性、Frame 来源、页面非侵入性和安全关闭的条件下，让自家手牌及四家牌河各自稳定达到 **≥0.5Hz**。