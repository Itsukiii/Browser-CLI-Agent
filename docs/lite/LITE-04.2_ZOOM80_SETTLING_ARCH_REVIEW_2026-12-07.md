# LITE-04.2 · Zoom80 Settling 架构复核（2026-12-07）

> 基线：`lite@3783e62fe7e35345144aca684cf050a1388a3bad`；实现与证据提交 `3a137ec`。
> **裁决：分步真实桌面缩放读回 Accepted（技术子项）；最大化窗口几何与首帧时效预检未通过，0 Quiz 点击是正确的安全结果。80% nonraw 点击仍待补证；此前 DPR2 raw/nonraw 四条真实闭环认可状态不变。LITE-04.2 整阶段尚未 Accepted，04.3 未解锁。**

## 核对范围

查看 `docs/lite/LITE-04.2_ZOOM80_SETTLING_HANDOFF.md`、`tests/lite/quiz_zoom80_geometry.py`、`tests/lite/quiz_scoped_click_probe.py`，以及 `docs/evidence/LITE-04/04.2-zoom80-settling/` 的原始 `geometry-live/report.json`、单帧 `01-01.json`、错误日志、SHA256 清单与回归日志。GitHub 复核不等于在 Windows/Edge/Maa 上重新执行；原始 PNG 已在仓库归档，本次核对其索引/哈希记录及相关 JSON，不声称本地重新计算二进制 PNG 哈希。

## 事实审查

- **缩放状态读回已实际通过。** 三次快捷键依次得到 100%、90%、80%，每步仅派发一次，分别采集 3、2、2 次 readback，并达到连续两个匹配稳定样本。首次 Ctrl+0 的首个样本出现 zoom=1.0、DPR仍为1.2，随后变为1.5，证明真实浏览器指标存在过渡态；它支持引入被动读回，不足以反证上轮无记录失败的唯一根因。
- **最大化后几何确实与许可证据不同。** owned WindowID `701528009` 未变化，outer bounds 从正常 `1420×1152` 变为最大化 `1936×1168`；CSS viewport `2390×1335`、raw Capture `2868×1602`、Maa nonraw `1289×720`。已验证基线分别为 `2394×2046`、`2873×2454`、`843×720`。两者宽度近似但高度差异巨大，不能用 DPR/zoom 相同代替真实图像和几何匹配。
- **同一首帧存在独立时效阻断。** 第一次 settlement 13 次 native 识别耗时 2.190354 秒，`source_current=true` 但 `expired=true`，业务状态 `NOT_FOUND` / `stale_action_frame` / `targets=[]`，程序在发布可操作状态前停止。实际没有进入 `check_capture()`，离线只验证了首先遇到的尺寸拒绝；不能宣称实机整套 guard 已通过/全部执行。
- **关闭与回归结果符合交接。** 0 Quiz native click Job/0 CDP click confirmation；native `released=true`、Tasker/Controller/Resource按序释放，原 Target 保留、自有 Target 清理，CDP pending=0、reader=false、connected=false。相关回归 161 passed、1 个历史 xfail；Ruff、format、mypy、构建通过；未运行本轮全量离线与干净 wheel。
- 最初 CDP 未启动导致连接错误，后由用户启动测试端点，唯一一次真实缩放实验记录于 `geometry-live`，无重复执行覆盖失败。历史证据和当前源码只涉及测试探针，不应改变既有产品行为结论。

## 架构裁决与下一步

不再以「最大化」作为复现旧高纵向 CSS viewport（高2046）的主要手段；当前物理桌面的最大化实测内容高度只有1335，在不改变显示/工作区条件下反复最大化没有新的证据价值。优先采用**明确可控的 normal 状态自有窗口**，控制原图宽高比，使 Maa nonraw 短边缩放后的总像素规模接近已测 `843×720`，但仍视为一套**新的真实窗口配置**，以完整新帧身份/几何/时效验证决定准入。

执行路线使用分阶段闸门：
1. 至多有限个只读窗口尺寸探针，先证明 80% desktop zoom 稳定、整张 Quiz UI 可见、常规 Action 各步识别时效 < 2s；失败记实测证据并停止本轮，不扩展 raw+all cases。
2. 性能和正确性初筛通过，才制作该**实际尺寸**的完整20场景独立安全矩阵与固定哈希，保留负例；新清单只属于该配置，不修改旧242份基线证据。
3. 新证据通过后才串行做正确/错误各一条真实选择→确认→计分/新回合测试，所有单帧与点击约束原样保留。

本轮是 80% nonraw 的**有界可行性决策**：如果现实窗口仍难以在2秒内满足动作级安全读帧，交付明确阻断证据，并由架构主会话评估将其作为独立性能工作流，避免继续阻塞已获成功证明的 DPR2 路线。后续任务：`docs/lite/LITE-04.2_ZOOM80_CONTROLLED_WINDOW_TASK.md`。
