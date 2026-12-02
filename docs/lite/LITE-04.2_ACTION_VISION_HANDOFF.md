# LITE-04.2 · R1/R2 Action Vision 实验交接

2026-12-02 · Codex 单主 Agent · 基线 `lite@73ca29c`。

**结论：未通过。停止继续扩展识别实验，交架构主会话裁决；04.3 保持冻结。**
R0 Accepted 不变。本轮发现真实可操作重复按钮漏拒绝，以及动作前计划超过两秒来源时效。
新增模块是未注册的实验实现，不得用于正式点击授权；未运行 Quiz native click 或自动答题。

实现、原始证据和回归提交：**`1112924`**。
本交接单独提交；最终交接提交号以 `git log -- docs/lite/LITE-04.2_ACTION_VISION_HANDOFF.md` 为准。

## 1. 已实现的有限范围

- `src/bca/lite/resources/quiz/page.html`：确认按钮具有人类可见的“已选择 B · 确认 / OK”文本，以及独立 identity / ready 标记。原生 disabled CSS 隐藏 ready，显示 blocked；原 `quiz.js` 回合、10秒换题、计分及旧轮保护不变。
- `tests/lite/generate_quiz_action_assets.py`：代码绘制三个原始64×32 PNG，CC0，无截图裁剪、第三方图像或字体。`glyphs.json` 保存SHA256；`quiz_assets.py` 验证并准备8～128px高的有限模板变体。没有自行实现OCR或模板匹配。
- `src/bca/lite/quiz_action.py`：纯 `QuizActionVision.plan_step/observe_step`、不可变 `QuizActionSnapshot/Result`。复用现有 QuizPlugin 的请求配置和 MaaVisionFacade，不创建 Runtime、Coordinator、worker 或输入流程。
- 每种步骤具有独立 `quiz.action.v1:<step>:` 请求命名空间；精确检查请求数量/键/算法、候选唯一、有限分数、ROI、来源current/expired及读取时两秒deadline。Monitor batch不能混入Action计划。
- `pre_confirm` 同帧检查expected round、selected、可选expected score、identity/ready整页唯一候选、局部method3守卫及几何一致性。失败返回无targets的BusinessState。**这些守卫仍有下述实测漏拒绝，不能宣称fail-closed已经完成。**
- 动作数字保留原 native only_rec 与独立数字模板一致、唯一及margin≥.15，不从Monitor结果复制数字/坐标/ObservationRef。R0源码和已验收语义未修改。
- `QuizActionResult`只携带Frame ID和deadline供追踪；不能替代真实batch/source对象。将来04.3仍须在现有gate内逐步新截图、保留精确对象身份并由Facade/Bridge执行一次性授权。此次未实现该写路径。

| 步骤 | 同一新截图的识别内容 | native请求数 | 目标提案 |
| --- | --- | ---: | --- |
| pre_select | round、score；题目+四选项各10模板及only_rec；四项neutral/selected | 65 | 四个本帧option候选 |
| post_select | round、score；四项neutral/selected | 10 | 无 |
| pre_confirm | round、score、八个选中态请求；整页identity/ready method5 + 局部各method3 | 14 | 本帧confirm候选，**实验存在漏拒绝** |
| settlement | round、score、题目10模板+only_rec | 13 | 无 |
| score (`?`读计划) | score OCR | 1 | 无 |

后两步仅返回新读数，没有实现+1/-1/delta0归属状态机。原完整67请求QuizPlugin保留作历史接口，新的确认按钮不再使用旧neutral图标，**旧full67并不是新页面可用的动作入口**。CLI仍只使用已验收fixture；Quiz尚未注册。

## 2. R1 的决定性失败证据

根目录：[`../evidence/LITE-04/04.2-action-vision/`](../evidence/LITE-04/04.2-action-vision/)。

最终修正夹具的 `zoom-guards/0007.png` 和 `0007.json`：80%真实浏览器缩放、nonraw，实际Frame ID保存在该JSON中。图片明确显示两个同样式、可操作的确认按钮；测试克隆保留CSS身份并安装确认处理器。

| 位置 | identity分数 | ready分数 |
| --- | ---: | ---: |
| 正常按钮 | .952567 | .947700 |
| 第二个按钮 | .870514 | .865173 |

第二个按钮出现在 Maa `all_candidates` 中，但未进入 `.9` filtered 集合；最终解析器据此错误发布confirm target。`0008.json` 的opacity .3弱重复也漏拒绝。二者均未过期，**不能用“没有实际点击”解释为安全通过**。

`zoom-guards` 共30帧：正常6帧中3有效、3raw过期；负例24帧中10有效拒绝、12raw过期、**2错误目标提案**。100%/125% nonraw拒绝重复，不能抵消80%的反例。正常原始DPR矩阵confirm为20/24有效（83.3%），低于95%。

这不是要求所有轻微模糊必拒绝的额外光学契约，而是真实多个可操作目标的歧义。到此停止调整阈值和技术路线。`test_known_real_zoom_duplicate_must_reject` 以strict xfail记录该缺陷，绝不计作通过回归。

## 3. R2 每步成本与时效

`validation`：四个新seed、DPR1/1.5/2 × raw/nonraw，150张独立截图；包含30次新分数OCR（0/-1/-20/-305/12345）、完整步骤及60个拒绝场景。逐帧PNG、完整native结果/候选、oracle、Frame ID、逐请求耗时均保存。

| DPR/raw | pre_select有效/4 | pre_select mean秒 | pre_confirm有效/4 | pre_confirm mean秒 |
| --- | ---: | ---: | ---: | ---: |
| 1 / true | 2 | 1.930 | 4 | .988 |
| 1 / false | 0 | 2.524 | 4 | 1.254 |
| 1.5 / true | 0 | 2.479 | 4 | 1.794 |
| 1.5 / false | 0 | 2.448 | 4 | 1.318 |
| 2 / true | 0 | 2.987 | 0 | 2.722 |
| 2 / false | 0 | 2.587 | 4 | 1.436 |

DPR2 raw：pre_select p50/p95=2.946/3.276秒；pre_confirm=2.720/2.889秒。post_select单样本1.032秒、settlement单样本1.063秒；score五样本mean .655秒、p95 .743秒。小样本不构成长时稳定性保证。所有发布的正常数字/round/score与本次oracle一致，但**过期样本不能计入正确可用率**。

成本分解（DPR2 raw正常均值）：

- pre_select native共2.735秒；七个OCR共1.748秒，约64%。没有因观察计划拆分就消除旧OCR瓶颈。
- pre_confirm整页identity/ready method5共1.595秒；round+score OCR .601秒；两局部method3共.021秒。整页查重成本仍显著。
- 首轮整页method3方案在DPR1 raw确认即需4.728秒，两个搜索耗时4.163秒，已停止该方案。

真实80/100/125%桌面缩放×raw/nonraw `zoom` 48帧，`zoom-guards`修正重复夹具30帧。真实DPR/viewport/zoom前后比值记录在report中并断言；使用精确自有窗口foreground守卫，结束恢复Ctrl+0。raw关键步骤仍超时。**未开展真实10秒回合内完整操作流程验收**：冻结时钟用于可复现视觉隔离，时效用真实monotonic；不能将几个延迟相加当作十秒流程成功。

外部psutil：validation真实工作PID **35320**，平均3.672核，峰RSS324,747,264 bytes、Private805,371,904 bytes；不是空闲venv父进程7160。原始CPU/RSS/Private及isolated Edge进程数据在各`*-process/process.json`，派生`metrics-summary.json`保留。CPU值包含初始化/导航/证据写盘的整个进程期，不是单步识别独占CPU。

`summary.json`可由`tests.lite.quiz_action_summary`重建；p95采用nearest-rank。elapsed在识别和解析完成时截止，随后才读取DOM oracle/存PNG/JSON，因此没有把证据写盘计入单次识别延迟；不是连续Hz测量。**没有把R0 ≥1Hz偷换为Action性能通过。**

## 4. 失败保留、测试边界与关闭

- `pilot`、`independent`：原始各13帧保留。测试脚本误用了`facade.close()`，正确API应为`aclose()`；因此两轮不能证明正常native销毁，也没有完整report。用户提到可能关过窗口，但实际异常是脚本AttributeError，不归因于用户。
- `validation`原始负例passed只检查无targets，含10过期帧；summary按diagnostic剔除后仅50次有效拒绝，不改原始JSON。其no_selection还同时改变round，不能独立证明selection守卫。
- `zoom`初版克隆更换ID，导致CSS/事件不一致；三个nonraw重复仍错误发布目标，全部保留。`zoom-guards`只修正夹具，不改算法，再证明上述两个真实可操作重复失败；其no_selection使用当前新round，实际以selection_changed拒绝。
- `validation/zoom/zoom-guards`共18次native关闭全部released=True，顺序tasker→controller→resource，stop succeeded。各report均pending=0、reader=False、connected=False，测试Target关闭且此前Target保留。资源上下文直到关闭成功才退出；失败不安全释放时探针退出进程。
- 首轮异常可能留下测试Target，后续探针不擅自关闭不明既有Target。正常轮关闭均有独立证据。
- 所有Edge/Maa实验串行；离线native回归在最后探针退出后开始，Edge fixture回归又在离线结束后开始；wheel native最后单独执行。本轮没有子Agent，未更改硬模型配置。
- 历史OpenCV access violation仍未归因；本轮未复现不意味着问题解决。保留旧失败、性能和所有历史证据。
- 正常视觉矩阵选中B；A/C/D真实选中态专项、更多字体/长整数和完整Action独立数字矩阵未扩展。关键步骤已触发失败停止条件，不能提前声称R1/R2完整覆盖或R3通过。

## 5. 质量回归与可复现命令

| 检查 | 本轮实测 |
| --- | --- |
| 全量离线 | 990 passed / 74 deselected / **1 xfailed**，136.50秒 |
| 新步骤纯解析 | 23通过；额外1 strict xfail保留实际重复漏拒绝 |
| 真实页端规则 + 原fixture CLI | 10 passed / 1 skipped，51.20秒；跳过显式65秒CLI长跑 |
| Ruff | 全仓check通过；代码format通过233文件 |
| 全仓format | 权威LITE-04_DESIGN.md旧代码块格式失败，原日志保留，未擅改架构文档 |
| mypy | 111源码文件通过 |
| build | wheel/sdist成功，见build-final.txt |
| 干净wheel | 新venv安装，`C:/Windows/Temp`下`python -I`，确认site-packages来源、模板定位、模型hash验证；真实新截图native OCR读出-305，关闭成功且临时资源删除 |

wheel验证不是完整动作/确认准确性验收，未掩盖上述失败。旧架构离线测试只作兼容回归；新阶段证据来自本轮真实Edge/Maa记录。

PowerShell，从仓库根目录（需要已启动独立9341；各命令**串行**）：

```powershell
$env:BCA_CDP_ENDPOINT = 'http://127.0.0.1:9341'
$env:BCA_OCR_MODEL = (Resolve-Path .maa-models/ppocr-v3-en).Path
.venv/Scripts/python.exe -m tests.lite.stability_probe <new-process-dir> -- .venv/Scripts/python.exe -m tests.lite.quiz_action_probe <new-evidence-dir> matrix
# 实际桌面缩放：将mode改为zoom或zoom-guards，保持测试窗口可见。
# 预期整体返回1：本报告明确记录性能/查重断言失败。
.venv/Scripts/python.exe -m tests.lite.quiz_action_summary docs/evidence/LITE-04/04.2-action-vision
.venv/Scripts/python.exe -m pytest -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

干净wheel探针：`tests/lite/quiz_action_wheel_probe.py <absolute-model-dir> <absolute-manifest> <endpoint>`，使用新venv Python的`-I`并从异目录执行。完整版本/命令在process.json、wheel-install.txt、wheel-native.txt及测试日志中。

## 6. 提交架构主会话的最小决策事项（尚未实施）

1. **确认查重需要独立于接受阈值的可疑候选协议**。本轮证明两组真实标记可同时低于.9；不能仅把阈值改成略低于.865来宣布解决。建议评审一次有界、预先冻结的疑似候选空间配对/几何检查实验，或调整可见标记协议后重新独立验证。仍只使用Maa结果，不自行匹配像素。
2. 为降低DPR2整页搜索成本，可评审“一个整页身份查重 + 每个候选的局部激活守卫”，前提是不会遗漏疑似第二目标；本轮未实现，也未假定必然提速。
3. pre_select的五个only_rec成本仍高。R0模板独立性通过**不自动授权删去Action OCR仲裁**。如架构考虑为Action的本次新截图明确批准独立数字模板计划，或按用户所选字母进一步裁剪必需字段，应重新固定安全契约并做独立验证；不可直接复用Monitor值或旧帧授权。

不建议放宽两秒、正常≥95%、零错误目标或受支持DPR/缩放矩阵。等待架构决策后才继续算法工作；本报告不是R1/R2 Accepted申请，更不是04.3放行。
