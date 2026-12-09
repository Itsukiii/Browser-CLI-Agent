# LITE-05.1 / 1A 离线识别准备版交接

日期：2026-12-09。基线 `333e5a1a8b3b953695eb550523049276c67d2c20`（含 507799dd 的素材迁移要求及新增数字图集要求）。分支 `lite`。

**交付结论：可安装运行的 Android 准备性版本，`awaiting_pc_samples`。尚未完成 PC 全字段正确识别验收，不申请进入 1B/在线观察/Executor。** 现有样本也存在漏牌、误分类和未校准字段；未知不是达标的替代品。

## 实现与接口

- `plugins/majsoul/{cli,native,geometry,recognition}.py`：完整图片输入 → 自动画面定位 → 固定归一化布局 ROI → 牌面分割/四角透视/朝向 → Maa TemplateMatch/OCR → 逐字段状态 → 原图标注、JSON、Markdown。
- `NativeVision` 仅增加无 Bridge 的资源绑定分支。Maa v5.16.1 Python `Tasker.bind` 要求 Controller，离线使用同版本 C `MaaTaskerBindResource` 并持有 `_resource_holder`；不伪造浏览器 Controller、Target 或 ObservationRef。复用 stop、销毁及 stop-failure 保留对象机制，现有在线路径不变。
- `Recognizer.recognize(rgb, source_id, observed_at=None)` 可供后续 worker 复用。离线 SHA/处理时间不提供输入授权。字段/坐标契约见 [运行说明](MAJSOUL_OFFLINE_RECOGNITION.md)。牌组完整性不因检测子集可读而标 valid。
- Maa 模型只接受显式路径与文件校验，新增 `models/ppocr-v3-zh.json`；模型二进制不提交。资源/牌码校验、37 类全量 native 比较、红色比例辅助仲裁、方向冲突拒识。CV 只做分割/归一化/逆透视，未另建通用 OCR。
- 数字字形独立对照脚本 `tests/majsoul/compare_hud.py`：所有 11 类均调用真实 Maa，保存全部候选及耗时。当前金黄图集模板不能可靠读出 HUD，未混入生产字段结果，保留 OCR 路径。

## 实际命令与输出

```powershell
python -m pip install '.[majsoul]'
bca-majsoul --image tests/majsoul/data/android-calibration.png --output results/calibration --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
bca-majsoul --image tests/majsoul/data/android-holdout.png --output results/holdout --model .maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn --manifest docs/lite/models/ppocr-v3-zh.json
```

正式输出从新建 venv 安装 wheel 的 `bca-majsoul` 命令运行，没有 PYTHONPATH；原始输出位于 `docs/evidence/LITE-05/05.1-offline/{calibration,holdout}/`，每目录有 `annotated.png/state.json/report.md`。原始 stdout、安装日志及回归日志同目录。模型取得与 hash 校验说明见运行文档。

| 项目 | calibration | holdout |
| --- | --- | --- |
| 输入 | 1280×2772 Android 牌谱，头像/昵称遮蔽 | 同设备另一回合，同一来源，不是独立数据集 |
| 场类/局/本场/余牌 | 金之间·四人南 / 东1局 / 0 / 余39 | 金之间·四人南 / 东2局 / 0 / 余26 |
| 四家分数（self/right/opposite/left） | 25000 / 25000 / 25000 / 25000 | 23000 / 21100 / 31900 / 23000 |
| 检测手牌数 | 11 | 12；自查可见13，末张漏检 |
| 检测牌河数（同上顺序） | 8 / 6 / 8 / 8 | 11 / 10 / 11 / 11 |
| 检测副露牌数 | 3 / 0 / 6 / 3 | 0 / 0 / 0 / 0 |
| 字段包装 valid/unknown 数 | 46 / 38 | 46 / 40 |
| 识别总耗时 | 5.455 s | 3.920 s |
| 定位 / native 模板 / OCR | 0.232 / 3.815 / 0.434 s | 0.231 / 2.660 / 0.441 s |
| 包括初始化及关闭 | 5.920 s | 4.322 s |
| native 退出 | tasker/resource destroyed，stop succeeded，无错误 | 同左 |

数量、字段状态数不等于正确数。当前无人工独立逐对象真值；上述值是实际输出，自查标记 `codex_self_check`，不声明准确率。holdout 在算法冻结后首次运行，但来自相同牌谱来源；未据它调整模型/阈值。

## 失败与边界

1. 牌体边缘/遮挡/光照造成漏检和误分类；holdout 末张手牌位于当前 ROI 外。即使单牌 valid，仍可能错误，不作为可信全局状态或点击依据。当前未以扩大 ROI 后重测 holdout 冒充独立验证。
2. 座风 OCR 不全，庄家 unknown；立直棒尚未校准；副露牌面可读但类型/来源不确定；牌河鸣走历史不可推断。按钮/计时器样本不覆盖正常显示，报告 unknown，不能声称 absence 已确认。
3. 白板依赖正面分割及中性空白检测，尚不能充分排除无牌桌面/牌背的假阳性。红五、粉色高亮及不同皮肤需 PC 实图验证。74 类原素材自匹配通过不证明这些情况通过。
4. 早期自动边界选择被手机系统栏干扰，改成双侧持续边界检测。早期错误输出原样保留为 `failure-baseline.json`（含原输入 SHA，仅结构数据，无私人原图）。历史手工 ROI 的29/33不计本轮验收。
5. HUD 对照 `hud-comparison.json`：四家25000的 OCR 单 ROI约0.012–0.013s，金黄数字模板约0.031–0.036s且均拒识；场次/余牌字体或颜色不匹配。本场数字无金黄分割结果。倒计时 ROI 的 OCR “文”被正式规则拒绝。没有放宽阈值强行选择候选。
6. 本机曾有旧 wheel 覆盖 editable，导致入口走旧 NativeVision；已停止该进程，使用干净 venv 重新安装实际 wheel 验证。本轮不改用户浏览器，不涉及非侵入式在线验收。
7. 新插件 Python 当前由 Ruff、实测、pytest 覆盖；项目 strict mypy 范围仍为原113文件，未声称新插件全部静态类型检查通过。后续可增补严格类型。

## 验证

- `python -m pytest -q`：**1095 passed，111 skipped，1 xfailed**，68.98s。跳过项需要显式 Edge/OCR/平台配置；原 Quiz 重复标记 xfail 原样保留。
- `python -m pytest tests/majsoul/test_offline.py -q`：5 passed，真实 Maa 两套全部37牌自匹配、赤五/白板映射、无模型、无Controller释放、资源hash、坐标边界、禁止覆盖证据等。
- 清理后 `python -m pytest tests/majsoul tests/lite/test_vision_native.py -q`：41 passed，22 skipped（旧英文 OCR 模型未显式配置）。
- `python -m ruff check .`：passed；`python -m mypy`：原113源码文件passed。
- `python -m build`：wheel/sdist 成功；全新 venv 仅安装 wheel[majsoul] 成功，两次实际入口均产生三件输出并完整释放原生对象。
- 无模型场景属于拒识回归，中文真实模型属于两次完整运行。没有 Edge、在线取消或人工 PC 验收结论。

## 文件迁移与实际清理

原 `mjs-res-1/` 479文件，本轮删除前26,619,670字节（用户中途替换一张截图；已明确同意读取后清理，主Agent完成检查）。主Agent逐字节核对87牌/按钮复制、11数字与原图裁剪像素一致后，实际删除临时目录全部文件，`git ls-files mjs-res-1` 应为空。

正式 `plugins/majsoul/res/` 共102文件、760,107字节：手牌37、桌面牌37、按钮13、数字11，另 manifest/digits/layout/空pipeline。运行不依赖原Bundle/HAR、中间解包、旋转副本、重复按钮、研究长文/原截图。两张必要测试图完成头像昵称脱敏，源hash与遮蔽矩形在 `tests/majsoul/data/sources.json`；只保留两组可检查输出及少量失败数据。没有迁入原字体或整图集；素材权利/来源说明随 ASSETS 保留。

更新安装包数据、AGENTS当前路径、当前阶段文档迁移注记、README及忽略输出目录；旧 manifest source_path/原任务书路径明确为历史来源。阶段整理不删除此前 Quiz 的失败证据。

## 分工与下一步

主Agent实现及串行执行全部 Maa/安装/回归，复核图像和资源。resource_migration 子Agent只负责指定素材提取/元数据，主Agent独立hash/像素复核；无共享 native 并发测试。后续由用户提供 PC 正常对局截图，以相同命令逐域检查，优先修复完整牌面检测与未知字段，不进入结算或在线执行。是否 Accepted 由用户/架构主会话决定。

Git：本报告随阶段实现提交；精确最终 SHA 由交付前台和 `git log -1` 核对，非先前的架构基线 SHA。
