# LITE-05 雀魂 Fast Observer 性能交接（离线检查点）

基线 f944867d027877b4a69f51951e46f93b7d597ba9，代码与证据 bd2706467770c720fa31524f33d82a4e5e4c88f5。按用户要求本轮止于离线测试。未取得真实对局验收结论。

## 对照结果

证据位于 docs/evidence/LITE-05/fast-observer/。baseline-domains.json 是早期诊断。paired.json 在同一进程对每张图先走全量 Maa 再走预筛，统计五域 tiles 调用之和，排除定位、解码与其他字段。末列来自独立干净 wheel 的 fast-offline.json，每张 PNG 输入一次 LiveWorker.fast_scan，模拟不同绑定，包含解码和定位，不含 CDP。均为单次测量，不能换算在线 Hz。

|PC|手牌加四河对象|五域 Job 前→后|五域 ms 前→后|wheel Fast ms|
|---|---:|---:|---:|---:|
|01|15|468→62|313→152|411|
|05|33|1152→100|1021→386|669|
|08|55|1980→110|1483→781|834|
|12|30|1116→62|1052→483|645|
|13|34|1260→70|1059→462|950|
|15|36|1368→76|1330→506|845|

01 到 08 多 40 个对象，端点差约 29.3→15.7 ms/对象，受旋转、回退和主机负载影响。08 含手牌 13、河 42。六图共 203 个五域对象，连同宝牌及副露共 224 个。60 组状态与逐对象牌值、状态、框、方向、横置、置信度差异为零，保留 17 个未知对象。wheel Fast 五域与全量也无差异。这里只证明样本一致性，未重新人工判定真值。

## 实现与风险

- candidate_screen.py / recognition.py 对所有非白板类别用归一化相关预筛，保留竞争者，前两名经 Maa 验证，沿用颜色、分数、间距与 1s/8p 重试条件。初版分数不一致直接拒绝使 01、05 各漏一个 0s，见 disagreement-trial.json。现差异超过 0.003 回退该裁片全量原生比对。复杂场景回退成本可能上升。
- fast.py 检查新图定位边缘、绑定、局况区及各域归一化像素。完全相同才记录 checked_unchanged，保留分类来源与年龄。换绑定、几何、控制代次或局况区变化清缓存。Fast 不推定完整场景，无输入权限。动态背景可能使每帧都重算。
- live.py / live_worker.py 两个单线程各自持有和关闭 Maa，Full 最多一个在途，间隔至少 10 秒，独立标注历史来源。Fast 不等待 Full 完成，但 CPU 竞争未测。停启代次、文档和几何检查避免跨绑定发布。Debug 客户端绘制四边形，不在 Fast 编码标注图。
- capture.py / geometry.py 保留截图前后检查和识别后复核，按帧关联计时，消除重复外围前测。此前独立无头 Edge 静态图诊断 edge-probe.log 有 6 个不同帧，平均截图 RPC 518.8 ms、PNG 处理 58.2 ms、前后几何合计 3.1 ms、采集 580.4 ms、发布 7.6 ms。双 worker released=true，CDP pending=0。此为早期静态页面，后五帧无变化，不能证明游戏性能。该测试实例已关闭。

## 验证与复现

Windows 仓库根目录，配置 MaaFramework 5.16.1、已校验的本地中文 OCR 模型与开发环境。

~~~powershell
$env:PYTHONPATH='src;plugins'
.venv/Scripts/python.exe tests/majsoul/fast_probe.py
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check .
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build --wheel --outdir .test-artifacts/fast-dist
~~~

1170 passed、111 skipped、1 既有 Quiz xfail。Ruff 通过，mypy 113 文件，仅 src、plugins/example、examples。首次无隔离构建缺 setuptools，标准隔离构建成功。新 venv 安装 wheel 的 majsoul,lite extras，离线 CLI 08 返回 76 valid、28 unknown（全字段口径），native_released=true，在线入口仅 --help。删除早期重复对照与静态页副本，忽略目录中的临时环境未提交。用户 example.zip 保持原样。

## 待实机

self.hand、players.self.discards、players.right.discards、players.opposite.discards、players.left.discards 在稀疏及密集窗口均为 not_verified，实局 N=0。待各采 ≥60 秒，以每域完成新帧核验数除以窗口秒数，逐域检查 ≥0.5Hz，记录间隔 median/P95/max、变更延迟、CPU/RSS、慢 Full 与 Debug 干扰。还需验证遮挡换局、旧任务迟到、stop/resume、退出及关闭失败、HTTP 释放、原 Target 保留和真人无闪烁。未启动点击或结算。

~~~powershell
.venv/Scripts/bca-majsoul-live.exe --list-targets
.venv/Scripts/bca-majsoul-live.exe --target '<精确Target ID>' --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json --debug-web
~~~

默认 CDP http://127.0.0.1:9341，Debug http://127.0.0.1:8765 。由用户与架构主会话后续验收。
