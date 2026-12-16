# Shared Codex HANDOFF 工作流 · HANDOFF

> 日期：2026-12-16；状态：repository_policy_integrated；目标分支：`lite`。此文档是共享交接规则的**第一份实际示范交接**，方便两个Codex确认该流程已在仓库中启用。

## 1. Git及范围

- 变更前的lite基线：`00701749c9be89566846975675526ede85b7a163`（包含近期合并的可视化工具PR #1）。
- 规则更新至：`cb58cd85f89c55a32ea8c67ca6a15686524aa2bc`（本HANDOFF写入前的lite HEAD）。
- 本轮依次提交：`bda407b5ca2d9a74c2706b24daee62ac529e6db6`、`5cd2ea0eeb2a9838058d9b37d0a821b52d11fe3d`、`883cfddc069da950c83c27828a7779b71a7ae3fd`、`d14968dfda3bfac249c73d1706c7c88e19d8db3d`、`cb58cd85f89c55a32ea8c67ca6a15686524aa2bc`。
- 修改：`AGENTS.md`、`docs/lite/LITE-05_DUAL_CODEX_COLLAB_PROTOCOL_2026-12-16.md`。
- 新增：`docs/lite/collab/README.md`、`docs/lite/collab/HANDOFF_TEMPLATE.md`、`docs/lite/collab/handoffs/README.md`及本文。

## 2. 已实现

- 根目录AGENTS.md增加所有Codex共同阅读的协作入口。
- 公共README规定每一独立任务/PR至少一份可供另一个Codex消费的HANDOFF，随代码提交、PR链接并随该PR补丁更新。
- 模板明确SHA、变更接口、实测命令/结果、证据、风险与给协作者的请求。
- `handoffs/`用于已合并和未合并PR的独立交接，开放PR需按实际分支SHA读取，Git历史和PR自身即可作为索引，避免并发编辑中央列表。
- 同步明确已有GitHub Collaborator可以直接推自己的功能分支，PR负责审查和集成；分工由两位开发者自行约定。

## 3. 验证

本轮是仓库文档与流程变更，检查各个新增Markdown及现有AGENTS、技术路线文件都能从GitHub lite读取，并验证公共协议无预设开发分工，引用路径正确。未修改运行时源码；无算法/真实Edge性能结果。

## 4. 待办与协作入口

- 两位Codex下一次开工均先读取`AGENTS.md`、`docs/lite/collab/README.md`和关联的最新HANDOFF。
- 进行独立功能变更时，复制`HANDOFF_TEMPLATE.md`到本目录以任务命名，并跟随本人的代码提交推送到功能分支/PR。
- 需要别的Codex协作或复核时，在对应PR及HANDOFF写明要消费的head_sha和具体接口；接收者反馈对应SHA和结果。
- 真实截图、账号、精确Target及用户私有素材保持在授权环境，HANDOFF仅记录匿名指标和复现条件。

## 5. 状态边界

共享流程规范已在`lite`生效；只提供Codex间可接续的信息和协作纪律。此前的LITE-05人工验收与五域≥0.5Hz真实窗口仍按原阶段计划独立裁决。
