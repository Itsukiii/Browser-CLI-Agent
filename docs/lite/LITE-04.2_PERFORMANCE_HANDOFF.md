# LITE-04.2 P0～P3 性能诊断交接（2026-11-30，未达验收门槛）

基线lite@aca257e，遵守性能裁决；没有进入04.3。本轮只改变诊断工具，产品仲裁/阈值/
ObservationRef/2秒时效/关闭顺序保持原样，原全证据测试quiz_edge_validation.py保留。

## 实际分工

主Agent负责实现、全部串行Edge/Maa实验、最终核对。只读Explorer子Agent
`maa_api_audit`审计本机Binding，继承当前模型/推理设置，未指定model或reasoning_effort，
没有写硬模型配置。未启动native/Edge或改文件；实际返回源码指针与未知边界，由主Agent复核。
子Agent未提供token计量，不虚构模型消耗。未并发执行集成测试。

## API审计（P1/P2依据）

- 本机maa/pipeline.py的JTemplateMatch接受template列表，无unique参数。
  项目的unique=False仅改变normalize多候选判定，不保证原生多返回结果。
- define.py的TemplateMatchResult=BoxAndScoreResult只有box/score，Tasker按raw数组构造
  all/filtered/best，无模板ID。C方案没有可靠身份，禁止按顺序/最高分猜模板归属。
- Tasker.post_recognition每Job创建ImageBuffer、set(image)、参数asdict/JSON、调用原生post。
  对C-contiguous uint8图Python无需另拷贝，但native SetRawData是否复制、复制次数未知；
  不能将submit墙钟叫做纯memcpy或推理时间。wait包含调度、排队、剩余执行。
- 详情惰性物化在task.nodes/recognition；normalize计时覆盖物化和raw JSON再序列化。
  template_verify只测项目template_path的路径/文件验证，不代表native模板解码成本。

源码指针：`.venv/Lib/site-packages/maa/tasker.py:158`、`:414`、`:837`；
`maa/buffer.py:284`、`:378`；`maa/define.py:1088`、`:1372`；
`src/bca/lite/_native_vision.py:73`、`:166`。版本固定5.16.1，路径不进入wheel依赖。

## P0测量边界

新工具quiz_perf_lab.py：同一Target、同一Resource/Tasker、960×640 DPR1/固定seed55391、
真实10秒时钟，串行lean→detail→lean，每轮≥60秒并重载页面复位种子。
lean热循环只保留最多4096条compact记录与当前batch，不做DOM/PNG/完整JSONL/打印。
detail显式计量两次oracle、双PNG、完整requests/results JSONL；每条entry_to_entry覆盖
整个入口间隔，valid_hz使用整个连续时段。分段wall计时包含少量探针开销。
有限完整诊断截图/JSON及前后oracle在每个计时窗结束后独立采集，不假称该帧属于热循环。
最终oracle只核验诊断帧；热循环计数依据已盲测的完整状态+source_current+not expired，
不宣称逐帧DOM证明准确率。没有后台队列，无无界图像缓存。所有compact帧ID可复核。
CPU/内存由既有外置stability_probe记录，温度不可获取明确记unavailable；无法据此排除
系统负载、温度/频率或跨进程波动。P0报告不把前三组旧慢帧都归咎于写盘。

所有失败轮次保留，不以diagnostic脚本退出0替代有效1Hz门槛。
本轮完成诊断与有界对照，没有采用生产优化：B不等价且更慢、固定相位模板有回归。
method=3只有样本级积极结果，尚未通过独立完整验收。04.2仍未Accepted、04.3未实施。

## P0结果：测量扰动不能解释全部性能故障

证据根目录：`docs/evidence/LITE-04/04.2-performance/`。以下均为完整视觉业务循环，
直接Facade→QuizPlugin，不含Coordinator/CLI，不能称完整交互CLI频率。
valid要求MATCHED、source_current、未超过2秒；循环无缓存答案或DOM业务取值。

|目录/模式|日期|有效/总帧|连续秒数|有效Hz|入口间隔p95秒|
|---|---|---:|---:|---:|---:|
|p0-paired/0-lean，DPR1 raw|11-27|96/96|60.746|1.580349|0.870|
|p0-paired/1-detail，同进程|11-27|86/86|60.380|1.424309|1.046|
|p0-paired/2-lean，同进程|11-27|123/123|60.138|2.045280|0.579|
|p0-dpr2，DPR2 raw|11-27|54/54|60.349|0.894791|1.380|
|p0-dpr2-repeat，独立进程|11-27|0/21|62.527|0|3.283|
|p0-nonraw-1130/0-lean，DPR1 nonraw|11-30|80/80|60.388|1.324769|1.032|
|p0-nonraw-1130/1-lean，同进程|11-30|77/77|60.731|1.267884|0.996|
|p0-dpr2-1130/0-lean，DPR2 raw|11-30|60/60|60.589|0.990282|1.301|
|p0-dpr2-1130/1-lean，同进程|11-30|64/64|60.662|1.055033|1.210|

配对detail每帧直接额外成本：两次DOM oracle约2.40ms、双PNG约16.62ms、
完整JSONL序列化/写入约2.76ms，合计21.78ms，约占detail入口间隔均值702.09ms的3.1%。
三轮native均值依次523.77/563.55/376.69ms，存在热身/调度等波动，不能将全部Hz差
归因于上述I/O，也不能将21.78ms当作其它窗口的固定开销。
DPR2-repeat即使去掉逐帧I/O，native均值2.706s、p95 3.029s，21帧全部过期。
11-30复测一轮0.990282仍不达1，另一轮只有约5.5%余量，不证明稳定达标。

初版p0-dpr2退出0但0.894791Hz，表示采集结束而非验收通过。后续脚本加入最终门槛assert；
p0-dpr2-repeat及p0-dpr2-1130退出1，stderr和process.json原样保留。各轮完整CloseReport
released=true，CDP pending=0、reader=false，保留原Target。计时窗外诊断帧不计入Hz。
环境跨日期变化：11-27 Edge 158.0.4370.33，11-30为158.0.4370.45，不能作严格跨版本A/B。
Python3.14.7、Maa5.16.1；后续脚本自动记录Browser.getVersion。早期报告未内嵌浏览器版本，
版本信息来自当时端点记录，属记录限制。raw DPR2 Maa图1920×1280；DPR1 nonraw为1080×720。

## P1：67请求成本与未知项

`p1-first`、`p1-repeat`是两个独立进程，每个对相同960×640与720×811真实Maa PNG各重放5次。
全请求、ROI、模板路径、raw候选、图像SHA及逐请求submit/wait/normalize/template_verify
在report.json；分组累计mean/p50/p95及占比在group-summary.json。

|960×640，67请求累计|first均值秒/占比|repeat占比|
|---|---:|---:|
|3次多数字段OCR|0.073334 /23.01%|25.87%|
|5次only_rec|0.125580 /39.40%|34.42%|
|50次数字模板|0.092409 /28.99%|30.69%|
|9次状态模板|0.027444 /8.61%|9.03%|
|总计|0.318767|总计0.307325秒|

两个尺寸、两进程都未复现2秒native长尾，不能宣布根因已找到。
真实Edge后续lean行的native_groups提供四类累计复核。native内部模型推理、模板解码、
图像复制无法可靠单独计时，明确未知；submit/wait不是互斥的native内部阶段。
每Job完成后dataclasses转存发生在计时外，所以累计Job时长既不是完整重放耗时，也不是Hz。

## P2：撤销宽ROI合并，不接入生产

`p2-ab`先以B阈值0.5作候选完整性诊断，不能单独用作同阈值性能结论。
`p2-same-threshold`补充严格A/B阈值均0.9：16张真实Edge图片（10数字与6旧负例）×2次，
A=50个窄ROI Job，B=10个宽ROI Job；保留每字段每数字all_candidates，不猜模板身份。
同阈值A平均0.181455秒、B 0.275262秒，B约慢51.7%。
1600个字段/数字比较中988项B没有该字段局部峰，**不等于988个正确数字丢失**；
A已有高阈值命中没有丢失，但4项（两个不同样本各重复两次）的A局部峰≥0.5在B缺失：
question竞争数字9的0.582084、另一个样本question数字1的0.668564。
宽ROI的all_results不能保留窄ROI全部局部竞争峰，无法证明原0.15 margin等价。
两轮阈值实验得到相同缺峰统计。结果见p2-summary.json及p2-same-threshold/summary.json。
C多模板方案没有可依赖template_id，未执行、不推测身份。没有更改QuizPlugin数字仲裁。

## P3：确认标记的独立样本与新拒绝边界

1. `p3-anchor`使用旧720×811失败图校准27个自制模板采样变体；原模板0.893674。
   固定bilinear缩放+(-0.5,-0.5)相位候选0.981929。所有资产/哈希、原生候选保留。
2. `p3-holdout`冻结该变体后，用新seed492713和新的真实Edge截图验证：
   960×640 DPR1/1.5/2及924×1041 DPR1.5，分别raw/nonraw，8配置；
   每配置正例/hidden/duplicate/low-contrast共32帧。阈值均0.9，只测试confirm定位，
   未冒充180数字完整盲测。原模板正例7/8，新相位7/8：新方案修好窄高nonraw，
   却令DPR1 raw正例降为0.868137。因此固定相位方案不采用。
3. hidden两方案均8/8拒绝；原模板duplicate仅5/8判AMBIGUOUS，另3/8仍MATCHED；
   low-contrast原模板7/8仍MATCHED。duplicate原始all确有两个峰，但其中一个低于0.9，
   不应描述为native只返回一个峰。完整列表见p3-comparison.json和原始report.json。
4. `p3-full-replay`用同32张PNG执行真实67请求+完整QuizPlugin：重复标记3次、
   低对比度7次仍输出MATCHED且来源有效未过期。17个MATCHED（含7正常）数字业务payload
   与采集oracle一致。应称**注入拒绝策略漏拒绝**，不能称答错题或实际错误点击；
   本轮未点击，重复标记位于同一确认按钮。新负例暴露先前六项负例未覆盖的边界。
5. `p3-method`进一步直接调用Maa JTemplateMatch method=5/3、相同阈值0.9及原资产：
   method3在这32张已知图片上8正例MATCHED、8hidden NOT_FOUND、8duplicate AMBIGUOUS、
   8低对比NOT_FOUND。方法3未接入生产DTO/插件；这是已知样本的确认标记技术对照，
   **不是新独立盲测，也不是完整插件改善或性能达标证据**。

最小后续建议：主会话审查是否允许仅为确认/状态标记引入明确的native method配置，
冻结策略后另采全新独立样本验证；数字模板与OCR冲突/0.15 margin保持不变。
仍需独立≥180数字、真实桌面缩放、正负例及全部支持配置持续有效Hz验证。
本轮没有已证实的整体加速方案，不自行放宽时效/阈值或缩减支持矩阵。

## 资源、CPU与内存证据

每个*-monitor/process.json保存实际PID、CPU累计、RSS/PrivateBytes和隔离Edge；
metrics-summary.json由`python -m tests.lite.quiz_metrics_summary <process.json>`生成。
下表取实际工作Python PID，排除venv启动器；均为含启动/释放的采样区间，**非热循环专属CPU**。

|monitor|工作PID|平均逻辑核|峰值RSS MiB|峰值Private MiB|
|---|---:|---:|---:|---:|
|p0|17932|5.950|193.5|648.6|
|p0-dpr2|3768|4.678|196.9|657.3|
|p0-dpr2-repeat|33344|3.899|189.8|649.0|
|p0-nonraw-1130|5628|5.473|174.2|630.9|
|p0-dpr2-1130|25724|5.162|209.5|667.7|
|p1-first / repeat|4100 /30576|3.316 /3.465|275.1 /274.6|789.5 /789.0|
|p2-same-threshold|17212|4.877|475.6|986.3|
|p3-full-replay|5644|5.037|205.8|664.9|

P1/P2完整JSON累积为有界样本诊断，不应作生产内存基线。温度不可用；记录系统CPU累计、
可用内存和亲和性，仍不足以排除主机负载影响。历史OpenCV access violation记录保留，
本轮未修改旧Vision也不据本轮无崩溃宣布其根因解决。

## 实现与复现

仅新增测试诊断脚本、文档与证据，src生产代码未改：
`quiz_perf_lab.py`（P0/live分组）、`quiz_native_profile.py`（P1/P2）、
`quiz_anchor_diagnostic.py`（P3校准）、`quiz_anchor_holdout.py`（新Edge样本）、
`quiz_source_replay.py`（完整插件重放）、`quiz_native_template_method.py`（原生方法对照）。
临时资源在native关闭后才离开context；关闭失败保存报告并os._exit(3)，不拆依赖。

所有monitor/process.json顶层command是实际完整运行参数；新跑需使用新的输出目录，避免覆盖。
PowerShell公共前置：

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL='.maa-models/ppocr-v3-en'
.venv/Scripts/python.exe -m tests.lite.stability_probe <new-monitor-dir> -- .venv/Scripts/python.exe -m tests.lite.quiz_perf_lab <new-result-dir> lean detail lean
```

DPR2设置`$env:BCA_PERF_DPR='2'`；nonraw设置`$env:BCA_PERF_NONRAW='1'`。
不同用例前移除不适用的BCA_PERF_*变量。P1/P2接收output、profile/batch、PNG列表；
同阈值B默认0.9，早期诊断使用BCA_BATCH_THRESHOLD=0.5。所有Edge/Maa实验串行。

验证日志：offline.txt（933 passed/74 deselected，含新Maa测试；旧架构测试不代替新验收）、
ruff.txt、mypy.txt（109源码）、build.txt。一次错误的`ruff tests/lite/quiz_*`通配符包含.cjs，
产生Python语法检查报错；改用`ruff check .`按项目文件类型检查通过，没有修改JS掩盖错误。
原有失败记录和早期报告全部保留。


## 最终验证与审阅边界

- Edge页面与既有fixture CLI：10 passed、1 skipped，52.21秒；见edge-regression.txt、quiz-page/、fixture-cli/。跳过的是显式启用的65秒旧fixture CLI性能用例，不是本轮Quiz性能门槛。
- 新建.test-artifacts/lite04-perf-clean环境安装本轮wheel及lite依赖，从C:/Windows/Temp用python -I执行quiz_wheel_probe.py，传入绝对模型、manifest、endpoint。site-packages加载、2524模板、模型校验、原生识别、released=true、pending=0/reader=false、临时资源删除通过，见wheel-install.txt、wheel-probe.txt；不证明持续性能门槛。
- 新增6个Python脚本ruff format及源码diff --check通过；原始ConPTY transcript带CR/ANSI和末尾空白，全证据diff --check会报告这些原始终端字节，保留原样而不清洗证据。
- 子Agent只读复核结论经主Agent核对。PNG重放使用测试Bridge，source_current/expired只描述重放新帧，不证明历史Edge来源仍有效，不能授权真实点击。replay seconds包含源文件SHA读取，非纯native；method对照固定5→3顺序，不能用于判断方法速度优劣。
- 旧quiz_native_diagnostics.py启动失败的独立close证据及释放不确定时临时bundle处理仍有限制；未修改旧脚本，也不据此断言必然泄漏。新脚本保存关闭报告并处理释放失败。

基线aca257e；诊断工具及原始证据提交`f96b63d`，随后独立提交本交接与偏差/阶段索引。两笔提交仅在lite，生产src未变。提交后推送origin/lite交主会话审查，不自行宣布Accepted。
