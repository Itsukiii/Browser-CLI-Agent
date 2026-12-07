# LITE-04.3 Quiz CLI 最小完整原型交接

日期：2026-12-07。基线 `lite@43e3b4c`。本报告提交实现与证据，正式 Accepted 由架构主会话裁决。本轮由主 Agent 完成，未启动子 Agent；Edge/Maa 实测串行。

## 1. 已实现的用户闭环

正式安装的 `bca-lite --config configs/quiz.example.toml --create-quiz` 创建自有页面，持续显示题号、题目与四个选项，支持 A/B/C/D 大小写答题、双步骤真实点击、视觉结算、`?` 新截图查分和安全退出。使用步骤见 [QUIZ_CLI.md](QUIZ_CLI.md)。生产路径不读取 DOM 答案；探针只在测试侧读取事后分数/回合作为 oracle。

支持范围为 CSS 960×640、DPR2、原始截图1920×1280、Maa nonraw1080×720、100%页面缩放。每步校验真实几何、完整视口、绑定、URL与来源年龄；并非仅相信 Emulation 参数。模型由配置显式加载并核验 manifest，MaaFramework v5.16.1。80%及任意外部Quiz不是本轮支持范围。

## 2. 源码与接口

- `src/bca/lite/quiz_flow.py`：`QuizSessionPlugin` 将 R0 五数字模板 Monitor 与题号 OCR 接入 BusinessPlugin（51个请求），只读状态无 VisualTarget。`QuizAnswerFlow.execute_text()` 封装 pre_select → 点击选项 → post_select → pre_confirm/分数基线 → 点击确认 → settlement；每步重新截图。`?`独立读取score，不使用缓存。
- `src/bca/lite/observation.py::run_exclusive`：小范围应用事务接口，与周期观察共用现有独占门、停用/退休检查和取消清理；不新增 Runtime。InputUncertainError 退休整个会话，禁止重发。
- `src/bca/lite/cli_config.py`、`cli.py`、`cli_session.py`：显式quiz/create-quiz配置，拒绝混用外部target/fixture，要求2秒来源时效与≤1秒观察间隔；生命周期持有bundle、HTTP服务、Target、Bridge、Maa、Coordinator，原生确认释放后才关闭依赖。
- `src/bca/lite/quiz_page.py::serve_quiz`：临时回环HTTP服务、每会话唯一`.localhost`主机、无缓存；解决实测的data URL继承历史缩放。服务只持有自制静态页面，不承担业务状态判定。
- `interactive.py`：可选命令执行器/显示函数，复用编辑、Busy拒绝、stop/resume、quit/EOF/Ctrl+C。Busy期间查询也明确拒绝、不排队，空闲后重新查询；所有实际执行仍串行。
- `vision.py`：新增native Job及CDP确认取证日志，保持既有输入结果语义。`quiz_action.py`仅更新用途说明，未改已批准识别算法或阈值。

Monitor仅显示，点击必须来自本步骤新帧的唯一目标。ObservationRef一次性、native/CDP双确认与未知不重试不变。提交后最多3次新截图等待，事务有界；分数差、轮次或题目无法归因时输出Unknown，不把native成功当作业务成功。取消走Coordinator关闭协议；原生释放失败保留依赖并由既有入口终止进程。

## 3. 真机轨迹与首次失败

原始目录：[04.3-quiz-cli-prototype](../evidence/LITE-04/04.3-quiz-cli-prototype/)。`terminal.txt`保留ConPTY原始输出，`plain.txt`为去控制码版，`report.json`记录终端命令与DOM oracle，PNG为事后截图。`*-process/process.json`记录外部资源采样。实际入口来自wheel安装，并非测试替代入口。

首次 `first/` 启动拒绝，未点击：历史data URL的80%缩放使几何成为CSS1200×800、DPR约1.6、zoom约0.8，虽然原图仍1920×1280。`startup-diagnostic.txt`保存实测诊断。没有放松门禁；改为独立HTTP来源后 `second/`、`third/`、最终wheel的 `final/` 均完成闭环。首次失败与所有中间日志保留。

最终 `final/`：自动观察真实10秒换题 #000001→#000002；随后：

| 终端操作 | 视觉题目/选项 | 事后分数及轮次 | 结果 |
| --- | --- | --- | --- |
| 小写 `a` | 6；A6/B7/C2/D0 | 0→1，000002→000003 | 回答正确，两个点击均双确认 |
| 大写 `A` | 2；A3/B2/C9/D7 | 1→0，000003→000004 | 回答错误，两个点击均双确认 |
| `?` | 新截图查分 | score=0 | FrameID `bda21ba8-76ba-40a2-8f22-5e179c792680` |
| `quit` | 退出 | exit=0 | released=True；pending=0；reader=False；自建Target消失，原有Target保留 |

完整选项/确认FrameID、Job ID、native=True/CDP=confirmed、各步观察年龄在 `final/plain.txt` 与 `analysis.json`，共四次实际点击。整个答题跨多张新截图，不能把事务总耗时误作单帧来源年龄。

真实竞争 `faults/`：剩余0.2秒时输入A；选项点击已confirmed，post_select新截图发现000001→000002，返回round_changed，**没有确认点击**，分数保持0。新截图查询后主动关闭自建Target，后续A被退休会话拒绝，退出资源完整释放。没有将此次竞争描述成“零输入”。

## 4. 性能与证据统计口径

| 运行 | Monitor含命令占用Hz | 空闲段Hz | Monitor平均/最大年龄(s) | Action最大年龄(s) | 事务内部到结算(s) |
| --- | --- | --- | --- | --- | --- |
| second | 1.317 | 1.340 | 0.289 / 0.449 | 0.334 | 1.042、0.964 |
| third | 1.300 | 1.339 | 0.283 / 0.416 | 0.329 | 1.102、1.027 |
| final | 1.068 | 1.373 | 0.429 / 0.727 | 0.680 | 2.348、1.912 |

每次19个有效Monitor；Hz=(N-1)/(最后完成时刻-首个完成时刻)，含命令列保留事务阻塞时间，空闲列为首次Action前样本（second/third约10.45秒，final约9.47秒）。这不是启动/退出全生命周期吞吐，也不是长期稳定性结论。最终终端驱动送入到收到结果为2.829/2.768秒，包含锁等待和终端轮询；来源有效性仍逐帧≤2秒。

外部psutil7.2.2采样覆盖测试驱动、ConPTY、应用及独立Edge进程树。`analysis.json`按PID给出RSS峰值与CPU时间增量，CPU%=100×CPU秒/采样墙钟秒（单核100%，多线程可超过100%）。最终高CPU应用子进程PID9116：60样本、23.804秒、84.328CPU秒、354.27%、RSS峰值160.33MiB；second/third对应高CPU进程为308.17%/315.40%、159.18/160.50MiB。启动器的0%不能代表应用CPU；不同PID的RSS峰值不能简单相加作同一时刻总量。原始文件还保留Edge、系统commit与可用内存，未声称零额外负载或低CPU。

## 5. 回归、构建与复现

Windows PowerShell，模型已显式配置：

```powershell
$env:BCA_OCR_MODEL = (Resolve-Path '.maa-models/ppocr-v3-en').Path
.venv/Scripts/python.exe -m pytest tests/lite -m 'not browser_integration'
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m ruff format --check src tests examples plugins
.venv/Scripts/python.exe -m mypy
.venv/Scripts/python.exe -m build
.venv/Scripts/python.exe -m pip install --force-reinstall --no-deps dist/browser_cli_agent-0.2.0-py3-none-any.whl
.venv/Scripts/python.exe -m tests.lite.stability_probe OUTPUT_PROCESS -- .venv/Scripts/python.exe -m tests.lite.quiz_cli_probe OUTPUT_CLI
.venv/Scripts/python.exe -m tests.lite.stability_probe OUTPUT_PROCESS -- .venv/Scripts/python.exe -m tests.lite.quiz_cli_fault_probe OUTPUT_CLI
```

`OUTPUT_*`应使用新的目录，避免覆盖证据；真实测试需独立Edge9341且串行执行。探针通过已安装`bca-lite.exe`和ConPTY操作，录制INFO诊断；默认WARNING交互保持增量安静输出。

- 最终全量lite离线/native模型回归：**330 passed、29 deselected、1历史xfail**，29.30秒，`lite-regression-with-model-final.txt`。29项浏览器测试未作为离线通过；本次真实范围另述。
- 新Quiz流程专项：31 passed，覆盖解析、轮次、几何/来源、阶段拒绝、未知不重发、结算pending/不一致、查询新帧、独占串行、取消/释放及HTTP关闭。
- 已有fixture真实可编辑CLI：1 passed，8.88秒，`fixture-test.txt`及`fixture/quit/`；半行编辑、点击/旧授权拒绝、stop/resume、歧义与退出保持可用。未重新声称人工中文IME验收。
- Ruff、格式248文件、mypy113源文件通过；wheel/sdist成功。`installed-provenance.json`给出版本、构建SHA256及**所有lite源文件与实际安装模块逐字节一致**校验。
- 中间回归 `lite-regression-final.txt`因模型环境变量未正确设置为293 passed/37 skipped；纠正为`BCA_OCR_MODEL`后上述330通过。该日志保留，不将跳过作为验收。早期专项曾因仍加载旧安装wheel出现1失败/18通过；重新安装最终wheel后31通过，不掩盖安装边界。

## 6. 遗留与下一步

本轮固定场景真实原型已验证，等待架构验收。CPU较高、运行间延迟波动仍存在；长期压力、跨配置、真实80%窗口前台失败和历史OpenCV access violation均未由本轮短测关闭。原历史xfail（页外人工重复确认标记）保留，ROI内安全与当前批准作用域未放宽。

真实换题竞争目前覆盖一个时间点；不是穷尽所有截图后到点击前TOCTOU。已发生选择时明确停止后续确认；业务结果不确定不自动重放。后续优先让用户实际使用当前原型，再有界增加换题竞争/取消覆盖及CPU优化，不恢复通用Runtime或扩张模板阈值实验。

Git交付：实现、使用说明、测试及原始证据提交为 `5e53a9c9bd0041e399decaca9d34a85ce66d6787`；本报告单独归档。仅推送lite，未改main。`manifest.json`记录57个证据文件的SHA256（文本按LF归一化，PNG按原字节；不包含manifest自身）。
