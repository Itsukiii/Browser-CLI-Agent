# LITE-05 · 高 DPR 截图与五域性能交接

基线 lite@a8d848a8c33b6afdc7a905f534e1817509534770。生产及单测 879f2053cfc4bc8bc6483d45b15a0619bbcca305。交付 SHA 由前台回报，可用 `git log -1 --format=%H -- docs/lite/LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md` 复核。单主 Agent 在本机离线执行。**新版现场未测，旧现场未达到五域各自 0.5 Hz，1A 与 Stage 3 待裁决。**

## 现场复核

live-river 下为 index.jsonl、log.txt、metrics.txt、采集和统计脚本、56 对 PNG/JSON。122181732 字节 PNG，2298×1227，DPR 1.5。逐张校验哈希、PNG verify/load、独立 Frame、时间和五域来源。56/56 完成处理，55/56 发布。采集脚本在 fast_scan 返回前写图和状态；退出时第 56 帧已落盘，CLI 未发布，最后日志为 quit、双 released、pending=0。该帧仅作回放，未推断缺失的发布计时。37–55 含过渡和结算，未纳入正常桌面或自动结算验收。

|窗口|帧数|首末完成跨度 s|N/含首帧周期窗口 Hz|(N−1)/跨度 Hz|周期间隔中位/P95/最大 ms|
|---|---:|---:|---:|---:|---:|
|1–15 稀疏|15|30.724|0.442|0.456|2123 / 3054 / 3054|
|16–36 密集|21|62.842|0.324|0.318|3190 / 4242 / 4958|

每个域 N 相同。按 checked_at 独立复算如下，列顺序为手、自、右、对、左。域耗时含 Native，单位 ms。

|域|稀疏 Hz|密集 Hz|密集均值 / 中位 / P95 / 最大|密集 Native 均值|累计 Job|
|---|---:|---:|---|---:|---:|
|手|0.4591|0.3225|604 / 580 / 1000 / 1093|266|988|
|自|0.4588|0.3231|139 / 126 / 246 / 356|37|128|
|右|0.4585|0.3201|111 / 64 / 228 / 593|28|90|
|对|0.4578|0.3191|183 / 186 / 313 / 355|51|164|
|左|0.4555|0.3181|503 / 475 / 959 / 1053|249|798|

稀疏平均截图 1144 ms、识别 827 ms、38.13 Job。密集最慢十帧依次为 35、32、31、33、27、28、23、26、34、30，最慢 4957 ms。密集现场平均单帧 3085.36 = 截图 1208.14 + Worker 解 PNG 230.82 + Fast 1550.85 + 其余 95.55。最后一项包括识别后额外几何核验、私图与状态写入、调度、序列化等未独立测量项，Debug 关闭，publish 仅 0.003 ms；CLI 实际输出在记录完成时间之后。首末间隔均值 3142 ms 排除了第一帧周期，不能用两个口径的差额推算单项耗时。

## 按现场成本排序的三处瓶颈

1. 截图 1208 ms。前测 37.8、Page.captureScreenshot RPC 911.8、校验及后处理 227.4、后测 29.6，余量含包装和等待。layout/runtime 已计入几何，不重复相加。截图后 Core 加载与 Worker 解码重复，消去第二次解码理论上限约 231 ms/帧，需扣除 RGB 复制。独立旧版重放密集均值 base64 3.7、头部/CRC verify 1.4、load 41.5、RGB 导出 5.6、独立 Worker 解码 51.4。现场未细分这些子项，不能直接替换。代表帧本地模拟 1300×650 CSS 裁切含校验与重编码中位 198 ms，capture_region 仍先全屏传输。真正减少远端像素须另测浏览器端 clip 或编码策略；本次未改 CDP 参数、视口或几何次数。clip 有尺度、可见区与闪烁风险，独立 Edge 证据前不进入 Core。
2. 手牌 604 ms。21 帧全部整域重新分类，前二 556 次、分歧回退 432 次（12×36），无额外方向或模糊补偿。原图序列 12→13 分离尾牌后变 13 张、14 仅检出 11 张、15 恢复 14 张；26–28 值序列不变仍有局部变化，不能据此断言真实摸打事件。281 次槽位中 239 次同索引框与角点不变，21 次框变、16 次仅角点变、5 次超出上帧长度。仅对完整校正牌面逐字节吻合的已接受对象复用，198/281 命中，消去 428 Job；现场 Native 即使全消去也至多约 266 ms。高光变化仍会触发重检与全类回退。
3. 左河 503 ms。前二 310、额外方向 4、模糊 16、全类回退 468；自/右/对河仅前二。NOT_FOUND 是候选无命中，不是 Native 执行异常。左河 9 次局部复核、9 次追加、2 次重同步（23 形状变化、29 多枚缺失）、1 次可见尾部撤销。206 框中同序框及角点不变 107，框变 23，仅角点变 65，新增槽位 11；只沿用 51。亮度和厚度导致的角点抖动仍保守处理。第 32 帧人工观察左家第二列确有横置牌，47×37 框高宽比 0.787，旧 0.8 规则误走普通方向。23–36 独立按 0°/180° 对照，前者约 0.897–0.908，后者最高约 0.316。修正后节约 440 Job，左河现场 Native 总量上限约 249 ms。不能把这三项理论上限当实测收益。

五域旧版离线探针逐帧核对现场检出、拒识、旋转和 Job。密集平均手/左河分割 2.89/1.66、透视 2.25/0.71、符号 8.52/2.95、矩阵筛选 26.13/16.62、Maa 37.65/28.57 ms。为带探针的包含计时，不能与现场或父调用相加。全 56 帧游戏矩形 (59,0,2181,1227)，占 94.9%，归一化 resize 加一致性校验约 4.5 ms。旧 1368×714 代表矩形 (50,0,1269,714)，占 92.8%。归一化密集手牌中位均 75×119，左河 60×31 与 59×30。旧低分辨率现场 0.343 Hz、611 ms 截图、2056 ms 识别、180 Job，算法与环境不同，不作 A/B。

## 三处生产改动

- src/bca/core/browser/capture.py 增加 capture_rgb，返回同一次解码的冻结 CapturedRGB(Frame, bytes)。无全局缓存。原 capture/capture_region 返回值、12 MB、16 MP、CRC、完整解码、滚动条裁切、几何/文档/会话守卫保留。plugins/majsoul/live.py 将同一对象交给独立 Fast 和 Full owner。live_worker.py 以只读 NumPy view 取像素，直接传普通 Frame 仍可解 PNG。保留原 PNG 用于 Debug。单个高 DPR RGB 持有约 8.07 MiB，Full 在途可能与下一帧重叠。
- fast.py 的 HandCheck 以相邻同序号、同框及四角、完全相同的透视 RGB 为复用条件。重新计算手牌顺序、间隙、完整度、checked_at 和当前来源。分类时间、候选及 source_id 保持原帧。换序、遮挡、形状变动、非 valid 槽位重识别。整域像素完全相同保留原捷径。会话、控制代次、局况、几何、超时及异常失效继续生效。
- recognition.py 在 PC 左河宽 40–51、高 35–45 且 h/w ≥0.75 的窄框补入双方向竞争。原有角度歧义拒绝、0.68、0.055、颜色 0.23、0.003 全类回退、模糊补偿和四河稳定前缀机制保留。无点击或输入权限。
## 对照与限制

原版用 git show 加载基线 fast、recognition、capture。高 DPR 56 张每轮按原始时间戳顺序推进，无 sleep，5 轮每帧交错交换新旧先后。首轮另跑只改方向的 angle，以及历史 62+78 私图和六张公开 PC 图，各一次。旧私图检查本地索引或配套元数据 SHA，公开图按文件独立绑定。OpenCV 单线程，同进程持久 Maa 5.16.1。total 从离线 base64 字符串开始，含 PNG 后处理、Worker 取 RGB、五域，不含浏览器 RPC、几何、磁盘和 Full。scan 为 Worker 取 RGB 加 Fast，生产解码成本移入 post，故应同时看 total。

|密集组|旧中位 / P95 / 最大|新中位 / P95 / 最大|
|---|---|---|
|total ms|293.0 / 336.9 / 389.4|188.7 / 254.9 / 326.6|
|post ms|45.0 / 54.9 / 79.9|49.7 / 59.6 / 97.8|
|scan ms|244.1 / 289.6 / 332.4|136.9 / 192.5 / 264.4|
|Fast ms|194.5 / 237.7 / 276.9|136.9 / 192.5 / 264.4|
|进程 CPU ms|281.3 / 328.1 / 390.6|187.5 / 234.4 / 312.5|
|Job|126 / 142 / 148|70 / 92 / 106|

密集 total 中位下降 35.6%，P95 下降 24.3%。平均 103.24 → 只改方向 82.29 → 全部 61.90 Job，降低 40.0%。左河 798 → 358，手牌 988 → 560，另三河不变。平均 post + 解码由 97.19 降至 51.14 ms。采样 RSS 中位约 281.5 → 289.0 MiB，进程峰值 421.4 MiB，包含两版引擎、额外对照与加载历史图。稀疏 total 中位 196.2 → 111.1 ms，Job 均值 38.13 → 20.93。旧小图密集单轮 total 中位 188.7 → 137.5 ms，Job 65.69 → 51.15。29–35 单独七帧 Fast 中位 159.4 ms，每帧并发 Full 191.8 ms，Debug 内存发布约 4 ms，双线程各自释放。未测 HTTP 真实客户端、游戏 CPU 和切换焦点。

对照共 202 图 6627 对象。逐对象核对原分类来源、时间及当前帧；新路径与无手牌槽位复用的方向修正版相比，牌码、状态、置信度、顺序、框、四角、横置、方向、摸牌分离标志差异为零。对旧版仅 23–37 左河可见序号 7 有差异，均从 Unknown 改为同一张横牌，安装包目检对照 15/15，一张牌重复观测，非独立盲测。密集 16–36 手牌 Unknown 保持 5/281，左河 56/206 → 42/206；37 为过渡，未加进密集收益。旧小图左河仍 139/254。不能推断完整牌局准确率，结算亦未验收。

证据在 docs/evidence/LITE-05/high-dpr/。live.json 有逐帧现场字段、分窗、逐域统计与各窗口最慢十帧；offset 是相对 captured_at 的核验延迟秒。第 56 条 timing 为 null。profile.json 的 ms 数组为旧 Worker 解码、缩放加比对、base64、verify、load、RGB 拷贝；by_domain 为旧代码单域 cProfile。paired.json 含交错数据，域顺序同上，域内为检出、Unknown、Job、沿用、检查 ms、Native ms、旋转。diff 为对旧版差异，cache 为对 angle 差异。summary.json 与 live.json 分布按平均、中位、P95、最大排列，P95 取向上整位。pressure.json 为独立竞争与释放记录。inventory.json 单指旧 78 私图。Frame 封装、队列等待、额外 measure_geometry、私图保存和终端写入各自现场耗时未单独测得。

## 实跑与复验

~~~powershell
$py='.venv/Scripts/python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONPATH='src;plugins;tests/majsoul'
& $py tests/majsoul/dpr_probe.py
& $py tests/majsoul/dpr_bench.py
& $py tests/majsoul/dpr_stats.py
& $py tests/majsoul/dpr_pressure.py
& $py -m pytest -q tests/majsoul tests/core/browser tests/lite
& $py -m pytest -q
& $py -m ruff check .
& $py -m mypy
Remove-Item Env:PYTHONPATH
& $py -m build --outdir .test-artifacts/dpr-dist
& $py -m venv .test-artifacts/dpr-wheel
$w='.test-artifacts/dpr-wheel/Scripts'
& "$w/python.exe" -m pip install '.test-artifacts/dpr-dist/browser_cli_agent-0.2.0-py3-none-any.whl[majsoul,lite]'
& "$w/python.exe" -m pip check
& "$w/bca-majsoul-live.exe" --help
foreach($pic in Get-ChildItem tests/majsoul/data/pc/*.png){
    & "$w/bca-majsoul.exe" --image $pic.FullName --output ".test-artifacts/dpr-results/$($pic.BaseName)" --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
}
~~~

定向 682 passed、70 skipped、1 xfail；全量 1243 passed、111 skipped、1 历史 Quiz 重复标记 xfail。覆盖损坏、CRC、体积、尺寸、裁切、取消及页面变动，Mock CDP 控制代次 stop/resume 丢弃在途帧；无真实 Edge/Quiz 新验收。Ruff 通过，现有 strict mypy 113 文件，不覆盖全部雀魂模块。隔离构建通过，干净 wheel 六图 annotated.png/state.json/report.md 非空且 Native 全释放。清理本轮 dpr-dist、dpr-wheel、dpr-results 及中间日志，保留原始本地私图、索引、模型、用户未跟踪 example.zip。未交详细牌码、昵称、头像或 Target。

下次在相同 DPR/视口先关闭 Debug 和逐帧磁盘保存，手动选定唯一 Target，稀疏与密集各至少连续 60 s；统计每域两个频率口径、最长空窗、Full 干扰和异常，复查 stop/resume/quit、真人窗口稳定及双释放。再开 Debug 做对照。旧本地 run.py 截图钩子依赖旧参数，勿原样运行；新钩子须从 sample.frame 取 PNG 并核对发布记录。若沿用现场截图与其他均值，剩约 696 ms 供 Worker 与新增复制，离线结果不能替代该预算实测。下一优先级为浏览器 RPC 独立非侵入对照与动态手牌分歧回退。
