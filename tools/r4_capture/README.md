# R4.1 · 浏览器只读采集

## 图片格式与容量

图形采集台在开始前选择「图片格式」，一批固定一档。保留原分辨率。采集时显示本批平均 KiB/帧和按当前目标频率折算的 MiB/分钟，实际用量取决于画面和有效采样率。CLI 默认仍为 PNG。

|图形选项|CLI 参数|建议用途|本地样本约 MB/帧|
|---|---|---|---:|
|JPEG 95 高清（图形版默认）|`--format jpeg`|一般对局和事件时序|0.70|
|JPEG 90 省空间|`--format jpeg --quality 90`|长时间观察、粗筛动画|0.49|
|PNG 标准无损|`--format png`|像素标注、模板提取、阈值校准和准确率对照|2.59|
|PNG 快速无损|`--fast-png`|短时连续采样，保留完整像素，文件更大|3.43|

样本为 140 帧 2552×1314 的本地画面，按十进制 MB 统计。JPEG 用隔离 Edge 等尺寸回放、直接输出。快速 PNG 使用其中 16 帧交替对照。JPEG 有损，识别结果可能变化。特别是侧河、遮挡或小字，正式复核请用 PNG。不同批次的压缩档位请分开统计。

### 使用快速 PNG

在采集台「图片格式」选择「PNG 快速无损」，或运行下方命令。命令行默认格式就是 PNG，不能同时指定 JPEG 或质量参数。

~~~powershell
python tools/r4_capture/run.py --fast-png --hz 2 --seconds 120 --mib 1024
~~~

每张都是可单独打开的完整 PNG。采集器向浏览器请求 `optimizeForSpeed`，仍核验尺寸、CRC、解码、目标与前后页面几何。实测同一组 16 帧从平均 710 ms 降到 205 ms，RGB 逐像素一致。结果来自隔离静态回放，游戏中的实际帧率和卡顿还需实测。

按样本均值，2 Hz 采满 120 秒约需 784 MiB。原容量上限 512 MiB 可能在约 78 秒时先到，建议按需调高。高分辨率或复杂画面可能触及单张 12,000,000 字节或传输大小限制。此时会停止，不会自动切换到有损格式。可改选标准 PNG 后开启新一批。

## 命令行启动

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
|status|显示帧数、图片容量、平均每帧大小、预计每分钟用量及含暂停的平均频率|
|quit|结束并保留数据|

默认 2 Hz，首次开始起 120 秒（含暂停）、1000 帧、512 MiB 图片三项先到即停。保留 512 MiB 磁盘余量。单次只有一次截图在途，慢帧不排队补抓，设置频率不保证实际达到。暂停和退出可能需等待当前 RPC 结束。若截图或写盘失败请检查末条日志，异常关闭时以日志与文件哈希一致的帧为准。

--out 默认在仓库同级 R4-private 下，每轮单独建目录。整页可见区域可能含昵称、聊天等个人信息，请只选游戏页面，勿上传原图或敏感标记。PNG 和 JPEG 可用本分支 tools/majsoul_visualizer/run.py 加目录参数回放。回放时序以 events.jsonl 为准，不能用文件修改时间代替。

PNG 兼容 r4-capture-v1，JPEG 用 r4-capture-v2 和 .jpg 文件。config 和 frame 记录 format、quality、fast_png。fast_png 表示已向浏览器请求快速编码，旧日志缺省为 false。PNG 的 quality 为 null。JPEG 默认质量 95，可用 --quality 指定 1–100。直接保存浏览器字节，只有裁去滚动条时会再次编码并记录 crop_reencoded=true。按实际文件字节算 SHA-256 和容量。end.image_bytes 是图片总量，保留 png_bytes，容量结束原因分别为 png_limit 和 image_limit。

日志逐行记录设置、命令、帧、丢弃和结束原因。ms、start_ms、end_ms 是相对启动的单调毫秒，time 为 UTC 截图响应时间，interval_ms 为计划间隔，实际间隔取相邻 start_ms 差值。capture_ms 截止于截图返回，save_ms 单独记录文件写入、原子改名与哈希耗时。按 epoch 分段，勿跨暂停算连续窗口。帧含 SHA-256、DPR、缩放、截图 RPC 和解码等耗时。截图数不能直接作为五域核验数。工具不发送游戏输入，不自动识别或执行 R4 稳定性策略。
