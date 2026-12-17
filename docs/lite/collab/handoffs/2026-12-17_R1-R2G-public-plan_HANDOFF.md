# 雀魂视觉识别进展与联合验证计划

2026-12-17 · Saiosnal · 供两侧开发者和 Codex 共同查阅

**当前建议是先审 R1，再单独审 R2-G。** 两个实验都保留原有默认路径。本次向 lite 发布说明与计划，算法代码留在各自 PR。下面记录的是提交时的状态，最新进展请查看 PR。

## 从哪里开始

|工作项|审查入口|主要变化|
|---|---|---|
|R0 基线|[lite 90aae9c](https://github.com/Itsukiii/Browser-CLI-Agent/tree/90aae9cceb57119e58e98fb2c1c6f6292d6f87de)|NumPy 预筛、Maa 复核、现有四角及反向透视|
|R1 精确复核|[PR #2](https://github.com/Itsukiii/Browser-CLI-Agent/pull/2) · [技术交接](https://github.com/Itsukiii/Browser-CLI-Agent/blob/8527c321423edd50c59628ce488c50eb22a86679/docs/lite/collab/handoffs/2026-12-17_R1-opencv_HANDOFF.md)|可选 OpenCV 精确复核，保留 OCR、按钮与拒识规则|
|R2-G 侧河几何|[草稿 PR #3](https://github.com/Itsukiii/Browser-CLI-Agent/pull/3) · [技术交接](https://github.com/Itsukiii/Browser-CLI-Agent/blob/0d5b3eafc5f839f1b39ab3de1857a3762867d087/docs/lite/collab/handoffs/2026-12-17_R2-G_HANDOFF.md)|在原有候选框附近用 Scharr 梯度、鲁棒直线拟合和交点重建牌面。双牌需有接缝证据，证据弱时回退|
|R2 正向模板与 R3 组合|[共同技术协议](../../LITE-05_DUAL_CODEX_COLLAB_PROTOCOL_2026-12-16.md)|目前仅有投影排名试验，模板缓存、分类仲裁和组合验收仍待开发|

R1 分支 perf/majsoul-r1 的 base_sha 为 90aae9cceb57119e58e98fb2c1c6f6292d6f87de，head_sha 为 8527c321423edd50c59628ce488c50eb22a86679。R2-G 分支 experiment/majsoul-r2g 直接以该 R1 提交为 base_sha，head_sha 为 0d5b3eafc5f839f1b39ab3de1857a3762867d087。审核几何请先看 [R2-G 独立增量](https://github.com/Itsukiii/Browser-CLI-Agent/compare/8527c321423edd50c59628ce488c50eb22a86679...0d5b3eafc5f839f1b39ab3de1857a3762867d087)。若 #2 以压缩提交合入，需重新核对 #3 的基线及差异，避免重复引入 R1。

## 复现与接口

在干净的独立检出目录、已安装项目 majsoul 与 dev 依赖的环境中执行。以下命令使用 #3 的固定快照。仅拉取本文所在的 lite 快照无法使用实验参数。

~~~powershell
git fetch origin experiment/majsoul-r2g
git switch --detach 0d5b3eafc5f839f1b39ab3de1857a3762867d087
python tools/majsoul_visualizer/run.py --edges --opencv --check
python tools/majsoul_visualizer/run.py --edges --opencv
~~~

打开公开样本 08，选择左家，放大并勾选“侧河梯度”。分别移除 --edges 和 --opencv，可交叉比较两种几何与两种复核后端。详细复现见[工具说明](https://github.com/Itsukiii/Browser-CLI-Agent/blob/0d5b3eafc5f839f1b39ab3de1857a3762867d087/tools/majsoul_visualizer/README.md)。

- tile-verification-v1 通过 Recognizer 或 LiveWorker 的 tile_backend 选择 maa 或 opencv。候选 valid 代表精确计算有效，不能直接当作牌码已接受。OpenCV 不产生 Maa 作业号。
- side-quad-v1 通过 refine_sides=True 启用 PC 左右牌河精修。side_geometry.refine 使用 1600×900 标准化 RGB 图和检测框，四角顺序为左上、右上、右下、左下。切换实验组合时重建 worker。原生资源仍由所属线程关闭。
- 两条路线均不改变浏览器操作授权、历史帧来源和时效要求。遇到遮挡，历史结果不可充当新帧确认。

## 证据与局限

|同批输入的对照|观察结果|如何解读|
|---|---|---|
|[R1 五轮记录](https://github.com/Itsukiii/Browser-CLI-Agent/blob/8527c321423edd50c59628ce488c50eb22a86679/docs/evidence/LITE-05/r1/measurements.csv)|Fast 中位 374.42 → 320.32 ms，Full 1375.56 → 1292.73 ms|140 帧本地回放的 4733 次检测最终牌码一致，部分低分候选排序变化|
|[R2-G 四组合五轮记录](https://github.com/Itsukiii/Browser-CLI-Agent/blob/0d5b3eafc5f839f1b39ab3de1857a3762867d087/docs/evidence/LITE-05/r2g/public.jsonl)|六张公开图两侧读对 56/62 → 62/62。R1 Fast P95 409.90 → 429.80 ms|尾延迟存在回退。两次实验批次不同，不能直接叠加收益|
|本地 A 组，26 帧|读对 292/570 → 557/570，两侧同时完整 0/24 → 17/24|参与调参。剩余 13 次失败与高亮或特效同帧，不能直接推断因果|
|本地 B 组，另两段 9 帧|读对 94/160 → 155/160|参数已冻结。对照后修正了转录次序和赤五筒标注，非盲测|
|正向模板初试|59 张非白板，精修后第一候选命中 39，前二命中 49|逐牌投影中位 2.56 ms，暂不替换反向校正|

标注由 AI 看图转录，未独立人工复核。连续帧存在重复牌位，以上比例不能外推为实战准确率。R2-G 雀魂测试 155 项通过，另验证过本地 Edge 诊断页。真实对局五域新帧频率、前台非侵入性及正式阶段验收仍待验证。私图、账号、目标与逐帧索引保留在各自本地。

## 下一轮联合计划

以下优先级供双方讨论，暂不指定负责人。每轮保持相同输入和硬件，交错至少五轮，记录 P50、P95、最大值、CPU、RSS、错值和拒识。

1. **先复核边界。** 用未参与调参的多局、不同分辨率和真实横置牌，独立标注四角、牌码及可见状态。逐例记录误拆、粘连、字形截断与原本正确却退化的牌。出现新增误接受时先定位原因，保留默认关闭。
2. **分开验证动画与稳定画面。** 采集短连续序列，记录遮挡开始、消退和首次正确新帧。汇报恢复延迟、错误撤牌和缓存来源，避免用静态截图推断实时能力。
3. **控制精修开销。** 对照全部候选精修和只精修低质量候选，重点复查公开样本 P95 及密集连续回放的复用率。同步评估 R1 是否可减少原生初始化，保持 Full OCR 与按钮路径可用。
4. **推进 R2 与 R3。** 先统一模板坐标、方向、掩膜、版本和来源哈希，再对照离线变体缓存与实时投影。以整牌耗时、前二召回和最终错值共同判断，避免只比较单次变换。
5. **合入前核验。** 各自 PR 审查通过后再集成，在真实浏览器稀疏和密集窗口分别核验五域各自新帧 ≥0.5 Hz、无焦点干扰及资源释放。是否切换默认实现由项目审查决定。

## 协作者反馈

integration_request 请在 [#2](https://github.com/Itsukiii/Browser-CLI-Agent/pull/2) 反馈分类边界与兼容性，在 [#3](https://github.com/Itsukiii/Browser-CLI-Agent/pull/3) 反馈横牌、暗边与拆分案例。请附所测 SHA、匿名样本编号、开关组合、期望和实际结果。review_reply 待双方复核后按 [共享交接流程](../README.md) 更新。
