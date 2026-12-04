# LITE-04.2 Zoom80 Click Handoff

日期：2026-12-05（Asia/Shanghai）。任务依据：`LITE-04.2_ZOOM80_GEOMETRY_TASK.md`。
基线：`lite@9f4cab9`，开始时工作树干净，已 fast-forward 同步远端。实现/证据提交：`fed3c4b`；本报告独立提交，最终 HEAD 见 Git 历史及前台交付。

## 实际结论

选择 **路线 A**，准备通过只操作自建窗口的 CDP window bounds 设置复现旧几何。唯一一次真实只读预检在设置80%缩放后的比例断言失败，尚未到达窗口最大化、新帧识别或 Quiz 点击。**本轮没有建立新的合法图像配置，也没有完成 correct/wrong 两条闭环。** 已按首次真实异常停止规则终止，没有重试、没有转路线 B、没有继续点击实验。04.2与04.3状态不变，交架构主会话复核失败证据与下一步。

现有 DPR2 raw/nonraw 四条闭环及旧失败证据原样保留。本轮单主 Agent 执行，未新建子 Agent，所有 Edge/Maa 操作和 native 回归串行。

## 历史几何来源核对

详见 `docs/evidence/LITE-04/04.2-zoom80-click/geometry-comparison.json`。

|来源|100% runtime viewport|80% CSS viewport|Capture raw|Maa nonraw|DPR / zoom|
|---|---|---|---|---|---|
|action-streamlining 已验证基线|1915×1637|2394×2046|2873×2454|843×720|约1.2 / .8|
|owned-click 上轮安全拒绝|1398×1061|1747×1326|2097×1590|950×720|约1.2 / .8|

两份历史报告均未记录外层 window bounds，无法补造请求值或精确外框尺寸。旧80% runtime innerHeight=2047、layoutHeight=2046并不矛盾：`geometry.measure_geometry()`采用visual/layout交集，`capture.py`依据native surface裁剪完整像素并floor，不能简单用CSS×DPR四舍五入替代真实Capture；之后Maa nonraw控制器执行其原生缩放。因此实际新帧的各项尺寸仍是最终准入依据。当前仍只许可旧843×720组合，950×720未被加入白名单。

## 实现变更与接口

仅测试层修改，产品 Vision、Bridge、Coordinator、Quiz、识别阈值及资源不变；旧242文件 manifest及hash不变。

- `tests/lite/quiz_zoom80_geometry.py::restore_baseline_window()`：核对owned Target，读取`Browser.getWindowForTarget`，记录before/window/metrics，向其windowId请求`windowState=maximized`，再记录浏览器返回尺寸与metrics，并检查窗口身份。最大化安排在桌面快捷键之后，因为现有`desktop_key()`使用SW_RESTORE聚焦窗口。最大化只是候选复现方法，不自动授权，必须继续通过原有`check_capture()`完整几何/时效检查。该helper本轮仅通过模拟单测，真实执行未到达它，不能声明已复现基线。
- `quiz_scoped_click_probe.run(..., zoom80_baseline=True)` / `--zoom80-baseline`：仅运行80% nonraw正确/错误两条配置，保留原模式默认行为。`geometry_only=True` / `--geometry-only`只允许与baseline模式组合；首个新截图通过原有guard后直接返回并清理，不进入点击。
- 保留显式环境开关与连接前固定证据gate。每步新截图、Coordinator独占门、精确一次ObservationRef、round/selected/ready检查、两秒来源和native/CDP双确认仍沿原实现。
- 记录每次点击耗时；每帧除了原始PNG及总report，额外输出独立JSON。该路径本轮未触达，因没有帧，不能生成冒充实际运行的截图。
- 真实失败后追加最小诊断修复：在快捷键前记录window bounds，先保存baseline/actual metrics再调用`validate_zoom()`；同时检查绝对zoom为1→.8与DPR比率，错误带具体数值。没有修改等待时长、增加快捷键重试或放宽阈值。**此最终修复仅离线测试，没有再次连接Edge验证。**

## 唯一真实运行与失败分析

原始目录：`docs/evidence/LITE-04/04.2-zoom80-click/`。
完整命令在该目录README；执行入口为：

```powershell
# 显式 BCA_CDP_ENDPOINT / BCA_OCR_MODEL / BCA_QUIZ_OWNED_CLICK_EXPERIMENT 见证据README
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-click/geometry-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-zoom80-click/geometry docs/evidence/LITE-04/04.2-action-streamlining --zoom80-baseline --geometry-only
```

环境：Windows本机、Python3.14.7、Maa v5.16.1、Edge158.0.4370.45；独立端口9341。监控launcher PID16720、实际Python PID460、隔离Edge root PID21568。UTC运行区间2026-12-04 16:48:01.727～16:48:14.420（北京时间12-05 00:48），进程exit=1。

固定证据gate通过（matrix80 admitted、zoom80 nonraw20 admitted、raw20 excluded）。owned Target已创建，native已启动，真实前台快捷键Ctrl+0、Ctrl+-两次已发送；然后旧表达式 `abs(actual.dpr / baseline.dpr - 0.8) < 0.01` 抛出AssertionError。该异常发生在实际图像几何校验之前。

**诊断限制：** 原探针在断言之后才写入flow.zoom，因而这次baseline/actual读数没有持久化；window bounds也尚未采集。不能断言具体落在90%、100%或其他比例，也不能证明是快捷键丢失、页面缩放异步生效或外部焦点变化。源码中Ctrl+0后很快读取metrics是一个时序调查点，不是已证根因。本轮仅修复记录顺序供下次调查，不以猜测改动浏览器行为。

实际证据：`geometry/report.json`记录failure和清理；`geometry-process/stderr.txt`保存原始堆栈，`process.json`保存CPU/RSS原始采样。`executed-probe.py.txt`、`executed-window-helper.py.txt`固定真实执行版本，与最后离线诊断修复明确区分。没有帧、没有PNG、没有FrameID、没有Quiz native click Job、没有CDP click confirmation或业务结算，不能报告频率和点击延迟。桌面设置快捷键不等于Quiz点击。

资源：native released=true，stop_status=succeeded，destroyed按tasker/controller/resource，errors=[]；自建Target清除，原Target全部保留；CDP pending=0、reader=false、connected=false。首次失败后未启动任何新的Edge实验。

## 回归与质量

显式加载`.maa-models/ppocr-v3-en`，运行：

```powershell
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_zoom80_geometry.py tests/lite/test_quiz_click_gate.py tests/lite/test_quiz_action.py tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

- **150 passed、1 historical xfailed，10.18秒**。含7项新增窗口/zoom测试、33项既有gate测试、Action/native/CLI相关回归；缺文件、坏hash、分组错误与实际尺寸/身份/来源偏差仍在输入前拒绝。
- 新测试覆盖owned window请求/返回记录、错误Target不发resize、windowId漂移拒绝、正确缩放与错误绝对/相对缩放、NaN拒绝。窗口复现单测不替代真实几何证明。
- Ruff通过；格式检查240文件通过；mypy111源文件通过；wheel/sdist构建通过。未运行全量离线或干净wheel安装，不沿用旧测试数宣称本轮通过。
- 所有命令、日志及文本规范化SHA256清单归档。历史严格xfail、OpenCV access violation、页端偶发首轮失败和大raw两秒限制均保留，没有新增已证根因。

## 下一轮建议

先用已补齐诊断的只读预检明确快捷键后的绝对/相对zoom和外层window bounds，验证事件完成条件；只有恢复许可几何并通过新帧guard才进入两条点击。如果最大化不能复现旧组合，再按任务书路线B建立独立20场景证据及新清单，不能直接放宽现有白名单。窗口最大化在本轮尚未真正执行，不能提前认定路线A不可能，也不应为本次提前失败直接扩展新配置。

本轮失败事实及停止行为提交审查，真实80%点击补证仍未完成。
