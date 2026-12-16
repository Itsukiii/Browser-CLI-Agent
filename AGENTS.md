# BCA-lite · Codex Repository Instructions

## Project authority

本仓库当前开发目标为 `lite` 分支。

开发前应阅读：

- `docs/md/BCA-LITE_MASTER_HANDOFF.md`：产品路线、阶段边界、质量与协作规范。
- `docs/md/BCA_PROJECT_CONTEXT.md` 第 0 节：当前已验收架构与接口。
- 当前阶段的 `DESIGN`、`KICKOFF`、架构裁决及交接文件。

已批准的架构设计与安全不变量优先于 Agent 自行提出的替代实现。需要实质性调整时，先提交证据和设计偏差，交架构主会话裁决。

## Shared multi-developer Codex handoff

本仓库有多名Collaborator、多个Codex会话并行开发。`AGENTS.md`是统一入口，**必须阅读**：
- `docs/lite/collab/README.md`：双方共用的交接规则、PR和未合并分支查阅方法；
- `docs/lite/collab/HANDOFF_TEMPLATE.md`：可直接复制的任务交接格式；
- `docs/lite/collab/handoffs/`：各独立任务/PR的实际交接；
- 当前涉及的技术路线（雀魂：`docs/lite/LITE-05_DUAL_CODEX_COLLAB_PROTOCOL_2026-12-16.md`）。

**每次开发交付都需要可被另一个Codex独立接手的HANDOFF**：每个独立任务或PR新建一份`docs/lite/collab/handoffs/YYYY-MM-DD_<topic>_HANDOFF.md`，随同代码与测试提交；同一PR多次commit持续更新这一份，不必为每个微小commit新建。若已有更完整的正式阶段HANDOFF，可以在公共目录建短索引链接。至少包含base/head SHA、分支或PR、真实修改、接口与数据、实际测试/性能证据、遗留风险和下一步协作请求。

开始工作前检查`origin/lite`、开放PR与其他分支中相关HANDOFF；尚未合并的HANDOFF应从其实际PR/head分支读取。对方每次更新后，按最新SHA核对代码；讨论通过PR评论，结论沉淀到本人HANDOFF。双方自行协商分工与文件写入归属，共享文件修改时先约定接口与集成顺序。Collaborator可推送原仓库自己的功能分支并创建指向`lite`的PR，合并按仓库权限与审核约定执行。

## Subagent orchestration

允许 Codex 根据任务复杂度、独立性和决策风险，使用子 Agent 并行完成有边界的工作。

具体角色、模型档位、委派条件、并发约束和汇总要求，遵守 `docs/md/BCA-LITE_MASTER_HANDOFF.md` 第 16 节。

不要为了使用多 Agent 而拆分简单任务。

## Repository and runtime safety

- 主 Agent 统一管理工作树、代码集成和最终交接。
- 子 Agent 的修改范围必须明确，避免并发修改同一文件。
- 共享 Edge/CDP Target、Maa native 对象及相互依赖的集成测试不得无协调地并发执行。
- 严格保留 ObservationRef 一次性授权、输入结果确认、未知结果禁止重试和原生资源安全释放规则。
- 不擅自修改或合并 `main`。
- 不使用强制 reset、force push 清除已有开发成果。
- 推送、合并和外部发布遵守用户的明确授权。

## Development cadence and acceptance scope

- **先原型，后扩展：** 先针对一个明确支持的真实场景，交付可运行、可操作、可验证的完整端到端原型；随后再逐步扩大设备、缩放、分辨率、故障组合、压力与性能回归。
- 每轮只实施当前纵向闭环所需的最小功能及与之直接相关的验证，真实用户使用路径和正确的业务结果优先于提前穷举测试矩阵。
- 当前已支持场景里的安全性、正确性、输入授权与资源释放属于必要验收；其他配置下发现的兼容性和性能限制应如实记录、分类安排后续迭代，而不是自动阻塞已验证场景的原型推进。
- 保持每个阶段的真实证据和支持边界清晰：测试通过、技术子项 Accepted、CLI 端到端可用、整阶段正式 Accepted 是不同的结论。不得通过放松输入安全门禁来追求进度。
- 为 Codex 下发工作时，把详细范围和验收条件写在仓库 MD 任务书，前台提示词只提供分支、阅读路径、执行与交接要求。任务描述聚焦实际需要实现的能力。

## Independent application and non-intrusive observation

- **被观察网页是独立产品，CLI 是外部 Agent。** 网页独立运行并管理自身的窗口、布局、状态和生命周期；通用 CLI 通过用户授权的精确 Target 观察和输入，不依赖网页为识别改造 DOM、业务状态机或显示方式。
- **隔离测试搭建与产品观察职责。** 自建 Quiz/fixture 页面、测试窗口和固定 DPI/视口模拟属于独立演示/测试环境的准备工作；正式 Agent 绑定现存用户页面时，以实测原有几何为准。每个插件只负责从真实图像提取业务含义。
- **只读观察不得扰动可见浏览器。** 周期截图、识别和主动刷新不得造成可见缩放、闪烁、窗口布局/焦点跳动、页面业务状态改变；无论原因来自页面脚本、CDP、Chrome/Edge 截图或模拟视口，均按产品缺陷处理。
- **用户可见验收是核心安全/体验门槛。** 每个真实页面原型至少检查一轮正常连续观察时窗口稳定、切换 stop/resume 无额外显示扰动、独立页面功能正常，并记录真人观察或视频证据。截图正确、1Hz和自动化回归通过不能代替这个检查。
- 保持 Target/Frame/document/geometry、一次性授权、输入双确认、unknown 不重复点击等安全协议；修复显示问题先定位 CDP 读图副作用，不以降低观察频率、隐藏窗口或放宽安全检查替代。
- Quiz 周期截图闪烁已在 `lite@5be02b0` 技术修复，并由用户完成真人复验确认稳定；保留根因与经验见 `docs/lite/LITE-04_NON_INTRUSIVE_OBSERVATION_DECISION_2026-12-07.md`。之后的所有页面适配继续遵守非侵入式观察契约。

## Stage-end repository cleanup

- **每个开发阶段完成实施与测试后，都要实际执行一次仓库整理。** 主 Agent 审核 `git status`、已跟踪文件、插件资源目录及输出目录：将运行时真正需要的文件集中放到对应模块；删除已无持续用途的临时交接资料、冗余拷贝、解包原始包和中间产物、生成缓存、过期实验和重复文档。用户明确接受未来需要时重新提供或重新提取素材。
- **以精简的最终交付为准。** 保留可实际运行的插件资源、必需的配置/元数据/测试和适量可复核验收证据；优先一份权威素材及简洁的来源说明，而非永久存放原始包与派生包的多份备份。Git 历史可以追溯此前提交。
- **删除时保持工程自洽。** 先把必需信息迁移到正式文档和插件目录，更新资源定位、引用、测试、安装/打包脚本及 `.gitignore`，确认运行入口与回归有效，再提交删除；交接报告列出关键迁移、删除及保留项。对非本阶段所有、来源不明的未提交用户文件，先确认归属，避免误删。
- 雀魂首个整理对象是临时 `mjs-res-1/`：Codex 在研究和提取必要内容后将最终素材归入 `plugins/majsoul/` 下自行规划的 `res/` 体系，完成本阶段交付时清除无需再留的临时资料和整个交接目录中的冗余内容。

## Verification and delivery

子 Agent 的结论必须由主 Agent 复核。

交付必须包含实际代码变更、源码引用、测试命令、原始证据、失败记录与未解决问题。

阶段完成由架构主会话正式验收；Codex 不得自行宣布后续阶段已获批准。

## Current Mahjong Soul milestone

- **Approved 2026-12-09:** follow `docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md` and `docs/lite/LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md` for the full multi-stage design and user-visible acceptance gates.
- **Current executable task:** `docs/lite/LITE-05_HIGH_DPR_LIVE_VALIDATION_AND_CAPTURE_RPC_TASK_2026-12-16.md` (user-controlled Edge retest of verified RGB/hand/left-river optimizations and isolated screenshot RPC evaluation; five domains each require genuine new-Frame ≥0.5Hz evidence in sparse/dense windows, 1A/formal Stage3 not Accepted). Previous high-DPR offline/performance tasks are historical evidence.
- **Latest stage handoff for new architecture chats:** `docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md` (current production code baseline, live/offline evidence, outstanding acceptance, next task).
- Reference materials migrated to `plugins/majsoul/res/` and `plugins/majsoul/ASSETS.md`; sanitized preparation samples are in `tests/majsoul/data/`. Original `mjs-res-1/` was cleaned after extraction. PC samples have been supplied; retained sanitized PC samples are in `tests/majsoul/data/pc/`. PC outputs await user and architecture review; Android preparation is not PC acceptance.
- Implement the **offline, inspectable acceptance path first** (annotated image + structured JSON + readable report), then settlement recognition after field confirmation, batch evaluation, multi-rate CDP Observer, and authorized Executor in that order. Keep recognized semantic information and safety provenance reusable across stages.
