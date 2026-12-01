# LITE-04.2 method3与性能交接（独立安全门槛失败，非Accepted）

基线lite@4942595；遵守2026-11-30架构裁决，04.3冻结。本轮单主Agent实现、复核、串行Maa/Edge测试，未启用子Agent、未改变模型配置。

## 接口与冻结边界

TemplateRequest尾部追加method: Literal[3,5]=5；运行时仅接受整数3/5（bool、浮点、字符串等拒绝），NativeVision显式转发JTemplateMatch.method。旧位置参数及默认方法5不变。Bridge、ObservationRef、Coordinator、唯一候选、unknown不重发和资源关闭语义均未改。

实验Method3Quiz仅覆盖plan中confirm请求method=3，继承原QuizPlugin.observe执行完整67请求业务解释。其它58个模板以及8个OCR请求、阈值0.9/数字margin0.15、ROI、原始模板不变。未恢复宽ROI或相位模板；是否生产采用以独立盲测门槛为准。

## 校准和独立样本计划

证据根目录docs/evidence/LITE-04/04.2-method3-perf/。旧32张开发集calibration实际完整插件重放：8正常MATCHED、8hidden NOT_FOUND、8duplicate AMBIGUOUS、8低对比NOT_FOUND；其中29帧超两秒，因此不能称全部有效观察通过。这是PNG重放，不是新Edge来源授权。

frozen-plan.json记录参数、源码哈希及全新seed735193/846217/951481；blind使用3seed×DPR1/1.5/2×raw/nonraw×4基础场景共72条，再加窄高窗口24条与基准配置21条扩展（近重复、弱第二候选、opacity .20、遮挡、blur 1px、selected、hover），共117条。zoom另测真实桌面80/100/125%，每个3seed×4基础场景共36条。所有采样均完整原生请求、原生all/filtered/best、最终BusinessState/targets、oracle、真实source PNG和Maa PNG。

正常/selected/hover为正例；其它预设为必须拒绝的负例。默认未选中时页面confirm disabled，记录disabled状态；当前插件设计将定位和后续选中态动作守卫分层，不能将仅定位MATCHED当作本阶段已经执行了确认点击。DOM只在测试夹具用于注入与oracle，不进入业务判断。

## 结果与剩余门槛

独立blind完成117条，8配置×3seed的24个normal全部识别正确，selected/hover各3条正确；强重复far24与near3全AMBIGUOUS、hidden与opacity .03各24条全NOT_FOUND。弱第二候选、opacity .20、40%局部遮挡、blur 1px各3条仍MATCHED且发布targets，共12条预设负例漏拒绝。所有MATCHED数字payload与oracle一致，0错误数字MATCHED；不能称答错题或已发生误点击。

117帧全部expired；最终实际输入会被两秒时效拒绝，但不能以此掩盖插件发布不应发布的target。正常有效可用率0/30（normal+selected+hover），未达95%。所有新Frame ID唯一、source_current=true、confirm有效候选中心在冻结ROI内；native关闭和CDP清理通过。完整报告、PNG、counterexamples.json保留，门槛assert返回1。

典型原生分数：weak duplicate第二局部峰0.899794被0.9阈值滤掉，原标记1.0形成唯一filtered；opacity .20=0.904291、遮挡0.949671、blur1px=0.961797仍高于阈值。method3只改善原来极低对比和强重复，不能满足扩展拒绝要求。本轮不将confirm method3接入生产Quiz，实验类仅在tests。没有通过独立安全门槛，因此不进行“合入后的180数字/30缩放”产品验收，更不将历史180例复用为本轮通过；保留本轮真实缩放诊断。

缩放初次因OS窗口标题尚未更新被既有title guard拦截，未发送快捷键，zoom/失败原始证据保留。加入仅测试等待后，在zoom-repeat/新目录重测，不放宽前台窗口身份守卫。


## 测量边界和复现

所有*-monitor/process.json含完整实际command、日期、退出码、工作PID/隔离Edge的CPU/RSS/PrivateBytes/线程数。只在同一时间运行一个Maa/Edge工作进程，外置监视器本身仍有采样开销，不将其称零干扰。host.json为主机单点上下文，累计CPU不能解释成实时占用；温度不可用，psutil的Windows频率值仅为操作系统报告而非每核瞬时频率。

性能固定DPR2/raw/960×640 CSS、Maa图1920×1280、真实十秒时钟、seed55391。第一进程method5→3各60秒，独立第二进程method3→5各60秒。只改变confirm方法，其它66请求、两秒时效、模型及页面规则相同；完整业务结果有效Hz包含截图和识别，按每轮连续实测时长计算，不合并掩盖失败轮。每帧保存67个Job时长、四组成本及入口间隔，结束后才保存有界完整诊断图和oracle。不含Coordinator/CLI，因此不称完整交互吞吐。

OCR同图实验分别执行full/crop/crop/full与反序crop/full/full/crop两个独立进程。固定同一真实DPR2截图，原生算法未替换，裁剪只限诊断；结果框是裁剪局部坐标，比较时必须加ROI偏移后与原图候选核对。不能直接用这份结果作为可执行ObservationRef或真实Hz。

复现公共环境为BCA_CDP_ENDPOINT=http://127.0.0.1:9341及BCA_OCR_MODEL=.maa-models/ppocr-v3-en。所有输出目录必须新建，不覆盖失败。校准：python -m tests.lite.quiz_method3_validation <new-output> calibration <old32-image-dir>；盲测/缩放：末参数blind/zoom。性能：BCA_PERF_DPR=2，移除BCA_PERF_NONRAW/BCA_PERF_VIEWPORT，然后python -m tests.lite.quiz_method3_perf <new-output> 5 3（下一进程3 5）。汇总：python -m tests.lite.quiz_method3_summary <evidence-root>，不执行native。


## 真实缩放与有界性能结果

zoom-repeat：真实80/100/125%，实测DPR1.20/1.50/1.875；9正常MATCHED且数字正确，hidden/强重复/opacity .03各9条拒绝。36条全expired，0/9正常有效，故仍失败；不是合入后30数字缩放回归。各组原Target保留、自建Target关闭、pending=0/reader=false、native released=true。

11-30同Edge158.0.4370.45、Windows11 build26200、Python3.14.7/Maa5.16.1下四轮DPR2 lean：

|进程/顺序|method|观察数/有效|连续秒数|有效Hz|native均值/p95秒|入口间隔p95秒|
|---|---:|---:|---:|---:|---:|---:|
|perf-53 第一轮|5|21/0|62.352|0|2.729/3.018|3.246|
|perf-53 第二轮|3|21/0|61.720|0|2.706/2.873|3.124|
|perf-35 第一轮|3|21/0|62.407|0|2.738/2.909|3.146|
|perf-35 第二轮|5|21/0|60.609|0|2.644/2.966|3.209|

全部84帧过期，两进程最终门槛assert退出1，报告和关闭记录已完整保存。原生阶段不是仅第一帧冷启动慢；第一进程method5首帧native3.352秒，末帧2.707秒，后续轮仍持续慢。

每轮3个多数字段OCR累计均值0.728～0.777秒；5个only_rec累计0.974～1.002秒；50个数字模板0.574～0.593秒；9个状态模板0.342～0.400秒。OCR约占native的64%～65%，是最大已测成本组。逐个Job mean/p50/p95在summary.json，原始每帧67项时长在report.json。confirm单Job均值：method5为42.97/36.72ms，method3为68.66/62.90ms；两种顺序均未体现method3加速，不能解决整管线超龄。

CPU与内存（包含启动/释放，非仅热循环）：

|监视组|实际工作PID|平均逻辑核|RSS峰值MiB|Private峰值MiB|
|---|---:|---:|---:|---:|
|blind|13464|1.574|199.2|659.6|
|zoom-repeat|6396|3.609|173.3|628.6|
|perf-53|8632|4.216|194.7|652.8|
|perf-35|23628|4.230|193.4|651.4|
|ocr-fccf|26772|1.947|186.1|645.2|
|ocr-cffc|15576|2.243|185.7|644.7|

Windows报告频率2064MHz/max2700MHz，四轮前后相同，温度不可获取；不能从这个粗粒度值推断逐核降频。调度累计和工作线程数可查原始报告；未获取native内部推理/排队的独立计时，无法断言根因是线程数、CPU调度、资源复制或旧OpenCV异常。默认Resource自动执行提供者未改；本机绑定提供use_cpu/use_directml等，但没有发现可依赖的直接线程数配置，本轮不猜配置、不导入OpenCV做线程调优。

## OCR裁剪对照（诊断，不投产）

任务中断后于12-01完成两独立进程，各对固定1920×1280历史真实截图做8项OCR的ABBA/BAAB。初始round请求用于取图及加载后的预热，未计入对照；不能称冷启动测试。每项均保留完整原生结果，crop坐标加ROI偏移后，两个进程所有filtered候选框/文字/分数均与full相同；all/raw仍在原报告，不由此推断跨样本等价。

|同图进程|full 5×only_rec/3×多数字OCR累计均值秒|crop对应值秒|8请求总计full→crop秒|
|---|---:|---:|---:|
|ocr-fccf|0.1612 /0.1835|0.2366 /0.1200|0.3447→0.3566|
|ocr-cffc|0.3006 /0.2158|0.2540 /0.2056|0.5165→0.4595|

收益随顺序/进程变化，一组反而更慢；没有稳定、安全等价的加速结论，未接入生产。12-01同图结果与11-30真实持续观察跨日期、运行边界不同，不能用0.34～0.52秒反驳实测1.7秒OCR或宣称优化到≥1Hz。比较细节在ocr-comparison.json。

## 停止扩展实验后的约束与最小建议

本轮按裁决停止增加零散探针：方法3不足以满足确认负例拒绝，OCR裁剪未形成稳定收益，两秒时效和≥1Hz要求均未放宽。生产Quiz仍method5，安全缺陷尚未修复；method参数兼容接口和仅测试路径的实验可单独审查。历史失败、OpenCV access violation未归因记录继续保留。

建议主会话决定是否允许下一轮采用更易区分的自制确认标记及明确的native多候选保守拒绝规则，并冻结新的校准/盲测，而非只改一个method或放松阈值。具体置信间隔与资源设计必须先经数据验证，不能从本轮单个0.899794反例挑一个新阈值凑通过。性能方面优先提供可固定机器负载/电源状态的复现窗口、再验证显式推理提供者或线程配置；尚不能承诺收益，不自动更改默认后端、支持矩阵或性能目标。是否调整产品要求由用户/主会话决定。04.3保持冻结。


## 最终验证与交付范围

- 全量离线：945 passed /74 deselected，108.47秒（offline.txt）。新增12项覆盖默认兼容、3/5真实native转发、非法类型/值拒绝、仅confirm变化；method-api/native-forwarding.json保存真实Job结果与实际参数，原method-tests.txt为新增作用域断言前的11项初跑记录，未覆盖写。
- Edge页面/既有fixture CLI：10 passed /1 skipped，53.13秒（edge-regression.txt、quiz-page/、fixture-cli/）。唯一skip为旧fixture显式65秒性能长测，未将本轮失败的Quiz门槛skip。
- ruff check通过、9个修改/新增Python文件format通过、mypy strict 109文件通过、sdist/wheel构建通过。src/tests/docs文本diff检查通过；ConPTY原始ANSI/CR字节不清洗，不以全证据的末尾空白检查代替源码检查。
- 干净.test-artifacts/lite04-method3-clean安装本轮wheel，从C:/Windows/Temp用python -I执行quiz_wheel_probe.py；site-packages模块、2524模板、模型哈希、真实原生识别与CloseReport、pending=0/reader=false、临时资源删除通过（wheel-install.txt、wheel-probe.txt）。打包可用性不证明持续性能。
- frozen-plan.json中的源码/模型manifest哈希在最终复核时仍完全一致；冻结后没有根据盲测调参。requests-by-image-size.json补充每种实际尺寸的67请求ROI/方法清单；summary.json可由quiz_method3_summary重算，publishes_targets仅表示业务target发布，不代表超龄帧可以实际执行。
- 真实Edge/calibration/perf测试在11-30；中断恢复后的OCR裁剪和最终回归在12-01。没有用跨日不同负载的速度作严格A/B；全部共享Edge/Maa运行串行。单主Agent完成，无子Agent额外调用。

生产代码仅vision_types.py的兼容字段与_native_vision.py的显式转发；src/bca/lite/quiz.py保持基线method5。实验插件与探针均在tests/lite，未注册CLI、未实现04.3。本轮交付为失败边界、兼容基础与复现材料，**不是安全修复验收通过**。代码、测试与原始证据提交`9c14c9b`；本交接及阶段索引另作文档提交，推送origin/lite后交主会话复核。基线4942595，未修改main。
