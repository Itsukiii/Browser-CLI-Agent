# LITE-05.1 · PC 语义补全交接（1A 第三轮）

日期：2026-12-11。分支 `lite`；开工本地/远端基线均为
`3e79c2b1a379881c1d58c6a8b3c6c1222e6e8b71`。任务书为
[LITE-05.1_MAJSOUL_PC_SEMANTIC_COMPLETION_TASK_2026-12-11.md](LITE-05.1_MAJSOUL_PC_SEMANTIC_COMPLETION_TASK_2026-12-11.md)。
本轮为有限真实样本下的实现与自测，不是 1A Accepted；不进入 1B/Observer/Executor。

## 实现与接口

- `plugins/majsoul/melds.py`：座位投影、实际相邻距离与唯一 3/4 张形态分组，替代固定切三。
  逐组保留原始 `tile_indices/tiles/sideways_indices/type/subtype/from_seat/status/reason/evidence`；
  赤五仅在同牌/顺子关系中归一化。歧义分割、牌码不明、方向矛盾、重复检测不补牌。
  吃按各座位上家规则解释；用户于本轮确认碰的横牌位置约定，现启用左/中/右到鸣牌者上家/对家/下家的座位转换。杠来源仍不外推。
  四张明杠、两端明确牌背的暗杠、明确叠牌 linkage 的加杠有纯逻辑支持；当前图像检测器
  不产生 `face_down/stacked_on`，不能将这些合成测试称为真实杠视觉识别完成。
- `recognition.py`：逐组类型与来源分别保留；确证的 pon 来源与组状态可以 valid。
  组框映射至原图，标注和报告复用同一 JSON。`Recognizer.recognize` 与 schema 不变。
- 1s/8p 局部回退：仅 PC、原候选为 1s/8p、原分数≥0.50、原差分≥0.15、颜色一致且原判定拒识时，
  对图像及全部 36 个非空白模板同做 sigma=1 高斯抗锯齿，再由真实 Maa 匹配。仍要求最佳类别与原判定一致，
  原阈值 **0.68 / 0.055** 不变。保留原分数、原 Job ID 与第二次候选；不是只与目标单牌比较。
  不增加截图派生的牌面模板，不硬编码图片 SHA。高亮 0p 不套用该回退。
- `geometry.py`：以实际行中心聚类，再按各座位可见顺序排序，替代绝对坐标取整分箱。
  不恢复被鸣走的历史；横置与 `called_away=unknown` 保留。
  手牌整体 valid 额外要求 13/14 张未被筛掉的完整牌体、ROI 边界清晰、尺寸/底边规整、无异常内部间隙；
  此完整性只针对当前可见的闭手行。四河、整个副露区及宝牌区域仍缺独立完整性证明，保持 Unknown。
  右家已识别碰的单组完整性可以 valid，不将整座位/整图升级为 valid。
- 白板：暗色/彩色空面不冒充白板；宝牌区即使分类器返回空白 5z，单图不能区分真实白板与扫光擦除，仍 Unknown。
  这是保守边界，真实白板宝牌也会暂时拒识；局部扫光导致的其他误分类尚未被真实样本验证。

公共 Core、Quiz、CDP、输入授权与 Native 生命周期代码未改。没有增加输入权限、线程或跨帧缓存。

## 真实 PC 对照与待检查结果

正式输出：`docs/evidence/LITE-05/05.1-semantic/accepted-rule/{01,05,08,12,13,15}/`，每张均有三件输出。
新旧逐对象候选、原图 quad、校正牌面及逐组差异见 `comparison.json`、`comparison.md` 与 `diagnostics/`。
旧 `05.1-pc/` 证据不覆盖；图 13 本轮已参与错误检查，**不再是本轮独立留出**，见 `freeze.json`。
所有“正确”描述是 Codex 目视自查，不是用户逐项真值或独立准确率。

- 05/08 手牌 8p：原分数约 0.592/0.586，现约 0.846/0.842，两处读出。
- 05/08 右河 1s：原约 0.637/0.675，现约 0.781/0.820；12/13/15 同一右河位置从 0.559 到 0.686。
  共五处改善，但后三处来自同局同位置，不能当五种独立场景。08 左河 1s 仍拒识。
- 01 高亮赤 0p：仍 Unknown；对照中模糊增强也不能可靠恢复，未降低阈值。
- 六图手牌共 81 个对象，读出从 78 增至 80；剩一处高亮 0p。没有发现原已读牌码发生改变。
- 05/08 右家西风碰：三张均保留，组类型 pon，来源 self（右家的上家）；原版已能判 pon，本轮收益是证据、分组与字段一致性，
  不把旧成果重复计作新增识别。
- 08 对家九张副露：保留三个几何组，仍有七张牌码拒识，三组类型/来源 self（右家的上家）。不能称完整吃组识别通过。
- 15 自家末张横置 3p 与眼镜立直维持正确自查结果。四家牌河可见排序在这六图未改变；新聚类修复由合成边界例验证，
  不宣称本批已修复原图中的排序错误。牌河仍有 9 个对象拒识，且不能以此推算漏检率/整图正确率。
- 08 计时仍是单段 2，`single_visible_number`，main/reserve 均为空；不伪装完整倒计时。

## 立直、扫光与完整性证据边界

重新检查 17 张 PC 中心 HUD 和宝牌区，保留不含昵称头像的 `hud-review.png/dora-review.png`。
自家 15 的眼镜装饰为正例，01/05 等为空态；其他三家没有可独立确认的立直正例，继续 Unknown。
11/16/17 为结算等状态，不能当正常牌桌校准。没有从现有 17 图确认到宝牌扫光遮挡帧。

最少补图：每个其他座位各一张立直装饰清晰的正常牌桌及同皮肤未立直对照；
至少一个宝牌扫光高峰与同一指示牌无遮挡对照；明确明杠/暗杠/加杠各一例及能证明碰来源的前后画面。
这些需求不阻塞本轮如实交付，不推测未知字段。

未来阶段 2/3 的补扫契约：新帧遮挡不覆盖同一业务版本的已确认值，但必须保留旧来源/时间，不能冒充本帧确认；
场次/本场变化、结算、新增宝牌指示牌必须失效或逐槽重认。只有可证明相同业务版本时才融合。
本轮没有实现或伪造跨帧补扫。完整性依赖可见边界与布局证据；严重遮挡和真实漏检仍需用户样本复核。

## 实测、安装与性能

- `pytest tests/majsoul -q`：**40 passed，8.02s**。
- 全量 `pytest -q`：**1130 passed / 111 skipped / 1 xfailed，66.98s**。
  跳过项需显式 Edge/英文 OCR 等环境；旧 Quiz 重复标记 xfail 保留，未称浏览器测试通过。
- Ruff passed；现有 mypy 范围 **113 files passed**，不称新插件全部 strict 类型检查通过。
- wheel/sdist 构建通过；全新 venv 安装 wheel 后六张完整 CLI 运行，所有 native 关闭 `released=true`。
  wheel 含 101 个雀魂 PNG，无 PC 图片、example.zip 或原始素材包；源文件与 wheel 逐字节一致。
  包 SHA、版本与安装原始日志见 `package.json` 与 `logs/`。
- 真实 Maa v5.16.1，Windows / Python 3.14；40 定向中包括 74 个同资产牌码映射、1s/8p 真图 crop、
  高亮拒识、暗色/彩色空面、宝牌空白安全门、分组规则、行完整性及原生关闭。资产自匹配不是截图准确率。
- 08 首轮开发运行含初始化/关闭 6.254s，保留原始日志；没有删除慢例。随后同机旧/新 wheel 各三个独立进程交错测量，
  详见 `performance.json`。108 个额外 native 请求是有限回退开销，不声称本轮达到实时 Hz 目标。

实际命令（仓库根目录，输出目录必须不存在或为空）：

```powershell
.venv/Scripts/python.exe -m pip install --force-reinstall --no-deps dist/browser_cli_agent-0.2.0-py3-none-any.whl
.venv/Scripts/bca-majsoul.exe --image tests/majsoul/data/pc/08.png --output .test-artifacts/user-semantic-08 --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
```

测试用独立 wheel 环境为 `.test-artifacts/majsoul-semantic/final-env/`；未隐式下载模型。
完整测试命令与证据索引见新证据目录 `README.md`。

## 整理与分工

本轮不新增运行时图像素材，沿用正式 107 文件资源集；不恢复旧 mjs-res-1。
保留六张现有脱敏 PC 输入，新的对象小图、两张无私人信息的证据拼图、最终六套输出及必要 JSON/日志。
删除本轮临时拼图及两轮重复标注 PNG；中间 JSON/日志保留用于审计，安装环境留在忽略的 .test-artifacts；旧失败证据保留。
用户未跟踪的 `plugins/majsoul/res/example/example.zip` 按任务书保留，不提交，不删除。

resource_migration 子 Agent 仅实现 `melds.py/test_melds.py` 与纯逻辑测试；主 Agent 审阅源码、
复跑真实旧 JSON 与全部测试，负责识别修正、所有串行 Maa/CLI、可视化、证据、清理、提交推送。
无并行共享 Maa，未指定或修改模型配置。

用户优先打开 `accepted-rule/05/annotated.png`、`accepted-rule/08/annotated.png` 核对副露边界与来源 self（右家的上家），
再看 `accepted-rule/13` 的 1s 与 `accepted-rule/15` 的横置/立直，最后检查 `accepted-rule/01` 的高亮拒识。
剩余重点是 08 多组副露牌码、真实来源与杠形态、其他座位立直、动态扫光及可见集合漏检。
等待用户与架构主会话裁决 1A 状态。


补充裁决：用户确认05/08右家视角最左张横置，来自其左家，即输出坐标系 self。
此前保守Unknown结果保留在 final/ 的原始记录；最终请以 accepted-rule/ 为准。
三个交错进程性能中位数（含初始化关闭）：{'before': 4.674130499988678, 'after': 4.421579099987866} 秒。

实现与输出提交：`f09dfac`；后续证据归档提交以前台完整 SHA 为准。
