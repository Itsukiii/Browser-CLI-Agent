# LITE-04.2 Zoom80 Settling 完整测试与交接报告

日期：2026-12-05（Asia/Shanghai）。任务依据：`LITE-04.2_ZOOM80_SETTLING_TASK.md`，并遵守 `ZOOM80_PREFLIGHT_REVIEW_2026-12-05` 与之前几何任务书。
基线：`lite@3114463c86721efe84f48765b8d8cfeea78ad117`。实现及原始证据：`3a137ec`。本报告独立提交，交付最终HEAD由Git历史及前台汇报给出。

## 1. 结论

**逐级真实缩放读回成功，窗口最大化已执行；独立 geometry-only 未通过，未进入真实答题点击。**

- Ctrl+0→100%、第一次Ctrl+-→90%、第二次Ctrl+-→80%，每步只派发一次，实际采样分别3、2、2次，均取得连续两次稳定且符合绝对zoom/DPR比例的读数。
- 首步第一次采样捕获到 **DPR仍为1.2、zoom已为1.0** 的过渡读数，等待后DPR变为1.5。证明本次确实存在非原子的缩放状态读回，现有被动确认避免了凭一次读数进入下一步；不能据此追溯断言上次缺读数失败的唯一根因。
- 最大化后CSS=2390×1335、Capture=2868×1602、Maa nonraw=1289×720，与许可的2394×2046 / 2873×2454 / 843×720不同。
- 首个settlement新帧识别全过程2.190354秒，batch source_current=true、expired=true，业务层输出NOT_FOUND、stale_action_frame、targets=[]。实机先因超龄拒绝而中止，完整check_capture尚未执行；离线用该帧的实际尺寸调用既有guard，其首个尺寸检查同样拒绝。
- **Quiz选项/确认点击0次，native click Job 0个，CDP click confirmation 0个；correct/wrong、分数变化及新回合补证均未执行。** 不是两条闭环通过，也不是80%配置已获准入。
- 原生资源和CDP关闭全部正常。停止后未重试实机、未调参、未更换窗口后继续；路线B和04.3未展开。

本轮达成了“缩放阶段可测、窗口复现成败有明确数值”的技术目标，80%点击补证仍待下一轮架构安排。旧DPR2四条闭环的认可状态、R0状态不变，LITE-04.2仍待主会话正式验收。

## 2. 范围、接口及实现

修改限于测试层三文件；产品Vision/Bridge/Coordinator/Quiz及阈值、两秒授权、资源协议不变。单主Agent完成，未启动子Agent，所有Edge/Maa实测与原生测试串行。

|源码|实际变更|
|---|---|
|`tests/lite/quiz_zoom80_geometry.py::settle_zoom80`|统一一次按键+有界被动读回，记录Target、binding、document、WindowID/bounds、前台身份、metrics、时间、每次匹配与连续稳定计数|
|同文件`foreground_identity`|只读Windows前台HWND、标题及owned标记；按键派发继续复用原desktop_key的唯一owned窗口/前台校验|
|同文件`restore_baseline_window`|增加expected_window检查；缩放完成至最大化之间WindowID漂移在resize前拒绝；保留请求及回读|
|`quiz_scoped_click_probe.py`|调用统一三步读回，成功后最大化；baseline模式移除流程末尾额外Ctrl+0，下一流程仍按单次三步准备|
|`test_quiz_zoom80_geometry.py`|逐级成功、迟到读数、缺一步、超时、NaN/Inf、比例/绝对量不一致、WindowID/Target/document/前台漂移及缩放后窗口移动的回归|

每步最多20次采样，间隔0.1秒，单步读取块另有3秒timeout；必须连续两次匹配且DPR、zoom、bounds、CSS layout签名稳定。初始read同样受3秒限制。相对比例误差<0.01、绝对zoom误差1e-6沿用现有口径；拒绝非正/非有限DPR/zoom。按键不会因为读回未满足而再次发送。

初始与每次采样的字典先进入trace再逐项填入，失败/超时保留已完成的局部读取；异常类型和message进入trace。所有证据gate仍在BrowserSession/Input对象创建前运行。当前Target/session/generation、owned document和WindowID均参与读回核对，最终点击仍须新截图、原有Coordinator门、精确ObservationRef与native/CDP双确认。

本轮真实运行后**无实现修正**；证据目录的三个`.py.txt`是实际运行源码快照。最后补充的窗口移动单测在真实运行之前已完成。

## 3. 环境、尝试次数与原始证据

Windows本机；Python3.14.7；MaaFramework v5.16.1；Edge158.0.4370.45；显式模型`.maa-models/ppocr-v3-en`；独立CDP端点127.0.0.1:9341。完整原始环境、进程CPU/RSS见process/report。

证据根目录：`docs/evidence/LITE-04/04.2-zoom80-settling/`，不覆盖任何旧运行。

|目录/文件|事实与用途|
|---|---|
|`geometry-process/`|最初端点未启动，UTC11:34:33～11:34:45，exit1；CDPConnectionError，未创建Target或native，未发送按键；不是一次真实缩放失败重试|
|`geometry-live-process/`|用户启动后唯一真实运行，UTC11:55:37.399～11:55:53.715（北京时间19:55），exit1；stdout/stderr与原始逐PID采样|
|`geometry-live/report.json`|三步时序、最大化前后、原生结果、失败和资源关闭|
|`geometry-live/01-01.json`、`01-01.png`|唯一新帧完整业务/原生结果、实际几何及截图|
|`analysis.json`|从原始记录派生的摘要、进程统计、离线尺寸守卫复核；不替代原始证据|
|`SHA256.json`|当前证据文件校验；文本按CRLF→LF规范化，PNG按原始字节|

连接失败发生在旧探针connect外层，未生成geometry/report，空目录不进入Git；失败堆栈/进程记录完整保存。用户启动后使用全新geometry-live目录。真实失败后没有第二次实机运行。

## 4. 三步缩放实测

Target：`DA59C4AFD59CA14A58FDD29969FD2F26`；WindowID：`701528009`。初始页面处于约80%，DPR1.2000000477；各采样前台owned=true、绑定和document保持一致。

|按键|预期|采样序号|实际绝对zoom|实际DPR|相对100%DPR|连续匹配|
|---|---|---|---|---|---|---|
|Ctrl+0|100%|1|1.0|1.2000000477|0.8000000119|0|
|同一次按键被动等待|100%|2|1.0|1.5|0.9999999752|1|
|同一次按键被动等待|100%|3|1.0|1.5|0.9999999752|2|
|Ctrl+-第一次|90%|1|0.8999999166|1.3499999046|0.8999999364|1|
|同一次按键被动等待|90%|2|0.8999999166|1.3499999046|0.8999999364|2|
|Ctrl+-第二次|80%|1|0.8000000119|1.2000000477|0.8000000318|1|
|同一次按键被动等待|80%|2|0.8000000119|1.2000000477|0.8000000318|2|

首步参考DPR来自初始DPR/zoom，确认100%后改用实测1.5；微小浮点差异已被原容差覆盖。每步从dispatch记录到最后一次采样开始的区间为0.4773、0.3386、0.3230秒；不是完整调用结束延迟。每个快捷键均只派发一次。首次混合读数的确切时间与后续变化见trace，没有按固定sleep直接认定成功。

## 5. 窗口及Maa几何

|项目|最大化前|最大化后|许可基线|
|---|---|---|---|
|WindowID|701528009|701528009|历史外框未记录|
|bounds left/top|10 / 10|-7 / -7|未知|
|bounds width/height|1420×1152|1936×1168|未知|
|windowState|normal|maximized|不能反推|
|CSS layout viewport|1747×1326|2390×1335|2394×2046|
|runtime inner size|1747×1327|2390×1335|2394×2047|
|Capture原图|本阶段未截图|2868×1602|2873×2454|
|Maa nonraw|本阶段未识别|1289×720|843×720|

实际请求为`Browser.setWindowBounds(windowId=701528009,bounds={windowState:maximized})`，请求前后均`getWindowForTarget`回读并记录metrics。当前桌面最大化返回的内容区域与旧记录不同；不能推定旧外框、分辨率或工作区改变的原因。本轮没有调整屏幕设置、扩大窗口、加入新配置。

FrameID：`ccdbd1fd-391d-4e30-8f0a-c430ca52b89c`。scroll/capture偏移均0，capture coverage2390×1335，DPR≈1.2，zoom≈.8。只有该帧实际尺寸，不凭标签或bounds代替截图准入。

## 6. 失败、守卫及性能边界

新帧的settlement计划完成13个原生识别请求，全部原生Job信息保留在01-01.json；它们不是点击Job。全过程2.190354秒（capture→Maa识别→业务解析记录口径），current=true但expired=true；业务拒绝为NOT_FOUND/stale_action_frame，snapshot=null、targets=[]。

实机异常是`VisionError: stop experiment: invalid fresh settlement`。代码先检查业务状态，因此本次没有执行到check_capture全量约束；不能声称geometry-only已通过身份/几何/时效所有条件。对实际记录的Maa/raw尺寸离线调用现有check_capture，在第一个尺寸检查即返回`unapproved image dimensions`。该离线复核只证明独立尺寸阻断，不模拟native、后续绑定或时效检查，更不能成为新的准入证据。

实际Python PID37404，采样区间11.827秒、峰值RSS145756160字节（约139MiB）、平均1.074 CPU cores；PID25016为launcher，不用其0CPU替代工作负载。进程采样包含启动/准备/关闭，只有1帧，无有效Hz、长期性能或median/p95结论。没有逐native耗时分段，不能将2.190秒全部归因OCR；这次超龄也不能证明所有相同尺寸必定超龄。

实机guard未通过，所以correct/wrong两条答题未启动，不存在选择/确认/选中态/±1分数/新回合/DOM结算轨迹。原有DPR2旧轨迹没有被当作此次80%证明。

## 7. 资源、安全及测试

唯一真实实例：stop_status=succeeded、released=true，销毁顺序tasker/controller/resource，errors=[]；owned_targets_remaining=[]，preexisting_targets_preserved=true；CDP pending=0、reader=false、connected=false。首次真实失败后不重试按键或Quiz点击，没有路线B实验。

最终相关pytest：**161 passed、1 historical xfailed，11.40秒**，显式加载模型，无模型跳过。分项：

|范围|结果|
|---|---|
|窗口/缩放读回|18通过|
|固定证据与新帧准入guard|33通过|
|Quiz Action|28通过、1历史xfail|
|Maa native Vision与CLI配置|82通过|

另有guards-final.txt记录51通过；regression.txt为补最后一个窗口移动用例前160通过/1xfail，保留而不覆盖。新用例验证单次派发、连续确认、缺90%步骤、比例/绝对量冲突、NaN/Inf、模拟读取超时、前台/文档/Target/窗口漂移及诊断先存；旧门禁覆盖缺文件、坏hash、错误分组、几何与时效拒绝。

Ruff check通过，format240文件通过，mypy111源文件通过，wheel/sdist构建通过。相关原生命令串行；未运行全量离线、干净wheel安装或额外Edge回归。旧OpenCV异常、页端偶发失败、严格xfail及大raw限制不变，不声称已解决。

## 8. 复现命令与后续建议

完整环境设置和历史连接失败命令见证据README。实际运行：

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-settling/geometry-live-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-zoom80-settling/geometry-live docs/evidence/LITE-04/04.2-action-streamlining --zoom80-baseline --geometry-only
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_zoom80_geometry.py tests/lite/test_quiz_click_gate.py tests/lite/test_quiz_action.py tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

上述输出目录已存在，探针禁止覆盖。下一轮只在新目录运行，不把失败目录替换为成功。

建议主会话基于真实窗口差异决定后续配置：当前最大化1289×720既不是已验证843×720，也不是此前候选950×720。若选择新配置，需先独立20场景证明及新的固定清单，并验证两秒时效；不能因缩放准备已成功就扩展白名单。本轮仅交付数值明确的最大化几何、当前帧超龄和未许可尺寸拒绝证明，等待架构下一步裁决。
