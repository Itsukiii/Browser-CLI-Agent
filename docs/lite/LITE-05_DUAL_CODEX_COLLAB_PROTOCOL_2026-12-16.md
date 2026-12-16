# LITE-05 · 双人 Codex 视觉算法协作共同协议

> 2026-12-16；Itsukiii/Browser-CLI-Agent，主干 lite；编制时基线 `eb59fee566470340e51b7b1a11b21e18d4146526`。开工均须核对远端最新HEAD和PR，后续真实事实优先于静态基线。
>
> 用户已确定：A（用户方Codex）负责 OpenCV 精确匹配后端替代；B（朋友方Codex）负责**从现有标准模板正向投影生成座位/牌位专用模板**；两条轨道同时开展、独立分支提交PR；用户可选择共享一部分脱敏真图。无需额外牌谱来源或新增游戏采集。

## 1. 统一阅读、执行与裁决

- 共同先读 `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md` 的3/12/13/16节、`docs/lite/LITE-05_ARCHITECTURE_STAGE_HANDOFF_2026-12-15.md`、`LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md`、`LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`、最近的 `LITE-05_MAJSOUL_HIGH_DPR_PERFORMANCE_HANDOFF.md`、本协议及双向HANDOFF规范。
- A正式任务：`docs/lite/LITE-05_CODEX_A_OPENCV_MATCH_BACKEND_TASK_2026-12-16.md`。
- B正式任务：`docs/lite/LITE-05_CODEX_B_FORWARD_SEAT_TEMPLATE_TASK_2026-12-16.md`。
- 双向交接规范：`docs/lite/LITE-05_DUAL_CODEX_BIDIRECTIONAL_HANDOFF_SPEC_2026-12-16.md`。
- 仍待用户实机检验的独立任务：`docs/lite/LITE-05_HIGH_DPR_LIVE_VALIDATION_AND_CAPTURE_RPC_TASK_2026-12-16.md`。当前没有五域≥0.5Hz的新版实机Accepted证据。
- 架构主会话裁决共用接口、异常与Unknown、最终集成和正式阶段状态。双轨可以大胆开展实验；生产入主分支需有证据且经主项目审核。

## 2. 现有架构与可复用材料

`geometry.py`：OpenCV定位、轮廓、四角透视、72×48 glyph标准化。`candidate_screen.py`：36个非白板模板，在9×9=81个平移点用NumPy矩阵算归一化互相关，默认matrix，可回退OpenCV。`recognition.py::classify()`：前二候选交Maa v5.16.1 TemplateMatch(method=5)复核，处理0.68阈值、0.055类别间距、0.23颜色差、0.003差异全类回退、白板特殊路径、1s/8p模糊重试、方向竞争/Unknown。Fast已有HandCheck和RiverCheck的同帧核验/跨帧复用；Full仍用Maa OCR、按钮及其他识别。

朋友的P4对照：完全相同的1330组候选，Maa完整调用1029ms，OpenCV直接189ms，最大分数差约3e-6。支持A开展生产替代；仍需测整条流水线、最坏边界与现场真实性能。

**共同公开图**：`tests/majsoul/data/pc/{01,05,08,12,13,15}.png`。旧带框结果：`docs/evidence/LITE-05/05.1-pc/after/{01,05,08,12,13,15}/annotated.png`；这些是历史输出，当前算法需重新生成独立基准。用户本地额外78+62+56张真图仅保留在`.test-artifacts/majsoul-private/`，使用前在真实工作环境逐张核对SHA/尺寸与索引。人工标注与算法猜测不得混称。

## 3. 唯一修改负责人、分支与PR

| 内容 | A（用户方） | B（朋友方） |
| --- | --- | --- |
| 分支（建议） | `feat/majsoul-opencv-backend` | `exp/majsoul-seat-templates` |
| 可写代码 | `plugins/majsoul/{recognition,candidate_screen,native,live_worker}.py` 与必要最小插件适配 | 新`plugins/majsoul/seat_templates/` 下的生成、标定与独立适配器 |
| 可写测试 | `tests/majsoul/test_opencv_*.py`、`bench_opencv_*.py` | `tests/majsoul/seat_templates/` |
| 可写交付 | `docs/evidence/LITE-05/opencv-backend/`、A HANDOFF | `docs/evidence/LITE-05/seat-templates/`、B HANDOFF |
| 共用`AGENTS.md`、协议、原正式资源、Core/Quiz、集成提交 | 主项目负责 | B提出变更请求 |

每人独立clone或独立git worktree，起点以双方确认的同一`origin/lite` SHA为准；先检查分支是否已有别人的提交。各自push到自己分支，PR目标为`lite`（初期可标Draft）。朋友可向远端推自己分支与PR，不直接改写lite；主项目唯一执行集成与合并。Git历史与用户未跟踪文件保留，不force push、不重置他人工作成果。同名文件有变更请求时，由owner修改。用户真实Edge/CDP/Maa测试有冲突的情况下必须串行协调。

## 4. 共享算法数据契约 v1

**实验共享的是输入/输出语义，而不是提前强绑实现文件。**

- **像素**：连续`np.uint8` RGB，shape H×W×3；记录源图SHA、Layout版本、DPR/尺寸、坐标空间与变换。当前归一化画面1600×900；glyph是72×48×3，padding后查询80×56×3。若B做透视前原视角匹配，必须显式标注`coordinate_space`（normalized_1600x900 / local_tile_roi / rectified_glyph）。
- **B模板元数据**：`asset_version`、`source_template_sha256`、`generator_version`、`region`（discards/melds）、`seat`（self/right/opposite/left）、`row/slot`、`orientation`、`variant_id`、`homography`（3×3变换）、`interpolation`、`padding`、`roi/coordinate_space`、`shape`、`template_sha256`。标准glyph不是完整3D牌体，B应区分“图案层”与“牌体背景/厚度”，不能把两者假装同一个资产。
- **候选输出**：`frame_key`（匿名）、`region`、`seat`、`visible_index`、`tile_code`、`variant_id`、`score`、`best_box`、`backend`、`timing_ms`、`valid_input`、`error_reason`、`coordinate_space`、`ground_truth`（human_verified / unverified）。分数排序稳定；所有候选可追踪，不只输出top1。
- **比较口径**：A负责现有牌码、置信度、Unknown、前二竞争、红色、1s/8p、白板及横牌方向语义；Maa Job ID不等于算法证据，OpenCV结果以独立有效性字段和不伪造Job的adapter表示。B只产生模板/姿态候选，不自行更改A的判决安全阈值。需要接口变化时先双向HANDOFF提出。
- **性能与正确性**：同输入同硬件至少五轮交错；分别提供单次匹配、生成/选模板、完整新增牌识别、整帧及CPU/RSS的median/P95/max。要有错分、漏检、Unknown、候选召回/差距和边界样本的比较。零diff只是旧结果回归，不能代替人工真值。A+B合流前分别先对现有生产方案单独对照，再统一比较。

## 5. 数据分享与隐私

公开6张为共享起点。用户可从本地多批已有真实截图中挑选不同DPR、左/右河粘连、横牌、不同座位、鸣牌区域、不同row/slot的部分图；**在分享前由用户人工检查脱敏效果并确认共享范围**。可采用朋友可访问的受控私有包，双方本地目录建议`.test-artifacts/majsoul-private/collab/`。原始截图、昵称/头像、账户/OCR敏感信息与具体CDP Target不进入PR。若计划将派生图片提交Git，需先取得用户对具体样本及可见范围的许可；先仅提交可复现代码、配方、统计与非敏感source hash索引。合成PNG可作为短期产物，不随生成规模无限增长。用户`example.zip`保持原样。

## 6. 双向HANDOFF与集成闭环

- 每条轨道至少交`START`（SHA、分支、代码/数据范围、接口）、`RESULT`（PR/提交SHA、实现、回归、性能、错误与交接需求）。
- 需要对方协作时提交`A_TO_B`或`B_TO_A`，内容必须有接口字段、消费者需求、最小可重复输入、期望行为、截止到哪个commit已实现，具体格式见双向HANDOFF规范。
- B PR不合入A文件；A可先进行独立生产验证/合并。B通过文档提出组合接口需求，A补适配器；B将其分支rebase/merge最新lite前核对主线与归属，最终由主项目集成A+B。
- 主项目交叉复核两个PR的测试/原始聚合证据，跑全量pytest、Ruff、mypy实有覆盖、build/干净wheel、六图及获批私图、Fast/Full、Maa生命周期、Core/Quiz安全；输出总集成HANDOFF，再由架构主会话裁定A、B或A+B是否采用。
- 当前实时截图、Frame/Target/Document/geometry来源、Maa所有者线程和非侵入观察继续是原架构安全边界。任何这方面改变先交主会话审批；同步项目既有图像结果与明确人工标注，不以性能换错误牌码。

## 7. 首轮完成定义

**A**：可运行且可审查的OpenCV准确复核，P4复现、分类阈值/故障边界测试、六图+获批私图差异、同硬件耗时与资源生命周期；经过可解释回归后可将其作为生产默认并保留所需Full OCR。**B**：从已有正版模板正向生成带席位/牌位/方向元数据的多姿态变体，至少左右河真实对应实验；明确是否有能力节省在线几何或提升Unknown，提供生成器、参数、独立标注、成本及接口适配；可扩展对家/鸣牌。两条PR及互相可消费的HANDOFF具备后进入统一合流裁决。真实Edge≥0.5Hz仍由用户独立实机确认。