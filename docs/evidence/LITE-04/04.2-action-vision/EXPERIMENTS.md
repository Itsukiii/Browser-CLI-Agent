# R1/R2 有界实验登记

基线 `73ca29c`；单主 Agent，Edge/Maa 实测串行；没有执行自动答题 native click。

- 页面协议：独立自制 64×32 identity 与 ready 标记，disabled CSS 隐藏 ready；人类可见已选字母。既有 JS 回合/计分/时钟引擎不变。资产来自可复现绘图代码，不从测试截图裁剪。
- pilot：整页 method=3 两标记，阈值 .9；正常 pre_confirm 4.728 秒，pre_select 2.748 秒，超时拒绝。此路径停止。
- independent：整页查重改用 method=5，首组正常 pre_confirm .383 秒。该探针和 pilot 均存在测试脚本误用 `close()` 的异常，不能证明 native 正常释放；原始 stdout/stderr/process 保留。这不是用户关闭窗口造成的异常。
- validation：最终有限方案：整页 method=5 identity/ready 唯一性 + 两个窄 ROI method=3 身份/激活守卫，阈值均 .9，几何约束固定来自自制页面协议；不再继续调整阈值或新增技术路径。四个新 seed，DPR1/1.5/2 × raw/nonraw，步骤、负分和多位分数。
- 主要负例：disabled、hidden、错位、强重复、opacity .3 弱重复、ready 遮挡60%、全按钮 opacity .03/.20、换题、无选中。判断最终 BusinessState.targets，而非单个 best 分数。所有超时拒绝仅计作安全拒绝，**不能计入有效视觉负例通过率**。
- validation 的原始 `passed` 对负例仅断言没有 targets，未区分超时。最终 summary 必须独立列出过期负例；不改写原始记录。其 no_selection 同时换题，不能独立证明选中态守卫；后续 zoom 组传入新 round，使其独立触发 selection_changed。
- 用户提到曾误关测试窗口。仅在实际 Target/transport 证据支持时归因，不把其他失败归于用户。
- 正常确认可用率要求≥95%、0错误可执行目标、每个动作前来源≤2秒；R0 Monitor ≥1Hz 不是动作计划的性能证明。
- 若最终步骤超时，交付失败矩阵和最小改进建议，不移除动作 OCR 冲突仲裁、不放宽时效、不恢复宽数字 ROI、不启动04.3。
- zoom：真实80/100/125% × raw/nonraw，同一方案48帧。三个 nonraw 重复样本仍发布目标。复查发现旧夹具给克隆改ID，未继承 #confirm CSS 及 onclick，因此不能作为“同样式可操作克隆”的完整证明。
- zoom-guards：仅修正上述重复夹具，保留ID使样式一致，并安装真实确认处理器；参数和识别算法未变。30帧中80% nonraw的强/弱重复仍错误发布目标（0007/0008），实际截图证明两个同样式按钮；其余raw样本因超龄不能给视觉查重记通过。**到此停止算法实验。**
- 已加入 strict xfail 回归记录该已知缺陷；它不是通过的安全回归。正常源码入口未注册实验模块，未执行 native 点击。
- summary.json 的 p95 使用 nearest-rank（ceil(.95*n)），逐帧 elapsed 不包括其后的DOM oracle/PNG/JSON写盘。所有原始逐请求耗时和外部进程采样保留。
