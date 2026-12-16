# LITE-05 · 高DPR增量 Observer 真实复验与截图RPC专项

> 日期2026-12-16；仓库 Itsukiii/Browser-CLI-Agent，分支 lite；编制代码基线 f964a768878cf9b8a61c163dd4d1a6eaef0cbf71。开工先核对 origin/lite 最新 HEAD、用户工作树和本地私有文件，若远端有更新以新代码为准。
>
> **架构裁决**：本轮 CapturedRGB、HandCheck 和左家横牌方向修正已经通过本地技术验证并进入生产。真实五域（self.hand 和 players.{self,right,opposite,left}.discards）每域各≥0.5Hz的新Frame核验、正式1A/Stage3仍待实机证据。
>
> **当前任务**：在用户授权的真实Edge里验证新代码的真实频率与端到端时间；精确测出浏览器 Page.captureScreenshot RPC 和真实Fast/Full竞争成本；若RPC仍是大头，再建立与生产隔离的非侵入截图候选实验。场景由用户控制，不替用户开局。

## 一、阅读和已证实基线

阅读 AGENTS.md、docs/md/BCA-LITE_MASTER_HANDOFF.md、docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md、LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md、LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md。

重点读取 docs/lite/LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md 和 docs/evidence/LITE-05/high-dpr/{live,profile,paired,summary,pressure}.json；SRC：src/bca/core/browser/{capture,geometry,session}.py、plugins/majsoul/{live,live_worker,fast,recognition,native,debug_web}.py。测试关注 tests/core/browser/test_capture.py 和 tests/majsoul/{test_fast,test_live,test_river,dpr_bench}.py。

**最新离线事实**：新56帧2298×1227/DPR1.5、历史62+78私图、6张公开PC图共202帧6627对象回归。新代码高DPR密集 total中位293→188.7ms（-35.6%）、P95 336.9→254.9ms，Maa Job均值103.2→61.9（-40%）；左河Unknown 56/206→42/206，手牌5/281不变。HandCheck 198个对象复用，左河同一横牌15次观测均有人工核对。数据是同版完整重扫一致性/有限人工抽查，不代表全部真实牌码正确。

**上一版真实Edge（尚非新代码）**：密集21帧/62.842秒、(N-1)/跨度=0.318Hz，稀疏15帧/30.724秒、0.456Hz。密集截图平均1208.14ms（Page.captureScreenshot RPC约911.8ms），Core PNG处理约227.4ms，Worker额外解PNG约230.8ms，Fast现场约1550.9ms，剩余约95.6ms（字段含义必须用日志核对）。完成处理56帧、实际发布55帧；1帧退出处理完但未发布。当前RGB复用避免了Worker再解PNG，但浏览器RPC方式/次数未变；上一版在线数据不能替代新版本实时测试。

**隐私输入**：D:\Project\BCA-lite\.test-artifacts\majsoul-private\live-river\ 的56张原图、时间/性能JSON和索引仅用户本机持有；Codex先检查是否可访问，核对SHA/PNG/Frame来源，不可访问则只用Git脱敏汇总，报告限制。私图和精确CDP Target不能上传Git或云端识图。

## 二、P0：真实测试入口准备

1. 检查 bca-majsoul-live 的实际参数、工作环境、模型/manifest、用户已开启的唯一Edge Target，确认 capture_rgb 返回的 CapturedRGB.frame 和只读RGB像素来自同一捕获。检查Full使用同一CapturedRGB时的Frame身份和Native资源owner。
2. **旧 live-river 本地采集hook可能依赖旧 capture() 接口**。如需继续本地采样，先适配 capture_rgb/Frame，正确记录当次FrameID、每域结果及处理和发布状态；并验证不用逐帧存PNG也能得到完整轻量性能报告。用户保存原图可用于异常问题，常规观测先不开Debug、不逐帧磁盘落盘。
3. 只使用用户现有Edge运行参数；实际DPR1.5、页面大小与2298×1227尽量保持一致，若不同记录CSS viewport、游戏实际rect、DPR、PNG字节长度，不能冒称跨轮严格A/B。
4. Codex未取得用户授权真实会话时，完成离线预检和准确PowerShell使用命令并标 awaiting_user_live_session；不编造五域在线数据。

## 三、P1：稀疏与密集各≥60秒真实五域硬验收

由用户控制并实际玩一局或最少必要人机局。Debug关闭主测，先取得连续有效正常稀疏牌河≥60秒，再取中后局密集牌河≥60秒；明确过渡/结算、暂停、Target代际与Frame异常，不为提高Hz随意剔除慢Frame。各域都必须真正核验新的浏览器Frame。

每窗口、每域分别报告：当前帧唯一ID、capture/checked/published时间、N、窗口秒数、N/window_seconds与(N-1)/(last_checked-first_checked)两种Hz（均须≥0.5Hz），扫描间隔median/P95/max、滚动60秒Hz、最长空窗和丢弃/延迟原因。保持旧分类来源classified_at/classification_source_frame_id，当前核验来源capture_frame_id/checked_at；区分手牌/河reuse、新分类、append、撤尾、resync。缓存旧结果经真实Frame结构核验仍可计检查，但重复旧Frame或刷UI不得计。

每Frame拆分时间：capture_total、geometry_before、screenshot_rpc、png_validate_crop、geometry_after、capture之后live.py额外measure_geometry、worker RGB取视图、Fast五域domain.check_ms和Native Job、Full并发及Full OCR、Debug/发布、CPU/RSS与端到端。列最慢10Frame及各项P95和max，子项包含的不要重复求和；没测到写unmeasured。重点解释为什么旧现场Fast均值1551ms，而相应离线仅约数百ms，优先核对Full竞争、系统负载、Native Job、磁盘记录及采样计时边界。

用户现场抽检真实手牌摸/打/理牌、左右牌河数量/方向/Unknown与增量来源。特别观察以前左家窄横牌修正是否正确；将真人确认、旧版对照及未知真值明确分栏。

真实运行stop→resume→quit，确认控制代次丢弃在途Frame、Native Fast/Full released、CDP pending=0、原游戏Target/窗口仍存在；截图没有闪烁、缩放、焦点变化或明显卡顿。用户条件允许时启用Debug Web作为第二段同源显示/性能对照，若不是同等密度不能推断开关开销。

## 四、P2：CDP截图RPC隔离性能研究

截图旧现场RPC约912ms是最大尚未改的瓶颈，但最新码在真实Edge的成本必须重新测。建议在**不依赖继续打牌的最短、低频只读CDP试验**里建立基线：每Frame截图像素范围、传输PNG字节、截取耗时、浏览器CPU和帧输出、P50/P95/max；对同一用户已有Target的实验必须得到用户同意。

候选：不改变页面时比较默认full-surface PNG与可证实有效的CDP原生clip小范围截图（完整涵盖实际游戏区域和必要边缘），验证真实传输像素是否降低、CSS→物理像素/DPR/滚动条/viewport/frame映射是否正确、截图对游戏有没有闪烁/缩放。项目capture_region当前是全图CDP后本机裁切，不能冒充真正clip。保留原PNG/CRC/大小、Front/Back Geometry/Document、Frame唯一身份、Core/Quiz消费者与Maa确认规则。

如果要尝试更改截图参数/区域、图像编码或其他RPC方法，先以隔离脚本/显式实验选项完成正负例与非侵入验证，再由架构主会话决定是否允许进入共享Core默认路径；**在没有真实CDP等价且用户确认无副作用前，不覆盖生产captureScreenshot**。解码/PNG本地微基准不能冒充浏览器RPC提速。

## 五、证据、回归、交接和状态

正式交接：docs/lite/LITE-05_HIGH_DPR_LIVE_ACCEPTANCE_AND_CAPTURE_RPC_HANDOFF.md。脱敏数据：docs/evidence/LITE-05/high-dpr-live/；原始截图、头像昵称账号、业务JSON、完整CDP Target仅存 .test-artifacts/majsoul-private/。用户example.zip原样保留。

报告应明确：当前最新HEAD、新在线测试是否真正完成、五域双Hz与P95/max、原/新采集方式及采样开销、captureRPC与真实Fast/Full分项、手牌与左河核验、是否达0.5Hz、独立截图实验真实性和安全结果、生命周期、后续最大瓶颈与建议。若没有游戏窗口仅报告preflight和pending，不宣称live_pass。

涉及代码修改运行定向/全量pytest、Ruff、mypy实际覆盖范围、隔离build、干净wheel六张公开PC三件输出、Core/Quiz Capture合同、CapturedRGB来源/只读、双Native释放与stop/resume/quit；清理本轮重复构建日志，推送lite并给完整最终SHA。

**正式阶段状态**：允许认可当前技术离线回归和真实复验的事实，不提前将Fast五域性能、整个LITE-05 1A或Stage3标记Accepted。