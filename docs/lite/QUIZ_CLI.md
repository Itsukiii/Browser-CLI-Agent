# Quiz CLI 原型使用说明

当前支持自有Quiz、CSS960×640、窗口原生DPR、Maa nonraw1080×720；CLI会实测核验。为避免设备模拟截图造成窗口周期放大，已取消强制DPR2。修复后本机实测DPR1.5、原图1440×960；历史DPR2/1920×1280证据保留。其他原生DPR尚未扩大真机支持声明。不支持绑定任意Quiz网页或80%缩放窗口。

在仓库根目录，先运行独立Edge（仅回环端口）：

```powershell
$edgeArgs = @(
  '--remote-debugging-address=127.0.0.1'
  '--remote-debugging-port=9341'
  '--user-data-dir=D:\Project\BCA-lite\.edge-capture-lite'
  '--no-first-run'
  'about:blank'
)
& 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' @edgeArgs
```

安装应用后启动正式入口（配置里的模型和manifest路径相对于配置文件）：

```powershell
.venv\Scripts\python.exe -m pip install -e '.[lite,dev]'
.venv\Scripts\bca-lite.exe --config configs\quiz.example.toml --create-quiz
# 等价显式插件选择：
.venv\Scripts\bca-lite.exe --config configs\lite.example.toml --plugin quiz --create-quiz
```

OCR模型需事先显式配置，启动校验来源manifest与SHA256，不自动下载。`--plugin quiz --check`可离线检查配置资源。交付wheel也提供同名`bca-lite`入口；本轮真机验证使用wheel安装后的可执行文件。

CLI创建并持有独立Target，只固定960×640 CSS视口，保留窗口原生DPR和单位显示比例。页面从进程内127.0.0.1临时HTTP服务加载，使用每会话唯一`.localhost`主机避免继承旧data页面zoom；不是公开服务器，退出关闭端口与自建Target。实际zoom、DPR或截图尺寸与启动绑定不符仍拒绝，不以URL或启动参数替代截图验证。开始运行后请勿手动改变页面、缩放、显示器或Target。

- 看到`【题目已更新】题号 #... 题目 ... A=... B=... C=... D=...`后输入A/B/C/D（大小写均可）。应用选择、重新识别选中态、重新识别确认，再确认和视觉结算。输出正确/错误、分数前后、轮次及FrameID。
- 输入`?`获取新截图中的当前分数，输出新FrameID。
- `stop`暂停观察，`resume`恢复；`help`查看命令。
- `quit`、EOF或Ctrl+C退出；预期显示`Close: released=True`与`CDP closed: pending=0 reader=False`。
- 命令执行中再次输入沿用既有Busy拒绝策略，不堆积写命令或查询；待结果后可再次查询。Monitor和命令通过同一个串行拥有者访问Maa。

新题按真实十秒或提交后刷新。同题不会反复打印；`--log-level INFO`仅在诊断/取证时开启，会额外打印每帧和native Job/CDP确认日志。默认WARNING适合正常交互。

若命令跨过换题边界、观察过期、候选不唯一或几何改变，会拒绝当前动作；选项可能已点但确认尚未执行，诊断日志能区分步骤。Input unknown退休会话，禁止重发原动作，应退出；业务结算Unknown不当成答错，也不重复确认。下一次新命令仍需全新的可信观察。

本次为固定场景原型；80%窗口的历史前台问题、大raw时效、长时与更大竞态矩阵保留到后续。正式阶段验收以架构主会话裁决为准。
