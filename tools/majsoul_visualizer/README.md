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

- 目录模式只读顶层 PNG，按文件名字典序作为同一组回放。建议用补零序号，每局独立目录。显示时间取文件修改时间。
- 兼容已有归档。若目录同时含 frames.json 与 majsoul-private.zip，优先按清单数组顺序读取 ZIP 内的 PNG 并校验 SHA-256。每项包含 file（组名/帧名.png）、sha256 和 time（ISO 8601）。同组连续排列，切组或回退会从组首重新计算。
- --quiet 只打印地址，不自动打开浏览器。服务仅监听 127.0.0.1 随机端口，单会话共用当前帧，请使用一个标签页。按 Ctrl+C 退出，空闲 15 分钟自动关闭。启动器在临时目录运行并在正常退出后清理日志。
- --check 不启动网页，逐帧检查识别结果及每张牌的首选候选详情能否生成，打印统计和释放结果。此检查不评判牌值准确率。

仅使用可信数据。请将私人截图、归档和标注保存在仓库外。该工具从源码树运行，不随 wheel 分发。
