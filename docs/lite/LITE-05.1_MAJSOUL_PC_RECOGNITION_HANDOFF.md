# LITE-05.1 · PC 截图续开发交接

日期：2026-12-11。分支 `lite`；任务书 `LITE-05.1_MAJSOUL_PC_SAMPLE_CONTINUATION_TASK_2026-12-10.md`；基线 `361882d5ac70839aa94a8b35bf70fd3100af9ba9`（素材基线 a8ce4a2）。

**结论：交付 PC 默认牌桌的离线可视化验证版，等待用户与架构主会话审阅；不宣称 1A Accepted。** 原图/脱敏图实跑及干净 wheel 验证完成，仍有牌河漏检/误类风险、高亮牌拒识、副露和立直状态缺口；没有整图全部要求字段正确的验收证据。不进入 1B、Observer 或 Executor。

## 1. 样本和证据口径

17 张 2590×1500 RGBA 原图逐张打开检查，原始合计67,063,612字节，SHA各不相同；同一友人场四人人机连续东1/东2局，并非17个独立场景。覆盖、遮挡和原始文件名见 [samples.md](../evidence/LITE-05/05.1-pc/samples.md) / samples.json。

- 开发：01/05/08/12/15；冻结后的留出：13。freeze.json保存规则/代码SHA，13未用于ROI或阈值调整。
- 09为大面积立直动画；10流局、11点数结算、16和牌、17点数结算，不开发结算schema。09/10/16实跑均未确认为正常牌桌，保留scope-XX.json。
- 样本可读浏览器书签、头像和自家昵称；公开保留6张脱敏样本，屏蔽浏览器私人区域和头像/昵称，记录原SHA、遮蔽矩形、最终SHA。对家与右家应以插件相对座位定义和实际牌码核对，不凭头像推断隐藏手牌。
- 真值均为 **codex_self_check**；没有用户独立逐对象标注。手牌读出数与自查一致数不等于客观准确率。保留每次算法原始预测，不手改标注标签。

## 2. 实现与兼容性

源码仍是 `plugins/majsoul/{geometry,recognition,native,cli}.py`，没有 Core/Quiz 接口修改。

1. PC 自动定位使用持续水平/垂直边界与16:9几何约束，当前原图检出 `(148,170,2352,1323)`；不按文件名/截图尺寸硬编码裁剪。自动选 `layout-pc.json`，Android保留原布局。配置是一次性共享标定，CLI不要求手工四角。半尺寸截图几何回归通过；不声称支持所有窗口/DPI/桌布。
2. 修复手牌ROI末张/摸牌覆盖；牌体检出与明亮正面分割分开，保持检出数，匹配到唯一明亮内框时只替换透视四角以排除3D灰边。提高字形采样尺寸，识别输入增加4像素局部位移余量；不下调原牌分类阈值0.68或差分0.055。灰边/高亮/遮挡仍可造成拒识或误类。
3. PC 字段分别选择OCR倍率：局数4倍、其他HUD3倍、倒计时2倍。原倒计时3倍时“4”约0.52置信度，2倍恢复约0.999，未降低阈值。单段数字记录`single_visible_number`，不会编造`x+xx`缺失部分。
4. PC按钮使用完整原Sprite和 Maa 原生 `green_mask`，透明部分不再污染相关分数；开发图05吃/碰/跳过约0.963/0.952/0.918。仍保留唯一目标合并、冲突unknown和非授权语义。
5. 四座风OCR完整时才推断庄家；牌河以座位顺序和横置姿态记录。副露增加兼容`groups`字段，仅在三张牌码和唯一横牌成立时尝试吃/碰，碰来源保持unknown；不从缺牌推断杠。
6. 自家立直采用同一HUD区域三张小模板（空闲空区域、当前行动空区域、眼镜装饰），原图来源/ROI/hash在hud.json；仅此皮肤与座位已做开发性匹配，其他三家立直仍unknown，不能由供托数推断各家立直。15为开发正例，不能声称独立正例泛化已通过。
7. 保持 `Recognizer.recognize(rgb,source_id,observed_at=None)` 和 `majsoul-state-1A-v1`；新增字段兼容。无CDP、VisualTarget或点击授权；使用既有固定v5.16.1 Resource-only Tasker及关闭路径。

## 3. 实际运行与结果

安装及用户复现：

```powershell
python -m pip install '.[majsoul]'
bca-majsoul --image tests/majsoul/data/pc/12.png --output results/pc12 --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
bca-majsoul --image tests/majsoul/data/pc/13.png --output results/pc13 --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
```

模型显式取得/校验方法见 [运行说明](MAJSOUL_OFFLINE_RECOGNITION.md)。输出目录必须新建或为空。

基线使用上一轮已安装wheel；修复后使用本轮全新venv安装wheel，不设置PYTHONPATH。6张原图及6张脱敏图全部实际调用CLI生成三件输出，原生Tasker/Resource均释放、stop succeeded。完整命令/退出码/stdout见证据`before/runs.json`、`original-results/runs.json`、`after/runs.json`及05/08-rerun.txt。

| 图 | 手牌检出 前→后 | 最终读出且自查一致 / 可见 | 局/本场、庄家 | 倒计时 | 操作按钮 | 原图端到端秒 |
|---|---|---|---|---|---|---:|
| 01 | 12→14 | 13/14 | 东1/0，left | 4+20 | 未确认存在 | 1.726 |
| 05 | 12→13 | 12/13 | 东1/0，left | 5+6 | chi/pon/pass | 2.572 |
| 08 | 12→13 | 12/13 | 东1/0，left | 单段2 | pon/pass | 4.686 |
| 12 | 12→14 | 14/14 | 东2/1，self | 5+20 | 未确认存在 | 2.225 |
| 13 holdout | 未运行旧版→14 | 14/14 | 东2/1，self | 3+20 | riichi/pass | 2.229 |
| 15 | 12→13 | 13/13 | 东2/1，self | 4+12 | ron/pass | 2.484 |

自查手牌总计81个可见对象，检出81、读出78、3 unknown、读出结果中自查未发现错误；**这是有限同源样本自查计数，不是独立准确率**。01高亮赤5筒和05/08的8筒拒识。除手牌外尚无完整逐对象独立真值，牌河检测数不能当作正确分类数。整图全部正确尚未证明。

六张均读出场类“友人场·四人人机”；东1四家25000，东2按self/right/opposite/left为25000/26000/26000/22000，15自家变为24000。15自家牌河末张横置3p、眼镜立直装饰识别成功；其他三家立直状态未完成可靠判定。

原图包括初始化与关闭的耗时范围1.726–4.686s，中位2.356s。分项在comparison.json：主要耗时为逐牌native模板请求，未为阶段3的频率目标重构。没有实时CPU/Hz结论。当前Windows/Python3.14、Maa5.16.1环境；离线不依赖Edge启动。

## 4. 用户请优先检查

根目录：`docs/evidence/LITE-05/05.1-pc/`。

- **after/12/**：第一张相对简单的完整牌桌原型；查看14手牌、四河、东2局1本场、庄家、分数及倒计时。
- **after/13/**：冻结后留出；重点核对摸牌8索、立直/跳过按钮、右河unknown，不把同局留出当跨场景泛化。
- **after/15/**：横置3筒、和/跳过、自家眼镜立直显示、分数24000。
- **after/05、after/08/**：右侧上端碰西风与顶部多组副露。右侧组可形成pon，来源未知；顶部多组仍有未知牌码/类型，请勿当完整副露识别通过。
- **before/05、before/12** 与 **after/** 并列；[comparison.md](../evidence/LITE-05/05.1-pc/comparison.md) 和comparison.json汇总字段差异。每个after目录均有annotated.png/state.json/report.md。

所有公开标注是程序预测；before两张标注仅遮蔽私人区域，不改框或标签。original-results为原图最终JSON，after为保留脱敏输入的实际输出。修正一次05/08头像遮蔽框碰到副露的证据准备错误后重跑；原图结果未修改。05吃/碰因native分数排序在两次运行中互换列表顺序，ID及框相同；其余可比语义一致。旧遮蔽错误在此记录；冗余中间图已清除。

## 5. 测试与限制

- 全量离线：**1098 passed / 111 skipped / 1 xfailed，56.63s**。既有Quiz重复标记xfail原样保留；需要Edge/显式模型等项目未执行，不算通过。
- 本轮定向：`pytest tests/majsoul -q` **8 passed**；包括真实Maa74牌同素材映射、无模型/关闭、PC原图/半尺寸几何和不完整副露不补全。
- 素材清理后：`pytest tests/majsoul tests/lite/test_vision_native.py -q` **44 passed / 22 skipped，5.87s**；22项需要显式旧英文OCR模型。本轮中文模型由真实完整CLI运行验证。
- Ruff passed；原有mypy范围113文件passed（未声称新插件全部strict类型检查）；build wheel/sdist passed。
- 干净wheel安装，6原图+6脱敏图成功；包内101个雀魂PNG模板，不包含example大图/ZIP或测试图。安装时实际依赖与日志保留。
- 缺少其他座位立直棒正负例、杠/加杠及可靠副露来源、不同桌布/分辨率/遮挡完整真值；当前单张图无法恢复被鸣走历史。01/12无动作按钮仅报告unknown，不能称不存在性验证成功。
- 字形模板前轮不理想，本轮使用实测OCR；金黄字形仍作为小规模对照资源保留，未启用为数值判定。白板、空桌面、牌背和强高亮仍需更多负例；不能仅凭单字段valid推导可执行目标。

## 6. 阶段整理与分工

已实际移除17张原始PNG（67.06MB）；仅保留6张脱敏图和source记录约13.58MB，来源总表覆盖全部17张。公开证据约25.93MB（包含前后标注、完整候选和原始日志）；不长期保留全部近邻原图。正式res仅107文件约0.772MB，不把样本打进wheel。example.zip为用户未提交重复素材，未经删除确认不纳入提交，若保留则明确是本地用户文件。

主Agent负责实现、所有串行native/CLI测试、原图与脱敏对照、集成及提交；resource_migration子Agent仅完成样本索引/覆盖文档，主Agent逐张复核并校验SHA。无共享Maa并发、无模型配置改动。

本报告随本轮提交；前台给出最终完整SHA，`git log -1`可核对。后续先由用户检查上述文件并确认具体错误，再由架构主会话决定1A状态；不得据本报告自动解锁1B。

实现与原始测试证据提交：623d47731a94c89e2b575bc902051879dfd63877 。随后仅补本文提交索引；最终归档SHA以前台及远端lite为准。
