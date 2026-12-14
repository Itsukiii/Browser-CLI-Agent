# LITE-05 雀魂牌面预筛生产重构交接

2026-12-15，lite，任务基线 1ef565faadf5deea7a62c1137086137acba58270。P0 独立提交 65dafcd37e11e1ac7dbb9c5bd5217976a4b4b2d1。代码、实测证据与交接文档分别可追溯。报告末尾列出 Git 核验方法。

## 交付范围

- plugins/majsoul/recognition.py 从同一份已校验 SHA256 的资源字节解码，拒绝越界、重码、缺类和资源损坏。每个 Recognizer 按版本、组、牌码、original 变体建立独立只读模板及颜色特征。动态高斯变体不进固定组。没有全局模板缓存、对象地址键或生产 monkeypatch。
- plugins/majsoul/candidate_screen.py 中 ScreeningBank 只接受手牌或桌面组。白板仍按物理牌面单独判断，36 个竞争类别在初始化时验证 uint8、72×48×3、非平坦和代码集。公开 screen(image, templates) 保留全校验和确定性排序。非标准大小退回 legacy，非法输入仍报错。
- 矩阵筛选只接受 80×56×3 查询。用 9×9 个有效平移窗口与去均值、归一化后的固定模板计算相关峰值。用双精度窗口一、二阶矩计算范数，扣除每通道均值与模板残余和的乘积。10368 个特征按 81 组、每组 128 列相乘，双精度累加。每个 Recognizer 两组矩阵、窗口及输出缓冲区独立，随对象释放。没有设置全局 BLAS 参数。
- 保护带 1e-4 只决定何时回精确路径。低方差、非有限、越界峰值、颜色兼容者近并列、0.68/0.055 和 1s/8p 重试 0.50/0.15 附近整组回精确 OpenCV。非正或接近零的类别单独精算。Maa 与预筛差值接近 0.003 时重算该候选，超过 0.003 仍回全类 Maa。颜色差 0.23、前二复核、全体竞争者、方向与拒识规则未放宽。缺失 Job、错误状态或非有限原生分数拒识。
- 生产未改 Fast/Full、CDP、CLI、Debug、输入权限、Quiz 及 maafw==5.16.1。未运行真实浏览器。离线 frame_id 仅驱动回放，不能授权，未以缓存替代本轮分类。

## 输入与对照

原始脱敏记录在 docs/evidence/LITE-05/screening-refactor/。校验两批本机索引、图片旁文件和终局旁文件。20+55+3 张各自唯一，2054×1071，共 144087823 字节。另含固定 PC 01、05、08、12、13、15。画像与牌值仅在本机处理。样本沿用上轮开发数据，没有独立盲测真值。

screening_probe.py 通过 git show 从任务基线临时加载原 Recognizer，调用保留的精确 screen。各路径在同一个所有者线程串行使用同一 Maa 图像服务，独立 Recognizer。首轮 84 图强制重定位。随后稀疏 02-0022/23、密集 01-0129/130、第四局 02-0041/42、过渡 02-0015/16 各两张，每张交替五轮，分类缓存逐次清空。每路径 124 次。比较座位与顺序、域和牌状态、牌码、摸牌分离、局部框和四边形、横置、方向、置信度。辅助函数复用 audit_replay 的 inventory、signature、compare、run。历史 audit_* 性能探针依赖旧模块级 screen，旧实验应在 0991f3a 重现。

CPU 为进程时间差，RSS 为调用后采样，非分配峰值。Fast 墙钟包含 PNG 解码和五域核验，不含硬盘读取、截图、Debug 发布和对照比较。OpenCV 1 线程，主对照 OpenBLAS 1 线程，Windows Core 5 220H。每组 n=10，最近秩 P95 与最大值相同。两阶段各用自己的旧版基线，不累加收益。

### P0 独立门槛

p0.json、p0-tests.log，91 项定向通过。84 图 2683 对象及所有热测比较零差异，Job 与全原生回退逐帧相同。密集组中位 694.5 → 469.8 ms，P95/最大 712.2 → 512.1 ms，CPU 中位 687.5 → 460.9 ms，RSS 最大样本 163.1 → 164.1 MiB。原版与 P0 构造 80.0/86.6 ms，含资源校验。资源替换、异常初始化关闭、图像不可写、分组隔离与损坏测试通过后才开始 P1。

### P1 三路门槛

**采用 P0+P1，Recognizer 默认 backend="matrix"。** 可在实例构造时选 cached 或 legacy 诊断，未新增 CLI 配置。p1.json 和 summary.json 为同轮三路，顺序均为旧版、P0、P0+P1。下表每格用斜线分隔三路。

|热组|Fast 中位 ms|Fast P95/最大 ms|进程 CPU 中位 ms|CPU P95/最大 ms|RSS 最大 MiB|
|---|---|---|---|---|---|
|稀疏|184 / 139 / 113|280 / 247 / 231|188 / 141 / 109|281 / 250 / 234|212.6 / 213.2 / 212.3|
|密集|704 / 484 / 353|821 / 583 / 435|703 / 477 / 344|813 / 563 / 438|214.6 / 214.6 / 214.7|
|第四局|566 / 382 / 287|576 / 483 / 341|555 / 375 / 281|563 / 438 / 344|218.0 / 215.8 / 217.3|
|过渡|68 / 60 / 55|79 / 62 / 68|70 / 63 / 47|78 / 63 / 78|218.3 / 217.3 / 218.2|

- 密集耗时精确中位 703.7 → 484.4 → 353.2 ms。P0 比旧版低 31.2%，P1 再比 P0 低 27.1%，整体低 49.8%。P95 比旧版低 47.0%。过渡组 P95 比 P0 增加约 5.4 ms，仍低于旧版。三张终局冷定位中位 214/190/194 ms，终局各图仍检出 5 个物体，其中 4 个未知，不是结算识别结果。
- 单次构造耗时 76.2/89.7/98.8 ms，RSS 增量约 0.41/1.50/5.33 MiB。进程内并存多个对照实例，RSS 不能用来推断单实例开销。每组 float32 矩阵、窗口缓存及输出共约 5.53 MiB，双组每实例约 11.1 MiB，首次访问才实际触页。双 worker 各自持有。
- 私图普通与过渡 75 张 2465 个对象、472 个 Unknown，额外方向 58，重试 63。终局 3 张 15 个对象、12 个 Unknown。公开图 203 个对象、10 个 Unknown。全部 2683 个对象和热测的逐项差异为 0。包含白板、赤五、1s/8p、横置。未知不算识别成功，不能推导真实正确率。
- 84 图固定预筛 2686 次，2676 次通过矩阵路径，10 次近并列整组回退（0.37%）。11258 个非正或近零的候选单独精算，可与整组回退重叠。全类 Maa 回退 11 次（私图 9、公开图 2），三路每帧一致。密集每帧 Job 中位 134，最大 136，其他组亦无 Job 差。precision.json 的 96696 个固定分数与原 OpenCV 最大绝对差 4.33e-6，按分数排序前二未变。此处不计未改动的模糊复筛，故与旧审计的 99252 口径有别。仅是本机观察到的误差。
- 首版整块乘法遇到默认 16 线程 CPU 中位 586 ms，高于 P0 的 453 ms，记录于 initial-blas.json。改用分块后再走完整三路对照。threads-*.json 由 threadpoolctl 读取 OpenBLAS 0.3.34.237.2。全部逻辑 CPU 可用、BLAS 1/4/默认 16 线程时，P1 密集中位 347/352/348 ms，最大 365/423/395 ms，CPU 中位 344/344/336 ms。额外仅限测试进程的 1 核/1 线程与 4 核/4 线程组合为 346/346 ms，均与 P0 输出一致。未测试其他物理 CPU 或 BLAS 实现。


### 竞争与发布压力

pressure.json 使用正式默认路径，独立 owner 创建 Fast 和 Full，在 01-0129、02-0041 同时从相同 PNG 开始。每种组合两张各五热轮，另有预热。Full 完成后才进入下一轮。Debug 在内存中发布 Fast JSON 和 PNG，不启动 HTTP，不含 Full 历史、网络或绘制。进程 CPU 仅统计 Fast 执行区间的所有线程，可能大于墙钟。

|Full / Debug|Fast 中位 / P95及最大 ms|发布中位 ms|CPU 中位 ms|RSS 最大 MiB|
|---|---|---|---|---|
|关 / 关|369 / 438|0|398|238.1|
|关 / 开|353 / 420|4.77|383|238.4|
|开 / 关|394 / 495|0|1578|261.0|
|开 / 开|419 / 509|4.62|1633|258.6|

48 次结果一致，两个线程分别 stop succeeded、released=true。Full 并发仍显著占用 CPU。当前样本不能证明开启 Debug 更快，也不能替代线上长期内存观测。按历史均值截图 1072 ms、发布 28 ms 加密集 353 ms 粗估约 1453 ms，未计浏览器竞争和在线时序差异。此前密集窗口仅约 0.22–0.26 Hz。**本轮实机 not_verified**。

## Windows 离线复现

仓库根目录。需要开发依赖、lite/majsoul、既有 OCR 模型与私图，保留基线 Git 对象。threadpoolctl 只供测试读取线程信息。每轮顺序执行，脚本会更新本地证据。独立 P0 实测属于其提交，在最终代码重跑 p0 可验证同等算法，但 Worker 默认构造已切换 P1。inventory.json 由最后一次探针写入，具体线程数见各文件。

~~~powershell
$env:PYTHONPATH='src;plugins;tests/majsoul'
$env:PYTHONUTF8='1'
$py='.venv/Scripts/python.exe'
& $py -m pip install --target .test-artifacts/screen-tools threadpoolctl
$env:PYTHONPATH+=';.test-artifacts/screen-tools'
$env:OPENBLAS_NUM_THREADS='1'
& $py tests/majsoul/screening_probe.py p0
& $py tests/majsoul/screening_probe.py p1
& $py tests/majsoul/screening_stress.py precision
foreach ($n in '1','4') {
    $env:OPENBLAS_NUM_THREADS=$n
    & $py tests/majsoul/screening_stress.py threads
    & $py tests/majsoul/screening_stress.py threads --cpus $n
}
Remove-Item Env:OPENBLAS_NUM_THREADS
& $py tests/majsoul/screening_stress.py threads
& $py tests/majsoul/screening_stress.py pressure
& $py tests/majsoul/screening_stats.py
$env:PYTHONPATH='src;plugins'
& $py -m pytest -q tests/majsoul
& $py -m pytest -q
.venv/Scripts/ruff.exe check .
.venv/Scripts/mypy.exe
Remove-Item Env:PYTHONPATH
& $py -m build --outdir .test-artifacts/screen-dist
& $py -m venv .test-artifacts/screen-wheel
.test-artifacts/screen-wheel/Scripts/python.exe -m pip install '.test-artifacts/screen-dist/browser_cli_agent-0.2.0-py3-none-any.whl[majsoul,lite]'
.test-artifacts/screen-wheel/Scripts/bca-majsoul-live.exe --help
foreach ($pic in Get-ChildItem tests/majsoul/data/pc -Filter *.png) {
    .test-artifacts/screen-wheel/Scripts/bca-majsoul.exe --image $pic.FullName --output ".test-artifacts/screen-results/$($pic.BaseName)" --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
}
~~~

## 下一次真实浏览器验证

使用已开启本机调试端口的 Edge 与用户自选人机牌局。在仓库根目录使用最新源码或本轮 wheel。先确认精确目标 ID，再替换下列占位符。默认不开 Debug。

~~~powershell
$env:PYTHONPATH='src;plugins'
.venv/Scripts/python.exe -m majsoul.live --list-targets
.venv/Scripts/python.exe -m majsoul.live --target '<精确Target ID>' --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
~~~

先测真实稀疏、密集窗口各至少 60 秒，再单独加 --debug-web 对照。每域以新 Frame 的真实五域核验为准，N/window_seconds 与 (N−1)/(t_last−t_first) 均须 ≥0.5 Hz。保留 P95、最大空窗、变化时延、CPU/RSS、牌值变化、漏读与 Unknown。换局、空画面不混入密集窗口。验证窗口稳定、stop/resume/quit、Debug 同源与端口关闭、原 Target 保留、双 Native released、CDP pending=0。不点击，无输入重试。此项、1A、Stage 3 仍待用户和架构主会话验收。

## 回归、清理和提交

- 最终生产实现 SHA 为 46b576d823710035a700f3670ee233ca4433e4d6。最后的证据和本报告另作提交，完整交付 SHA 由 git log -1 --format=%H -- docs/lite/LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md 读取，前台同步给出。
- targeted.log 为 121 passed。pytest.log 为 1211 passed、111 skipped、1 个既有 Quiz 重复标记 xfail，包含 Core、fixture、Quiz 离线回归。static.log 中 Ruff 通过，mypy 113 个文件，仅覆盖 src、plugins/example、examples。雀魂生产包没有全部纳入 strict mypy。
- wheel.log 记录 sdist、wheel、干净安装和在线入口 --help。六张 PC 图片均通过已安装 bca-majsoul 生成 annotated.png、state.json、report.md，全部 native_released=true。wheel-comparison.json 对照 fast-observer/paired.json 的未筛选侧，含副露和宝牌 60 组 224 个对象，按牌码、状态、框、方向、横置、置信度比较无差异。
- 清除了本轮 screen-dist、screen-results、screen-tools、screen-wheel 和冗余本地日志。107 个已跟踪资源未变。保留用户私图、模型及未跟踪 example.zip，不在本次提交中。
