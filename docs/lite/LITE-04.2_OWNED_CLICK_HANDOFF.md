# LITE-04.2 OWNED CLICK HANDOFF

日期：2026-12-04。实施依据：`LITE-04.2_OWNED_CLICK_SCOPE_DECISION_2026-12-04.md`。
同步基线：`473a8bede60aaffc031673832a718f5181b446a3`；实现与原始证据提交：`631224c`。本报告单独提交，最终提交号由 Git 历史及前台交付给出。

## 结论与范围

DPR2 raw / nonraw 各完成正确、错误选择，共四条真实 **选择→确认→分数变化→新回合** 闭环，8/8 次 native 与 CDP 双确认成功。80% nonraw 首帧实际图像尺寸偏离已验证组合，在该组任何点击前拒绝并终止全部实验；没有重试、没有继续错误选项 case。因此本轮不是三配置全部通过，80% 点击仍待补证。04.2 正式验收与 04.3 解锁继续由架构主会话决定。

仅修改测试入口及守卫、测试、证据；未改产品源码、识别阈值、模板、Coordinator 或 CLI。单主 Agent 完成，未新增子 Agent；所有 Edge/Maa 实测串行。

## 实现与接口

- `tests/lite/quiz_scoped_click_probe.py::gate()` 委托 `quiz_owned_click_guard.evidence_gate()`。必须显式设置 `BCA_QUIZ_OWNED_CLICK_EXPERIMENT=1`，证据验证完成前不连接 Edge、不创建输入对象。
- `owned_click_evidence.json` 固定 242 个基线文件的 SHA256（2 份报告、120 份逐帧 JSON、120 张 PNG）。清单本身哈希固定于代码；JSON 按 LF 规范化后哈希，兼容 Windows Git CRLF；PNG 逐字节校验。基线失败文件未改。
- 全部 matrix 80 帧与 zoom80 nonraw 20 帧验证类型、数量、分组及每组 20 个场景、独立 frame/binding、report 与原始行一致、source_current/expired、两秒耗时、最终 BusinessState、负例空目标、正常回合/数字/分数/唯一 native 目标、完整 native/CDP/Target 清理。zoom80 raw 20 帧保留并检查哈希、结构与分组，明确 excluded，不作为许可配置。
- `check_capture()` 校验 Maa 尺寸、原图尺寸、viewport、DPR/zoom、滚动与裁剪、owned document、Target/session/generation、source 时效。三项白名单严格限定为 DPR2 raw 1920×1280、DPR2 nonraw 1080×720（原图均1920×1280）、80% nonraw 843×720（原图2873×2454）。
- 每步新截图，Coordinator 原有独占门覆盖完整流程。每次点击前重复核对几何与当前绑定、精确 issued/source、唯一候选及年龄；仍由原有 `MaaVisionFacade.click()` / Bridge 执行一次性授权、native Job 成功和 CDP ACK 确认。历史帧和已消费帧各在四条完成流程中拒绝一次，未新增输入。
- 测试包装实际 `post_click()` Job，保存 job_id、point、succeeded；Bridge 保留 CDP outcome。Binding 的 `str(status)` 是对象 repr，不用它判定成功。`click-trace.json` 按串行顺序关联这三份记录。
- 实验用真实页面时钟，未启用 quizTest、未按 DOM 答案选项。DOM 只用于页面就绪与事后独立结果核对；几何检查沿用既有 CDP/运行时信息。

## 真实结果

原始证据：`docs/evidence/LITE-04/04.2-owned-click/`。`first/report.json`、21 张 PNG、`first-process/stdout.txt` / `stderr.txt` / `process.json` 是原始记录；`analysis.json` 和 `click-trace.json` 是派生索引，`SHA256.json` 固定文件内容。

|配置|命令/真实选择|真实点击|回合|分数|全过程秒|
|---|---|---|---|---|---|
|DPR2 raw|正确 / B|选择+确认均 confirmed|000001→000002|0→1|2.886|
|DPR2 raw|错误 / A|选择+确认均 confirmed|000001→000002|0→-1|2.591|
|DPR2 nonraw|正确 / D|选择+确认均 confirmed|000001→000002|0→1|2.140|
|DPR2 nonraw|错误 / A|选择+确认均 confirmed|000001→000002|0→-1|1.757|
|80% nonraw|正确 case 首帧|0 次，尺寸拒绝|未进入选择|未结算|首帧识别0.562|

四条成功流程均验证新题数字变化、视觉分数增减及 DOM 回合/分数完全一致。8 次点击前最大来源年龄 **0.7656 秒**。全部 FrameID、候选、截图、点击源、Job ID、ACK 见原始报告/trace；实际 Job IDs：100000076、100000100、100000189、100000213、100000304、100000328、100000417、100000441。每对依次是选择/确认。

### 首个失败与停止原因

80% 实际 DPR=1.2000000477，zoom=0.8000000119，CSS viewport=1747×1326，原图=2097×1590，Maa=950×720。基线许可为 CSS2394×2046、原图2873×2454、Maa843×720。缩放比例正确，但新建窗口自然几何与原证据不同；不能因“80% nonraw”标签相同而认为配置已验证。首帧视觉解析 MATCHED 不构成操作许可，运行时守卫抛出 `VisionError: unapproved image dimensions`，进程 exit 1。该帧 `6e9dbed6-e65e-4c41-957c-f195170bfd40` 与 `05-01.png` 保留。

没有调整窗口、降低门禁、再次启动点击实验或继续剩余 case。记录不能证明该新尺寸不准确，只能证明它不属于本轮已验证白名单。尺寸来源差异可由报告的 zoom baseline/actual、actual_geometry/raw_size 独立复核。

三个 native 实例均 stop succeeded、released=true，按 Tasker/Controller/Resource 完整释放，errors=[]。自建 Target 已清除、原 Target 保留，CDP pending=0、reader=false、connected=false。

进程采样：实际 Python PID1780 峰值 RSS277999616 bytes（约265.1 MiB），19.719 秒采样区间平均3.028 CPU cores；PID20648是轻量 launcher，不能用其0 CPU代替实际负载。原始记录含独立 Edge 进程树。以上仅小样本开销，不是长期稳定性/频率验收；保存 PNG 在清理后执行。

## 测试与复现

完整 PowerShell 命令见证据 `README.md`；实验输出目录拒绝覆盖，原始失败不可用重跑覆盖。

- 门禁最终定向：**33 passed**。覆盖固定真实证据准入、未启用开关、缺文件/坏哈希在创建浏览器前拒绝、数量/类型/场景/来源/负例/native关闭/CDP清理/绑定错误、三配置的真实图像尺寸/身份/缩放/时效/滚动/文档漂移。
- 全量离线：**990 passed、37 skipped、74 deselected、1 xfailed**，47.86秒；37个跳过均为未显式指定模型。随后显式加载 `.maa-models/ppocr-v3-en`，native + CLI config 离线测试 **82 passed**，9.42秒，覆盖这37项。两个运行分开记录，不伪称全量一次全部通过。最后仅增加一个缺文件测试，定向33通过，无产品修改。
- Ruff check 与 format check 通过（238文件）；mypy 111源文件通过；sdist/wheel构建通过。未声称本轮做过干净 wheel 安装。
- 早期开发测试的 CRLF 哈希规范化失败及修正见证据README；没有改旧证据来适应门禁。历史严格xfail、页端偶发首轮失败和OpenCV异常记录全部保留；旧架构离线测试只是回归，不能替代本轮新架构原始点击证据。

## 未解决问题与建议

1. 80% nonraw 本轮真实点击未完成。建议主会话复核后，下一次独立实验显式恢复已验证窗口几何并先核对实际截图；若改用950×720组合，应先独立验证该组合，不直接扩大白名单。本轮按首失败停止规则不再尝试。
2. 超大2873×2454 raw 两秒性能限制未解除；历史OpenCV access violation和页端偶发首轮失败无新增根因结论。
3. 四条成功闭环不能证明长期竞态可靠性；公共CLI、持续自动写入、04.3仍未实施。后续建议先补足窗口配置与竞态证据，由架构主会话决定阶段放行。
