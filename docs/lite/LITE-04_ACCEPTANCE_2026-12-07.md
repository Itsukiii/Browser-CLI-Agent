# LITE-04 · Quiz Demo 正式阶段验收（首版受控场景）

> 日期：2026-12-07。
> 审核对象：`lite@8b0ebc8e962da6997ad34274d2a6175627197f14`；LITE-04.3 实现及原始证据 `5e53a9c9bd0041e399decaca9d34a85ce66d6787`。
> **裁决：LITE-04 Quiz Demo 在明确支持的自有页面/DPR2/nonraw 配置下正式 Accepted；LITE-04.3 正式 Quiz CLI 最小完整原型 Accepted。允许推进 LITE-05 雀魂业务适配。** 首版受控场景的验收不等于任意分辨率、任意网页或长时运行均已通过。

## 验收后缺陷补充（2026-12-07，用户真实手工验证）

用户在正式CLI使用中发现：周期观察约每0.75秒使Quiz窗口内容短暂铺满整个窗口；`stop` 即停止，`resume` 即复现，CSS变换锁定仍无法消除。该现象是**影响用户使用的观察副作用**，此前自动化成功用例未覆盖窗口肉眼观感。原有输入、分数与原生释放的功能证据维持有效，但**持续观察时无可见扰动的体验验收目前未通过**，不能再仅以本文件的 Accepted 表示完整用户体验已无阻断缺陷。

权威根因追查与修复任务：`LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md`。修复前优先处理本缺陷，之后再开展LITE-05真实页面适配；根因须实机定位，当前仅有高度可信的CDP截图与设备模拟关联假设。

## 人工复验与关闭记录（2026-12-07）

针对上述用户验收后闪烁缺陷，`lite@5be02b0` 完成修复及源码/实验/操作轨迹复核，用户已明确反馈亲自验收通过、无问题。**已确认该显示闪烁问题关闭**，原LITE-04功能验证成立。另须区分：Quiz独立网页+普通Target绑定是下一步架构工作，尚未经真机验收。详见 `docs/lite/QUIZ_CAPTURE_FLICKER_FIX_HANDOFF.md`。

## 1. 复核的真实性与证据

直接审核 GitHub `lite` 上的：

- `docs/lite/LITE-04.3_QUIZ_CLI_PROTOTYPE_HANDOFF.md`、`docs/lite/QUIZ_CLI.md`、`configs/quiz.example.toml`；
- `src/bca/lite/quiz_flow.py`、`quiz_page.py`、`cli_session.py`、`cli_config.py`、`interactive.py`、`observation.py`、`vision.py`；
- `docs/evidence/LITE-04/04.3-quiz-cli-prototype/final/report.json`、`final/plain.txt`、`faults/report.json`、`analysis.json`、回归日志与安装来源清单；
- LITE-04.2 已审核的 DPR2 raw/nonraw 真实试验，以及 R0 Monitor Accepted 记录。

这些是远端代码与真实 Windows/Edge/Maa 日志的独立交叉复核，**本架构会话未另行在 Windows 执行原生实机实验**，不把录制日志冒充二次实测。

## 2. 可实际使用的纵向闭环

正式 `bca-lite.exe` wheel 安装入口创建自有 Quiz 页面，CSS `960×640`、DPR2、100% page zoom、Capture `1920×1280`、Maa nonraw `1080×720`，CLI 按真实 Frame/几何进行核对，固定观察来源绑定。页面为每次会话独立的 loopback HTTP 来源，避免继承实验中已有 data URL 的浏览器缩放状态；首次缩放拒绝与后续修正日志保留。

最终 `final/` 真机运行证据：

| 事件 | 视觉与业务观察 | 终端或输入 |
| --- | --- | --- |
| 自动换题 | 题号 `000001→000002`，题目与选项变化 | 监控自动输出 `【题目已更新】` |
| 小写 `a` | 题目 6，A=6，得分 `0→1`，题号 `000002→000003` | `option_A` 与 `confirm` 均 native succeeded 且 CDP confirmed |
| 大写 `A` | 题目 2，A=3，得分 `1→0`，题号 `000003→000004` | 另两次独立 native/CDP 双确认 |
| `?` | fresh screenshot 新 FrameID `bda21ba8-76ba-40a2-8f22-5e179c792680` | 视觉查得分 0 |
| `quit` | CLI exit 0，native released=True，CDP pending=0/reader=False | 自有 Target 清除、原有 Target 保留 |

四次输入使用四个不同的新来源 FrameID，独立的后置选中/激活检查与视觉结算，测试端 DOM 仅作为事后 oracle。最终 `final/` Monitor 含命令占用 1.068Hz、空闲段 1.373Hz；Action 最大来源年龄 0.680秒，维持动作级2秒预算；真实两条业务事务内部耗时2.348秒与1.912秒，命令至输出含终端调度2.829秒和2.768秒。这些都是短样本，非长期稳定性结论。

## 3. 安全、质量与遗留

- 换题竞争 `faults/` 在剩余0.2s提交 `A`，允许已经确认的一次选项点击，但 `post_select` 观察到回合变化后拒绝确认，得分保持0；自有 Target 消失后新命令拒绝、资源正常释放。此结果代表**有输入发生但不会盲目进行第二步**，不是零点击竞态。
- 当前生产 `QuizAnswerFlow` 复用同一 Coordinator 事务独占门、步骤级新截图、Frame/Target/session/文档/几何核验、一次性 ObservationRef、2秒动作来源、唯一候选、native/CDP双确认和 unknown 不重复输入。Query `?` 为独立 score 新帧，业务结算按新题/分数差确认。
- 真实 Windows+ConPTY 入口来自 wheel；安装的全部 `bca/lite/*.py` 源文件与构建工作树逐字节相符的校验记录已提交。相关 `tests/lite` 离线+显式模型回归 **330 passed / 29 browser deselected / 1 historical xfail**，专项31通过；已有 fixture CLI 实机回归1通过；Ruff、format、mypy、wheel/sdist均通过。
- 运行中 CPU 约3.54逻辑核（final子进程统计），峰值RSS约160.33MiB，属于需要跟踪的性能成本；真实80%窗体焦点问题、高raw时效、历史OpenCV access violation、多浏览器/分辨率、长时/压力测试仍有待后续迭代。前期尝试失败、模型环境纠正及安装旧wheel报错原始日志均保留。

## 4. 阶段边界与后续路线

**本次正式验收的产品价值是一个可以从 CLI 真实操作、读取、查询、确认结果并安全退出的完整技术原型。** 对当前明确支持的场景进行必要正确性、安全性和资源验证；其他窗口、缩放与极端故障矩阵转为独立后续工作，并非进入 LITE-05 的先决条件。

下一阶段开展 `LITE-05` 雀魂 WebGL 页面业务插件。首先在一张真实可访问的游戏页面截图上，实现一个明确可用的场景观察闭环，再增加第二场景、状态迁移、手牌公开信息及用户命令。参考 `docs/lite/LITE-05.1_MAJSOUL_SCENE_PROTOTYPE_TASK.md`。

**工程原则：** 先真实场景最小完整原型 → 端到端验收 → 逐步扩展场景及回归/压力/debug，测试覆盖范围随产品能力成熟而增长。LITE-05 阶段不因 LITE-04 的跨窗口性能缺口而停滞。

本次 Accepted 只针对 `lite`，`main` 的历史 BCA-00～04 保持不变；LITE-06 发布验收仍另行执行。
