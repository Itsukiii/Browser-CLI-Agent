# LITE-04.2 Controlled Window 交接报告

日期：2026-12-07；基线 `lite@d1e77b1`；任务书 `LITE-04.2_ZOOM80_CONTROLLED_WINDOW_TASK.md`。实现/原始证据提交 **`4c208c7`**，本报告独立提交，最终HEAD见Git历史及前台交付。

## 结论与阶段范围

**可控窗口 B 的动作级只读可行性与独立20场景准入证据通过；真实点击准备阶段被前台身份校验阻断，未完成80%答题闭环。**

预先限定 A=1240×1152、B=1060×1152（外框请求）；A在调整窗口前因非owned前台拒绝，故仅B真正完成新几何验证。没有第三种几何。B初筛发生一次测试调用参数错误，修复后只对同一几何补跑一轮，旧失败保留；随后一份独立矩阵20/20通过。基于新固定证据尝试一次真实闭环，在第一条Ctrl+0派发前遭前台保护拒绝，未发送该快捷键，未执行Quiz输入。首次真实异常后停止，无重试。

本轮新增合法实验组合：normal外框1060×1152、CSS1297×1326、Capture1557×1590、Maa nonraw720×735、DPR约1.2、zoom约.8。它仅属于测试私有准入，不扩展公共CLI或通用产品支持范围。LITE-04.2正式验收与04.3解锁仍由架构主会话决定，旧DPR2四条技术闭环保留。

## 实现与安全边界

- `tests/lite/quiz_controlled_probe.py`：预声明两个候选，`set_window()`先normal再显式宽高，最多20次/3秒读回，记录请求与返回bounds/metrics；每候选四步各三帧，使用真实CDP截图→Maa→Action，窗口身份、DPR/zoom、来源、图像尺寸固定性逐帧校验。
- 只读入口仍先执行旧证据gate，再创建Browser/Input。`ReadOnlyInput.execute()`直接拒绝；bridge.click及native controller.post_click也绑定拒绝函数。`native_clicks=0`、`cdp_click_confirmations=0`有代码路径保护，场景状态仅由允许的自有quizTest设置，不能作为真实点击业务答案来源。
- `test_real_addendum.desktop_key(None)`增加仅聚焦入口：复用原有唯一owned窗口枚举、SW_RESTORE及前台校验，返回前不执行keybd_event；原整数参数行为不变。A原失败说明Page.bringToFront不足以保证Windows前台，修改没有放宽owned身份条件。
- 初筛参数修复：只给post_select/pre_confirm传入expected_selected；settlement计划不识别选中态，因此原先强传B会必然selection_changed。修复测试调用，不改产品Action，不改阈值，不重写旧失败。
- `--matrix`先验证已通过初筛report的固定hash，再以独立seed915283（初筛783117）产生20张新帧，固定B窗口，按旧streamlining场景执行。无native/CDP点击。
- `controlled_click_evidence.json`独立固定66文件（纠正初筛25文件+矩阵41文件），`quiz_controlled_guard.py`校验清单自身hash、全部文件、20场景分组/FrameID、逐帧JSON与report、来源age、业务值、原生唯一候选、窗口/绑定稳定性及完整清理。旧242文件manifest与旧证据完全不变。
- `quiz_scoped_click_probe.py --controlled`要求旧、新证据门禁同时通过，且在构造输入对象前完成。每个新帧由专用guard精确匹配新profile的Maa/raw、Geometry及真实Viewport覆盖范围，检查owned document、Target/session/generation、来源age；每帧及点击前另读WindowID/bounds并核对本次owned窗口。不会将前次matrix WindowID直接授权给新窗口。
- 保留Coordinator独占门、当步新截图、round/selected/ready、唯一native目标、一次性ObservationRef、2秒时效、native/CDP双确认和unknown不重试。没有产品源码变化。

单主Agent完成，无子Agent；所有Edge/Maa实例和native回归串行。当前源码快照和早期阶段快照在证据根分别归档；最终源码不能冒充早期失败版本。

## 实际尝试与失败记录

根目录：`docs/evidence/LITE-04/04.2-zoom80-controlled/`。每次单独目录；过程stdout/stderr、逐PID CPU/RSS、逐帧JSON/PNG、报告与清理均保留。

|运行|结果|实际输入与后续|
|---|---|---|
|candidate-a|前台是其他Edge窗口；zoom readback identity drift|0快捷键、0帧、未创建Maa、未resize；安全关闭|
|candidate-b|12帧均未超龄；9通过、3 settlement被selection_changed拒绝|探针误传expected_selected，非产品识别故障；未进行matrix|
|candidate-b-corrected|12/12通过|同一B几何，一次纠正复测；未覆盖旧目录|
|matrix|20/20通过|新种子、新FrameID，固定几何，只读|
|clicks|真实入口初始聚焦成功，第一条Ctrl+0再次确认前台失败|step sent=false，0样本、0新截图、0Quiz native Job、0CDP确认；停止correct和wrong|

另有一次matrix子进程命令误写`.venv/Scripts.python.exe`导致WinError2，未启动子进程、未连接Edge，只有空monitor stdout/stderr。README记录确切命令及原控制台异常，实际矩阵使用新matrix-live-process目录，不能计作第二份实机矩阵。

真实点击失败为 `RuntimeError: Owned Edge fixture is not foreground; no keys sent`。已有focus_only结果为true，但随后desktop_key重新聚焦/校验时未持有前台；本轮不能证明焦点变化的系统原因，亦不能归因用户操作。没有绕过前台验证或自动再次发键。

## B实际几何和布局

外框normal，left/top=10/10，width/height=1060/1152。CSS layout=1297×1326，runtime inner=1297×1327；Capture=1557×1590，Maa=720×735。窗口在每轮内稳定，所有帧原图/Maa尺寸一致，DPR≈1.2000000477、zoom≈0.8000000119。捕获coverage按真实Viewport精确冻结，并非用CSS×DPR推断。

board rect：x=0，y=231.158844，width=1297，height=864.666626；布局oracle确认整个board可见。检查了candidate-b-corrected/0009.png，题号、题目、四项、分数、确认完整位于截图。布局DOM仅用于受控材料验证，Action仍只读图像；矩阵场景及本次计划点击的业务推断均未改用DOM答案。

## 纠正初筛：逐帧结果

age从Capture ObservationRef.observed_at至facade识别返回计算，elapsed另记录调用前至识别返回，native_times逐请求计时；JSON/PNG持久化安排在资源关闭后，不计入上述识别耗时。每帧均source_current=true、expired=false。

|步骤|重复|FrameID|来源age秒|native请求|正确/有效|
|---|---|---|---|---|---|
|settlement|0|126ea36d-e7a0-4f8f-9a34-367cf09f834a|0.568907|13|True|
|settlement|1|65bfd485-5fe2-4086-8b82-827552b8f735|0.405221|13|True|
|settlement|2|9084a94d-1066-412c-a3a6-ba721d74473b|0.368496|13|True|
|pre_select|0|2c58ac51-baa9-4a54-ae55-111da3b58e64|0.372316|59|True|
|pre_select|1|5c5bb23b-29ec-42ac-81d8-004ed06b1c65|0.352257|59|True|
|pre_select|2|fd44aff2-b275-41b2-9a56-46acb3e772aa|0.396455|59|True|
|post_select|0|2eaecb1c-1c62-4731-9136-97411b97ecc1|0.235713|9|True|
|post_select|1|04f71d97-a61b-440c-8ff1-98ec055aea10|0.206101|9|True|
|post_select|2|87b049c6-175a-488d-ab8b-fc5af2d69c89|0.242938|9|True|
|pre_confirm|0|e6971056-a2bd-4faf-a5cd-9cea8877589c|0.317090|12|True|
|pre_confirm|1|dfa4ec70-0013-4120-9a01-f48be0e65c9b|0.324680|12|True|
|pre_confirm|2|0ae5ec22-5247-46aa-8d28-f24ab839db20|0.316579|12|True|

|步骤|native请求/帧|age最小/最大秒|native累计均值秒|正确有效|
|---|---|---|---|---|
|settlement|13|0.368496 / 0.568907|0.239063|3/3|
|pre_select|59|0.352257 / 0.396455|0.204499|3/3|
|post_select|9|0.206101 / 0.242938|0.055688|3/3|
|pre_confirm|12|0.316579 / 0.324680|0.153351|3/3|

没有以均值覆盖任何过期帧。只证明有限样本的动作级观察可行性，不证明长期Hz或并发竞态可靠性。CPU/RSS原始数据保留于各process.json，统计归属须区分venv launcher与实际Python子进程。

## 独立20场景矩阵

20张独立FrameID、固定实际B几何，20/20通过；最大age0.720063秒，全部来源当前且未过期。12正常场景覆盖A/B/C/D的pre_select、post_select、pre_confirm。

确认变体按既有SCENARIOS语义：disabled、no_selection、round_changed、roi_duplicate、overlay、shift、wrong_identity七种不安全场景全部拒绝，snapshot=null、targets=[]；第八种off_roi_duplicate是此前owned-ROI裁决允许的对照，正常唯一ROI目标可以MATCHED。**不能将其写成“八种负例均拒绝”。** 本轮保留原场景定义，没有自行恢复整页重复标记拒绝或调整阈值；提交架构复核此与任务书“既有8个确认负例”简称的对应关系。

新manifest与semantic gate校验通过。矩阵本身不产生点击授权，真实流程必须自己的新截图；此次真实流程停在准备阶段，因而没有实机执行新profile guard/选择/确认/结算链路，不能把门禁离线通过写为点击实证。

## 资源与回归

A未启动Maa；B原始、B纠正、matrix、clicks四套Maa均released=true、stop succeeded、errors=[]，Tasker/Controller/Resource按序销毁。五个实机入口均自有Target清除、原Target保留，CDP pending=0、reader=false、connected=false。Quiz输入始终0次；自有测试页的JS场景设置与桌面缩放快捷键单独记录，不冒充真实Quiz点击。

相关回归 **176 passed、1 historical xfailed，17.08秒**，显式模型已加载。覆盖窗口恢复/稳定/漂移、只读两层禁止输入、settlement参数契约、新固定门禁成功/缺文件/坏hash/分组/负例/过期、实际新帧尺寸/裁剪/绑定/文档/age拒绝，以及旧Quiz Action、旧guard、Maa native与CLI配置回归。

Ruff通过；format通过；mypy111源文件通过；wheel/sdist构建通过。未执行全量离线、干净wheel安装或公开CLI答题。历史xfail、OpenCV access violation、页端偶发首轮失败、大raw限制保留，无新增已证根因。

## 复现与下一步

所有实际PowerShell命令见证据README，主要入口：

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
# 每个输出目录必须全新，原失败禁止覆盖
.venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe <new-output> b
.venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe <new-matrix-output> b --matrix
.venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe <new-click-output> docs/evidence/LITE-04/04.2-action-streamlining --controlled
```

有限成本结果已明确：该B窗口新组合有12帧时效初筛和20场景独立视觉证据，当前阻断是真实准备阶段的Windows前台可靠性，而不是此次样本的两秒识别性能。建议下一轮在保持“每键一次、身份不符拒绝”的条件下，单独确认前台获取/保持的可观察协议，再复用本轮固定证据执行两条答题闭环；不重复扩展窗口/模板参数。正式阶段状态由架构主会话复核，04.3本轮未开展。
