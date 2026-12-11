# LITE-05 只读 Observer / Debug Web 技术预验证

2026-12-11；基线 b3cb46fb5c5c10345802f96f848f92396f22e66c，lite 分支。
当前仅 implemented / 部分 locally_verified，未验收1A或阶段3。用户牌局结束后明确要求停止截图，已停止，不再继续采集。

## 实现

新增实验命令 bca-majsoul-live（任务书允许的最小接入）：复用 BrowserSession、BrowserCaptureProvider、ImageVision/Recognizer。
不接入不适合逐牌分割的静态BusinessPlugin计划，不改Quiz/Core接口，不含InputProvider，不导航/置前/关闭目标，也不设置模拟DPR。
单持久ThreadPoolExecutor worker在线程内初始化、识别、销毁Tasker/Resource；顺序获取Frame后等待识别，没有截图队列。
以Frame ID作为字段source_id和本帧scene_revision；business_revision为空，不声称跨帧同局或动作授权。
发布前复核session generation/document/geometry；变更时丢弃并退出。初始化取消时先取得worker再释放；关闭失败进程退出3，避免析构重试。

Debug默认关闭，仅127.0.0.1。最多10帧且32MiB，以原图、标注、完整JSON原子存入同一序号；本机大图实际只能保留约6帧。
HTTP检查Host/Origin/Sec-Fetch-Site，禁止写请求，8并发/2秒socket超时，慢客户端不持发布锁。网页一次取齐JSON与两图并解码后一起替换。
网页只呈现同一Recognizer结果；CLI显示其手牌/局/状态及性能摘要。可回看历史；缓存淘汰不计为扫描成功。
标注使用从旧离线write_outputs抽出的render_outputs，离线三件输出接口保持。

## 真实实验

用户开启独立Edge，game.maj-soul.com精确Target 596806BA74F6A449C39A68BE710414B7。
初次失败：旧定位认为游戏边界不明确，原始日志first-failure.log保留。真实CDP截图2582×1349，DPR1.5，zoom1。
视觉边界x=93/2490，游戏2397×1349；16:9栅格取整相差约1像素。
修正只接受两条强持续边界与≤3像素比例误差，不改变页面；另修复无外框横屏回退误用Android配置。
原图坐标框为[[93,0],[2490,0],[2490,1349],[93,1349]]。内容截图和带边界回归通过。

完成20次真实CDP扫描，16次normal_table，4次场景未确认；用户期间明确反馈“已在正常打牌”。
日志记录手牌变化及Unknown，未推测结算。完整完成Hz=0.08567；平均端到端11.662s，中位9.862s，P95=21.306s。
平均截图链路1.895s（包含现有Capture的验证/解码以及前置几何测量）；RGB解码0.207s；定位0.828s（包含在识别中）；
识别8.713s，其中Maa模板5.691s/OCR0.714s；叠加编码0.791s。
publish_ms未单独测量，null；端到端目前截止发布前，不包含HTTP传输和用户浏览器绘制，不能称屏幕可见延迟。
CPU一次1秒抽样约323%单核（16逻辑核，约20%总容量），RSS约259MiB；不是长期均值。
详细数据summary.json、resource-sample.json、real-scans.log。

20次后正常关闭：released=true，销毁tasker/resource，stop_status=succeeded，CDP pending=0。
用户要求停止时已无Observer进程及8765监听；未发送关闭游戏Target命令。
原始截图仅本地诊断，不提交头像昵称；公开日志不含网页URL路径或用户姓名。

## 未完成或待验收

- 用户尚未明确确认没有闪烁/缩放/焦点跳动/卡顿，不能据正常打牌推导非侵入体验通过。
- Debug API真实访问成功，界面同帧机制有自动测试；用户未明确确认网页肉眼显示正确。
- 真实stop/resume、Ctrl+C/EOF、CDP断连、native超时未做完整集成故障矩阵；HTTP慢客户端/断连/关闭有21测试。
- 当前一次识别异常会退出并清理，不自动恢复；stop期间在途识别排空后丢弃。stop递增控制代际，立即resume也不发布停止前在途结果；实机交互仍待验证。
- 游戏信息更新远慢于对局，模板请求是主要瓶颈；本轮没有启动第二轮多速率重构。
- 对未知/遮挡、部分副露、其他家立直、扫光的旧限制继续存在；四次非normal不等于四次程序失败。

## Windows运行

先自行启动开启9341的独立Edge资料目录，再进入雀魂。正常浏览器未开CDP不能直接附加。
安装：.venv/Scripts/python.exe -m pip install --force-reinstall --no-deps dist/browser_cli_agent-0.2.0-py3-none-any.whl
依赖需安装majsoul和lite extras（prompt_toolkit用于交互）。

```powershell
.venv/Scripts/bca-majsoul-live.exe --list-targets --endpoint http://127.0.0.1:9341
.venv/Scripts/bca-majsoul-live.exe --target EXACT_TARGET_ID --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json --debug-web --debug-port 8765
```

打开 http://127.0.0.1:8765 ，命令stop/resume/quit；--scans 3可有限运行。当前测试已结束，地址不再监听。
离线bca-majsoul --image入口不变。

## 测试、整理及分工

定向65 passed（14.53s），包括真实Maa模拟Frame持久双扫描与关闭；模拟Frame不是在线游戏证据。
全量、Ruff/mypy、build及干净wheel记录在docs/evidence/LITE-05/live-preview/；最终数值见日志。
原图只保留本机调试期间，交付不含浏览器配置/截图；.edge-majsoul-live已加入gitignore，用户profile与example.zip不删。
主Agent负责CDP/worker/CLI/几何、实测与整合；resource_migration仅负责Debug HTTP与21纯HTTP测试，已由主Agent审查。
本轮没有额外截图或点击权限，未开展1B/Executor。最终提交SHA以前台及git log为准。

最终全量：1155 passed / 111 skipped / 1 xfailed（64.92s）；Ruff passed；mypy 113 files passed。
全量后仅补stop控制代际失效；最终wheel help与离线12完整识别通过，未再次拍摄用户页面。
