# BCA-lite · Codex 共享交接目录

> 本目录是**双方及后续任何协作者**在 `lite` 工作的统一交接入口。仓库根目录 `AGENTS.md` 是自动阅读入口；本目录解释执行流程；具体变更通过 `handoffs/` 下的单份独立文件交接。
>
> 技术路线：`docs/lite/LITE-05_DUAL_CODEX_COLLAB_PROTOCOL_2026-12-16.md`。这里管**变更事实、交流和可接手性**，不分配开发任务，也不改变大阶段的正式验收裁决。

[Saiosnal · 雀魂开发进度与计划](saiosnal/README.md) · [固定开发分支的最新版本](https://github.com/Itsukiii/Browser-CLI-Agent/blob/dev/saiosnal/docs/lite/collab/saiosnal/README.md)

[雀魂视觉识别进展与联合验证计划（2026-12-17）](handoffs/2026-12-17_R1-R2G-public-plan_HANDOFF.md) · R1、R2-G 待审分支、复现入口与后续计划。

[R4 提案 · 雀魂自适应时序采样实验章程（2026-12-17）](handoffs/2026-12-17_R4-adaptive-sampling_HANDOFF.md) · 稳定窗口、宝牌周期、事件时延与验收口径。

## 1. 每次开始开发

1. `git fetch origin`，确认当前分支、当前提交、`origin/lite` 的真实SHA、`git status`，查看远端现有相关分支及尚未合并的PR。比较自己起点与最新主线的变化。
2. 阅读 `AGENTS.md`、本文件、当前技术路线以及`handoffs/` 中**涉及相同模块/接口的最新交接**，必要时查看对方PR里的最新HANDOFF。不能只读lite主线就以为看到了对方尚未合并的工作。
3. 双方自行约定开发范围、是否修改共享文件与谁最终集成；各自独立工作树/分支。允许Collaborator直接推送自己在原仓库创建的功能分支。可以自行采用PR，即使无需Fork。
4. 根据最新事实开发测试；若接口有变化，用自己分支的HANDOFF和PR向对方表达需要，避免两个Codex同时覆盖同一路径。

## 2. 每次交付更新必须有HANDOFF

**每一项独立开发任务、可供别人接续的变更集或PR，至少创建一份独立Markdown HANDOFF；将其与代码/测试一起提交到该开发分支。** 同一个PR连续提交多个实现commit时，维护/补充同一份HANDOFF，跟进最新HEAD、测试与改动，不要求每个小commit重复新建文件。不同的独立任务各自留档。

- 路径：`docs/lite/collab/handoffs/YYYY-MM-DD_<short-topic>_HANDOFF.md`，短主题建议含 PR号或唯一关键词，避免两人创建相同名称。查看 `HANDOFF_TEMPLATE.md` 的最小模板。
- 至少记录：目标和实际实现、`base_sha`/`head_sha`/branch/PR、实际修改的文件与API、实测命令与结果、来源/数据限制、失败或尚待验证、对另一方可消费的接口、需要的后续动作。
- HANDOFF跟随开发分支提交；PR正文附可点开的HANDOFF相对路径或GitHub链接。接收方在审查时按PR的实际head_sha定位对应HANDOFF，必要时在评论里要求修订。
- 合并后该HANDOFF随PR进入`lite`。**跨分支尚未合并时，以对应分支/PR内的HANDOFF为准**，不期待`lite`里已经有那份文档。
- 不得只凭HANDOFF宣称通过：以实际提交、测试和可重现证据为准。手工审查、真实Edge/人类目视验收和主会话正式Accepted分别标识。

## 3. 双向Handoff消息怎么走

- 发起方：在自己的 `HANDOFF` 的“给协作者的接口/请求”写明输入/输出版本、要对方读取的提交SHA、路径/函数、兼容性、最低可运行命令；在PR说明里@对方并链接文档。
- 接收方：读取那个具体SHA对应的PR文件及代码，回复PR评论（支持/疑问/调整请求），必要时在**自己任务的HANDOFF** 记录“已消费对方PR #、SHA、结果及兼容要求”。
- 对方继续提交后更新同一HANDOFF；接收方重新检查其`head_sha`，不默认旧结果还适用。若需要共改一个文件，先商量接口和集成顺序。
- PR Review/Discussion可作为即时交流，HANDOFF则是沉淀下来的**可独立接续的事实快照**；二者互补。

## 4. 怎样找到最新的交接

在独立工作树中执行：

~~~powershell
git fetch origin
git log --date=short --pretty=format:"%h %ad %s" -- docs/lite/collab/handoffs
Get-ChildItem docs/lite/collab/handoffs -Filter "*_HANDOFF.md"
~~~

最新未合并工作请查看仓库 `Pull requests` 页面及对方开发分支；该分支里相同目录的HANDOFF是最新来源。

> 注意：不维护一个每次修改都必须编辑的公共“最新HANDOFF列表”，以减少两人并行编辑同一索引导致的冲突。Git提交与PR本身即为实时索引。交接历史按需归档或合并总结，避免永久保存重复临时日志。

## 5. 安全与隐私

- 原始游戏截图、账号/昵称/头像、真实Target、授权信息只在用户许可的环境中处理；共享的截图先脱敏并由提供者确认。已有`.test-artifacts/majsoul-private/`图片属于本地证据，未共享不视为可访问。
- HANDOFF记录SHA、匿名样本、聚合耗时/准确率、复现实验命令；不要把图片或敏感JSON直接粘进Markdown。
- 保留 Core的Frame/Target/Document/Geometry来源与观察安全、Maa资源生命周期、Unknown判定；任何偏离现有批准架构的方案需要记录偏差并提请架构主会话裁决。
- 提交/推送/合并各自按照仓库权限与用户授权行动，不force push覆盖协作者工作、不改写main，不删除未知用户素材。

## 6. 目录约定

- `README.md`：共用工作机制与发现规则（本文）。
- `HANDOFF_TEMPLATE.md`：新任务/新PR复制模板。
- `handoffs/`：每次独立任务或PR的实际HANDOFF。可以按照任务编号/日期命名，不需要由架构主会话分配任何人的职责。

若一个已有正式`docs/lite/*HANDOFF.md`完整包含本模板的关键内容，可以在`handoffs/`留一份**短索引与准确路径/SHA**而不复制整篇报告；每次仍保持明确的独立交接入口。
