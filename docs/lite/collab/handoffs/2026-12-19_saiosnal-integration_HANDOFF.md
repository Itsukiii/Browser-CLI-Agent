# Saiosnal · R1、R2-G 与 R4 联合交接

2026-12-19 · 本批完成离线集成验证，待协作者评审。后续进度见[专属 README](../saiosnal/README.md)。

## 提交关系

- 目标 `lite`，base_sha `19b073da751b9438f28bf71394294451cfe201e1`。开发分支 `dev/saiosnal`，集成实现 head_sha `6e37c6463997cb4aa61b61a8ec1c5ad1d6de1e17`。本批未新建 PR。
- 第一父提交为 R4 的 `26e88524e66a1a3ef6b0fcbe48102ce2b5bb7a69`。第二父提交为 [PR #3](https://github.com/Itsukiii/Browser-CLI-Agent/pull/3) 的 `0d5b3eafc5f839f1b39ab3de1857a3762867d087`，已包含 [PR #2](https://github.com/Itsukiii/Browser-CLI-Agent/pull/2) 的 `8527c321423edd50c59628ce488c50eb22a86679`。保留原提交及评审历史。
- 使用 Git 三方合并。两个来源都修改了 `tools/majsoul_visualizer/server.py` 和同目录 README。合流后保留双后端、侧河梯度和精修，以及 PNG/JPEG 文件读取、格式校验和 MIME。无额外算法调参。

## 接口及证据

- [R1](2026-12-17_R1-opencv_HANDOFF.md) 的 tile-verification-v1 和 [R2-G](2026-12-17_R2-G_HANDOFF.md) 的 side-quad-v1 各自独立开关，默认使用 Maa、关闭侧河精修。
- [R4](2026-12-18_R4-collector_HANDOFF.md) 保留 PNG 的 r4-capture-v1 和 JPEG 的 r4-capture-v2。快速 PNG 仅显式启用，保留原尺寸、CRC、解码、几何、目标和文档校验。无自动出牌、无差分存储、无用户私图或本机发行包。

## 联合验证

从仓库根目录运行以下命令。使用临时工作目录时要保持相同的资源相对路径。

~~~powershell
python -B -m pytest -p no:cacheprovider -q -m "not browser_integration" tests/core/browser tools/r4_capture/test_record.py tests/majsoul
python -B tools/majsoul_visualizer/run.py --edges --opencv --check
~~~

首轮空临时目录缺少相对路径 `plugins/majsoul/res`，造成 17 项失败、22 项初始化错误。复制仓库同版资源后完整重跑，428 项通过、4 项外部浏览器测试未选，未调整代码或测试断言。公开 PC 六帧回放生成 203 张牌的候选详情。

取公开 PC 样本中按文件名排序的前三张，以 PNG、JPG 和 JPEG（质量 95）写入隔离目录。分别以无开关、仅 `--opencv`、仅 `--edges` 和两者同时开启运行 `--check`，每组 3 帧、102 张牌。另以双开关按 0、1、2、0 顺序加载，逐次核对两幅梯度图层、模式、图片字节与 MIME。原生资源均成功释放。上述验证覆盖程序接口，未执行真实游戏或前端交互验收。

## 评审请求

请先核对 R1、R2-G 的边界样本与 R4 可选截图路径，再确认合入顺序。如果此前 PR 已单独合并，请按实际 `lite` 重新核对增量和回放器组合。评审回复请附提交号和复现条件。真实局面正确性、前台流畅度及稳定窗口仍待独立确认。
