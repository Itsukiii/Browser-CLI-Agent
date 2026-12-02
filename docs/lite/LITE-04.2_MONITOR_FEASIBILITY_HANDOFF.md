# LITE-04.2 R0 QuizMonitor 可行性交接（2026-12-02，待架构复核）

基线lite@15becff。遵守分层观察裁决与主交接§9.2。本轮单主Agent完成，不使用子Agent、不改变模型配置；所有真实Edge/Maa测试串行。未实施R1/R2或04.3写操作，不宣称04.2 Accepted。

## 独立只读接口

src/bca/lite/quiz_monitor.py提供QuizMonitor.plan_monitor/observe_monitor，返回独立的QuizMonitorSnapshot（question和四项options）与QuizMonitorResult。结果仅有状态、只读snapshot、诊断Frame ID、valid_until、诊断原因和plan_id，不含VisualTarget、ObservationRef、坐标、可执行interaction_revision、分数或历史题号。它不实现可写BusinessPlugin协议、不注册CLI，也不改变fixture。

每帧50次原生TemplateMatch：五个窄ROI分别用0～9自制模板，method5、阈值0.9、唯一命中、首二竞争差≥0.15、框在字段ROI内、四选项互异且恰好一项等于题目。plan keys带独立命名空间，结果必须恰好匹配全部50键与算法；错误计划、缺项、重复、native错误、歧义、过期或不再current均拒绝。不根据最高分猜数字，不使用DOM或旧值。Observe再次检查精确来源observed_at+2秒，延迟调用也不能恢复旧读数。

结果的frame_id只是追踪字符串，不能拿它调用授权；不会保留原始batch/capture/坐标。后续Action观察必须由另外的新截图及严格计划产生。当前Facade/Controller/Resource/Tasker、一次授权和native+CDP输入确认完全未改，也未建立新Runtime。

裁决允许的唯一混合对照为QuizHybridMonitor：同一张图的50模板加5个only_rec（threshold0，ASCII单数字与模板结果精确一致），明确hybrid计划标签、55键校验。它不改变模板分差，也不读score/time/按钮，输出同样没有targets。没有继续新增第三种技术策略。

## 冻结与独立准确性证据

根目录docs/evidence/LITE-04/04.2-monitor-feasibility/。

模板候选冻结记录frozen-plan.json：新seed102193/287131/964373，第二seed使用bold，另两个normal。DPR1/1.5/2×raw/nonraw×3seed×题目0～9，共180组完整五数字。原生Resource没有加载OCR（各组ocr_loaded=false）；每次独立新截图，所有结果原始all/filtered/best、完整请求、PNG、Frame ID、最终只读状态均保留。

第一次blind/在重复data URL导航中保留了上一项DOM像素修改，删除img后下一次等待超时，完整释放；其35条不作为最终准确性矩阵。仅修改夹具为先导航about:blank再载入新文档，未更改识别参数，blind-repeat/重新采满。

blind-repeat：180/180正例正确、0错误数字MATCHED、0过期。另48条视觉干扰样本：blur7、hidden、遮挡60%、系统字体1/7/6/8等42条无snapshot；6条opacity=.03仍输出正确的五数字。全部均无target输出。

hybrid-frozen-plan.json冻结唯一混合候选及新seed173527/462607/809191，重新采集180正例和72干扰样本（增加A-D逐字段opacity=.03）；仍为180/180正例、0错误数字MATCHED、0过期。低对比读数仍正确接受，没有提供我预设的极低对比拒绝效果，故不再扩展混合策略。

**重要的测试契约边界：** 我在最初夹具中额外预设了“opacity=.03必须拒绝”。模板与混合候选都未满足这个更强的断言，两个报告退出1，原始失败不删除、不改成通过。但低对比下实际值全部与oracle一致，不应称数字误识别，也不能把过去confirm写目标的漏拒绝直接套用为本只读Monitor已经造成输入风险。新裁决R0的硬读数要求是零错误MATCHED、≥95%正确识别且无targets；低对比仍可正确读出的输入究竟必须拒绝还是允许读数，需主会话依据分层产品契约复核。我未在看到结果后改变原有断言或据此启动R1。

因此本报告分别给出实际数字正确性、额外缺陷拒绝断言和持续频率，不将它们混为一个“全通过”。频率测试固定原模板候选、正常受控页面，只完成R0矩阵，不再调参。原始模板源码随后仅追加混合类/拓宽结果plan标签，没有改变原50请求判定；两个冻结文件分别保留对应阶段源码哈希，不伪称最终扩展文件仍等于第一阶段整文件哈希。

真实桌面缩放template-zoom-blind：80/100/125%×raw/nonraw，每组覆盖0～9，60/60正确、0过期；OS前台窗口标题守卫及实测DPR比例验证保持，不以CSS缩放冒充桌面缩放。

## 连续性能口径

perf-*每次独立进程、真实十秒自动换题、连续≥60秒；DPR2 raw/nonraw各两个独立进程。zoom-perf覆盖原生窗口80/100/125%×raw/nonraw每组≥60秒。测试只有Monitor50模板、不加载OCR，不含Coordinator/CLI/Action开销；不能称完整答题吞吐。

热循环无DOM oracle、PNG或完整JSON写盘，只保留有界4096条紧凑记录；每次Facade.recognize产生真实新截图。有效要求最终Monitor MATCHED/current/≤2秒，分母为完整入口循环连续时长。结束后另采诊断帧保存原图、Maa图与前后oracle；不把该额外帧计入Hz，不宣称热循环每帧都由DOM证明。50 Job总耗时、入口间隔p50/p95、FrameID与丢记录数可重算，process.json保留实际工作PID CPU/RSS/PrivateBytes和关闭报告。温度不可取，OS频率和CPU累计不等于每核瞬时频率或唯一根因。

最终性能矩阵、回归与提交号完成后补录。旧的67请求/confirm缺陷及历史OpenCV异常记录均保留，Monitor的新Hz不抵消未解决的Action安全与延迟问题。


## 实测矩阵与检查器失败记录

|配置|有效Hz（每轮≥60秒）|
|---|---:|
|DPR1 raw / nonraw|2.383 /2.198|
|DPR1.5 raw / nonraw|1.806 /2.055|
|DPR2 raw，两独立进程|1.383 /2.670|
|DPR2 nonraw，两独立进程|1.778 /3.682|
|桌面80% raw / nonraw|2.166 /3.322|
|桌面100% raw / nonraw|2.474 /3.639|
|桌面125% raw|2.476|

DPR2第一轮有效83/83，但诊断截图跨换题，结果与after oracle完全一致。检查器把tuple options与list比较而误报diagnostic_correct=false，原report/退出1保持；修正只在汇总中规范化序列并保留pre oracle不一致字段，新增回归测试防止再次误报。不是事后修改识别结果。其他热循环未用oracle参与判断，准确性仍由独立矩阵支撑。

zoom-perf最后125%/nonraw被前台窗口守卫拦截，未发送快捷键，报告关闭成功。单配置补测首次因工具错误要求BCA_MONITOR_DPR而在进入测试前失败；修正为zoom独立参数，不放宽窗口身份守卫。失败目录均保留，后续补测结果单列。

可复现：设置BCA_CDP_ENDPOINT=http://127.0.0.1:9341，python -m tests.lite.stability_probe <new-monitor-dir> -- python -m tests.lite.quiz_monitor_probe <new-result-dir> blind/zoom-blind/perf/zoom-perf。perf设置BCA_MONITOR_DPR和BCA_MONITOR_RAW=1/0；混合仅设置BCA_MONITOR_HYBRID=1及BCA_OCR_MODEL=.maa-models/ppocr-v3-en。所有输出目录必须新建，完整实际命令见process.json；汇总由quiz_monitor_summary重算。summary.json含混淆矩阵、Frame去重、误读、过期、CPU/RSS/PrivateBytes链接和关闭，原始JSONL每次诊断后落盘。

最终建议：正常受控读数准确性与已完成配置速度显示轻量模板监控可行，但预设低对比必须拒绝断言未通过，不能自称全部验收通过或擅自更改输入契约。因此本轮止于R0，将“只读正确读数是否允许低对比接受”的明确边界交主会话裁决，不实施R1/R2/04.3。既有Action的confirm拒绝缺陷和超龄问题未由本轮解决。


## 最终补测、回归与限制

zoom125-final：125%/nonraw有效213/213，3.546919Hz，≥60秒，诊断oracle正确、native released=true、CDP pending=0/reader=false。至此六个DPR/raw、六个真实缩放/raw配置全部有≥60秒证据，DPR2两种raw各两个独立进程。14轮持续测量均超过1Hz（最低1.383Hz），未修改两秒时效。原DPR2检查器失败与缩放窗口守卫失败继续保留，不将全部进程退出码伪报为0。

验证：全量离线967 passed /74 deselected；22项Monitor/混合/检查器语义回归通过；既有页面/fixture CLI 10 passed /1 skipped（显式65秒旧fixture性能长测）；mypy110源码、Ruff、构建通过。干净wheel在异cwd以-I导入site-packages Monitor、50请求、2524模板、模型哈希及临时资源删除通过，wheel-probe.txt；wheel检查本身未调用native，原生关闭证据来自本轮真实Edge各组和离线测试，不能混称wheel完成原生链路。

恢复时最终离线回归尚在后段，Edge回归启动与其尾段短暂重叠；这是验证调度限制，应与全部R0准确性/性能运行的串行安排区分。所有性能实测均未与这些回归并发；不把回归耗时作为性能数据。未重新运行旧OpenCV稳定性调查，不宣称历史异常解决。

本轮新增quiz_monitor.py及3个测试/汇总文件，旧QuizPlugin/Facade/Controller/Bridge/CLI无改动。模板与混合方案均只读且未投产注册；报告保留额外负例断言失败，待主会话明确契约后决定R1。本轮没有自动选择/确认或其它04.3功能。

代码与原始证据提交`5509371`；交接另笔提交，基线15becff，仅lite，推送origin/lite供主会话复核。
