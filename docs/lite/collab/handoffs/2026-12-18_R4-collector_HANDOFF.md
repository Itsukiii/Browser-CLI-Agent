# R4.1 控制台采集工具 · 2026-12-18

本地 tools/r4-collector 分支，base_sha 19b073da751b9438f28bf71394294451cfe201e1，实现 head_sha 2bc534f600fb75dc15abb8de1cdab792931fefd8。未提交 PR。

[操作说明](../../../../tools/r4_capture/README.md)。tools/r4_capture/run.py 复用 BrowserCaptureProvider，单目标单请求，r4-capture-v1 输出 PNG 和 events.jsonl。独立于 R1/R2-G，不执行输入或调度决策。start.cmd 为 Windows 入口。

python -B -m pytest -q tools/r4_capture/test_record.py 在允许本机回环的环境中 7 项通过，沙箱内 asyncio 停滞。Ruff 通过。隔离 Edge 动态测试页从 2 Hz 暂停后调至 4 Hz、10% 抖动，标记后恢复共 10 帧，暂停期无落盘。自动模式限 3 帧后停止，13 张图片哈希均已核对。测试数据已清理。

尚未验证真实牌局吞吐、前台干扰和稳定窗口。下一步在授权对局中先采短片段，检查时间轴和隐私。请复核日志字段及操作期限标注方式。共享时只提交脱敏汇总。

图形版 R4 Desk 在工具分支本地追加。Desk.cs 通过 .NET Framework csc 以 winexe 编译并引用 System.Web.Extensions.dll。放入免安装包 runtime 目录，由启动采集.cmd 调用。复用原独立配置，打开国际中文服，run.py --game-only 二次核验域名。隔离测试副本替换为本地测试地址和随机端口，验证了自动选择、按钮控制、最小化和退出时丢弃在途帧。正式站点与跨设备兼容性尚待验证。
