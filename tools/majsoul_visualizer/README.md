# 雀魂牌面诊断工具

离线查看自家手牌和四家牌河的识别结果。页面展示检测框、透视校正、字形掩膜、候选模板、差异热图和缓存来源。工具只读本地文件，不连接游戏或发送操作。

## 从仓库根目录启动

使用 Python 3.12 或更新版本和项目虚拟环境。已有 majsoul 依赖可跳过安装。

~~~powershell
python -m pip install -e ".[majsoul]"
python tools/majsoul_visualizer/run.py
~~~

Windows 也可在已激活环境中运行 tools\majsoul_visualizer\start.cmd。默认打开浏览器并使用 [已有的脱敏 PC 样本](../../tests/majsoul/data/pc)。左右方向键切帧，上下方向键切牌。可按区域或拒识状态筛选，点击牌框和候选行查看中间结果。缓存命中时，候选来自标出的来源帧，裁片来自当前帧。

## 自有数据

~~~powershell
python tools/majsoul_visualizer/run.py "D:\captures\round01" --quiet
python tools/majsoul_visualizer/run.py --check
~~~

- [R4 采集工具](../r4_capture/README.md) 的单次采集目录可直接打开。支持顶层 PNG 和 JPEG（`.png`、`.jpg`、`.jpeg`，大小写不限），可混合回放。工具按文件名字典序连续识别，跳过符号链接和临时文件。建议用补零序号，每局独立目录。
- 目录模式显示文件修改时间。分析 R4 采样间隔时请使用 `events.jsonl` 中的采集记录。JPEG 有损压缩可能改变细节和识别分数，精度对照请保留 PNG 样本。
- 兼容已有归档。若目录同时含 frames.json 与 majsoul-private.zip，优先按清单数组顺序读取 ZIP 内的 PNG 或 JPEG 并校验 SHA-256。每项包含 file（如 `组名/帧名.png`）、sha256 和 time（ISO 8601）。同组连续排列，切组或回退会从组首重新计算。
- --quiet 只打印地址，不自动打开浏览器。服务仅监听 127.0.0.1 随机端口，单会话共用当前帧，请使用一个标签页。按 Ctrl+C 退出，空闲 15 分钟自动关闭。启动器在临时目录运行并在正常退出后清理日志。
- --check 不启动网页，逐帧检查识别结果及每张牌的首选候选详情能否生成，打印统计和释放结果。此检查不评判牌值准确率。

仅使用可信数据。请将私人截图、归档和标注保存在仓库外。该工具从源码树运行，不随 wheel 分发。

## R1 实验

追加 --opencv 仅切换牌面精确复核。默认仍用 Maa。示例为 python tools/majsoul_visualizer/run.py --opencv --check。页面区分初筛、Maa 和 OpenCV，OpenCV 没有原生作业号。

安装项目 majsoul 和 dev 依赖后，可从临时工作目录运行 compare_r1.py。参数为与仓库清单匹配的中文 OCR 模型目录。请在运行前将源码树的 src 和 plugins 加入 PYTHONPATH。输出为逐行 JSON。五轮交替后端顺序，每轮每个后端各创建一个 worker，首个后端作当轮参考。same 比较五域的牌值、状态、方向、横置、四角与分类来源，top2_same 另比候选顺序。Full 用原生 OCR 和按钮检测，不生成标注图。脚本不访问浏览器。

## R2-G 侧河几何实验

在仓库根目录运行以下命令，启用 PC 左右牌河精修及 R1 复核。

~~~powershell
python tools/majsoul_visualizer/run.py --edges --opencv
~~~

只加 --edges 可保留 Maa 复核。两个开关都不加时沿用原识别路径。查看 PC 图片时勾选“侧河梯度”，红色表示横向亮度变化，绿色表示纵向亮度变化。建议选择左家或右家再放大，配合角点图层检查牌缝。此图层只作辅助，无法反映拟合时的梯度正负。

compare_r2g.py 在与 R1 相同的临时工作目录中运行，无需 OCR 模型参数。使用 --rounds 5 交错测试两种后端与两种几何路径。每行 JSON 记录一次 Fast 调用（含 PNG 解码），只按侧河可见顺序评分。corners 为样本 13 每个参考框的四角距离与 IoU。forward 是首轮 OpenCV 后端下额外执行的投影试验，记录目标类别的排名和单牌耗时，未计入 Fast。公开参考为 AI 看图转录，并非人工复核真值。
