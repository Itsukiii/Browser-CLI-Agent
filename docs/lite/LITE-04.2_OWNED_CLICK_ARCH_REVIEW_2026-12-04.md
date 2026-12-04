# LITE-04.2 · Owned Quiz Click 架构复核（2026-12-04）

> 审查基线：`lite@0bdc56a6362535aefd26c0ddbbf21c4f0b22479c`；实现与原始证据 `631224c`。
> **裁决：DPR2 raw / nonraw 的受控真实 Quiz 点击技术闭环认可；80% nonraw 的准入拒绝行为正确，闭环仍待补证；LITE-04.2 整阶段尚未 Accepted，04.3 正式 CLI 阶段保持等待。**

## 核查依据

- `docs/lite/LITE-04.2_OWNED_CLICK_HANDOFF.md`；
- `tests/lite/quiz_owned_click_guard.py`、`quiz_scoped_click_probe.py`、`test_quiz_click_gate.py` 和证据哈希清单；
- `docs/evidence/LITE-04/04.2-owned-click/first/report.json`、`first-process/stdout.txt`、`stderr.txt`、`click-trace.json`、`analysis.json`、测试及质量日志。

此复核直接查看 GitHub 提交的代码和证据；并未在 Windows / Edge / Maa 环境重新运行实验。成功确认以原始实验记录为准，派生索引用于交叉比对。

## 验证结论

1. **真实成功链路：四条闭环通过。** DPR2 raw 和 nonraw 分别完成正确、错误选择，四组均由新截图识别、选择、再观察选中态、确认、再观察结算组成；合计八次点击都有唯一 FrameID、Maa Job ID、native succeeded=true 以及 CDP confirmed，实际得分 `0→+1` 或 `0→-1`，回合 `000001→000002`，结算与独立页面 oracle 相符。最长点击前来源年龄约 0.7656 秒；四组全过程 1.757～2.886 秒，低于真实题目 10 秒限制。
2. **授权来源：本轮测试入口按先证据、后连接顺序执行。** 基线清单锁定 242 文件，matrix 80/80 入准；zoom80 中 nonraw 20/20 入准，raw 20 条原始证据保留、排除于准入。新增 guard 对截图/Maa 大小、原图大小、viewport、DPR、zoom、document、绑定、裁剪/滚动及时间进行逐新帧检查，复用现有 Coordinator 独占事务、一次性 ObservationRef 与 native/CDP 双确认。
3. **80% 首帧拒绝正确。** 本轮真实 CSS viewport=1747×1326、raw=2097×1590、Maa=950×720；原许可组合分别为 2394×2046、2873×2454、843×720。实际缩放与 DPR 正常，但图像/窗口几何不在原已验证白名单。源码在产生该配置的任何点击前抛出 `VisionError: unapproved image dimensions`，后续 case 停止，原始失败日志保留。这证明守卫起效；尚不能证明 80% nonraw 的点击闭环。
4. **清理与回归：** 三套 native 实例 release 成功，CDP pending=0/reader=false/connected=false；自建 Target 清除、原 Target 保留。新门禁 33 passed；离线 990 passed / 37 skipped / 74 deselected / 1 historical xfail；显式提供模型的独立专项 82 passed，覆盖该 37 项；Ruff/mypy/格式与 wheel/sdist 构建通过。既有历史失败仍按原始记录保留。

## 架构边界与下一步

- **Accepted（限定技术证明）：** DPR2 raw/nonraw 自有 Quiz 页面的小样本真实选项—确认—结算双确认闭环。
- **正确拒绝、待补证：** 80% nonraw 实际窗口几何变化；坚持由真实截屏和强观察许可，不以配置名称直接放行。
- **阶段状态：** R0 Monitor 既有 Accepted 不变；R1/R2 的完整 LITE-04.2 尚未 Accepted，长期竞态、故障与窗口配置可重复性需要后续证据；LITE-04.3 正式 CLI 仍待架构解锁。
- **下一份执行任务书：** `docs/lite/LITE-04.2_ZOOM80_GEOMETRY_TASK.md`。优先以最小测试代码恢复已验证窗口几何；若环境不能复现，则独立建立实际窗口的新视觉准入证据后再进入受限真实点击。所有未通过、拒绝与超时原样记录。

审查结论不扩大现有产品功能承诺，也不推断四条成功样本可代表长时间稳定运行。
