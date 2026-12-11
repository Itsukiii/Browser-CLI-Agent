# LITE-05 · 雀魂真实浏览器 Observer 预验证与实时 Debug Web 回显任务书

> 日期：2026-12-11（Asia/Singapore）  
> 工作分支：`lite`  
> 已复核基线 HEAD：`b3cb46fb5c5c10345802f96f848f92396f22e66c`；开工必须重新 `git fetch origin`，以实际最新远端为准。  
> 任务性质：**LITE-05 阶段 3 的只读在线技术预验证**，并非宣布已通过 LITE-05.1 / 1A，也不正式验收阶段 3。  
> 目标：让用户在 **1～2 次真实雀魂人机对局测试**中，看到随每次视觉扫描变化的网页回显，直接复核识别质量、截图非侵入性、延迟、吞吐和资源使用。最终产品交互仍以 CLI 为中心；Debug 网页默认关闭，可后续删除或留作可选工具。

## 一、开工前必读与事实边界

1. 根目录 `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`；`docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`、`docs/lite/LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md`。
2. `docs/lite/LITE-05.1_MAJSOUL_SEMANTIC_COMPLETION_HANDOFF.md`、`docs/evidence/LITE-05/05.1-semantic/README.md`、`docs/evidence/LITE-05/05.1-semantic/accepted-rule/` 和 `performance.json`；既有 1A 核心接口及 `majsoul-state-1A-v1` 契约。
3. `plugins/majsoul/{cli,native,recognition,geometry,melds}.py`、`plugins/majsoul/res/layout-pc.json`；`src/bca/core/browser/{session,capture,geometry}.py`；`src/bca/lite/{cli,cli_config,cli_session,observation,vision,_native_vision,bridge,plugin}.py`。核对当前运行路径与资源所有权，不凭交接文件推断未读取的代码。
4. 现有 `bca-lite` 的正式 CLI 插件选择只包含 `fixture` / `quiz`，`bca-majsoul` 目前是单图离线程序。**尚无已验收的在线雀魂装配，不得将离线循环进程当作实时 Observer。**
5. 最新离线性能证据：图 08 三组交错独立进程的整图耗时中位数（含初始化/关闭）约 `4.674s → 4.422s`；还有一例约 `6.55s`。不是在线频率、CPU 或捕获延迟的测量；不能据此承诺 3Hz。
6. 现有 PC 开发图有浏览器外框（例如游戏矩形 `(148,170,2352,1323)`），而 CDP `Page.captureScreenshot` 获取页面可见内容，不带浏览器标签栏/地址栏。**先检查并校准游戏区域自动定位、原图坐标、缩放/DPR 与 ROI**；不允许直接套用窗口截图坐标或通过修改网页缩放解决。
7. 当前 PC 检出与语义不足：部分副露牌码、真实杠形态、其他三家立直棒、动态宝牌扫光、高亮赤五仍有 Unknown；本任务允许真实场景揭示问题，禁止通过降低安全标准伪造成功。

## 二、交付的最小纵向闭环（第一优先级）

让用户自己打开并维持 Edge/Chromium 中正常运行的雀魂人机牌局，再从另一个 CLI 进程：

`精确选择现存 Target → 非侵入式 CDP 截图 → 交给已存在的同一 Recognizer → 生成对象框与结构化状态 → 同步发布到 CLI 与本地只读 Debug Web → 继续下一帧 → 有序关闭，游戏页面保留`。

**一次识别完成定义为一个 snapshot**。每个 snapshot 必须绑定同一个实际采集 Frame 的原图、标注图、完整结构化状态和时序统计。禁止用“最新截图 + 上一帧识别结果”拼接成貌似同一帧的展示。可以在界面单独显示带旧来源和时间的 last-known 字段，但第一轮优先不做跨帧融合。

优先实现并验证这条闭环，再开展分域性能实验；不要在第一轮一并重构完整多速率调度器、缓存版本协议或 Executor。

## 三、在线 CLI 与生命周期

### 3.1 用户入口

首选把 `majsoul` 作为 **真实页面的只读在线模式**接入正式 `bca-lite` CLI，提供明确 `--target`、`--model`、`--manifest` 和可选 `--debug-web`/`--debug-port`（参数名可经现有风格小范围调整）。保留既有 `bca-majsoul --image ...` 离线命令。示例目标用法（以最终 `--help` 和文档为准）：

```powershell
bca-lite --list-targets --endpoint http://127.0.0.1:9341
bca-lite --plugin majsoul --target <EXACT_TARGET_ID> `
  --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn `
  --manifest docs/lite/models/ppocr-v3-zh.json `
  --debug-web --debug-port 8765
```

由于现有 `BusinessPlugin.plan()/observe()` 是静态请求接口，不能自然表示雀魂的分割/透视/逐牌匹配长流水线：**先调查最小、安全的接入方式**。若直接适配正式 CLI 会导致大规模 Core/Quiz 重构，可先使用明确标记实验性质、可从 CLI 启动的 `bca-majsoul-live` 或 `bca-majsoul observe`，但仍复用既有 `BrowserSession` / `BrowserCaptureProvider` / native 资源与清理机制，记录未来合流正式 CLI 的差异；不得复制/弱化 CDP 安全实现。不要新增第二套控制浏览器页面的程序。

### 3.2 安全与资源

- 仅允许回环 CDP endpoint、精确 Target ID；不按标题或 URL 模糊自动绑定。用户页面独立运行；程序**不能创建、重载、导航、置前、变更 CSS/DPR/viewport、切焦点或关闭原目标**。
- 使用现有已验证的 `Page.captureScreenshot(format=png, fromSurface=True, captureBeyondViewport=False)` 原生 DPR 路径；不得主动使用 `Emulation.setDeviceMetricsOverride`，也不要以隐藏窗口、降低频率掩盖闪烁。测试时明确观察周期截图造成的可见影响。
- 此入口彻底只读：无 `InputProvider` 操作调用，无模拟键鼠、DOM/内部游戏状态读取作为业务证据；Debug Web 不提供向游戏执行点击的 API。
- 实际 Frame 的 Target/session/generation、可用的 document/viewport/geometry、帧 ID、采集完成时间与识别时间必须在 snapshot 元数据或等价日志中可追溯；离线文件 SHA 不得当作浏览器动作授权或稳定牌局版本。
- 识别复用 `Recognizer.recognize(rgb, source_id, observed_at=...)`，不复制牌面判断或在 Web 层重新猜测语义；为在线提供 Frame 来源适配及必要状态包装。在线场景的 `scene_revision` 暂不得误宣称为跨帧同一业务版本；不做无证据的旧值融合。
- 原生 Maa `ImageVision` / `NativeVision` 是单线程所有者；可采用单一持久 worker 持有 Resource/Tasker/Recognizer，按次提交帧，不得从 asyncio 事件循环线程跨线程调用 native。持久复用资源，避免每帧重新初始化/关闭。严格处理 stop/resume、用户退出、Target 消失、CDP 断连、超时及 native 关闭失败：先停止采集与队列、排空在途 native，再释放资源/连接；失败时遵守现有隔离与保留机制，不让析构器无序重试。
- 避免采集无界排队：识别慢于请求频率时跳过/合并新采集请求（记录 skipped），不要无限缓存截图；过期/错绑 Frame 不发布为当前帧。第一轮允许顺序串行完整扫描并真实显示其频率。

## 四、Debug Web：默认关闭、本地只读、与 CLI 同源

本轮必须可用、可亲自观看，不是空页面或只有 API 的框架；浏览器网页应在第二个窗口/显示器打开，**不能把脚本注入雀魂页面**。

建议使用 Python 标准库或项目已有的轻量 HTTP 方案提供 `127.0.0.1` 上的 Web 服务；前端普通 HTML/CSS/JS 即可，不必引入 React/Vite/npm/打包体系。SSE 推送已完成 snapshot 的事件（或选择技术上更简洁的等价只读本地方案），初始加载与断线重连可获取最新 snapshot。显示线程和网络慢客户端绝不能阻塞采集/native worker。

**用户必须能够看到：**

1. 最新一次扫描的原图或适当压缩版 + 与**该帧**一致的牌面/按钮/HUD/副露框（有效、拒识/Unknown、横置和分组可辨）。标注结果是程序算法输出，不是人工修图。
2. 当前场类、局/本场/庄家、宝牌指示、四家分数与立直、自己手牌与摸牌分离、四家牌河及副露类型/来源、行动倒计时与可见按钮。不可见和 Unknown 明确呈现，不用旧值偷偷冒充当前值。
3. `scan_seq`、Frame/source 身份、`captured_at` / `recognized_at` / `published_at`、对应的耗时与状态（running/stopped/disconnected/error）；用户能区分“新帧捕获时间”和“网页更新时间”。
4. 逐次扫描的 `capture_ms`、`decode_ms`、`locate_ms`、`maa_template_ms`、`maa_ocr_ms`、`recognition_ms`、`serialize_or_overlay_ms`、`publish_ms`、`end_to_end_ms`，区分完整扫描实际完成 Hz 与网页显示更新 Hz；字段缺省时明确标为未测量。附累计成功、失败、跳帧/丢弃、过期和最新错误。
5. 至少保留一个**有界历史列表**（建议最近 10～30 次已完成的扫描，默认内存中），可点选回看对应原图、检测叠加和状态；内存上限/图片尺寸要有约束。慢客户端可以跳过中间的界面更新，但不能将丢帧计为实际扫描完成；历史可显示被覆盖数量。
6. 一个清晰的 `Debug only / Read-only` 标识；无游戏操作按钮，无网页控制 Target 的行为。可选择只通过 CLI 停止/继续或退出。

**隐私与安全：** 默认 `--debug-web` 关闭；仅绑定 `127.0.0.1`，不得绑定 `0.0.0.0`、外网或自动部署；禁止跨站访问和无关 HTTP 指令，调试图片默认只驻留受限内存、不自动公开、不上传第三方、不持久化全程视频。必要截图/日志导出应由用户主动启用并在提交前去除头像/昵称/浏览器私密区域。页面退出或服务停止要释放缓存、连接和 listener。

网页既不需要每秒强制刷新，也不要为它单独执行截图/OCR。**识别器和 CLI 是唯一真值来源，Web 只是订阅最新 snapshot 的展示端。**

## 五、第一次实机测试（优先交付）

### 5.1 Codex 开发侧先行验证

- 用隔离 fixture 或本机支持的真实独立页面验证：精确 Target 绑定、正确 Frame 对应、同一个识别结果发布、`stop/resume/quit`、断连、超时、有界缓存、慢浏览器客户端、原生关闭。可以用有控制的模拟帧测试，但**不能把模拟帧称为真实雀魂验证**。
- 优先在本地 Windows Edge 做真实 CDP 截图回归，检查 DOM 外壳不包含于截图、游戏区域定位、色彩格式 RGB、图像尺寸/原图标注坐标与缩放/DPR；保存最少量可核查、脱敏的端到端证据。
- 如果没有真正打开的雀魂对局，标注“待用户实机验收”，不要伪造。

### 5.2 用户人机对局实际检查

- 用户启动普通 Edge/Chromium 雀魂人机局，CLI 以准确 Target 连接，另一个本地浏览器窗口打开 Debug Dashboard。
- 连续经历至少一次自己摸牌/出牌、其他玩家出牌、按钮出现或消失；机会允许时观察副露、立直和宝牌扫光。
- 用户肉眼核对截图框、牌码、牌河变化、副露语义；尤其追查扫光及动画、1s/8p、高亮赤五、其他玩家立直 Unknown。
- 全程观察页面是否闪烁、尺寸变化、短暂铺满、焦点跳转、掉帧或按键延迟；CLI stop 后仍可正常打牌，quit 后原 Target 继续存在。
- 获取真实抓帧频率/整图吞吐/延迟/CPU 和内存（能可靠测量的部分），对异常情况保留对应 source 和耗时，不以日志刷新 Hz 代替扫描 Hz。

**第一轮通过条件：** 实际已存在的牌局页面上连续完成多次扫描，Dashboard 与 CLI/源 Frame 同步，能逐次检查识别与性能，并且游戏可见体验和生命周期安全通过用户真人观察。**不要求 3Hz，也不因此自动宣布阶段 1A/3 Accepted。**

## 六、第二次实机测试（条件满足后开展）

依据第一次真正的耗时分项选择最小优化，不提前做完整架构大重写。

- 如全图模板请求是主要瓶颈（当前离线记录高度暗示这一点），优先实验小区域高频扫描：行动按钮和计时器、必要 HUD；整图及牌河/副露以低频或变化触发为候选。Fast/Full 结果分别显示自己的帧源和时间，不拼装假同帧状态。
- 只有实测快任务被慢任务阻塞且收益明显，才研究独立 native worker、截图 Broker / 优先级 / 队列；不要把两个 asyncio Task 或多个共享 Tasker 当作资源真正隔离。明确内存、竞态与关闭成本。
- 宝牌扫光/遮挡补扫可先做**可观测的候选诊断**：展示当前 Unknown 与最近有效值的不同来源；只有能够证明同一业务版本时才考虑真正融合，换局/翻宝牌要强制重新确认。
- Debug Web 上对比前后 FPS/Hz、scan latency、采集占用和游戏流畅性，报告收益与退化；不自行将 3Hz、0.5Hz 设计候选当成通过指标。

## 七、交付物、测试、阶段边界与清理

1. **真实可启动命令**（含 Windows PowerShell、Edge/CDP 启动前置、目标选择、OCR 显式模型、Debug 页地址、停止/退出步骤），以及 `--help` 和 README。不给用户要求改变游戏缩放或手动 ROI 的使用方式。
2. 能连续运行的只读 Observer、单来源 snapshot 流、可实际展示的本地 Debug Web 和相关最少量测试。保持离线 `bca-majsoul --image`、Quiz 已验收功能与 `--target` 安全约束。
3. 一套测试证据：正常/断连/停止/退出、闭环日志、原生生命周期、source/frame 对应、界面截图与运行耗时；`pytest` 定向与全量、Ruff、现有 mypy、build、干净 wheel 安装实测。区分 `passed/skipped/xfail` 和真实 CDP/游戏是否执行。
4. Debug HTTP 服务的多客户端/断连/慢客户端不阻塞识别；只读接口无点击、端口关闭后不可访问；资源释放有证据。
5. `docs/lite/LITE-05_MAJSOUL_LIVE_OBSERVER_PREVALIDATION_HANDOFF.md`：记录最终完整 SHA、开发环境、实现与原生 ownership、真实在线/尚未测试部分、性能分项、已知识别失败、非侵入性证据及清理。可按运行状态增加 `docs/evidence/LITE-05/live-preview/` 少量可复核材料。
6. 收尾审计代码、临时截图、生成缓存、重复录屏、原始私人图、wheel 附带资源与文档路径；清理有明确来源的临时产物，不删除用户未跟踪、未授权删除的 `example.zip` 等文件。
7. Codex 提交并推送 `lite` 后提供完整最终 SHA 和使用命令。当前本轮只交付在线预验证的 `implemented` / `locally_verified` 证据，**是否通过实机测试由用户与架构主会话决定**；不跳到结算 1B、不实现自动出牌或任何 Executor 输入。

## 八、架构主会话的验收视角

在第一次实机测试结束时，最先回答五个事实问题：

1. CDP 截图是否在不改变游戏显示的情况下稳定获取？有没有窗口/缩放/焦点抖动？
2. 有效游戏区域定位是否对**真实 CDP 内容截图**有效？标注坐标与原始截图严格对应吗？
3. 每一次完整扫描是否产生一份真实可复核的快照，网页是否展示这一帧而非错帧？
4. 整图实际处理的耗时构成、平均/中位/P95、扫描完成 Hz 和主要资源瓶颈是什么？
5. 关闭扫描和 Debug 网页后，native/CDP/HTTP 是否正确释放，原游戏 Target 是否仍正常？

上述五项构成这轮在线预验证的最小成功条件。其余高频调度、跨帧补扫及业务准确性改进，以真实实验作为下一轮任务书依据。
