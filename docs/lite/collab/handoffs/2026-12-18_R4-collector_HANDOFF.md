# R4.1 控制台采集工具 · 2026-12-18

原开发分支 tools/r4-collector，base_sha 19b073da751b9438f28bf71394294451cfe201e1，R4 实现 head_sha d789571681190e09210fc100855ef8b7f52653da。2026-12-19 汇入 [dev/saiosnal](../saiosnal/README.md)，见[联合交接](2026-12-19_saiosnal-integration_HANDOFF.md)。

## 2026-12-19 · R4 Desk 快速 PNG

本次只推进快速无损 PNG。已 fetch 核对 origin/lite。GitHub API 查询 PR 时限流，改用 git ls-remote 比较三个 PR 的分支头，R1、R2-G 与本次改动无重叠。

- src/bca/core/browser/capture.py 的 BrowserCaptureProvider 新增仅限关键字的 `fast_png: bool = False`。仅显式开启时才在 Page.captureScreenshot 上附加 optimizeForSpeed=true。capture、capture_rgb 和 capture_region 共用此路径。默认 CDP 参数、像素上限、12,000,000 字节限制、CRC 与完整解码、几何与文档校验不变。未改生产消费者的默认配置或输入路径。
- tools/r4_capture/run.py 提供 `--fast-png`，拒绝与 JPEG 或质量参数组合。每帧仍是独立 PNG。r4-capture-v1 日志 config 和 frame 添加 fast_png 标识请求的编码模式，frame.save_ms 单列写盘和哈希。旧日志缺省视为标准 PNG。Desk.cs 下拉框新增 PNG 快速无损，原 JPEG 95 仍为默认。[操作与容量建议](../../../../tools/r4_capture/README.md)。

### 隔离对照

用免安装运行时 Python 3.12.10、Pillow 12.3.0 和独立无头 Edge 144.0.3719.82，在本地静态测试页等尺寸显示 2552×1314 原始截图，DPR 1。按文件名排序，从第 5 张起每隔 9 张取一张。两档预热后交替先后顺序，每档每图调用一次 record，单次总时间从进入 record 至返回，含写盘、哈希和内存日志。32 帧均核验原图 RGB、文件字节数、SHA-256、模式、视口与无 .part 残留。16 对均为快速 PNG 耗时更低。

|模式|截图 RPC 均值 ms|解码校验均值 ms|写入与哈希均值 ms|单帧总均值 / 中位 / P95 ms|平均 MB|
|---|---:|---:|---:|---:|---:|
|标准 PNG|647.56|54.66|4.49|710.08 / 734.92 / 766.73|2.599|
|快速 PNG|156.70|37.46|6.88|204.56 / 205.94 / 223.26|3.426|

按抽样顺序保留单次总耗时原始值（毫秒），不附私图、账号或目标信息。16 个样本的最近秩 P95 为该组最大值。

~~~text
标准 763.46 724.84 749.06 735.54 739.47 693.07 726.88 740.63 725.22 624.31 751.95 421.56 766.73 716.68 734.31 747.55
快速 222.89 192.15 195.50 216.94 210.82 199.22 203.96 198.79 218.68 223.26 219.96 135.34 207.92 221.81 203.23 202.58
~~~

另用前六个抽样画面在独立测试页每 400 ms 轮播，目标 2 Hz。连续采 24 帧，实际 1.9732 Hz，平均 capture_ms 203.58，最大间隔 516 ms，84,621,977 字节，六张源图均有覆盖。另设 8 MiB 上限，写入 2 帧共 7,090,808 字节后以 png_limit 停止。两批逐像素匹配源图，CDP pending 归零。这些结果不能代替实际游戏的前台流畅度、长时帧率和高 DPR 复验。

### 测试和交付

- `python -B -m pytest -p no:cacheprovider -q -m "not browser_integration" tests/core/browser tools/r4_capture/test_record.py`。首轮 272 通过，1 项 30 ms 模拟连接测试 test_http_timeout_redirect_and_retry_after_partial_failure 超时。未调整超时或代码，单项复跑通过，随后整组 273 通过，4 项需要外部 CDP 的测试未选。Ruff check、format --check 和 mypy 对 capture.py 的检查通过。
- 首次命令行编译因 csc 相对路径解析失败，改用绝对源文件路径成功。WinForms 测试副本只改本机测试页地址、端口并注入测试动作，快速 PNG 的暂停、标记、调频、继续、最小化、保存共 9 帧，另三档各 3 帧。格式、字节、哈希和两档 PNG 的 RGB 一致性通过。
- 本地 R4-Desk-FastPNG-Win64.zip 共 249 个文件，SHA-256 为 `d5720981a69579d3e1e3f55661a39063f08b6c02d61b02b9c38752b911e13f0f`。以原 Compact 发行包为基础，只替换采集台程序、采集脚本、capture.py 及说明。已验证 ZIP 完整性和每个文件，无用户数据。E 盘测试副本和临时配置已清理。
- 下一步用实际对局复核快速 PNG 对前台的影响，并检查更大画面是否遇到单帧及消息上限。保留默认设置，未推进差分存储。

## 2026-12-19 · R4 Desk Compact

用户在原版采集台做了首轮实测，反馈有轻微卡顿，希望保留画质并减小体积。单批原版日志持续约 120 秒，目标 2 Hz，实际 140 帧，capture_ms 平均 840.4 ms，其中 screenshot_rpc_ms 672.3 ms、png_validate_crop_ms 160.4 ms。原图均通过原日志 SHA-256 复核。Git fetch 连接重置后，通过 GitHub API 核对 lite 与远端分支头，已知开放 PR #2、#3 无本工具重叠改动。

### 实现边界

- tools/r4_capture/run.py 新增采集器专用的 `--format jpeg --quality 95` 选项，直用 Page.captureScreenshot 的 JPEG 编码。保留指定页面、采集代次、单请求、前后几何与文档核验、超时、大小和完整解码校验、暂停在途丢弃、磁盘余量。带滚动条时按可见内容裁切再编码并记 crop_reencoded。没有修改共享 Core 或游戏识别、执行链路。CLI 默认仍为 PNG。
- JPEG 批次用 r4-capture-v2，文件为 .jpg。设置和帧含 format、quality，新增 jpeg_validate_crop_ms 和 end.image_bytes，按落盘字节计量和计算哈希。JPEG 容量到限为 image_limit。PNG 的旧字段及 png_limit 保留。详见[使用说明](../../../../tools/r4_capture/README.md)。
- Desk.cs 提供 JPEG 95、JPEG 90、PNG，默认 95，实时展示均帧用量和按目标频率折算的每分钟用量。tools/majsoul_visualizer/server.py 兼容 .png、.jpg 和 .jpeg，校验格式并按实际类型返回图片，保留原路由和归档校验。

### 实测结果与复核方法

本地真实画面 2552×1314。隔离的无头 Edge 静态页逐张等尺寸显示，DPR 1，等待图片解码与绘制后交替请求两档 JPEG。先从第 6 张起每隔 14 张取样 10 张，Edge 回放 PNG 的 RGB 与源图完全一致。全量对照用源 PNG 和两档浏览器输出。每帧单独重建 FastRecognizer，LiveWorker.fast_scan 读取手牌、四河牌码序列，含未知值和数量变化。原图与 JPEG 按同帧同域同索引核对，短序列用缺项补齐。已清理临时画面和测试浏览器配置，未上传私有数据。

|档位|140 帧图片字节|每帧 MB|较原图节省|平均 RGB PSNR|五域牌码序列完全相同的帧|
|---|---:|---:|---:|---:|---:|
|原 PNG|362870681|2.592|基准|基准|140|
|JPEG 95|97937685|0.700|73.0%|42.35 dB|124|
|JPEG 90|68542411|0.490|81.1%|40.84 dB|118|

两档手牌均 1638/1643 位置输出相同。四河 95 档 1060/1078，90 档 1055/1079。相同项包括双方均为未知。95 档仍有 16 帧出现差异。未用人工真值判分，不能推导准确率。正式标注、模板、阈值与精度回归需保留 PNG。隔离回放 JPEG 95/90 平均截图 RPC 为 71.8/64.5 ms，无头静态页与实战负载不同，不能据此宣称游戏内提速。下一步请求实机复核前台卡顿、有效频率及横置、遮挡等敏感区域。

### 测试和包

- `python -B -m pytest -p no:cacheprovider -q tools/r4_capture/test_record.py` 17 项通过，含 JPEG 容量、哈希、破损、导航、重绑、几何变化与裁切。Ruff check 和 format --check 通过。
- WinForms 测试副本替换网址和端口，连接独立 Edge 本机测试页。JPEG 95 完成暂停、标记、调频、最小化、结束共 8 帧，JPEG 90 和 PNG 各 3 帧按上限结束。解码、哈希、字节计数均通过。本分支回放工具 --check 通过混合三图 102 牌，原生资源已释放。尚未做全仓回归和新版本真人对局体验复验。
- 在旧版干净运行时基础上更新采集脚本、WinForms 可执行文件、说明，保持免安装版默认输出到 Data。R4-Desk-Compact-Win64.zip 249 个文件，ZIP 校验通过，无用户图片、日志或浏览器配置。SHA-256 为 `a4651a9d142fbc0ec10a25fe9529737cc7b06d5877396d3b178b2408a3166638`。包仅在本地。

## 2026-12-18 · 初版

[操作说明](../../../../tools/r4_capture/README.md)。tools/r4_capture/run.py 复用 BrowserCaptureProvider，单目标单请求，r4-capture-v1 输出 PNG 和 events.jsonl。独立于 R1/R2-G，不执行输入或调度决策。start.cmd 为 Windows 入口。

python -B -m pytest -q tools/r4_capture/test_record.py 在允许本机回环的环境中 7 项通过，沙箱内 asyncio 停滞。Ruff 通过。隔离 Edge 动态测试页从 2 Hz 暂停后调至 4 Hz、10% 抖动，标记后恢复共 10 帧，暂停期无落盘。自动模式限 3 帧后停止，13 张图片哈希均已核对。测试数据已清理。

尚未验证真实牌局吞吐、前台干扰和稳定窗口。下一步在授权对局中先采短片段，检查时间轴和隐私。请复核日志字段及操作期限标注方式。共享时只提交脱敏汇总。

图形版 R4 Desk 在工具分支本地追加。Desk.cs 通过 .NET Framework csc 以 winexe 编译并引用 System.Web.Extensions.dll。放入免安装包 runtime 目录，由启动采集.cmd 调用。复用原独立配置，打开国际中文服，run.py --game-only 二次核验域名。隔离测试副本替换为本地测试地址和随机端口，验证了自动选择、按钮控制、最小化和退出时丢弃在途帧。正式站点与跨设备兼容性尚待验证。
