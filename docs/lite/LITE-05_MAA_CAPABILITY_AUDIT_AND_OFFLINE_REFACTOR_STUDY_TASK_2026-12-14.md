# LITE-05 · MaaFramework 能力深度审计及真实图片离线性能预研

> 日期：2026-12-14；仓库 `Itsukiii/Browser-CLI-Agent`，仅 `lite` 分支。  
> 审查基线 `dad72c15c53c6ee5c69a60e17313a8a5dab88eea`。开发前以远端最新HEAD和本地未提交状态为准。  
> **本轮性质**：Maa v5.16.1 API/源码审计、Python/OpenCV耗时归因、78张用户私有截图离线对照、可隔离的局部原型、下一轮生产重构提案。先决策再生产替换，现行在线链路保持可用。  
> **持续硬目标**：真实Edge雀魂自家手牌及四家牌河，五个信息域各自≥0.5Hz的新Frame核验频率；要求中后局密集牌河同样满足，性能和视觉质量双门槛。当前轮不把无法实机验证的性能自行宣布通过。

## 一、先核实实际基线

1. 阅读 `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md`、`docs/lite/LITE-05_MAJSOUL_VISION_TECHNICAL_DESIGN.md` 和 `LITE-05_STAGE_PLAN_AND_ACCEPTANCE.md`。
2. 阅读 `docs/lite/LITE-05_MAJSOUL_FAST_OBSERVER_PERFORMANCE_HANDOFF.md`、`docs/evidence/LITE-05/fast-observer/{DIAGNOSIS.md,paired.json,fast-offline.json}`、`game-01/{frames.jsonl,summary.json}`、`game-02/{frames.jsonl,summary.json}`。
3. 审计项目 `plugins/majsoul/{candidate_screen,fast,recognition,native,geometry,live,live_worker,debug_web,melds}.py`、`src/bca/lite/{_native_vision,maa_controller,vision_resources,plugin}.py`、`src/bca/core/browser/{capture,geometry,session}.py`、`pyproject.toml`。
4. 依当前锁定 `maafw==5.16.1` 对齐上游 `MaaXYZ/MaaFramework` **tag `v5.16.1`** 的 `source/binding/Python/maa/{pipeline,tasker,resource,custom_recognition,controller}.py` 及同tag Pipeline文档和原生关键实现。官方main文档只能辅助发现候选，不能证明旧tag能力。额外比较2026-12-06稳定v6.0.0的相关变更，6.1 beta只作参考，不在本轮直接升级依赖。
5. 用户本地已有 `.test-artifacts/majsoul-private/` 真实截图。先确认可读取 `rounds-01/`、`rounds-02/`、`final-points/` 和两个索引；校验数量、PNG格式与SHA256，然后选择有代表性的图片/相邻帧。**这些图片不会出现在GitHub，其他环境看不到时应明确报告并退回到六张脱敏PC回归样本**，不得假装已使用私有78张。

**交接已核实的事实**：真实Observer第一批135帧、第二批55帧合计190帧，约595秒，另独立终局截图3帧；本地共有78张不同原始PNG（2054×1071，144087823字节），非完整190帧录像。用户人工核对终局四家分数30900、23100、23000、23000，不代表插件已实现结算识别。窗口频率首局稀疏0.505Hz，首局密集0.247Hz，第二局密集0.222Hz，第四局0.258Hz；**密集未达标**。用户确认窗口稳定，双Maa worker released，CDP pending=0；真人交互stop/resume/quit仍待单独复验。

## 二、主要性能事实与两个需独立回答的问题

前轮已用OpenCV预筛 + Maa top2确认降低Native调用。六张离线PC图中，08五域Job `1980→110`，五域耗时 `1483→781ms`；六图203个五域对象的结果与旧全原生自检保持一致，不是独立真值正确率。

**真实稀疏→密集**：Fast五域识别平均 `741→2830ms`，其中Maa原生模板 `120→496ms`，其余差值 `621→2334ms`。密集场景原生模板仅占识别时间约17.5%，不能把整个2.83秒都归因于Maa，也不能仅凭减少Job数宣布可达0.5Hz。现场采集均值约1072ms、发布28ms；Full worker并发抢CPU尚未量化。

**缓存现状**：原135帧五域全部重新分类，完整ROI的 `np.array_equal` 零命中。游戏扫光、背景动画、移动高亮、几何偏差都可能使整块ROI改变，但必须用真实相邻截图验证，不得擅称原因已经确认。

本轮必须分别得出：
A. **Maa真正可以接管什么且是否显著更快？**
B. **Maa之外的2秒级OpenCV/Python耗时是什么，怎样在保真前提下消减？**

## 三、MaaFramework 能力归属矩阵（强制交付）

按“功能/当前实现/ v5.16.1真实API源码证据/可复现benchmark / 输出语义兼容/线程与内存/成本和收益/归属裁决”的列格式逐项分析，选项为 `keep_python`、`move_to_maa`、`hybrid`、`defer`。

1. **多模板TemplateMatch**。tag v5.16.1 的 `JTemplateMatch.template` 已是 `list[str]`，当前 `plugins/majsoul/native.py` 每次仅传 `["offline.png"]`。务必实测一次传多个模板时，每类匹配结果/模板身份/分数/竞争者/索引能否恢复，能否等价维持当前0.68相似度及0.055 margin、安全Unknown、颜色差异、赤五/白板/1s/8p、横置和方向。不能因为模板列表存在就认定“一次调用直接得到可用牌码”。
2. **Resource加载与override成本**。现有每候选 `override_image("offline.png",...)`，核查多个静态模板一次加载/常驻、动态输入crop与模板不同用途，测加载、预热、任务、回收及RSS；不要每次覆盖导致缓存反复失效。
3. **Tasker、Pipeline、批量任务与识别结果**。比较 `post_recognition` / `post_task`、pipeline override、固定节点/ROI、任务结果详情读取、多个对象与多模板的组织方式、错误处理及高频调度阻塞。Maa静态Pipeline只承接擅长的计算，不负责雀魂游戏规则或CDP业务授权。
4. **CustomRecognition回调**。分析将透视/分割/模板向量化封装到Maa自定义识别是否降低调用开销，还是多一次Python回调与历史Task节点访问；检查真实tag源码、线程所有权及callback成本。
5. **OCR、ColorMatch、NNClassify/NNDetect**。检查哪些HUD/按钮/牌面场景适用，比较现有Maa OCR与OpenCV局部分析；若需要新标注集与训练，只提出成本和证据缺口，不拿框架支持ONNX当已有模型能力。
6. **CustomController/CDP**。BCA保留精确Target、Frame来源、捕获/安全与生命周期；分析将截图交由Maa Controller是否有具体收益，测双截图/新鲜度/异常退出成本，避免破坏已验收非侵入行为。
7. **Maa 6.0.0 与5.16.1差异**。只选择与本项目直接相关的API/执行模型/Resource/回调/性能改动，评估升级的实际迁移成本、二进制兼容、Windows打包与已有NativeVision所有权证明，是否值得后续提案；本轮保持依赖锁定。

## 四、Python/OpenCV 真正的热点拆解

使用能读取到的实际私有图片，按索引选稀疏、密集、第四局、换局/过渡各若干张，并包含**相邻新截图**。每组写清真实可用的Frame数、来源和是否参与开发；六张公开脱敏图片作为固定回归集。对相同输入、固定硬件/线程数，在热启动下重复至少5轮并给出median/P95/最大值，另记录冷启动和profiling本身的影响。允许自建基准脚本，但不修改用户页面。

把一次Fast五域识别的耗时拆为互不重叠的子项：
- 截图解码、游戏矩形定位/边界检测、resize、布局配置读取、区域抽取、全ROI比较/深拷贝；
- 各区域 `tile_faces` 轮廓/候选数、`rectify` 透视、`symbol` 提取和白板快速路径；
- `candidate_screen.screen` 每张牌×所有非白板模板的 `cv2.matchTemplate` 时间、排序/颜色计算、重复预筛及1s/8p重试；
- `ImageVision.match` 的RGB→BGR、`override_image`、`post_recognition/wait`、`normalize` 各项；
- 差值回退到全36类的触发数/原因/时间；Fast+Full同时跑和关闭Full的CPU竞争；Debug开/关对实际Fast耗时影响。
必须同时记录对象数、方向数、模板评估次数、Maa Job数、回退数、Unknown/失败数和CPU/RSS；注明计时的包含关系，不能把原生子项与整个识别重复相加。

**重点实验**：对业务未改变但画面像素变化的实际帧，分离牌体/格子与背景、扫光、高亮等变化，评估对象级/牌槽级指纹和只识别新增弃牌，而非whole ROI全等。无变化必须以本次新Frame真实检查为基础，带 `checked_at` 和原分类 `classified_at/source`；有遮挡、换局、几何/Target变化则保守unknown与失效，不伪造完整牌河。

## 五、有界离线原型与选型判决

允许在 `tests/majsoul/` 或受控实验模块建立可运行基准原型，不自动把实验结果并入正式 `bca-majsoul-live`。按上面实测挑收益最大的两到三条路线：
- Baseline：当前OpenCV逐类预筛 + Maa top2 + disagreement时全类回退；
- Maa多模板：同一crop多模板一次Native请求 + Resource常驻，若无法恢复类别/竞争分数必须真实说明；
- OpenCV/NumPy批量模板特征或低成本分类：预先缓存模板特征，避免每牌反复小图OpenCV调用；
- Object-level变化检测 + 新增牌局部重识别 + 其它区域可信新Frame复核；
- Hybrid：由Python分割/业务规则，Maa做适合的Native批量确认/OCR，考虑Full并发成本。

所有候选**同一帧/同一ROI输入**比较识别结果和速度，报告每个对象的牌码、未知、坐标、方向、横置、置信度差异；输出仅存SHA/座位/索引/统计，不公开用户原图。对比类别错读/漏检、1s/8p、赤五、白板、模板竞争与撤销误报；质量不及基线时标为失败或回退。既有六张样本相符只说明回归一致，不能自称真实正确率。

最终选择方案须真正减少**整段五域Fast耗时**、在密集样本受益，而不是只减少Native Job。给出与Capture约1秒相加后是否可能达到2秒级的实测预算，不能把离线吞吐当在线证明。必要时提出Full限频/CPU隔离的独立建议。

## 六、安全、交付与验收

- 本轮不修改用户既有Edge页面、没有点击、没有修改DPR/Viewport/窗口焦点，也不启动未授权的新实机采集；Debug仍默认关闭，只读回显是显示层，不作为单独采集器。
- 78张用户私有PNG和原始帧业务JSON保留在 `.test-artifacts/majsoul-private/`，不提交仓库、不上传任何第三方识图平台；输出仅脱敏聚合数值和必要的SHA索引。任何原图保存、裁剪展示、外部传播先获得用户明确许可。已脱敏且正式需要的有限固定PC图继续作为公开回归。
- Native对象由其owner线程管理，独立Full/Fast Tasker不交叉调用；失败/取消/关闭按现有流程。受控离线benchmark不证明真人stop/resume/非侵入通过。
- 完成定向/全量pytest、Ruff、项目当前mypy实际覆盖、构建、干净wheel的离线入口及六张PC回归。项目`plugins/majsoul`未被现有strict mypy文件列表完全覆盖，要准确写实，不放大宣称。测试不足注明not_verified。
- 输出 `docs/lite/LITE-05_MAA_CAPABILITY_AUDIT_HANDOFF.md` 和精简脱敏机器可读 `docs/evidence/LITE-05/maa-audit/`：v5.16.1能力/升级矩阵、源码引用、原始分项测量、候选试验对照、精度差异、选定职责归属（keep_python/move_to_maa/hybrid/defer）、下一轮生产**局部重构提案**（文件/接口/风险/预期收益/验证方法），以及仍待实机确认的问题。
- 收尾核查仓库临时材料和 `git status`，精简过期产物；不动未跟踪用户素材（含 `example.zip`）。提交并推送`lite`，提供完整最终SHA、可复现命令和交接证据。
- **架构验收边界**：本轮审计与离线原型可标Implemented/Locally verified；生产替换须另经主会话对提案裁决，真实0.5Hz/Stage3/1A仍等待用户实机证明。