# LITE-04.2 · Action 计划精简交接

2026-12-02 · Codex 单主 Agent · 架构基线 `lite@f62543c`。

**精简已实现；小规模点击闸门未整体通过，未执行 Quiz 原生选择/确认点击。**
DPR2 raw/nonraw及DPR1/1.5小矩阵通过，80%真实缩放nonraw通过；80%真实缩放raw在本次大尺寸窗口下仍超龄。按裁决停止点击，不缩小支持范围、不放宽两秒、不继续模板阈值试探。

实现、测试与原始证据提交：**`cfe0156`**。本报告独立提交，最终文档提交号可通过`git log -- docs/lite/LITE-04.2_ACTION_STREAMLINING_HANDOFF.md`查询。

## 1. 源码与接口

[`quiz_action.py`](../../src/bca/lite/quiz_action.py)保留现有专用plan/parser结构，未修改Maa、Bridge、Coordinator公共协议或CLI注册。

| 步骤 | 本轮请求 | 与上一轮差异 |
| --- | ---: | --- |
| pre_select | **59** | 50个数字模板 + round OCR + 8个option状态模板；去掉5 only_rec及score OCR |
| post_select | **9** | round OCR + 8状态模板；去掉score OCR |
| pre_confirm | **12** | round/score OCR + 8状态模板 + 合法按钮ROI内identity/ready各1个TemplateMatch |
| settlement | 13 | 保持round、score、题目模板/only_rec；只读 |
| score查询 | 1 | 保持本步新截图OCR，不回退缓存 |

- `pre_select`直接复用R0 `QuizMonitor.plan_monitor/observe_monitor`的五数字原生模板判定、唯一性、margin≥.15和几何规则；Action拥有独立请求前缀，解析时仅把**当前Action batch同一CaptureContext的50条结果**映射给纯解码器。没有读取后台Monitor对象、旧图或旧值，更不把Monitor结果作为授权。
- `QuizActionSnapshot.score`改为`int | None`；pre_select/post_select明确返回None，表示本步未读取，不伪造0或历史分数。真正的分数基线仍须来自pre_confirm新截图。
- confirm两个请求均使用已验证的native method3、threshold .9，查找范围为本图像缩放后的合法按钮ROI `(610,510,260,90)`；候选仍需落在identity/ready各自合法几何区域，并与本帧选中态、expected round相符。点击定位只能引用Maa唯一candidate，不能使用ROI中心。
- ROI内多候选、遮挡、错位、错标记、disabled、无selected、换题保持拒绝；合法ROI外的重复按钮按最新裁决不独立阻断。未修改原页面HTML/JS或视觉资产、数字仲裁阈值。
- 检查精确计划键/数量/算法、current/expired、候选分数/ROI；解析结束再检查deadline，避免解析耗时延长来源时效。Facade/Bridge在未来点击前的精确batch、一次性ObservationRef、native+CDP双确认及unknown退役语义未变。
- 旧strict xfail和所有历史失败证据保留。该xfail记录的是旧全屏唯一性要求，不再代表当前自有Quiz范围内的独立阻断；新增通过用例明确ROI外重复与ROI内重复的区别。

## 2. 真实小矩阵：120个独立Frame

证据根目录：[`../evidence/LITE-04/04.2-action-streamlining/`](../evidence/LITE-04/04.2-action-streamlining/)。

`matrix` 80帧，优先DPR2 raw/nonraw，再DPR1 raw、DPR1.5 raw。每组A/B/C/D各一次pre_select/post_select/pre_confirm；七种拒绝场景和一个ROI外重复正例。**80/80通过，无过期、无错误数字或可执行目标。**

`zoom80` 40帧，用Win32精确自有窗口前台守卫执行真实Ctrl+0及两次Ctrl+-；记录浏览器devicePixelRatio比例，实际80%而非仅CDP模拟。每种raw模式同样覆盖A-D及上述八种场景。

| 配置 | Maa图像尺寸 | 正常pre_select有效 | 正常pre_confirm有效 | pre_select mean秒 | pre_confirm mean秒 |
| --- | --- | ---: | ---: | ---: | ---: |
| DPR2 raw | 1920×1280 | 4/4 | 4/4 | 1.298 | 1.078 |
| DPR2 nonraw | 1080×720 | 4/4 | 4/4 | 1.165 | .927 |
| DPR1 raw | 960×640 | 4/4 | 4/4 | .932 | .692 |
| DPR1.5 raw | 1440×960 | 4/4 | 4/4 | 1.077 | .986 |
| 80% raw | **2873×2454** | **0/4** | **0/4** | **2.842** | **2.144** |
| 80% nonraw | 843×720 | 4/4 | 4/4 | 1.463 | 1.402 |

表中正常均值不含ROI外重复正例；`summary.json`按正/负分组，正组pre_confirm含额外1个ROI外重复样本，因而均值略有区别。p95采用nearest-rank，小样本4/4不能宣称长时稳定性达标。

关键时效：

- DPR2 raw pre_select p50/p95=1.331/1.371秒；pre_confirm（正常+ROI外重复5例）=1.102/1.344秒。
- 80% raw pre_select p50/p95=2.682/3.392秒；pre_confirm（5正例）=2.090/2.329秒。四个正常确认观察全部超过两秒，而不是只有均值偏高。
- 80% nonraw pre_select p50/p95=1.470/1.706秒；pre_confirm（5正例）=1.371/1.506秒。
- 80% raw post_select四例均有效，mean1.643秒；不是所有步骤都失败。

80% raw组20帧中15帧超龄：4 pre_select、4正常pre_confirm、1 ROI外重复正例、6负例；四个post_select和一个遮挡拒绝在时效内。nonraw20帧全部通过。**这15帧不能记作有效视觉拒绝或可用正例；没有发布任何超龄target。**

负例定义：disabled；无选择但expected round使用当前新round；旧expected round；在合法按钮内复制identity；用红色按钮遮住identity；identity位置偏移；把identity替换为ready图像。ROI外克隆仍保留合法按钮不变，作为非阻断正例。最终检查BusinessState.targets，不以native best分数代替。

120张截图Frame ID全部不同。有效pre_select共20帧，question覆盖0/1/2，题目+选项合计覆盖0/1/2/4/5/7/8/9；**不是新的0～9全覆盖验收**。每次都用当步截图识别，未引用R0旧180帧作为本轮通过证据。逐帧PNG、完整native候选、oracle、结果、请求数量及耗时见各编号JSON。

## 3. 性能边界与成本

本次80%桌面窗口的runtime：devicePixelRatio约1.2、innerWidth2394、innerHeight2047；实际raw图2873×2454，明显大于DPR2仿真1920×1280。模板、ROI和截图处理成本均随图像尺寸变化，不能把失败简单归因于“DPR2”或“80%”。本轮**没有调整窗口大小重定义支持范围或切换nonraw来掩盖raw失败**。

正常样本平均成本：

| 配置/步骤 | native总秒 | OCR秒 | 截图+传输/其他成本（elapsed减native，非纯截图计时） |
| --- | ---: | ---: | ---: |
| DPR2 raw pre_select | 1.009 | .326 | .288 |
| DPR2 raw pre_confirm | .813 | .458 | .265 |
| 80% raw pre_select | 2.090 | .392 | .752 |
| 80% raw pre_confirm | 1.461 | .657 | .683 |
| 80% nonraw pre_select | .750 | .361 | .714 |
| 80% nonraw pre_confirm | .632 | .529 | .770 |

图片面积和时延相关，但本轮未做控制其他条件的因果实验，不声称唯一根因。与旧65/14请求的DPR2测量相比观察到明显改善；不同进程/时刻的差异不构成严格硬件基准。

外部psutil：matrix真实工作PID13044，平均3.802核、峰RSS203,747,328、Private683,937,792 bytes；zoom80 PID16552，平均1.822核、峰RSS307,384,320、Private796,725,248 bytes。原始进程树、CPU、RSS/Private在`*-process/process.json`及派生`metrics-summary.json`，包括初始化、导航和证据写盘的整个进程期。不是空闲venv父进程数据。

elapsed截在解析完成，DOM oracle/PNG/JSON在其后执行。此为Action单步时效测试，不是Monitor Hz。未重跑R0长时频率，也未改变R0已Accepted结论。历史OpenCV access violation仍未归因。

## 4. 点击闸门与本轮明确未执行项

[`quiz_scoped_click_probe.py`](../../tests/lite/quiz_scoped_click_probe.py)准备了仅测试入口的受限实验：显式`BCA_QUIZ_OWNED_CLICK_EXPERIMENT=1`，先检查两个原始视觉report、完整行数和通过状态，再允许建立浏览器/输入对象。

若闸门通过，预定在新建自有Target的真实十秒时钟页面中，用现有Coordinator **同一`_gate`**贯穿新截图读轮次、选项点击、post_select、确认前新图/分数基线、确认点击、结算新图；定位仍交Facade.click消费精确batch，一次性授权由既有Bridge完成；记录native Job成功与本次CDP outcome，非confirmed立即停止，不重发。没有扩展Coordinator公共协议或开放CLI；入口使用私有方法只为隔离技术验证。

**本轮闸门实际结果为拒绝**：`click-gate.json`列出zoom80失败行。调用gate没有连接浏览器，更没有调用该入口的native click；单测证明失败闸门连BrowserSession对象都不会创建。故准备的点击主体**未获真机执行验证**，不能声称同轮两步、+1/-1/0 pending、真实结算、旧帧重放拒绝或点击退出已经通过本轮端到端验收。

原fixture CLI回归中的点击属于既有fixture，不是Quiz集成实验。后续若修订受支持窗口/图像尺寸或继续优化，须先得到架构裁决并重新满足闸门，再执行此入口；不能把当前DPR2子集通过等同于完整闸门通过。

## 5. 回归、失败保留与资源关闭

| 检查 | 实测结果/证据 |
| --- | --- |
| 全量离线 | 994 passed /74 deselected /1 xfailed，130.29秒，`pytest-offline.txt` |
| 最终定向补测 | 30 passed /1 xfailed，含后补的解析deadline及点击门禁测试，`pytest-targeted-final.txt`；未把两批数量简单相加冒充全量997通过 |
| Edge页端+fixture CLI首轮 | **1 failed、9 passed、1 skipped**，62.94秒，`pytest-edge.txt` |
| 页端独立复测 | 1 passed，24.29秒，`pytest-page-recheck.txt`；首轮失败未覆盖 |
| Ruff /代码format | 通过；format237文件；未改权威设计文档的历史代码块 |
| mypy | 111源码文件通过 |
| build | wheel/sdist成功，`build-final.txt` |
| 干净wheel | 新建lite04-streamlining-clean venv，异目录`python -I`确认site-packages、模板路径/模型hash；真实新截图native OCR读取-305，无targets；正常销毁与临时资源删除，`wheel-native.txt` |

页端首轮失败在旧`test_quiz_page.py:128`：三个相隔约10.1秒采样只观察到两个round。随后原样独立复测通过，**没有修改页面JS、测试时序或断言**。可能涉及调度/窗口状态，但未证明根因；不能用复测通过删除首轮失败。本轮静态build/install与非性能回归有重叠，性能矩阵期间没有并行Maa实测。

matrix四次、zoom80两次native close均released=True，Tasker→Controller→Resource、stop succeeded；两个report均pending0、readerFalse、connectedFalse、原Target保留、自有测试Target关闭。wheel额外一次native关闭也成功。所有实际Edge/Maa工作串行；离线native在视觉探针结束后，fixture回归在离线结束后，wheel native最后独立执行。

解析结束deadline检查在矩阵后补入，属于只增加拒绝的保守检查；有专门纯时钟测试，不声称为此重跑了全部真机矩阵。旧xfail不删除、不改为历史成功；新的ROI内拒绝证据在本轮单独归档。

## 6. 复现与下一步

从仓库根目录PowerShell，独立Edge9341已启动，各native命令串行，输出目录必须全新：

```powershell
$env:BCA_CDP_ENDPOINT = 'http://127.0.0.1:9341'
$env:BCA_OCR_MODEL = (Resolve-Path .maa-models/ppocr-v3-en).Path
.venv/Scripts/python.exe -m tests.lite.stability_probe <new-process-dir> -- .venv/Scripts/python.exe -m tests.lite.quiz_streamlining_probe <new-rows-dir> matrix
# 真实80%桌面缩放：把最后一个mode改为zoom，保持自有测试窗口可见。
.venv/Scripts/python.exe -m tests.lite.quiz_streamlining_summary docs/evidence/LITE-04/04.2-action-streamlining
.venv/Scripts/python.exe -m pytest -m 'not browser_integration'
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_action.py tests/lite/test_quiz_click_gate.py -q
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

真实缩放组在本次尺寸下预期整体返回1；完整命令和版本见process.json。干净wheel使用`quiz_action_wheel_probe.py <absolute-model-dir> <absolute-manifest> <endpoint>`，从C:/Windows/Temp以新venv的`-I`运行。点击探针当前会因保存的失败闸门拒绝启动，不能用于绕过该结果。

下一步建议主会话先确定**自有测试窗口/最大raw图像尺寸的验收边界**，或批准针对大图处理成本的有界优化。当前证据支持1920×1280及以下所测矩阵通过，不支持自动推断任意大窗口都能满足两秒。没有自行限制窗口、降低时效、默认为nonraw，也没有继续调模板阈值。

本轮单主Agent，无子Agent或硬模型配置改动；`lite`分支开发，`main`未动。R1/R2整体Accepted和正式Quiz CLI仍交架构主会话审查。
