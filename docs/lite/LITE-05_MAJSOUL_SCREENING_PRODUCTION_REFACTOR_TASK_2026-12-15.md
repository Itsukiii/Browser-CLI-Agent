# LITE-05 · 牌面预筛局部生产重构任务书

> 日期：2026-12-15；仓库 `Itsukiii/Browser-CLI-Agent`，只在 `lite` 工作。正式裁决：**P0 固定模板一次校验批准；P1 NumPy 矩阵预筛有条件批准**。  
> 审查基线 `0991f3adf7fc6bf0bad3d3a00cc01b3adb9175cf`。Codex 开工先核对远端最新HEAD和本地工作树，按最新事实执行。完成生产代码、离线验证和交接后提交推送。  
> 用户长期要求：真实Edge雀魂**自家手牌＋四家牌河，五域各自≥0.5Hz新Frame核验**，覆盖密集牌河；本轮离线开发成功不自动等于实机性能验收。

## 一、权威依据与基线

先读 `AGENTS.md`、`docs/md/BCA-LITE_MASTER_HANDOFF.md`、`docs/lite/LITE-05_ARCHITECTURE_MAIN_HANDOFF_2026-12-11.md`、`docs/lite/LITE-05_MAA_CAPABILITY_AUDIT_HANDOFF.md`、`docs/lite/LITE-05_MAJSOUL_FAST_OBSERVER_PERFORMANCE_HANDOFF.md`，以及 `docs/evidence/LITE-05/maa-audit/{summary,replay,bank,precision,profile,contention}.json`。
源码读 `plugins/majsoul/{candidate_screen,recognition,native,fast,live_worker,live}.py`、`tests/majsoul/audit_{replay,bank,precision,adjacent,contention}.py` 和 `test_audit_offline.py`。

审计已在78张用户私有图＋6张公开PC图上比较，五域2683个检出对象零差异，99252个候选分数前二排序不变，最大差约1.044e-5；这是旧实现对照一致性，不是独立人工真值。原基线→固定模板缓存密集组中位734→498ms，另一配对基线→缓存＋矩阵708→422ms，不把不同基线的收益相加。稀疏组P95曾出现退化。真实在线密集仅0.222～0.258Hz，Fast均值约2.83秒、截图约1.07秒；离线422ms不能直接换算在线Hz。

MaaFramework继续锁定`v5.16.1`。该版多模板返回不能恢复所有模板身份/类别竞争分数；保留当前Maa前二确认、分数歧义回退与OCR。模板分类业务保持原来`0.68`相似度、`0.055`margin、`0.23`颜色差、`0.003`分数不一致全类回退、白板、赤五、1s/8p特殊重试及横置/旋转/Unknown规则。

## 二、P0：固定模板只做一次完整验证

1. 在Recognizer的资源/模板加载阶段，对每套固定非白板模板完成一次dtype、形状`72×48×3`、非平坦、有效code及资源manifest SHA校验，存为只读/连续模板及缓存的颜色特征。查询crop仍需做必要格式安全检查；动态模糊模板及未知大小继续走受验证的旧筛选。
2. 依`资源版本 + 模板组 + code + 变体`建立稳定身份，模板银行由每个Recognizer/Native owner独立持有并随资源生命周期结束；拒绝直接从实验类复制`tuple(map(id,...))`当作长期版本身份，也不在生产代码全局monkeypatch`rec.screen`。
3. 保持`screen(image, templates)`返回`list[tuple(code,score)]`语义与候选顺序、原先异常/Unknown行为。保持`Recognizer.recognize`完整离线入口及`FastRecognizer`五域结果schema。
4. **P0门槛**：同图逐对象牌码/Unknown/框/方向/横置/置信度一致，Maa Job数与回退次数无意外变化；定向测试、资源初始化/替换/损坏与异常关闭通过；单独记录old→P0的median/P95/max、CPU/RSS及初始化成本。P0有问题先修好再接入P1。

## 三、P1：矩阵预筛保守接入

1. 根据`tests/majsoul/audit_bank.py`设计正式内部ScreeningBank：预计算组内非白`72×48×3`模板的逐通道去均值与归一化矩阵，对固定`80×56×3`查询的81个平移位置进行归一化相关计算，返回全部类别及其分数，按确定code顺序保序/平局处理。矩阵、可复用缓冲区按Recognizer实例和资源版本持有。
2. 实验原型采用了对象`id`和`rec.screen`全局替换；正式实现用清晰的组身份、显式依赖注入或小范围实例方法，不让两个Maa worker互相污染。分配/预处理成本和内存占用纳入统计，不用全局环境变量强迫用户BLAS线程数。
3. 低方差、平坦/负相关、非有限值、非法尺寸、数值不稳定、同分/近并列、`0.68`和`0.055`阈值边缘及`0.003`Maa分数差异必须走原精确路径或保守Unknown；回退理由可计数，业务最终牌码须经原有Maa确认。PC 1s/8p模糊重试、白板、赤五、横置旋转、所有竞争者margin与异常原生结果沿用现有规则。
4. 旧screen作为内部可选择基准与真实异常回退，默认路径只有经过测试后才切换矩阵；记录backend、精确回退率、Native Job、耗时。测试不同CPU/BLAS线程和随机/低对比/阈值邻近数据，确认误差范围（旧审计最大约1.044e-5）不会改变接受/拒绝结果。
5. **P1门槛**：84张可访问输入逐帧五域所有对象状态、牌码、摸牌分离、顺序、框、四边形、横置、方向、置信度对照old/P0/P1，无无解释的差异；困难边界样本安全拒识；在真实密集样本整体Fast时间、CPU及P95确有收益，无严重资源/准确率退化。若P1未通过，P0可独立交付，P1留实验关闭。

## 四、基准、隐私、在线边界

- 私图在用户本地`.test-artifacts/majsoul-private/`，`rounds-01`20张、`rounds-02`55张、`final-points`3张；先核对索引和SHA-256。若运行环境不具备私图访问，明确说明，只能做6张公开图有限验证，不能声称84图通过。
- 固定测试密集`01-0129/130`、第四局`02-0041/42`，稀疏`02-0022/23`、过渡`02-0015/16`，六张公开PC图及本地其余帧。三路径old/P0/P1在同输入上交错顺序运行，至少5轮热测；输出median、P95、max、CPU/RSS、Job、回退次数、初始化开销、对照delta；测Fast alone与Fast+Full、Debug开关压力。
- 当前整块ROI完全相等缓存几乎不命中，但本轮围绕模板预筛小范围改造，保持`FastRecognizer`真实新Frame五域检查、来源/场景/Target代际、跨帧缓存失效和Unknown。不要以复用旧JSON、网页刷新或旧Frame重复计算冒充0.5Hz。
- 真实在线性能仍须用户下一次人机实测，稀疏和密集分别至少60秒，五域各自按`N/window_seconds`及`(N-1)/(t_last-t_first)`均≥0.5Hz；同时给出更新间隔P95/max、变化时延、CPU/RSS、页面无闪烁/卡顿、stop/resume/quit、双Native released、CDP pending=0。尚未跑实机时标记`not_verified`。
- 保持BCA CDP截图非侵入、Frame身份、Target/session/document/generation/geometry/viewport验证、资源线程所有权、只读输入权限以及默认关闭的Debug Web。正式Quiz基线也必须回归。

## 五、测试、交付、裁决

- 新增测试覆盖模板异常、模板替换与生命周期、不同组和模糊变体、低方差/平坦/负值、同分、0.68/0.055/0.003边界、Maa失败/缺失、保守旧路径、1s/8p、赤五、白板、四河横牌方向、Fast/Full双线程、非法Frame/缓存失效。
- 运行定向和全量pytest、Ruff、当前mypy的**实际文件覆盖范围**、构建及全新wheel安装；六图`bca-majsoul --image`实跑三件输出、`bca-majsoul-live --help`、Native释放及Core安全回归。插件不在全部strict mypy覆盖范围，报告准确说明。
- 仅输出去标识化数字和图像SHA；用户原始PNG、头像昵称、详细游戏JSON、模型与DLL保留本地，不上传Git或第三方。用户未跟踪素材（包括`example.zip`）保持原状，清理本轮冗余中间物。
- 代码主要限`plugins/majsoul/{candidate_screen,recognition}.py`及必要的小bank模块和测试。提交`docs/lite/LITE-05_MAJSOUL_SCREENING_PRODUCTION_REFACTOR_HANDOFF.md`与`docs/evidence/LITE-05/screening-refactor/`脱敏证据。交接至少列旧/P0/P1对照、P0/P1各自门槛、CPU/P95最差值、回退/Unknown、终局或过渡样本差异、真实在线未验证项、Windows复测命令与最终完整SHA。
- Codex按真实证据决定最终保留P0或P0+P1，推送`lite`等待主会话和用户复核。局部生产重构通过不自动宣布0.5Hz、1A、正式Stage3 Accepted。