# R4.1 控制台采集工具 · 2026-12-18

本地 tools/r4-collector 分支，base_sha 19b073da751b9438f28bf71394294451cfe201e1，最新实现 head_sha a3acee5936718b698aad62e075c01331ce01e2c4。未提交 PR。2026-12-19 更新，初版记录见下。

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
