# R1 牌面 OpenCV 精确复核 · HANDOFF

2026-12-17 · Saiosnal · offline_verified · Itsukiii/Browser-CLI-Agent

## 范围与入口

- base_sha 为 lite 的 90aae9cceb57119e58e98fb2c1c6f6292d6f87de。
- 实现 head_sha 为 de74baf5c2035a0ecc76dedd525db6b05659bc30。后续文档提交以 PR HEAD 为准。
- 原开发分支 perf/majsoul-r1，见 [PR #2 快照](https://github.com/Itsukiii/Browser-CLI-Agent/tree/8527c321423edd50c59628ce488c50eb22a86679) 和 [R1 独立增量](https://github.com/Itsukiii/Browser-CLI-Agent/compare/90aae9cceb57119e58e98fb2c1c6f6292d6f87de...8527c321423edd50c59628ce488c50eb22a86679)。后续集成见[开发进度](../saiosnal/README.md)。
- contract_version 为 tile-verification-v1。plugins/majsoul/recognition.py 的 Recognizer 与 live_worker.py 的 LiveWorker 新增关键字 tile_backend，默认 maa，显式传入 opencv 启用 R1。矩阵预筛参数 backend 保持独立。切换需重新建立 worker，避免跨后端复用缓存。
- tile_match.py 的 exact 接收 uint8 RGB 图像 80×56×3 和模板 72×48×3。只支持无掩膜字形。转 BGR 后执行 TM_CCOEFF_NORMED。峰值框为带 4px 边距字形坐标系的 x,y,w,h。负峰值按零分无匹配处理，输入无效、常量模板、非有限或越界响应导致该次分类拒识。
- 候选保留 code、score、status 与 job_id。新增 backend 和 valid，后者仅代表精确计算有效，不代表已接受类别。纯预筛 valid 为假。OpenCV 另带 peak_box、coordinate_space 和 elapsed_ms，job_id 为空。失败通过牌级 reason 报告。Maa 保留原作业检查。candidate_screen.py 和 classify 的常规及高斯重试按有效证据仲裁，分歧超过 0.003 时用选定后端全类复核。原有 0.68、0.055 和 0.23 不变。
- 未改 Fast 增量策略、OCR、按钮、几何、浏览器截图及输入。即使 R1 Fast 的原生匹配调用降为零，LiveWorker 仍初始化并关闭 Maa。尚未实现跳过精确复核的可选策略。

## 复现

使用项目 majsoul 和 dev 依赖。测试需保留仓库原有 docs/evidence 和模型清单。提供 BCA_OCR_MODEL 英文模型路径，性能对照另传本地中文模型目录。工作目录与临时目录分开。以下命令在仓库根目录运行，最后两行在隔离工作目录中执行。

~~~powershell
python -m pytest -q -m "not browser_integration" --tb=short
python tools/majsoul_visualizer/run.py --opencv --check
$root = $PWD.Path
$env:PYTHONPATH = "$root/src;$root/plugins"
$env:OPENBLAS_NUM_THREADS = "1"
# 先将 $ocr 指向中文模型目录，$scratch 指向独立临时目录
Set-Location $scratch
python "$root/tools/majsoul_visualizer/compare_r1.py" $ocr --rounds 5 > measurements.jsonl
~~~

## 实测

同机 i7-13700H，Python 3.12.4，OpenCV 4.14.0，NumPy 2.5.5，OpenCV 和 OpenBLAS 各 1 线程。基线提交 tests/majsoul/data/pc 的 01、05、08、12、13、15 六张 PNG，来源见同目录 sources.json。交替先后顺序五轮，每个后端每轮独立初始化，微基准和单牌各重复 20 次手牌一索，Fast 与 Full 各顺序处理 6 帧，含 PNG 解码，不含初始化、清缓存和渲染。Full 含 OCR。共 520 条[原始计时记录](../../../evidence/LITE-05/r1/measurements.csv)，每对首次运行是参考，差异看第二次。下表为毫秒，CPU 为平均进程毫秒，RSS 为各次结束时采样最大 MiB。

|路径|后端|P50|P95|max|CPU|RSS|
|---|---|---:|---:|---:|---:|---:|
|单候选|Maa|0.656|0.897|1.314|0.78|307.65|
|单候选|OpenCV|0.140|0.279|27.149|0.00|307.80|
|单牌|Maa|4.095|4.740|5.473|4.06|311.88|
|单牌|OpenCV|2.578|3.244|3.704|2.81|312.16|
|Fast|Maa|374.42|480.95|491.50|370.83|332.91|
|Fast|OpenCV|320.32|424.83|446.20|330.21|334.32|
|Full|Maa|1375.56|1958.97|4991.21|3235.94|493.78|
|Full|OpenCV|1292.73|1842.52|1871.16|3134.38|477.34|

微基准 CPU 计时粒度不足，零值不能解释为零成本。保留 OpenCV 27 ms 和 Maa Full 4991 ms 离群值。五轮 Fast 原生作业 1910 → 0，Full 4290 → 870。十次 worker 释放均成功。Fast 中位下降 14.45%，Full 下降 6.02%。小样本不外推到在线帧率。

- 每轮每条路径 203 个五域检测结果，10 个 Unknown。五域牌码、状态、方向、横置、四角及分类来源一致，输出置信度最大差约 0.00000185。此结论不覆盖完整 HUD 或所有候选分数。两个手牌赤五索的低分第二候选改变，不能声称完整 Top2 等价。
- 另以本地 140 帧哈希校验归档做双后端 Fast 顺序回放。4733 次检测，985 次 Unknown，最终牌码、状态、方向、四角和分类来源零变化，两张拒识牌的低分候选排序不同。私图、哈希索引、逐帧结果均不上传。
- 其中 26 帧按此前 AI 转录的五域位置比对，标注等级 unverified，非独立人工真值。1314 个可配对结果中读对 995 个，另有 57 次漏配。排除白板后两个后端均有 1114/1246 个已配对目标进入前二。没有证据表明 R1 能改善几何分割或遮挡。
- tests/majsoul/test_tile_match.py 与 test_semantic.py 覆盖非法形状、空白、非有限分数、负峰值、色差、阈值、竞争间距、复核失败、全类回算、实际高斯重试、赤五与模板库。可视化 --opencv --check 通过 6 帧 203 牌，原生释放成功。8 个变更 Python 文件通过 Ruff 检查与格式检查。

## 交接请求

integration_request 请在上述实现提交审查两种后端的有效性和拒识，运行可视化检查并核对赤五索候选。R2 若使用不同尺寸或 mask，需要单独约定契约再接入。建议继续保留默认 Maa，待更多独立标注和实机证据后再决定切换。review_reply 待 PR 审查。未运行真实 Edge 五域频率、遮挡与非侵入性验收，未申请正式 1A 或 Stage3 裁决。

## 回归记录与收尾

初跑沙箱阻止模拟回环，改在允许回环的临时副本执行。初次完成的 19 项失败包括临时目录层级和未复制的 Quiz 证据。修正环境后，最终隔离回归 1296 passed、2 failed、1 skipped（缺 winpty）、1 既有 Quiz 重复标记 xfail、64 browser_integration deselected。两项失败均为隔离目录缺 zoom80 或 candidate-b-corrected 的 PNG。在完整仓库执行以下两项均通过，合计分批通过 1298 项。未修改 Quiz 代码或证据。

~~~powershell
python -B -m pytest -p no:cacheprovider -q tests/lite/test_quiz_click_gate.py::test_pinned_evidence_allows_only_approved_groups tests/lite/test_quiz_controlled_probe.py::test_controlled_fixed_gate_and_semantics
~~~

所有原生测试与回放串行运行，临时副本由启动器回收。仅交付公开样本的匿名测量表和本地归档的汇总数据。实现提交后工作区仅新增本交接文档。
