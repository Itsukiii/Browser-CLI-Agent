# LITE-05 雀魂 Fast Observer 性能交接（离线检查点）

基线 f944867d027877b4a69f51951e46f93b7d597ba9，代码与证据 bd2706467770c720fa31524f33d82a4e5e4c88f5。下方补记同一版本两局实测。密集牌河未达标，尚未验收。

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

## 离线检查点时的待验项（后续进展见实机补记）

self.hand、players.self.discards、players.right.discards、players.opposite.discards、players.left.discards 在稀疏及密集窗口均为 not_verified，实局 N=0。待各采 ≥60 秒，以每域完成新帧核验数除以窗口秒数，逐域检查 ≥0.5Hz，记录间隔 median/P95/max、变更延迟、CPU/RSS、慢 Full 与 Debug 干扰。还需验证遮挡换局、旧任务迟到、stop/resume、退出及关闭失败、HTTP 释放、原 Target 保留和真人无闪烁。未启动点击或结算。

~~~powershell
.venv/Scripts/bca-majsoul-live.exe --list-targets
.venv/Scripts/bca-majsoul-live.exe --target '<精确Target ID>' --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json --debug-web
~~~

默认 CDP http://127.0.0.1:9341，Debug http://127.0.0.1:8765 。由用户与架构主会话后续验收。

## 2026-12-14 实机补记

实测 lite@68a8b94756dc4e244021de0de4ffac16f2a93bdf。上述在线命令增加 --scans 135，既有用户 Target，1369×714 CSS，DPR 1.5。Debug 开启。用户确认观察时窗口稳定，并告知进入第二局。未做输入操作。两局密集窗口均低于 0.5Hz，专项未通过。

原始证据见 docs/evidence/LITE-05/fast-observer/game-01/。frames.jsonl 保留每帧五域、时间、计数、来源、值变化标记，去除牌值。summary.json 记录各窗口每域明细和按秒滑动的 60 秒实际完成数。手牌、自己、右、对、左五域每帧同批发布。区间频率按 (N−1)/(末次完成−首次完成)，全窗按 N/(末次完成−上窗末次完成)，第一个窗口从扫描计时开始。完成使用 CLI complete_s，位于 Dashboard 发布后、终端输出前。另以各域 checked_at 独立计算。P95 用最近秩，未测网页实际绘制频率。

|场景与帧号|牌河检出范围|N / 秒|区间 / 全窗 Hz|间隔均值 / 中位 / P95 / 最大秒|
|---|---:|---:|---:|---:|
|首局稀疏 1–33|4–12|33 / 65.38|0.512 / 0.505|1.95 / 1.82 / 2.56 / 3.86|
|首局密集 50–78|23–67|29 / 117.62|0.243 / 0.247|4.11 / 3.82 / 6.76 / 7.09|
|第二局密集 108–133|27–63|26 / 117.31|0.220 / 0.222|4.54 / 4.46 / 6.13 / 6.95|
|全程含过渡|0–67|135 / 420.41|0.321 / 0.321|3.12 / 2.76 / 6.02 / 7.09|

首局从首次检出 24 张起，第二局从第 107 帧短暂回落后再次检出至少 24 张起，均保留其后波动。第 79–86、134–135 帧按过渡或识别不确定处理，未确认结算。第二局 87–109 的 65.68 秒包含从稀疏向密集变化，23 次完成，0.350 Hz。滚动 60 秒最少 10 次，最多 31 次。第 66–78 帧连续 13 次发布间隔超过 3 秒。稀疏窗口均值达标不代表持续达标。

|域|首局稀疏核验 Hz|首局密集核验 Hz|第二局密集核验 Hz|首局密集值变化后截图返回至核验中位秒|
|---|---:|---:|---:|---:|
|self.hand|0.513|0.253|0.220|1.23|
|players.self.discards|0.512|0.250|0.220|2.04|
|players.right.discards|0.512|0.248|0.221|3.06|
|players.opposite.discards|0.513|0.246|0.220|3.77|
|players.left.discards|0.512|0.244|0.220|4.35|

135 个不同 Frame，675 次核验全部重分类，未命中完全一致 ROI。上述延迟只统计相邻牌值列表变化时本帧 captured_at 到 checked_at，不含游戏事件到截图的等待。未独立标注真实出牌时刻与牌值。牌河整组完整性仍为 Unknown，检出数可回落，右河两段密集窗口分别累计 85、139 个未知牌对象（重复帧累计），不可将核验次数当准确率。

全程平均采集 1072 ms（截图 RPC 861 ms），Fast 识别 1828 ms，发布 28 ms。首局稀疏、首局密集、第二局密集平均五域 Job 为 43、96、109，原生模板耗时 120、496、580 ms，识别 741、2830、3049 ms。优先离线剖析逐牌预筛、重复模板校验、图像处理和 Full 竞争，不能将剩余耗时全部归因于单一原因。CPU 采样从开局约第 17 秒开始，进程累计 CPU 差除以墙钟差约 2.28 核，抽样 RSS 峰值 342.4 MiB。

debug.jsonl 抽查 70 份快照，均与 CLI 帧 ID、五域记录一致。Full 有未确认场景，未合并旧值。第 116 帧起的部分缓存原图在用户授权后导出本机，可能引入额外负载。close.log 两线程均 released=true，CDP pending=0。随后相同 Target 和 Debug 端口再次绑定成功。此为限帧自动退出，交互 stop/resume/quit 仍待专项验证。用户截图及完整业务 JSON 只存本机忽略目录，不进入 Git。

### 第三、四局与终局留样

用户授权后，在同一 Target 开始第二批采集，期间有关闭及重绑定间隙。临时本机脚本在 Dashboard.publish 中保存新帧原始 PNG 和识别 JSON，未改线上识别代码。game-02/ 包含 55 帧脱敏记录，174.70 秒，含换局及无手牌阶段，全窗 0.315 Hz。平均发布含写盘 65 ms，不能直接与第一批归因对比。第三局 1–17 帧仅 58.89 秒，含 15–16 帧手牌暂时未检出，未满足 60 秒窗口。第四局 22–43 帧 85.30 秒，全窗 0.258 Hz，区间 0.254 Hz。44–55 连续未检出手牌，采集脚本按上限退出，不能以此自动推断终局。双 worker 释放，CDP pending=0，8765 已无监听。

用户另行确认当前为终局后，单独使用 BrowserCaptureProvider 获取 3 帧并关闭连接，pending=0。人工核对第二张可见终局排名和四家点数，未开发或验收结算 OCR。两批合计 190 个 Observer 帧，额外 3 帧终局留样。仅本机 .test-artifacts/majsoul-private/ 保留 78 个不同的原始 PNG（2054×1071，共 144087823 字节，已验证 PNG 与 SHA-256）。rounds-01/ 为第一批缓存 116–135，rounds-02/ 为第二批 1–55，final-points/ 为单独留样及人工标注。前两目录有对应 index-01.jsonl、index-02.jsonl 索引。更早画面没有回溯原图。原图可能包含昵称、头像，未经脱敏不发布。
