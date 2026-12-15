# LITE-05 · Live-River 高分辨率截图与 Fast 五域性能专项

> 日期：2026-12-15。仓库：Itsukiii/Browser-CLI-Agent；分支 lite。编制时远端 HEAD 3ac7bd59b1bd649bd5877d75b063b27070e1fcee；最新增量识别业务实现源自 77a1e49a4fc0221ef26d9d400f05af2973575958。
> **本轮目标**：对已经保存的56张高DPR真实原图和现场日志开展离线归因，优化截图后处理、手牌和左家河的实际耗时，争取大幅降低真实每轮总成本。用户已停止采集，**先在本地离线推进，无需重新开局**。本轮本地通过仍不等于真实五域≥0.5Hz通过。
> 开工先检查 origin/lite 最新HEAD、工作树、未跟踪素材；后续更新的代码/报告优先于本任务书基线。

## 一、必读材料与现有真实信息

阅读 AGENTS.md、docs/md/BCA-LITE_MASTER_HANDOFF.md、docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md、LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md、LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md，以及最近的 LITE-05_MAJSOUL_LIVE_P1_DENSE_PERFORMANCE_HANDOFF.md、LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md。

源码重点：
- src/bca/core/browser/{capture,geometry,session}.py：BrowserCaptureProvider._capture、_decode_crop、measure_geometry，及Core/Quiz回归。
- plugins/majsoul/{live,live_worker,fast,recognition,geometry,native,debug_web}.py：Fast/Full独立owner、RiverCheck、手牌、左右河、Native分数/Unknown。
- tests/majsoul/{test_river,test_fast,dense_probe,dense_bench,dense_pressure}.py及上轮脱敏证据。

**用户本机私有权威素材**：D:\Project\BCA-lite\.test-artifacts\majsoul-private\live-river\ 。先按实际目录列出报告、索引、原图、识别JSON、性能日志；确认索引与每张图SHA256、PNG解码、Frame来源与时间，不预设某个固定日志文件名。私有文件没有上传GitHub；若Codex环境无法访问，明确报告 live_river_private_data_unavailable，不能声称看过56图。

用户报告的新事实，须由本地日志独立复算：
- 原图56张，约116.5MiB，尺寸2298×1227、DPR1.5；55帧发布，1帧退出时处理完成但未发布。结算画面已保存但尚无自动识别结算的证明。
- 稀疏窗口30.72秒，实际0.456Hz，平均截图1144ms、识别827ms、38.1 Maa Job。频率和时长均不满足当前验收。
- 密集窗口62.84秒，实际0.318Hz，平均截图1208ms、识别1551ms、103.2 Maa Job。密集未通过。
- 密集完成周期按1/0.318Hz约3145ms，截图+识别约2759ms，两者差约386ms只是不同计时字段尚未复核的估算。距离两秒目标周期约1145ms，应同时攻关截图和识别，实际还需考虑P95/max与完成间隔。
- 两Native已释放、CDP断开、页面保留。上一轮1368×714/DPR1密集0.343Hz、截图611ms、识别2056ms、180 Job；与新轮不是同条件A/B，不能将差异单独归因于算法或分辨率。
- 最新生产路径：四河稳定前缀复用/新增后缀分类/最新被鸣走的尾牌撤销/失效重同步；手牌目前仍整体像素变动后重分类；NumPy矩阵预筛及MaaFramework 5.16.1复核继续使用。

## 二、P0：先重建完整耗时与未知原因

**先定量分解，再优化。** 提供可由本地原始日志重算的逐Frame表、各窗口各域的均值/median/P95/max及TOP10最慢帧。

1. 明确55个published和另一个processed-but-unpublished Frame，分别报告识别完成率、发布频率和退出帧原因；按每域checked_at和真实Frame身份复核N/window、(N-1)/首末时间以及局面过渡/失效影响。不可把未发布Frame直接计为已发布，也不可用CLI轮询次数代替新Frame。
2. **截图分项**：CDP Page.captureScreenshot RPC、前后measure_geometry、截图后 live.py额外measure_geometry、base64解码、PNG header/CRC verify、完整pixels.load、裁切/重编码、Frame封装与同步等待。当前capture_region先全屏CDP PNG再本机裁切；须指出真正可节省远端编码/传输的环节，并检查计时重叠。现场日志未分项的标unmeasured。
3. **五域识别分项**：live_worker解PNG、locate与归一化resize、手牌tile_faces/rectify/symbol/矩阵候选/Native复核、四家牌河结构核验与重分类、左家resync原因、Unknown与额外角度、Fast/Full并发抢CPU、Debug与日志发布/私图保存。输出每域detected/Unknown/jobs/native_ms/reused_tiles/newly_classified_tiles/append/revoke/检查耗时。
4. 高分辨率2298×1227和旧1368×714分开建基准，比较游戏有效rect占比、每张牌归一化后的大小/轮廓与识别质量。提供“最贵三处瓶颈及实际可省时间上限”，不要先假定Maa Job是主因。

## 三、P1：截图链路实验与小范围落地

- 当前BrowserCaptureProvider对同一PNG执行签名/尺寸上限、PIL verify CRC及完整load；LiveWorker随后又解码为RGB。基于本地原PNG测重复解码、验证、重编码、内存复制及worker解码各耗时，设计如可行的已验证Frame像素复用，保留PNG/Frame原有接口、12MB编码字节及16MP像素上限、损坏文件拒绝、只读与内存所有权。测内存峰值，不应把跳过完整性校验当加速。
- CDP截图大头可能来自浏览器端PNG压缩/RPC，单靠本地图片无法测实际RPC。评估captureScreenshot原状与局部clip、坐标和DPR缩放的可行性时，保持fromSurface=true、captureBeyondViewport=false、Target/viewport/document几何核验和用户窗口无闪烁、焦点/缩放变化。clip原型需独立可复核真实CDP证据后才能进入共享Core；本轮先对本地可实测的解码/布局消耗动手。
- 对当前同帧多次图像格式转换、PNG重复解码与多轮几何验证提出最小变更；只有在逐Frame输出、异常/取消与Core/Quiz消费者保持原语义、收益实测明确时合入生产。

## 四、P1：手牌与左家牌河专项

**手牌**：从56帧找出摸牌、打牌、理牌、仅光效变化及牌位变化。尝试基于本帧可见牌框与完整牌面证据的对象级关联/局部分类，减少unchanged hand全量重识别。手牌可能任意理牌换序，不能直接照搬牌河稳定前缀；身份不明、遮挡、位置重排或画质恶化要保守重扫。保持hand摸牌分离、Unknown、source_frame/classified_at/checked_at、Maa前二确认规则。

**左河**：分析角点轻微移动、亮度分割与牌体厚度、方向/横置、检测漏牌导致RiverCheck被迫重同步的实际频率。针对真实粘连或稳定牌的错误recheck做最小修正，已知麻将业务规则为稳定前缀 + 新增尾部 + 最新弃牌被鸣走的尾部撤销。兼顾高DPR和此前1368×714/DPR1样本，不能通过强行锁定旧Unknown或跳过当前Frame结构检查换速度。

**Maa Job**：按手牌/四家河分开列出正常前二、额外方向、1s/8p重试、Native分歧全类回退和失败；只去除有证据的完全重复请求。保留0.68、0.055、颜色差0.23、0.003全类回退以及原生错误传播，避免为“速度”制造无真值牌码。

对上述候选先做隔离对照，按“速度节省、风险与准确率、实现复杂度”选2～3项最有价值的局部生产修改；对共享src/bca/core/browser的改动必须提供Core/Quiz回归与额外安全证据。

## 五、回归、证据、交付

- 将新56帧与既有62+78张私图、六张公开PC图按真实存在的样本索引核验并按源时间顺序回放；本机无法读取的明确说明。比较原生产和候选的牌数/顺序/类别、Unknown、位置四边形、方向横置、源与分类时间；局部改进须有人工可确认的实际图像支持。和旧实现一致只说明回归，不代表独立正确率。
- 同机同输入交错至少5轮，分别给离线含PNG decode与五域Fast的median/P95/max、CPU/RSS、Maa Job、缓存重用率、单独截图后处理成本，标出所有实验限制；不要把离线吞吐/与旧轮的平均混合当作在线≥0.5Hz。
- 异常用例：非法PNG、过大尺寸、Frame重复/过期、Target/session/generation/viewport变化、几何抖动、跨局重置、手牌重新排序、左河误尾撤销、Full资源关闭、stop/resume后新Frame与Quiz/BrowserCaptureProvider旧合同。
- 正式交接docs/lite/LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md；脱敏数据docs/evidence/LITE-05/high-dpr/。交接报告必须列56图真实校验、55+1口径、各域时间分布、最贵帧及优化结果、已有与待现场验证、准确可复现命令及最终SHA。
- 原始图片、截图中的昵称头像、用户具体Target和详细牌码JSON仅保留本地.test-artifacts/majsoul-private/；仓库只交必要匿名聚合数字和最小实验/测试，example.zip等用户未跟踪素材保持原状。整理本轮临时脚本/构建输出，审查工作树。
- 生产代码改变时完成定向与全量pytest、Ruff、现有mypy真实覆盖、build、干净wheel与六图离线三件输出、Native双worker释放及Core/Quiz非侵入/安全回归。
- Codex完成后提交推送lite，返回完整SHA、诊断TOP3、实际提速、手牌与左河Unknown变化、可复现实验证据和下一次最小真实Edge复验建议。真实五域≥0.5Hz、正式1A/Stage3继续等待用户真实测试与架构裁决。

**实施顺序**：读取live-river新56张和现场日志→核对各项频率与P95→量化截图/手牌/左河三处开销→离线试验→最小生产优化→安全回归→脱敏HANDOFF→提交推送。