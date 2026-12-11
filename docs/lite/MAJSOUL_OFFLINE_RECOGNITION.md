# 雀魂静态图片识别：阶段 1A PC 可视化验证版

已接入用户提供的 PC 浏览器默认牌桌截图；6张保留脱敏样本可直接复查。未获用户/架构验收，仍有高亮牌、牌河/副露及其他三家立直状态缺口。不要用于自动操作。

## 安装与运行

```powershell
python -m pip install '.[majsoul]'
bca-majsoul --image tests/majsoul/data/pc/12.png --output results/pc12
```

不指定模型时仍运行牌面模板识别，OCR 字段报告 unknown。中文模型必须显式加载，不自动下载：从 `https://github.com/MaaXYZ/MaaCommonAssets` 的 `dabcd4681ac990dc4361de26416d986abd80e4aa` 获取 `OCR/ppocr_v3/zh_cn/{det.onnx,rec.onnx,keys.txt}`，保持三文件同目录。每个文件按 `docs/lite/models/ppocr-v3-zh.json` 校验后才交给 Maa。

```powershell
bca-majsoul --image tests/majsoul/data/pc/12.png --output results/pc12-ocr --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
```

路径有空格时加引号。输出目录必须不存在或为空，拒绝覆盖历史证据。入口接受 PNG/JPG 等 Pillow 可读图片，应用 EXIF 方向，限制 1600 万像素。无法定位画面时退出码 2，打印明确错误；不伪造成功报告。

## 输出与接口

- `annotated.png`：输入原图上叠加字段/牌的位置、预测值，绿色为 valid，橙色为 unknown。手机截图保留原始方向。
- `state.json`：`schema_version=majsoul-state-1A-v1`；`source` 包含原文件 SHA256、像素尺寸、`kind=offline_image`、`input_authority=false`；含资源 manifest SHA、布局版本、分项耗时和实际 native close 报告。
- `report.md`：逐字段状态、值及原因。对象数量、valid 数量均不是准确率。

字段包装为 `{value,status,confidence,reason,source_id,observed_at,scene_revision,region,quad}`。`quad` 为原图矩形边界坐标；牌 `local_box/local_quad` 为 1600×900 归一化画面坐标；OCR 候选框为旋转后的 ROI 像素坐标：PC局数4倍、倒计时2倍、其余3倍；Android2倍，逐字段显式命名坐标空间。confidence 是原生匹配分数或分割启发式值，不是校准概率。静态 observed_at 是处理时间，不声称截图拍摄时间。

顶层包含 `scene/match_class/round/dora_indicators/remaining_tiles/self/players/actions`，四家采用 `self/right/opposite/left`。牌数组按可见顺序保存；漏检可能存在，组整体保持 unknown。对子对象局部成功不代表组完整。副露增加兼容字段 `groups`，只在可见三张牌码及唯一横牌成立时尝试吃/碰；碰来源、杠和不完整分组仍 unknown。牌河 `called_away` 不推断历史；自家眼镜装饰立直有/无采用开发图三种HUD模板，其余三家立直和按钮合法性保持 unknown。当前未实现 occluded/stale 的可靠判定，不把未知状态改写为不存在。

调用边界：`Recognizer(resources, vision).recognize(rgb, source_id, observed_at=None)`。`ImageVision(ResourceSpec(...))` 必须由同一线程创建、调用和退出；使用固定 v5.16.1 Resource-only Tasker、直接图像 recognition，不伪造 CDP Target 或 ObservationRef。在线扩展应另行建立真实截图来源和授权，不能复用离线结果作为点击依据。

## 已知局限及复现

默认牌面 37 类各两套、13 按钮、11 数字字形位于 `plugins/majsoul/res/`。正式来源、hash、版权见 `plugins/majsoul/ASSETS.md`。PC通过持续画面边界+16:9约束自动选择layout-pc.json，手机使用原布局；仅验证当前默认桌布/牌面及浏览器几何。分割受牌体阴影、粉色高亮、遮挡和桌面光照影响，存在漏牌/误类。白板仅依赖正面分割加中性色平面判据，仍须 PC 负例校准。副露分组、座风/庄家、立直棒及倒计时/按钮正常显示样本不足。

`tests/majsoul/compare_hud.py` 为可复现的原生字形/OCR 对照；金黄数字模板在当前 HUD 未通过，因此运行管线保留 OCR。该试验输出全部候选及每 ROI 耗时，不凭最高分强行输出数字。

```powershell
python -m pytest tests/majsoul -q
python tests/majsoul/compare_hud.py --image tests/majsoul/data/pc/12.png --output results/hud.json --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
```

复核样本为 Codex 自查，无独立真值；不能据此宣称泛化准确率。PC本轮结果和剩余错误见 LITE-05.1_MAJSOUL_PC_RECOGNITION_HANDOFF.md；先由用户检查第12、13、15张及第05、08张副露，再决定阶段验收。

新增PC能力：完整Sprite透明区域使用Maa green_mask，避免背景污染。牌检测保留牌体数量，明亮正面仅用于透视校正；分类分数/阈值未用于宣称准确率。单段倒计时保留原数字并标single_visible_number，不伪造缺失的另一段。


本轮 PC 语义结果见 [语义补全交接](LITE-05.1_MAJSOUL_SEMANTIC_COMPLETION_HANDOFF.md)。
入口与 schema 不变；副露增加分组边界、逐组类型/来源/证据，未知字段不补猜。
`13` 本轮已参与错误检查，不再视为新一轮独立留出。请检查新目录
`docs/evidence/LITE-05/05.1-semantic/accepted-rule/`，不要将旧结果与新结果混用。
