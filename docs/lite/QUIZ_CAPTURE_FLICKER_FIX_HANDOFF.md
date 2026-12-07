# Quiz 周期截图闪烁修复交接

2026-12-07，分支 `lite`，同步基线 `c570567`。本轮仅修复用户报告的 Quiz 显示缺陷，不启动 LITE-05。单主 Agent，Edge/Maa 测试串行。

## 结论与最小修改

真实 Edge 158.0.4370.45 中已隔离复现：强制 DPR2 的设备模拟与 `Page.captureScreenshot(fromSurface=True)` 组合，导致 Windows `Chrome_RenderWidgetHostHWND` 每次截图临时变大再恢复。页面 JS 仍报告 CSS960×640，不是 `#board` 的布局变化。

最终修复位于 `src/bca/lite/cli_session.py::configure_quiz_view`：保留 CSS960×640，设置 `deviceScaleFactor=0` 使用平台原生 DPR，保持单位显示比例；取消强制 DPR2。截图仍使用 surface，不改观察频率、页面CSS、识别阈值或输入投递。Chromium 此时截图的 DPR 比值为1，临时渲染视图与正常视图尺寸一致。

`QuizSessionPlugin` 将启动时在新Target测得的原生DPR固定到会话，严格核验每帧DPR和对应原始PNG尺寸，而非允许任意尺寸。CSS960×640、Maa1080×720、100%zoom、Target/session/generation/document、完整视口、当前帧及≤2秒时效仍需全部匹配。跨显示器DPR变化或缩放漂移继续拒绝。Frame.pixel_to_css、Bridge一次性授权、Maa/CDP双确认、Unknown不重发及原生关闭代码未变。

**运行配置变化需明确记录：** 本机原生DPR1.5，修复后原始图为1440×960，Maa仍1080×720。历史模拟DPR2/1920×1280证据保留；不将本次结果声称为其他原生DPR或多显示器的真机验收。默认构造参数仍保留DPR2兼容现有调用者；正式CLI显式传入新Target的实测值。使用说明已更新。

## 原始隔离与失败记录

证据目录：`docs/evidence/LITE-04/quiz-flicker/`。`isolation/report.json`保留逐样本Windows窗口矩形与截图时间区间，PNG保存对应页面图；`isolation-summary.json`给出汇总。测试只操作新建自有Quiz窗口，无Maa、无周期DOM业务查询；每种条件5次截图，截图后间隔0.75秒。

| 条件 | 渲染子窗口尺寸（同一Win32坐标空间） | 尺寸切换次数 | PNG |
| --- | --- | --- | --- |
| 强制DPR2、无截图 | 960×640 | 0（680样本） | 无 |
| 强制DPR2、surface截图 | 960×640 ↔ 1280×853 | 10（774样本） | 1920×1280 |
| 强制DPR2、window截图 | 960×640 | 0（911样本） | 1440×960 |
| 强制DPR2、预设scale=4/3及对应view | 1280×853 | 0（761样本） | 1920×1280 |
| **最终原生DPR、surface截图** | **960×640** | **0（756样本）** | **1440×960** |

window截图会使图像尺寸与模拟DPR不一致，未采用。预匹配scale/view候选虽稳定，但真实点击验证失败，**已撤回**：`cli/`记录双确认后分数不变，应用返回Unknown、无重发，测试等待正确结果超时并清理退出。`input-diagnostic.txt`独立记录同一候选配置下请求点击(740,555)，DOM实际收到(555,416)、落在option_C，证实非单位模拟scale影响输入命中。不是靠放松结算判断掩盖失败，也没有加入脆弱的输入补偿。

上游机制参考：[Chromium PageHandler 源码](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/content/browser/devtools/protocol/page_handler.cc)。CaptureScreenshot 在模拟开启时计算模拟DPR/平台DPR、修改scale与view size，ScreenshotCaptured恢复原值。该链接是调查时的上游main，不冒充Edge对应提交；具体触发结论依据上述本机实验。`capture.py`仅纠正“无clip就无临时resize”的旧注释。

## 最终正式 CLI 真机验收

`cli-native/`为重新构建并安装的正式`bca-lite.exe`，ConPTY真实终端输入；`cli-native-process/`为独立CPU/RSS采样与进程退出状态。通过安装源码哈希一致性核对（`installed.json`）。生产无DOM答案读取，DOM仅测试侧事后oracle。

- 等待真实10秒换题：000001→000002。
- 小写a正确：题目6，A6/B7/C2/D0；score0→1，round000002→000003。选择Frame `c2f42656-f60d-44d8-9b5a-ce4e0c5307c8`/Job100000790，确认Frame `d30c2bd7-b0b6-447b-af12-80a4dc57d000`/Job100000814。
- 大写A错误：题目2，A3/B2/C9/D7；score1→0，round000003→000004。选择Frame `411489b2-8d03-4723-be72-a2e7fb4fddc8`/Job100000993，确认Frame `6394f024-0f14-41e7-b6dd-24fda4c3ecb4`/Job100001017。
- 四次点击均native=True、CDP=confirmed；post_select、pre_confirm和settlement均为独立新截图。
- `?`新帧 `778c5d17-eb3b-41da-995c-a385a48c8cac`，score0。退出0，released=True、pending=0、reader=False，自建Target关闭，原有Target保留。
- Monitor 19个有效观察；含命令独占时间的完成间隔频率 **1.168Hz**，最大帧龄0.963秒；Action最大帧龄 **0.452秒**。事务内结算耗时1.352/1.101秒，终端送入到收到结果1.814/1.698秒。未降低0.75秒配置间隔。
- 从首个到最后一个有效Monitor之间，独立Win32采样 **962次**，渲染矩形始终 `(21,90,981,730)`，没有周期尺寸跳变。`render-window.json`包含完整记录，统计排除启动初始化窗口调整。

这是真实Edge/终端与窗口尺寸采样验证，不声称已替代用户再次人工目测；没有录制其他桌面窗口或读取私有页面。

## 回归及复现

```powershell
$env:PYTHONUTF8 = '1'
$env:BCA_CDP_ENDPOINT = 'http://127.0.0.1:9341'
$env:BCA_OCR_MODEL = (Resolve-Path '.maa-models/ppocr-v3-en').Path
.venv/Scripts/python.exe -m tests.lite.quiz_flicker_probe NEW_ISOLATION_DIRECTORY
.venv/Scripts/python.exe -m tests.lite.quiz_flicker_probe NEW_FIXED_DIRECTORY --native
.venv/Scripts/python.exe -m tests.lite.stability_probe NEW_PROCESS_DIRECTORY -- .venv/Scripts/python.exe -m tests.lite.quiz_flicker_probe NEW_CLI_DIRECTORY --cli
.venv/Scripts/python.exe -m pytest tests/lite tests/core/browser -m 'not browser_integration'
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m ruff format --check src tests examples plugins
.venv/Scripts/python.exe -m mypy
.venv/Scripts/python.exe -m build
.venv/Scripts/python.exe -m pip install --force-reinstall --no-deps dist/browser_cli_agent-0.2.0-py3-none-any.whl
```

使用新的输出目录，不能覆盖已有记录；应先构建安装再执行真机测试。环境Python3.14.7、Maa5.16.1、Windows/Edge如上。

- **566 passed、33 deselected、1历史xfail，46.25秒**。包含lite原生模型、Bridge/授权/Unknown、Browser截图裁剪、像素坐标、绑定及生命周期回归。33个集成项没有作为离线通过数；本轮真实范围见上。
- 新增原生DPR配置及初始测量失败拒绝4项；扩展精确截图门禁至DPR1/1.25/1.5/2和DPR漂移（离线参数验证，不宣称跨设备真机支持）。
- Ruff、格式、mypy113源文件通过，wheel/sdist构建并安装成功。最初4个新增async测试因仓库未使用pytest-asyncio失败，改为既有asyncio.run方式后通过；`regression.txt`保留，最终见`regression-final.txt`。初始临时探针的lint记录也保留。

不扩大修复到任意外部设备模拟Target；原始Capture接口仍允许调用方使用强制DPR，因此其他调用方如果创建不匹配的模拟视图仍可能触发Chromium行为。当前Quiz入口已移除触发组合。长时性能、80%窗口历史限制及历史OpenCV异常继续保留，不由本次短测关闭。

实现、测试及原始证据提交：`af8bdc92a4b76d53aba5ae126fdae82ae8735b9e`。本报告单独归档；推送仅限lite，交架构主会话复核。证据manifest覆盖58文件，文本按LF归一化校验，PNG按原字节校验。

## 推送时收到的架构更新

第一次推送因远端新增提交被正常拒绝；随后读取并合并 `8b59e9c`，保留双方提交，没有强推。新增 `LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md` 要求真人复验后才能关闭缺陷。本轮上述程序化证据只能证明渲染窗口尺寸稳定与功能闭环，**缺陷关闭仍等待真人观看至少一次10秒换题及stop/resume的结果**，已向用户请求，尚未收到反馈。

新增裁决还提出独立网页创建者与普通Target绑定路径。本次针对已报告的`--create-quiz`截图集成修复，没有为此扩张为任意外部Quiz绑定；现有入口仍创建并持有演示页。普通Target的Quiz独立运行验证尚未完成，不能将当前记录用作该项验收。后续按裁决补齐，且不因本次自动化通过提前推进LITE-05。
