# LITE-05 · Maa 能力审计与离线预研交接

2026-12-15，lite 基线 df73cc639e19114ab8b748b4d7d8537aab891d79。实验代码限 tests/majsoul/audit_*.py，原始数据在 docs/evidence/LITE-05/maa-audit/。本轮只用本地文件，不连接用户浏览器，不变更生产入口、依赖、阈值、输入或关闭协议。

**建议先批准固定模板一次校验，再有限引入矩阵预筛，继续由 Maa 复核竞争者。** 第二局密集图整体 Fast 中位 708.5 → 422.5 ms（−40.4%）。直接多模板在单张裁片上节约时间，却丢失类别归属。现有 0.5 Hz 实机指标仍未达到。生产替换、1A 和 Stage 3 均未获本报告验收。

## 能力与归属矩阵

上游 [v5.16.1 Python](https://github.com/MaaXYZ/MaaFramework/tree/ea944bd7b75f649851dc4807295966b3676bc821/source/binding/Python/maa)、[原生源码](https://github.com/MaaXYZ/MaaFramework/tree/ea944bd7b75f649851dc4807295966b3676bc821/source/MaaFramework)、[同版 Pipeline §TemplateMatch / And](https://github.com/MaaXYZ/MaaFramework/blob/v5.16.1/docs/en_us/3.1-PipelineProtocol.md#templatematch)。以下 .py 为该 binding 路径，.cpp 为原生路径。api.json samples 各列为提交至 wait 返回 ms、详情物化 ms、取图次数、节点数、Job 成功。表中报告去首轮后两段之和的中位，常规 10 次、失败 Pipeline 5 次。

|功能|当前实现|v5.16.1 源码证据|可复现实验|输出语义兼容|线程与内存|成本和收益|归属裁决|
|---|---|---|---|---|---|---|---|
|多模板|native.py:37 每次一个 offline.png|pipeline.py:58，Vision/TemplateMatcher.cpp:24–45,105–126,156–180 与 .h:14–20|audit_maa 的 ab、ba、duplicate、index1、two_objects、real|各模板逐 ROI 匹配、各自 NMS，再合并排序。结果只有 box、score。index 选排序后的 filtered，不是模板编号|同一 Tasker 传入一张 BGR，模板在 Resource|真实四裁片各 5 热轮，36 个单 Job 合计 23.22 ms → 一次列表 7.64 ms。不能还原按类 margin|defer|
|常驻模板|每候选 override_image|resource.py:169，Resource/ResourceMgr.cpp:300 set_image|resident、override、preload_ms|常驻按名取模板，当前 crop 仍传 post_recognition。命名应包含资源版本、组、模糊变体|每个 owner 自建 36 名模板，禁止跨 Resource 共写|一次预载 0.70 ms，单次 0.653 对 0.625 ms，未见可靠优势。密集 override 合计仅 7 ms|defer|
|直接任务|ImageVision.match 与 normalize|tasker.py:142,381,545,584，Tasker/Tasker.cpp:32,97,296，Task/RecognitionTask.cpp:51–70|miss、index1|Job 成功可同时无命中。必须解析节点、hit、all/filtered/best|同一 runner 排队，get 需在销毁前完成|保留同图复核与单调度所有权|hybrid|
|组合与流水线|现为独立识别|pipeline.py:142，Task/Component/Recognizer.cpp:385–413，Task/PipelineTask.cpp:167–177，tasker.py:117|two_roi、and_miss_first、pipeline_success、pipeline|And 双 ROI 命中有命名子详情，首项 miss 只剩首项。不得把后续缺失当零分。post_task 的节点链不保证同帧|内存 Controller 成功链 3 节点取图 2 次，失败取图 3 次|双 ROI And 0.989 ms，成功链 1.52 ms，失败链约 1012 ms。固定位置全命中可用，竞争牌不可用|defer|
|CustomRecognition|Python 直接做分割和筛选|custom_recognition.py:117–144，resource.py:418|custom 对 cv_single|回调可自定义 box/detail，先取 task_detail 和图像，封装算法仍要运行 Python|回调线程 11492 与 owner 23476 不同，勿在回调重入同一 Tasker 或持有旧图|同一峰值计算 0.651 对 0.156 ms，未测整段回调收益|keep_python|
|OCR|低频 HUD|pipeline.py:96，native.py:59，_native_vision.py:131–181|contention.json slow.maa_ocr_ms|模型校验、ROI、文本候选、only_rec 保留，未证明轮次全可读|Full 独立资源|视觉文本继续交 Maa，Fast 不引入逐牌 OCR|move_to_maa（已在用）|
|ColorMatch|OpenCV 色彩门与牌体|pipeline.py:83|color|合成亮区返回 box/count，不能直接替代暗墨红色占比、轮廓和透视|额外传图及任务|单次 0.426 ms，未做等价替代|keep_python|
|NNClassify / NNDetect|无牌面模型|pipeline.py:110–132|仅接口核对，无模型性能数据|要求 ONNX、标签映射、拒识与定位校准|每个 Resource 的模型、推理后端及内存待测|需独立标注、训练、跨牌局留出和新分辨率验证|defer|
|Controller / CDP|BrowserCaptureProvider 与 Frame 绑定|controller.py:311，Task/TaskBase.cpp:155，项目 maa_controller.py:20–81、capture.py:160|audit_maa 与 audit_capture|只用内存 80×56 BGR。重复取图没有同一 Frame 保证。空图 6/6 拒绝，无重试|owner stop 后销毁 Tasker、Controller、Resource，失败保留规则不改|单/双取图 0.086/0.163 ms，空图后关闭中位 0.73 ms。未包含实际 CDP|keep_python|
|牌局语义|geometry、recognition、melds、plugin|Pipeline 无当前业务完整性与来源协议|replay、bank|保留牌河排序、方向、Unknown、四家和分类来源|Python 只处理图像与业务快照|Maa 只承担局部视觉任务|hybrid|

正反序无法补出缺失项。4 个真实裁片分别只有 20、25、24、23 条结果，单模板有 16、11、12、13 个空列表。合并后分数多集一致，未携带牌码。重复模板可返回两条相同框和分数，同模板在不同位置也可能多条。直接按序映射没有依据。API 进程启动 66 ms，RSS 从 62.5 MB 到资源准备后 83.8 MB、实验后 96.1 MB、关闭后 91.9 MB，含模型和模板处理，不能全部归于预载。tasker/resource/controller 均释放，原生内存分配器未承诺立即退回 RSS。

### 版本裁决

比较 [v6.0.0 正式发布](https://github.com/MaaXYZ/MaaFramework/releases/tag/v6.0.0) 与 [两个 tag 的源码差异](https://github.com/MaaXYZ/MaaFramework/compare/v5.16.1...v6.0.0)，v6 解引用提交 eef3b7d052259603924e8079a87985ef9e9efbec。只做源码审计，不声称跑过 v6 性能。

|差异|收益|迁移代价与判断|
|---|---|---|
|TemplateMatcher.h/.cpp、custom_recognition.py 两版无差异|没有模板身份或回调加速依据|不为此升级|
|define.py 新增 cancelled=6000，完成态包含取消。tasker.py 增加原图、绘制图、缓存字节与状态接口|改善诊断和缓存控制|normalize、stop、取消竞态和延迟结果需独立回归，不能按普通失败处置未知输入|
|controller.py 改用 MaaCustomControllerCreateV2，新增动态库构造。pipeline.py 增加 BindTarget 和目标点方法|可扩展控制器，不能替代 CDP Target/Frame 身份|锁版本、底层 ctypes 参数、句柄销毁和回调寿命均需复审。Windows 新 venv 配套 wheel/DLL、Quiz 双确认与故障注入、CDP 非侵入和退出均需重测|
|resource.py 新增加载详情、微信 OCR 配置，pipeline.py OCR engine|可加强资源诊断|需要单独模型、分发及 HUD 正确率验证，非牌河瓶颈|

建议保持 5.16.1。版本变更建议另行隔离验证，本轮未使用 beta 或更换任何 DLL。
## 实验数据与测量口径

Windows，Core 5 220H（16 逻辑处理器），Python 3.14.7，NumPy 2.5.5，OpenCV 4.14.0。每个实验独立进程，OpenCV 1 线程，OpenBLAS/OMP 环境各设 1，未强行控制 Maa 内部线程、系统调度和睿频。仅压力实验同时运行两个独立 owner。全程无 CDP、HTTP 监听和用户输入。离线模拟 ID 仅用来驱动扫描，不能用于授权。

inventory.json 核验 rounds-01 的 20 张、rounds-02 的 55 张及 final-points 的 3 张，全部 2054×1071，144087823 字节，78 个不同 SHA-256。校验 75 条索引及图像旁文件，终局按旁文件校验。不是 190 帧录像。另有公开 01/05/08/12/13/15 六图。全部参与了开发或诊断，没有独立盲测。未改写或导出私有图片。

- 每条路线跑 84 张一次，重置布局，逐对象比较。热组取相邻帧各两张，每张再跑五轮，奇偶轮交换顺序。每次清 Fast 分类缓存，保留布局边界复核，两个候选各与自己的原实现配对。原始 replay.json、bank.json 的 ms 包含 PNG 解码、定位、五域、复制和状态构造，不含读盘、比较及写证据。CPU 为进程时间差 ms，rss 为调用后采样字节。首个 Worker 初始化 244.7 ms、首图 baseline 703.4 ms、关闭 42.9 ms。密集 129/130 强制重定位时 bank 535/535 ms。
- cached 对不可变的固定非白模板一次校验，动态模糊模板仍用原路径。bank 把每组 36 张模板按通道去均值、单位化，81 个偏移一次矩阵乘法计算归一化相关峰值。仅适配 80×56 查询、72×48 模板。低方差、动态模板保留 OpenCV 路径。白板、颜色差 0.23、0.68 阈值、0.055 间距、1s/8p 重试、0.003 原生分歧回退保持不变。

每格为中位 / P95 / 最大 ms，组内 n=10，最近秩 P95 等于最大。summary.json 可重算。

|热样本|基线一|cached|基线二|bank|
|---|---|---|---|---|
|稀疏 02-0022/23|195/237/237|154/259/259|185/195/195|130/231/231|
|密集 01-0129/130|734/814/814|498/626/626|708/732/732|422/439/439|
|第四局 02-0041/42|596/673/673|396/468/468|555/576/576|341/356/356|
|短时手牌不可见 02-0015/16|73/96/96|66/75/75|70/77/77|58/66/66|

密集组 bank 进程 CPU 中位 695 → 406 ms，RSS 样本最大 157.4 → 157.5 MiB（同进程共享已建 bank，不能推断额外内存仅 0.1 MiB）。稀疏组两方案尾延迟均有恶化，禁止用中位替代稳定性验证。每次矩阵临时展开约 3.2 MiB，生产需评估可复用缓冲区。

### 精度和热点

84 图共 2683 个五域检出对象，其中私图 2480、公开图 203。两组各 124 对比较，按座位、顺序检查域状态、数量、牌码、Unknown、局部框及四边形、方向、横置、置信度、分离标志，delta 均为空，Job 数未变。precision.json 额外对照 99252 个预筛分数，2686 次使用矩阵，最大绝对差 0.00001044，按分数排序前二无改变。保留 494 个未知对象，含私图 484 个。3 张终局仍各有 5 个检出、4 个未知，不能把残留检出当正常牌局。无独立真值证明错读或漏检已消除。白板、赤五、1s、8p、横置均沿用原判定，未增加识别能力。

profile.json 对生产路径包装嵌套函数并扣除子调用。表中为密集热组每帧独占均值 ms，归并和四舍五入。总均值 720.2，未插桩两次 740.4、708.3，时序及负载不同，无法单独分离探针开销。lines.json 独立行跟踪约 779 ms，只用于细分，不叠加。冷启动首图 locate 不含 resize 106.9 ms。

|归属|测量|
|---|---|
|图像和配置|解码 42.0，所有 resize 3.6，读取及区域盒 0.34，所有 JSON 解析 1.45，像素相等 0.02，深拷贝 4.76|
|几何与符号|tile_faces 8.2，非 RGB→BGR 转色 1.24，rectify 6.79，symbol 23.63，GaussianBlur 1.01|
|逐牌预筛|每帧平均 2412 个类别评估。重复 np.ptp 209.94，cv2.matchTemplate 261.93，screen 其他工作 23.45，classify 其他工作 12.69|
|Maa 适配|RGB→BGR 1.61，override 6.98，post 18.59，wait 61.48，normalize 18.51，match 其余 4.27|
|业务与剩余|order_tiles 1.25，tiles 剩余 4.74，外层剩余 1.74|

独立行跟踪的边界复核含 resize 3.05、布局读取与解析 0.61、轮次保护 0.37、五域切片和先前像素检查 0.024、白板分支 0.27、颜色 7.89、两次常规排序 1.85 和 1.07 ms。私图 91872 次预筛模板评估、67 次额外方向、63 次重试、9 次全量回退（8 帧，共 207.3 ms，包含在上层耗时内），公开图回退 2 次。回退由已复核候选分差超 0.003 触发，不应为了少量收益移除。profile 的 native 错误计数为零。以上均不能按比例外推线上原有 2334 ms 差额。

### 相邻帧与争用

adjacent.json 仅比较同批同矩形 73 对，前后检测四边形并集作为牌体，余下为背景。365 个域仅 7 个整域像素未变，回合保护区仅 1 对未变，综合后重分类 363 次。117 个非空域虽当前预测牌值列表相同但像素已变。遮挡、扫光、动画或识别漂移可能并存，不凭差分推断确切原因。按同序号、同四边形、同方向再比透视后的完整像素，2398 个后帧对象有 1015 个相同。手牌 501/625，自己河 34/407，右河 276/463，对河 200/485，左河 4/418。只比符号会多命中，无法证明背景、遮挡与白板条件相同。此为上限调查，未复用任何旧分类或对外发布。

contention.json 对 01-0129 与 02-0041 每图五轮，同时从同图起跑，Fast 用 bank，Full 用原算法，每次等两者结束才开始下一轮。低频 Full 实际线上并非每次同起。Debug 用内存 Dashboard.publish 和 Fast JSON，不含 HTTP、Full 历史及浏览器绘制。每组结果一致。

|Full / Debug|Fast 中位 / P95 ms|进程 CPU 中位 ms|发布中位 ms|RSS 采样最大 MiB|
|---|---|---|---|---|
|关 / 关|403 / 416|391|0|217|
|关 / 开|397 / 458|367|4.1|217|
|开 / 关|430 / 524|1313|0|239|
|开 / 开|439 / 579|1391|4.3|239|

CPU 仅计 Fast 窗口内所有线程，Full OCR 中位约 198 ms。并发明显增大 CPU 和尾延迟。首次压力脚本漏填离线 page_id，失败前记录见 initial-missing-page-id.json，两个 worker 均安全释放。补足离线身份后重跑 48 组。未跨线程使用 Maa 句柄。
## 交主会话裁决的局部方案

1. P0 只改 plugins/majsoul/candidate_screen.py 和 recognition.py。在 Recognizer 生命周期内由不可变组构造校验后的模板库，按资源版本和组隔离。动态模板仍走旧 screen。先独立验证约 32% 的密集收益。不要把实验的模块替换或按 Python id 索引直接复制到生产。
2. P1 增加可回退的矩阵 screen(image, templates) 同形返回值。先保持所有竞争者，复核前二和全部拒识规则。遇到低方差、非有限值、顺序或尺寸异常、近并列和阈值附近时回原精确路径，不能自动接受。补测不同 CPU/BLAS、极低对比和边界分差，比较相同输入逐对象 delta 和真实误读，未过则只保留 P0。
3. P2 暂缓跨帧标签缓存。可先在 fast.py 评估只缓存相同组、相同像素的预筛向量，仍需新图定位、分割、排序与仲裁。真正跳过分类时必须同时核实轮次、Target、文档代次、几何、遮挡及候选槽位。checked_at 指向本帧，classified_at 和 classification_source_frame_id 保留原始来源。牌消失、换局或证据冲突立即失效。Full 保持独立 owner 和最多一项在途，再按负载安排启动时机。禁止进一步降低五域核验要求。
4. 预算估算用历史采集 1072 + 发布 28 + 密集 bank 422 ≈ 1522 ms。并发压力 P95 579 代入约 1679 ms，混合统计量不构成线上 P95。若线上密集 2830 ms 的识别仅按同样比例下降，仍约 1688 ms，仅加截图就超过两秒。必须按同硬件与真实负载另测两段 ≥60 秒新帧，报告双口径 Hz、延迟、CPU/RSS、Unknown、独立真值、真人无闪烁、stop/resume/quit、双 worker 释放及 pending=0。保持现有 Frame 身份、一次性授权、双确认和 unknown 不重发。未启动 1B、Observer 生产替换或 Executor。

## 复现与清理

在 Windows 仓库根目录用带 dev、lite、majsoul 的 .venv、原模型和本机私有数据。脚本串行运行，结果写入同名 JSON，复核归档时先另存结果。仅汇总脚本不需要原图和 native。api.json 示例来自合成输入或插件模板，真实裁片只留数量及时间。其余 JSON 以批次与序号定位，没有用户牌值或账号。未追踪 example.zip 不动。

~~~powershell
$env:PYTHONPATH='src;plugins'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
foreach ($name in 'replay','maa','capture','bank','precision','profile','lines','adjacent','contention','summary') {
    .venv/Scripts/python.exe "tests/majsoul/audit_$name.py"
    if ($LASTEXITCODE) { throw $name }
}
.venv/Scripts/python.exe -m pytest -q tests/majsoul
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check .
.venv/Scripts/mypy.exe
Remove-Item Env:PYTHONPATH
.venv/Scripts/python.exe -m build --outdir .test-artifacts/audit-dist
.venv/Scripts/python.exe -m venv .test-artifacts/audit-wheel
.test-artifacts/audit-wheel/Scripts/python.exe -m pip install '.test-artifacts/audit-dist/browser_cli_agent-0.2.0-py3-none-any.whl[majsoul,lite]'
.test-artifacts/audit-wheel/Scripts/bca-majsoul-live.exe --help
foreach ($pic in Get-ChildItem tests/majsoul/data/pc -Filter *.png) {
    .test-artifacts/audit-wheel/Scripts/bca-majsoul.exe --image $pic.FullName --output ".test-artifacts/audit-results/$($pic.BaseName)" --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
}
~~~

定向 83 passed，全量 1173 passed、111 skipped、1 个历史 Quiz xfail。Ruff 通过。mypy 现有 src、plugins/example、examples 共 113 文件，不含全部雀魂与实验。构建 sdist 和 wheel 成功。干净 wheel 完成六图三件输出，对照 fast-observer/paired.json 的全量侧，60 组 224 个对象无差异且 native 全部释放。在线 CLI 仅 --help，不是交互验收。依据为 targeted.log、pytest.log、static.log、wheel.log、wheel-comparison.json。未提交临时上游源码、构建目录、模型、截图或缓存。
清理已删除本轮重复构建、安装与 API 控制台日志。环境策略拦截临时目录递归删除，.test-artifacts 下的 audit-dist、audit-results、audit-wheel、maa-audit-upstream 仅留本机，均不在 Git 交付中。
