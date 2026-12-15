# LITE-05 · Incremental Fast Observer 真实 Edge 复验与验收任务书

> 日期：2026-12-15；项目 Itsukiii/Browser-CLI-Agent；目标分支 lite；基线 77a1e49a4fc0221ef26d9d400f05af2973575958。先核对最新 origin/lite 与工作树，保留用户私有素材。
> 核心目标：在真实雀魂人机局下，五域（自家手牌 + 自/右/对/左四家牌河）各自实际新帧核验持续 ≥0.5Hz，分别覆盖稀疏与密集牌河。真实在线尚未验证，本轮以实际场景和来源安全为准。

## 1. 必读依据与基线事实

AGENTS.md；docs/md/BCA-LITE_MASTER_HANDOFF.md；docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md；docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md；docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md。

核心报告：docs/lite/LITE-05_MAJSOUL_LIVE_P1_DENSE_PERFORMANCE_HANDOFF.md、LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md；证据 docs/evidence/LITE-05/live-p1-dense/ 中的 paired.json、stats.json、review.json、splits.json、pressure.json。源码：plugins/majsoul/{fast,recognition,native,geometry,live,live_worker,debug_web}.py；测试 tests/majsoul/test_river.py、test_fast.py、dense_bench.py；BCA core/browser Capture/Geometry。

现已生产实现：牌河稳定前缀复用、新增后缀识别、最新弃牌被鸣走的尾部撤销、异常有界重同步；每个Frame都核验四河结构，逐牌分类来源时间不伪造。首次或局次变更正常完整建立状态。手牌仍依实际画面检测。NumPy矩阵预筛 + Maa v5.16.1 Native复核仍为生产路径。

离线62张新实机截图、历史78张私图和六公开PC图：密集Maa Job/帧 180→65.69（−63.5%）、Fast中位285.7→164.8ms（−42.3%）、P95 388.7→259.5ms；左右河Unknown 78.6%/72.4%→38.1%/54.7%；146图4936对象与新版完整重扫结果一致。这是自查一致性，不是每张牌的人眼真值。左河仍因角点/分割抖动复用少（约16.5%）。原真实 Edge 1368×714 DPR1密集0.343Hz，截图平均611ms、Fast识别2056ms、发布含本地写盘约101ms；当前增量代码**没有再次在Edge跑过**。

## 2. Codex准备与运行入口

先确认正式Wheel/当前CLI命令、Target绑定、识别来源、Frame时间及JSONL日志指标是否足够。如果现有运行参数与日志已经完整，直接复用；只在真实信息缺口处做小范围 instrumentation/统计脚本。用户需要能照着命令运行一次场景，不必为采数改源码。

~~~powershell
# 用户自行在独立CDP调试端口下打开Edge及雀魂
$env:PYTHONPATH='src;plugins'
.venv/Scripts/python.exe -m majsoul.live --list-targets --endpoint http://127.0.0.1:9341
.venv/Scripts/python.exe -m majsoul.live --target '<EXACT_TARGET_ID>' --endpoint http://127.0.0.1:9341 --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
# 对照：加入 --debug-web --debug-port 8765；交互 stop、resume、quit
~~~

本轮实机由用户开启真实牌局，Codex准备/执行有权限的工作。没有用户真实在线会话时，应交付完整预检与明确命令，标 awaiting_user_live_session，不能把离线回放当现场数据。

## 3. 场景与性能验收（硬门槛）

第一段Debug关闭，用户真实人机局观察；分别取得稀疏河和密集河**各至少60秒连续有效正常牌桌窗口**。按四河检出对象数说明密度，并保留完整时间边界。换局/过渡/结算/Target异常单列，不得为刷Hz任意剔除高耗时帧。

五域：self.hand；players.self.discards；players.right.discards；players.opposite.discards；players.left.discards。每域各自报告：新实际Frame核验完成数N、window_duration、N/window_seconds、(N-1)/(last_check_mono-first_check_mono)，**两个频率口径各 ≥0.5Hz**；相邻检查完成间隔中位/P95/最大、60秒滚动频率（如果数据允许）、长空窗及失效/排队/丢弃原因。不能用网页轮询、重复发布缓存或只截某家牌河计入完成次数。

保留每域 checked_at/captured_at、源Frame ID、classified_at/classification_source_frame_id、reused_tiles、newly_classified_tiles、appended_tiles、revoked_tail_tiles、resync_reason、check_mode，区分“当前新Frame结构核验”与“新增牌真正重新分类”。每帧汇总截图RPC+校验/裁切、解码、Fast、Full后台线程、Native Job与耗时、发布、端到端、CPU/RSS及Job节省；计时子项避免双算，无法实测写unmeasured而非零。

必须抽样用户独立人工检查标注：四河可见牌数/顺序、左/右Unknown、横置、分割、一次真实摸打牌后是否更新。尾牌鸣走与换局如自然发生则留例，不要求为了制造特定事件多开局。已确认业务不变量无需重新证明，但视觉漏检导致的错误尾牌撤销必须警惕。

## 4. Debug、Full、生命周期验证

第二段用户允许且牌河密度可比时打开 Debug Web（127.0.0.1:8765），检查网页与CLI同Frame、信息来源和最近变化；统计同等密度的Debug开关与Full并发对时延/CPU的影响。不同牌局/分辨率不可直接作为A/B，标matched/unmatched。

真实stop→resume→quit：停止时无新发布，恢复新Frame且Source守卫正确；退出后Maa Fast/Full都released、CDP pending=0、Debug HTTP关闭，**用户原雀魂页面继续存在**；真人确认无闪烁、缩放、焦点变化、卡顿。只读，无输入，不修改网页/Viewport/DPR。

重点排查造成仍不达0.5Hz的实际原因：左河只有16.5%复用率、局次视觉guard或帧间隔超过6秒而触发重同步、Full CPU竞争、CDP截图波动。仅在证据清楚时做最小修正，保持0.68/0.055门槛、Maa确认、原生资源所有权及Unknown。

## 5. 交付与裁决

正式报告：docs/lite/LITE-05_MAJSOUL_INCREMENTAL_LIVE_RETEST_HANDOFF.md；必要脱敏数据：docs/evidence/LITE-05/incremental-live-retest/。报告真实运行命令、完整SHA、帧数/窗口/场景/DPR、五域各自Hz与P95、Native Jobs/缓存/重同步、左河Unknown与人工观察、Full/Debug影响、生命周期、失败与修复情况。用户未运行时交预检报告与待实测列表，不虚称通过。

本地截图、包含昵称/头像/账号的PNG和JSON、具体Target、私有62/78图仅保留 .test-artifacts/majsoul-private/，不上传Git或云端识图；用户example.zip不动。若修改源码，完成定向与全量pytest、Ruff、现有mypy实际文件范围、build、干净wheel、六公开图三件输出和Core/Quiz安全回归，并清理冗余构建物。

**真实五域稀疏和密集有效窗口各≥0.5Hz，用户确认识别和非侵入以及安全退出后，可由架构主会话裁决Fast Observer本轮性能专项 user_accepted；这不自动使整个1A或正式Stage3 Accepted。**

执行顺序：读报告与代码→预检/必要统计→用户实机→逐域复算→小范围纠偏（有证据时）→脱敏报告与回归→提交推送lite。