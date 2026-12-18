# R4.1 · 浏览器只读采集

使用 Python 3.12+ 和仓库基础依赖。无需 Maa、OCR 模型或识别工作线程。未开调试端口的普通网页无法直接连接。已有本机 CDP 浏览器时复用端口，避免同时运行其他采集器。若没有，可在 PowerShell 启动独立 Edge 配置，由玩家自行打开游戏。

~~~powershell
& "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9341 "--user-data-dir=$env:LOCALAPPDATA\BCA-R4-Edge"
python tools/r4_capture/run.py --hz 2 --jitter 10 --seconds 120 --mib 512 --frames 1000
~~~

端口仅供本机使用，不要开放到网络。独立配置保留登录状态，采集结束后自行关闭该浏览器。工具只断开连接。用 --port 改端口，--list 查看域名和 ID，用 --target 指定精确 ID。默认等待选择序号和 start。--auto 需配合 --target，连接成功即采集。页面导航、连接失败或文档改变时停止，不自动改绑。多张同域标签页建议先关闭无关游戏页。

|回车执行|用途|
|---|---|
|start / resume|开始或恢复|
|pause / stop|暂停并丢弃当前在途帧|
|hz 4|设置目标频率，0.1–30 Hz|
|jitter 10|在周期间隔上加 ±10% 均匀抖动，范围 0–50，默认 0，--seed 默认 42|
|mark 宝牌翻开|写入控制台事件和前一帧序号，人工按键时间不代表真实事件起点|
|status|显示帧数、PNG 容量及含暂停的平均频率|
|quit|结束并保留数据|

默认 2 Hz，首次开始起 120 秒（含暂停）、1000 帧、512 MiB PNG 三项先到即停。保留 512 MiB 磁盘余量。单次只有一次截图在途，慢帧不排队补抓，设置频率不保证实际达到。暂停和退出可能需等待当前 RPC 结束。若截图或写盘失败请检查末条日志，异常关闭时以日志与文件哈希一致的帧为准。

--out 默认在仓库同级 R4-private 下，每轮单独建目录。整页可见区域可能含昵称、聊天等个人信息，请只选游戏页面，勿上传原图或敏感标记。PNG 可用 tools/majsoul_visualizer/run.py 加目录参数回放。回放时序以 events.jsonl 为准，不能用文件修改时间代替。

日志 r4-capture-v1 逐行记录设置、命令、帧、丢弃和结束原因。ms、start_ms、end_ms 是相对启动的单调毫秒，time 为 UTC 截图响应时间，interval_ms 为计划间隔，实际间隔取相邻 start_ms 差值。按 epoch 分段，勿跨暂停算连续窗口。帧含 SHA-256、DPR、缩放、截图 RPC 和解码等耗时。截图数不能直接作为五域核验数。工具不发送游戏输入，不自动识别或执行 R4 稳定性策略。
