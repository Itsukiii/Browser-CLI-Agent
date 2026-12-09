# 雀魂客户端资源定向提取技术记录

> 从浏览器 HAR 到 Unity AssetBundle，再到中文 UI 图集及独立透明 PNG
>
> 归档日期：2026-12-09  
> 案例环境：雀魂网页客户端 `chs_t-WebGL-release-4.0.51(51)`；Microsoft Edge DevTools；Python 3  
> 目标：提取简体中文、繁体中文的麻将对局操作按钮（吃、碰、杠、荣和、立直、自摸等）。

本文整理自本次实际资源提取过程，保留原讲解中的技术路线、关键数据、结构体示意、代码片段和排查方法。原对话中的交互示意图改为 Markdown 表格、Mermaid 流程图和静态示例。归档时复核了仍可访问的资源清单、索引包文件头、解压后的索引数据以及定向提取脚本；文件大小统一优先使用字节数。代码中的简化解析片段用于讲解原理，并非一套经过完整测试的通用 Unity 解包工具。

## 目录

- [1. 整体技术路线](#1-整体技术路线)
- [2. 从浏览器获取游戏资源](#2-从浏览器获取游戏资源)
- [3. 寻找游戏的资源索引](#3-寻找游戏的资源索引)
- [4. 解析 UnityFS 资源包](#4-解析-unityfs-资源包)
- [5. 逆向解析雀魂自定义资源索引](#5-逆向解析雀魂自定义资源索引)
- [6. 解析 Unity SerializedFile](#6-解析-unity-serializedfile)
- [7. 将 Texture2D 转换为 PNG](#7-将-texture2d-转换为-png)
- [8. 根据 Sprite 精确裁剪独立按钮](#8-根据-sprite-精确裁剪独立按钮)
- [9. 工具及复现操作](#9-工具及复现操作)
- [10. 技术思想总结](#10-技术思想总结)
- [附录 A：提取脚本](#附录-a提取脚本)
- [附录 B：最终成果与限制](#附录-b最终成果与限制)

---

## 1. 整体技术路线

本次实际解决了三个不同层次的问题：

1. **资源定位**：确定所需图片究竟存放在哪个资源包中。
2. **容器解析**：从资源包中提取 Unity 内部的序列化对象。
3. **数据还原**：将 GPU 纹理数据转换为普通 PNG，并按原始坐标裁剪 Sprite。

```mermaid
flowchart TD
    A[雀魂 Unity WebGL 客户端] -->|DevTools Network| B[HAR 文件]
    B -->|JSON 解析、Base64 解码| C[bundle_info_so.majset]
    C -->|UnityFS 解压、解析资源映射| D[Asset 路径 → Bundle ID → 文件名]
    D -->|匹配 HAR 请求| E[chs / chs_t / common / prefabs.majset]
    E -->|UnityFS 解析、LZ4 解压| F[CAB / SerializedFile]
    F -->|TypeTree、Object Table| G[Texture2D]
    F -->|TypeTree、Object Table| H[Sprite]
    G -->|DXT5 解码| I[完整透明 PNG 图集]
    H -->|纹理引用、Rect 坐标| J[精确裁剪]
    I --> J
    J --> K[独立透明 PNG 按钮]
```

整个过程没有修改游戏客户端，没有进行代码注入，没有反编译 GameAssembly.dll 或 WebAssembly，也没有破解加密算法。针对本次成功解析的文件，使用标准容器解压、序列化数据解析及纹理解码即可恢复资源。

需要区分：文件名混淆、二进制序列化、压缩和加密是不同的概念。某些文件不能被通用解包工具直接打开，并不必然意味着其内容经过加密。

## 2. 从浏览器获取游戏资源

### 2.1 为什么从网页客户端入手

Steam 版安装目录内存在大量混淆命名的 `.majset` 文件，难以直接判断用途。网页端则可以通过浏览器观察客户端加载资源的全过程。

客户端自身需要掌握资源服务器地址、逻辑资源到物理资源包的映射、缓存状态及实际下载流程。因此，观察客户端如何定位资源，通常比盲目扫描数千个文件更有效。

本次捕获的客户端版本为：

```text
chs_t-WebGL-release-4.0.51(51)
```

浏览器控制台中出现了 UnityCache 成功将 `.data.gz` 写入 IndexedDB 的日志，Network 中的部分 `.majset` 请求则由 Service Worker 处理。

这说明普通 HTTP 缓存、Service Worker 缓存、IndexedDB 等可能同时存在。开发者工具的 Disable cache 不保证绕过 Service Worker；请求显示 `0 B` 也不意味着实际资源为空。

### 2.2 抓包步骤

1. 打开雀魂网页客户端：`https://game.maj-soul.com/1/`。
2. 按 F12 打开开发者工具，进入 Network。
3. 勾选 Preserve log（保留日志）和 Disable cache（禁用缓存）。
4. 刷新页面，并进入教学、人机或普通对局，触发对局相关资源加载。本次实际完成了一局游戏。
5. 不要仅筛选 Img；Unity 资源通常出现在 Fetch/XHR 或 Other。
6. 导出 HAR（优先选择已清理 / sanitized 版本），保留原始文件。
7. 确认导出完成后即可关闭网页；必要时保留浏览器持久化缓存。

如果后续必须重新捕获资源，可以考虑在 Application → Service Workers 中启用 Bypass for network，但这可能造成重复下载，且不能保证绕过所有应用层缓存。

### 2.3 HAR 文件的格式

HAR（HTTP Archive）是一种 JSON 格式的 HTTP 事务记录，不是网络层原始数据包。它包含浏览器观察到的请求、响应和部分响应内容。

示例：

```json
{
    "log": {
        "entries": [
            {
                "request": {
                    "method": "GET",
                    "url": "https://example.com/test.majset"
                },
                "response": {
                    "status": 200,
                    "content": {
                        "size": 102400,
                        "mimeType": "application/octet-stream",
                        "encoding": "base64",
                        "text": "VW5pdHlGUwAAAAAI..."
                    }
                }
            }
        ]
    }
}
```

关键字段：

| 字段 | 作用 |
|---|---|
| `request.url` | 原始请求地址 |
| `request.method` | HTTP 方法 |
| `response.status` | HTTP 状态码 |
| `response.content.size` | HAR 记录的响应内容大小，不一定等于实际保存的字节数 |
| `response.content.mimeType` | 响应类型 |
| `response.content.encoding` | 内容编码方式 |
| `response.content.text` | 可选的响应内容 |

JSON 无法直接表示任意二进制字节，所以 HAR 通常使用 Base64 保存二进制响应。

```text
Base64:  VW5pdHlGUwA=
ASCII:   U  n  i  t  y  F  S  \0
HEX:     55 6E 69 74 79 46 53 00
```

还原代码：

```python
import base64
from pathlib import Path

content = entry["response"]["content"]
if content.get("encoding") == "base64":
    data = base64.b64decode(content["text"])
else:
    data = content["text"].encode("utf-8")

Path("test.majset").write_bytes(data)
```

这一步不是解压也不是解密，只是把响应内容恢复为字节数据。HAR 并不保证包含每个请求的响应体；非 Base64 文本转 UTF-8 也不一定能逐字节恢复所有原始编码的响应。

### 2.4 将 HAR 精简成资源索引

原始 HAR 达到上百 MB，不适合直接全文阅读和分享。先提取资源元数据，剥离响应内容、Cookie、请求头、响应头、查询参数及 POST 数据。

详见附录 A.1 的 `har_filter.py`。输出为 `resource_index.json`，同时保留原始 HAR 中的 entry index，用于之后定向还原文件。

注意：即使是 sanitized HAR 或精简后的 URL 清单，也可能在路径等字段中包含私人信息。分享前应检查，不建议把原始 HAR 提交到公开 Git 仓库。

## 3. 寻找游戏的资源索引

### 3.1 资源清单统计

根据本次 `resource_index.json` 的实际内容：

| 项目 | 数量 |
|---|---:|
| GET 请求记录 | 741 |
| `.majset` 请求记录 | 576 |
| 去重后的 `.majset` URL | 458 |
| 带响应内容的 `.majset` 请求记录 | 89 |
| 直接请求的 PNG | 0 |

这里的 89 指请求记录数量，不是去重后的包数量。请求记录可能因 Service Worker 等机制而重复出现。

直接请求的图片主要是网页背景 `background.jpg` 和网站图标 `favicon.ico`；目标按钮并未以独立 PNG 的形式出现在网络清单中。

典型的资源包名称：

```text
$0qqs86vvx-2$d224jd_88@ciuaac6_ebc5ef8f4d8004ac36c6.majset
```

逐包下载、解压、检查贴图，既耗时又无法保证覆盖目标。更好的办法是寻找客户端自己的资源映射表。

### 3.2 四个关键文件

| 文件 | HAR 索引（含响应体的记录） | 作用 |
|---|---:|---|
| `clientBundleSettings/chs_t-release.json` | 34 | 客户端资源仓库配置 |
| `warehouseSettings/chs_t-release.json` | 36 | 资源服务器及 bundle 路径配置 |
| `bundle_hash.txt` | 38 | 疑似资源索引版本标识，具体用途未验证 |
| `bundle_info_so.majset` | 40 | 实际包含资源路径、Bundle ID 与文件名映射 |

索引包的完整 URL：

```text
https://game.maj-soul.com/assetbundles/DXT/bundle_info_so.majset
```

对应网络响应在索引 39 处记录了大小 639,554 字节，而索引 40 处包含 Base64 响应内容，即使其 size 字段显示为 0，仍可还原完整二进制文件。

`bundle_hash.txt` 本次内容：

```text
db7d7b835fdaffb53a1f456f41364312e81209b2
```

`SO` 通常是 Unity ScriptableObject 的缩写。后续解析发现名为 `BundleInfoSO` 的对象，说明这里使用了 Unity 可序列化资源对象存储自定义资源索引。

提取这四个文件的脚本见附录 A.2。无需重新打开游戏，也无需把完整 HAR 传到其他设备。

## 4. 解析 UnityFS 资源包

### 4.1 检查 Magic Number

先检查陌生二进制文件的文件头：

```python
from pathlib import Path

data = Path("bundle_info_so.majset").read_bytes()
print(data[:44].hex(" "))
```

本次原始文件头（归档时重新核对）：

```text
0000  55 6E 69 74 79 46 53 00 00 00 00 08 35 2E 78 2E
0010  78 00 30 2E 30 2E 30 00 00 00 00 00 00 09 C2 42
0020  00 00 00 CE 00 00 01 69 00 00 02 43
```

前八个字节是 `UnityFS\0`。因此，虽然文件扩展名是 `.majset`，本次遇到的外层文件格式实际上是 UnityFS。

### 4.2 UnityFS Header 与容器结构

概念布局（本次 Flags 下）：

```text
+----------------------------+
| UnityFS Header             |
| Signature / Version        |
| Bundle size / Info sizes   |
| Flags                      |
+----------------------------+
| Alignment padding          |
+----------------------------+
| Compressed Blocks Info     |
| Block table                |
| Directory table            |
+----------------------------+
| Alignment padding          |
+----------------------------+
| Compressed Data Block 0    |
| Compressed Data Block 1    |
| ...                        |
| Compressed Data Block N    |
+----------------------------+
```

C 风格逻辑结构（不能直接 `fread` 为固定 C 结构体）：

```c
struct UnityFSHeader {
    char     signature[8];
    uint32_t version;

    /* unity_version: 变长 NUL 结尾字符串 */
    /* unity_revision: 变长 NUL 结尾字符串 */

    uint64_t bundle_size;
    uint32_t compressed_info_size;
    uint32_t uncompressed_info_size;
    uint32_t flags;
};
```

先读取 NUL 结尾字符串，再按大端序解析固定字段：

```python
import struct

# f 已位于两个版本字符串之后
size, compressed_size, uncompressed_size, flags = \
    struct.unpack(">QIII", f.read(20))
```

其中 `>` 表示大端序（Big Endian），`Q` 是 64 位无符号整数，`I` 是 32 位无符号整数。

| 字段 | 实际数值 |
|---|---|
| Signature | `UnityFS` |
| Format Version | 8 |
| Unity version 字符串 | `5.x.x` |
| Unity revision 字符串 | `0.0.0` |
| Bundle size | 639,554 B |
| Compressed Blocks Info Size | 206 B |
| Uncompressed Blocks Info Size | 361 B |
| Flags | `0x243` |

Format Version 8 是容器格式版本，不是 Unity 引擎版本。

### 4.3 Flags 的意义

```text
0x243 = 0b0010_0100_0011
```

| 位掩码 | 本次结果 | 意义 |
|---|---|---|
| `flags & 0x3F` | 3 | Blocks Info 使用 LZ4HC |
| `flags & 0x40` | 非零 | Blocks Info 与目录信息合并 |
| `flags & 0x80` | 0 | 本次 Blocks Info 不位于文件尾部 |
| `flags & 0x200` | 非零 | 数据区起始位置需要对齐 |

LZ4HC 是 LZ4 的高压缩率编码模式，仍然可以用 LZ4 解码器进行解压。

```python
import lz4.block

block_info = lz4.block.decompress(
    compressed_data,
    uncompressed_size=361
)
```

### 4.4 实际遇到的对齐问题

本次文件头解析完毕时，读取指针位于偏移 44，但 UnityFS v8 的 Blocks Info 起始位置需要 16 字节对齐，因此真正的起点为 48。

```python
offset = (offset + 15) & ~15
```

Blocks Info 读取后，还需要根据 Flags 再执行一次对齐。

| 字节区间（左闭右开） | 含义 |
|---|---|
| `[0, 44)` | Header |
| `[44, 48)` | Padding |
| `[48, 254)` | Compressed Blocks Info，206 B |
| `[254, 256)` | Padding |
| `[256, ...)` | 实际数据块起点 |

最初从 254 开始解压时出现类似错误：

```text
Decompression failed:
corrupt input or insufficient space in destination buffer.
```

调整到 256 后，数据块可以正常解压。两个字节的偏差足以导致整个 LZ4 块解析失败，这也是为什么不能仅凭解压错误判断资源是否加密。

### 4.5 解压块表、目录表和数据块

解压 Blocks Info 后，可以得到各数据块的压缩大小、原始大小和压缩方式，以及内部文件目录表。

块记录概念结构：

```c
struct BlockInfo {
    uint32_t uncompressed_size;
    uint32_t compressed_size;
    uint16_t flags;
};
```

目录记录保存内部文件的偏移、长度、标志和文件名。目录中的偏移量是相对于拼接后的解压数据，而不是原始压缩文件。

逐块解压示意：

```python
result = bytearray()

for block in blocks:
    chunk = f.read(block.compressed_size)
    assert len(chunk) == block.compressed_size

    mode = block.flags & 0x3F
    if mode in (2, 3):  # LZ4 / LZ4HC
        chunk = lz4.block.decompress(
            chunk,
            uncompressed_size=block.uncompressed_size
        )
    elif mode == 0:  # 不压缩
        pass
    else:
        raise NotImplementedError(f"Compression mode {mode}")

    assert len(chunk) == block.uncompressed_size
    result.extend(chunk)
```

本次索引包解压结果：

| 项目 | 数值 |
|---|---:|
| 压缩包大小 | 639,554 B（624.6 KiB） |
| 解压数据大小 | 3,656,372 B（约 3.49 MiB） |
| 数据块数量 | 28 |
| 解压前后体积比 | 约 5.72 倍 |

解压后的数据保存为 `bundle_index_raw.bin`。其他 UnityFS 版本可能将 Blocks Info 放在尾部、采用 LZMA 或不同的对齐规则，上述片段并非完整的通用解析器。

## 5. 逆向解析雀魂自定义资源索引

这一阶段不再是通用 Unity 容器格式，而是雀魂自己的业务数据结构。目标是还原两张表：

```text
Asset path -> Bundle ID
Bundle ID  -> Bundle filename
```

### 5.1 搜索可打印字符串

不必第一时间完整反序列化整个 ScriptableObject，可以先检查解压数据中是否有目标路径字符串。

Linux 命令：

```bash
strings -a -t d bundle_index_raw.bin

strings -a -t d bundle_index_raw.bin | \
    grep -Ei 'atlas|button|/mj/|/chs|sprite'
```

也可以通过 Python `bytes.find()` 或正则表达式搜索。

本次找到以下原始资源路径：

```text
MyAssets/ui/mj/main/prefab_output/UI_ChiPengHu.prefab
MyAssets/ui/mj/main/prefab_output/UI_LiqiZimo.prefab

MyAssets/ui/mj/main/pic/chs/atlas_mj_main_chs_config.json
MyAssets/ui/mj/main/pic/chs/atlas_mj_main_chs_0.png
MyAssets/ui/mj/main/pic/chs_t/atlas_mj_main_chs_t_config.json
MyAssets/ui/mj/main/pic/chs_t/atlas_mj_main_chs_t_0.png
MyAssets/ui/mj/main/pic/common/atlas_mj_main_common_config.json
MyAssets/ui/mj/main/pic/common/atlas_mj_main_common_0.png
MyAssets/ui/mj/main/pic/common/atlas_mj_main_common_1.png
MyAssets/ui/mj/main/pic/common/atlas_mj_main_common_2.png
```

`UI_ChiPengHu` 和 `UI_LiqiZimo` 的名称也为目标图集提供了交叉验证线索。

### 5.2 分析字符串前后的二进制布局

以简体中文图集为例，实际路径字符串位于解压数据偏移 3,176,180 处。观察其前后字段：

```text
33 00 00 00
MyAssets/ui/mj/main/pic/chs/atlas_mj_main_chs_0.png
00
53 1C 00 00
```

| 字段 | 含义 |
|---|---|
| `33 00 00 00` | 小端序字符串长度，0x33 = 51 |
| 路径字符串 | 51 字节 |
| `00` | 1 字节的 4 字节对齐填充 |
| `53 1C 00 00` | 小端序 Bundle ID，0x1C53 = 7251 |

概念结构：

```c
uint32_t path_length;
char     path[path_length];
/* Padding to 4-byte boundary */
uint32_t bundle_id;
```

这部分是小端序，与 UnityFS 文件头的大端序不同。

同一图集目录下的 JSON 与 PNG 指向同一个 Bundle ID，不同语言的目录则对应不同的 ID；这为字段含义提供了验证。

### 5.3 找到 Bundle 文件名表

搜索 `.majset` 文件名并观察排列规律，在解压数据偏移 6004 处发现：

```text
EA 1C 00 00
```

```python
import struct

count = struct.unpack_from("<I", data, 6004)[0]
print(count)  # 7402
```

紧接着，偏移 6008 起为长度前缀字符串数组，每条记录包含：

```c
uint32_t filename_length;
char     filename[filename_length];
/* Padding to 4-byte boundary */
uint32_t extra;
```

`extra` 字段的具体业务意义没有进一步确定；本次解析只需要正确跳过它。

```python
bundle_names = []
offset = 6008

for i in range(7402):
    length = struct.unpack_from("<I", data, offset)[0]
    name = data[offset + 4:offset + 4 + length]
    bundle_names.append(name.decode("utf-8"))

    offset = (offset + 4 + length + 3) & ~3
    offset += 4
```

最初使用正则搜索文件名只得到 7,332 条，造成数组下标偏移、映射错误。改用长度前缀严格遍历后，才得到完整的 7,402 条记录。

**经验：字符串搜索适合寻找线索，但不能替代结构化解析。**

上述偏移只适用于本次索引数据；后续版本应根据对象结构重新定位，不可假设固定偏移永远有效。

### 5.4 关联资源路径、Bundle 名称及 HAR 请求

最终映射关系（原始文件名与 HAR 清单复核一致）：

| 目标 | Bundle ID | HEX | HAR index | 大小（字节） |
|---|---:|---|---:|---:|
| 对局 UI Prefab | 7246 | `0x1C4E` | 520 | 438,453 |
| 简体中文图集 | 7251 | `0x1C53` | 537 | 616,660 |
| 繁体中文图集 | 7252 | `0x1C54` | 539 | 636,638 |
| 公共图集 | 7253 | `0x1C55` | 540 | 1,833,902 |

完整文件名：

```text
prefabs:
$0qqs86vvx-2$d224jmac_a_pwwtzzeeg@_95f866d3a3993641254e.majset

chs:
$0qqs86vvx-2$d224jd_88@ciuaac6_ebc5ef8f4d8004ac36c6.majset

chs_t:
$0qqs86vvx-2$d224jd_88@ciubxcce8_2d7c33125a38485648ea.majset

common:
$0qqs86vvx-2$d224jd_88@cpopssddf9_9046db75de5644170a12.majset
```

完整请求 URL 由 `https://game.maj-soul.com/assetbundles/DXT/` 与对应文件名组成。本次四个包的响应体均已存在于原始 HAR 内。

映射过程相当于数据库的两次 JOIN：

```sql
SELECT har.response_content
FROM assets
JOIN bundles ON assets.bundle_id = bundles.id
JOIN har ON bundles.filename = har.filename
WHERE assets.path LIKE '%ui/mj/main/pic/chs/%';
```

实际处理使用 Python，并没有建立 SQL 数据库。

通过映射，我们从 458 个不同 URL 的 `.majset` 资源包中精确找到了目标包。附录 A.3 收录了实际使用的定向提取脚本。它还根据 URL 文件名检查重复请求，优先选取带 Base64 响应体的记录，因此不完全依赖固定 HAR index。

## 6. 解析 Unity SerializedFile

将四个目标 `.majset` 文件按照第 4 节的方法解压后，得到内部的 `CAB-xxxx` 等文件。这里的 CAB 指 Unity 的序列化资源文件，不是 Windows Cabinet 压缩包。

| 资源包 | 压缩大小 | 解压大小（约） | 数据块数 |
|---|---:|---:|---:|
| `chs.majset` | 602 KiB | 3.03 MiB | 25 |
| `chs_t.majset` | 622 KiB | 3.02 MiB | 25 |
| `common.majset` | 1.75 MiB | 11.90 MiB | 96 |
| `prefabs.majset` | 428 KiB | 1.41 MiB | 12 |

### 6.1 SerializedFile 的用途

Unity 使用 SerializedFile 存储各种类型的序列化对象，而非简单地将所有 PNG、JSON 等原始文件直接拼接在一起。本次遇到的序列化格式版本为 22。

| Class ID | 类型 | 用途 |
|---:|---|---|
| 28 | Texture2D | 纹理 |
| 49 | TextAsset | 文本资源 |
| 83 | AudioClip | 音频 |
| 114 | MonoBehaviour | 脚本关联的序列化对象 |
| 142 | AssetBundle | 资源包内部管理信息 |
| 213 | Sprite | 二维精灵 |

简体中文包共 82 个序列化对象，繁体中文包 80 个，公共图集包 267 个。

结构示意：

```text
SerializedFile
├── Header
│   ├── Format version
│   ├── Metadata size
│   └── Data offset
├── Metadata
│   ├── Type Table
│   │   ├── Class ID
│   │   └── TypeTree
│   └── Object Table
│       ├── Path ID
│       ├── Byte offset
│       ├── Byte size
│       └── Type index
└── Data region
    ├── Object 0: Sprite
    ├── Object 1: TextAsset
    ├── ...
    └── Object N: Texture2D
```

### 6.2 TypeTree

TypeTree 描述序列化对象的字段类型、排列方式、嵌套层级以及部分对齐规则。它类似嵌入式开发中解析二进制协议时所需要的结构体定义，但还必须处理变长数组和字符串。

Texture2D 的逻辑结构可以简化为：

```cpp
class Texture2D {
    string m_Name;
    int m_Width;
    int m_Height;
    int m_TextureFormat;
    int m_MipCount;
    // 其他成员
    byte[] image_data;
};
```

本次资源包保留了 TypeTree，因此可以检查实际字段：

```text
Texture2D
    m_Name
    m_Width
    m_Height
    m_CompleteImageSize
    m_TextureFormat
    m_MipCount
    ...
    image data
    m_StreamData
```

需要注意，贴图数据可能直接内嵌于对象，也可能通过 `m_StreamData` 引用外部资源文件（例如 `.resS`）。解析时应根据具体字段确定存储位置，而不是假设所有纹理均内嵌。

### 6.3 Object Table

对象表负责定位每个序列化对象。针对本次 v22 格式，其对象记录逻辑结构为：

```c
struct ObjectInfo {
    int64_t  path_id;
    uint64_t byte_offset;
    uint32_t byte_size;
    int32_t  type_index;
};
```

读取对象数据：

```python
start = data_offset + byte_offset
end = start + byte_size
object_data = file_data[start:end]
```

根据 `type_index` 查找 Type Table 中的对应 Class ID，即可定向筛选 Class ID 28（Texture2D）和 213（Sprite）的对象。

`path_id` 是序列化文件中的对象标识。Unity 的 PPtr 通常还包含 `fileID`，用于区分当前文件与外部文件引用。因此，只有在同一文件内部或正确解析外部引用关系之后，才能根据 Path ID 找到目标对象。

## 7. 将 Texture2D 转换为 PNG

### 7.1 GPU 纹理与 PNG 的区别

游戏构建过程中，原始 PNG 往往被转换为适合目标 GPU 使用的纹理格式。PNG 主要解决图片的存储与传输，而 GPU 压缩纹理可以在硬件支持时直接保持压缩形式并降低显存占用和带宽开销。

| 格式 | 说明 |
|---|---|
| RGBA32 | 每像素 32 bit，未压缩 |
| DXT1 / BC1 | 常用于不透明或有限透明度纹理 |
| DXT5 / BC3 | 支持更丰富的 Alpha 透明度 |
| ETC2 | 常用于移动设备 |
| ASTC | 支持不同压缩块尺寸的纹理格式 |

本次请求 URL 中的 `/assetbundles/DXT/` 已经提供了一个纹理格式线索。

简体中文图集 Texture2D 的实际解析结果：

| 字段 | 值 |
|---|---|
| m_Name | `atlas_mj_main_chs_0` |
| m_Width | 2036 |
| m_Height | 1520 |
| m_TextureFormat | 12（DXT5） |
| m_MipCount | 1 |
| Image Data Size | 3,094,720 B |

### 7.2 DXT5 / BC3 的原理

DXT5 按 4×4 像素块进行有损压缩，每块共 16 字节：

```text
4 × 4 RGBA pixels (64 bytes)
              │
              ▼
+-----------------------------+
| Alpha Block       8 bytes   |
| alpha endpoints + indices  |
+-----------------------------+
| Color Block       8 bytes   |
| RGB565 endpoints + indices |
+-----------------------------+
      DXT5 block (16 bytes)
```

Alpha 块和颜色块分别保存端点及像素索引，解码器按照插值规则恢复每个像素的颜色和透明度。相对于 RGBA32，压缩比在宽高均为 4 的整数倍时固定为 4:1。

单级纹理数据大小：

$$
S_{BC3} = \left\lceil \frac{W}{4}\right\rceil
          \times \left\lceil \frac{H}{4}\right\rceil \times 16
$$

原始 RGBA32 数据大小：

$$
S_{RGBA32} = W \times H \times 4
$$

代入简体中文图集实际宽高：

```text
W = 2036
H = 1520

DXT5  = 509 × 380 × 16 = 3,094,720 bytes ≈ 2.95 MiB
RGBA  = 2036 × 1520 × 4 = 12,378,880 bytes ≈ 11.81 MiB
```

DXT5 的理论大小与对象记录的 Image Data Size 完全一致，为纹理格式、尺寸及数据定位提供了交叉验证。

注意：多级 Mipmap 需要分别计算每级尺寸，再累计其占用。上述计算不包含其他元数据。

### 7.3 利用 DDS 封装解码 DXT5

不必自行实现整个 BC3 解码器。DDS（DirectDraw Surface）支持 DXT5，因此可以构造标准 DDS 文件头，将已经从 Texture2D 提取出的 DXT5 数据拼接进去，再利用 Pillow 解码。

```text
原始 DXT5 payload
        │
        ▼
DDS magic + DDS header + DXT5 payload
        │
        ▼ Pillow DDS decoder
RGBA 像素
        │
        ▼ 垂直翻转（本次资源）
PNG 图集
```

核心代码示意：

```python
import io
from PIL import Image

dds_data = dds_header + texture_data

image = Image.open(io.BytesIO(dds_data)).convert("RGBA")
image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
image.save("atlas_mj_main_chs_0.png")
```

其中 `dds_header` 需要写入 DDS Magic、宽高、像素格式 FOURCC `DXT5`、线性数据大小等字段，`texture_data` 是已经正确定位的原始压缩纹理数据。

为了便于后续复现，下面补充一个针对单级 DXT5 纹理的完整 DDS 封装函数（是归档时整理的参考实现，不是原完整解包程序）：

```python
import io
import struct
from PIL import Image


def decode_dxt5(data, width, height, flip_y=True):
    if width <= 0 or height <= 0:
        raise ValueError("Invalid dimensions")

    expected = ((width + 3) // 4) * ((height + 3) // 4) * 16
    if len(data) != expected:
        raise ValueError(f"DXT5 size mismatch: {len(data)} != {expected}")

    # DDS_HEADER: 124 bytes, little-endian
    flags = 0x00081007  # CAPS | HEIGHT | WIDTH | PIXELFORMAT | LINEARSIZE
    header = struct.pack("<7I", 124, flags, height, width, expected, 0, 0)
    header += bytes(11 * 4)  # dwReserved1[11]

    # DDS_PIXELFORMAT: 32 bytes
    header += struct.pack("<II4s5I", 32, 0x4, b"DXT5", 0, 0, 0, 0, 0)

    # dwCaps, dwCaps2, dwCaps3, dwCaps4, dwReserved2
    header += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    assert len(header) == 124

    dds = b"DDS " + header + data
    image = Image.open(io.BytesIO(dds)).convert("RGBA")
    if flip_y:
        image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return image
```

本次实际纹理方向需要进行垂直翻转。对其他资源应根据数据方向和预览结果确定是否翻转，不能将这一操作无条件应用于所有 Unity 纹理。

到此得到五张完整透明 PNG 图集。

## 8. 根据 Sprite 精确裁剪独立按钮

### 8.1 Texture2D 与 Sprite 的关系

Texture2D 保存像素，而 Sprite 保存对纹理的引用、显示范围及其他几何和渲染相关信息。

```mermaid
flowchart LR
    T[Texture2D 完整图集] --> R[引用的纹理]
    S[Sprite: op_hu] --> R
    S --> B[Rect / Pivot / Border / Mesh 等]
    R --> C[裁剪与必要的变换]
    B --> C
    C --> P[独立透明 PNG]
```

共享图集可减少纹理切换，有助于渲染批处理。由于游戏本身已有裁剪元数据，因此没有必要使用 OpenCV 轮廓识别或人工估算坐标，避免破坏阴影、透明留白和边缘。

### 8.2 Sprite 坐标

矩形字段的概念结构：

```c
struct Rect {
    float x;
    float y;
    float width;
    float height;
};
```

Sprite 还可能包含纹理引用、Pivot、Border、Mesh、纹理偏移等数据。本次按钮适合直接矩形裁剪；对于一般打包后的 Sprite，需要区别逻辑矩形和实际纹理矩形，并处理旋转、裁剪偏移等情况。

简体中文图集内主要按钮的实际坐标：

| Sprite | X | Y | W | H |
|---|---:|---:|---:|---:|
| `op_hu` | 1812 | 1041 | 220 | 107 |
| `op_chi` | 1364 | 1055 | 220 | 107 |
| `op_peng` | 863 | 948 | 220 | 107 |
| `op_gang` | 1588 | 1041 | 220 | 107 |
| `op_lizhi` | 320 | 949 | 220 | 107 |
| `op_zimo` | 1311 | 944 | 220 | 107 |

这些坐标来自本次序列化对象解析，而不是人工测量。对应 Texture2D 通过纹理引用确定。

### 8.3 坐标系转换

Unity 此处采用左下角原点，而 Pillow 采用左上角原点。

```text
Unity                         Pillow
(0,H) ┌────────────┐          (0,0) ┌────────────┐
      │     ┌────┐ │                │     ┌────┐ │
      │     │    │ │                │     │    │ │
      │     └────┘ │                │     └────┘ │
(0,0) └────────────┘          (0,H) └────────────┘
      x→   y↑                       x→   y↓
```

若 Unity 矩形为 `(x, y, w, h)`，图集高度为 `H`，则转换公式为：

$$
y_{top} = H-y-h
$$

$$
y_{bottom} = H-y
$$

Pillow crop box：

```python
(x, H - y - h, x + w, H - y)
```

以 `op_hu` 为例：

```text
图集尺寸：2036 × 1520
Unity Rect： (1812, 1041, 220, 107)
Pillow top： 1520 - 1041 - 107 = 372
Pillow bottom：1520 - 1041 = 479
Pillow Crop Box： (1812, 372, 2032, 479)
输出尺寸：220 × 107
```

裁剪实现：

```python
sprite = image.crop((
    x,
    image.height - y - height,
    x + width,
    image.height - y
))
sprite.save(name + ".png")
```

实际示例：

```python
image.crop((1812, 372, 2032, 479)).save("op_hu.png")
```

对于存在旋转打包、紧密网格、独立 Alpha 纹理、外部纹理引用或裁剪偏移的 Sprite，必须额外解析相关字段，不能直接套用本次矩形裁剪代码。

## 9. 工具及复现操作

### 9.1 工具和库

| 工具或库 | 用途 |
|---|---|
| Edge DevTools | 捕获网络请求、导出 HAR |
| `json` | HAR JSON 解析 |
| `base64` | 恢复响应二进制数据 |
| `struct` | 大小端整数、浮点等字段解析 |
| `io` | 内存文件及二进制流操作 |
| `re` / Linux `strings` | 寻找可读字符串及结构规律 |
| `lz4` | UnityFS LZ4 数据块解压 |
| Pillow | DDS / DXT5 解码、RGBA 转 PNG、裁剪 |
| `pathlib` | 文件操作 |
| `zipfile` | 结果打包 |

安装额外 Python 依赖：

```powershell
py -m pip install lz4 pillow
```

本次最终成功提取过程没有依赖 AssetRipper、AssetStudio、UnityPy、IDA、Ghidra 等工具，也没有反编译客户端代码。

### 9.2 复现顺序

1. 在浏览器中捕获并保存原始 HAR。
2. 使用 `har_filter.py` 生成 `resource_index.json`。
3. 使用 `har_extract.py` 定向恢复资源索引文件及配置。
4. 检查 `bundle_info_so.majset` 文件头，解压 UnityFS 并获得索引二进制数据。
5. 搜索原始资源路径，解析 Bundle ID 和文件名数组。
6. 将 Bundle 文件名与 HAR 请求关联，使用 `extract_mj_ui.py` 提取目标包。
7. 解析目标包中的 SerializedFile、TypeTree、Object Table，获得 Texture2D 和 Sprite。
8. 根据 Texture2D 格式恢复 DDS / RGBA，再保存完整图集。
9. 根据 Sprite 纹理引用和矩形坐标裁剪，保存独立透明 PNG。

原始 HAR 始终应保留在本地。索引和文件名依赖客户端版本，更新后应重新抓取并解析映射关系。

## 10. 技术思想总结

| 遇到的问题 | 解决思路 |
|---|---|
| 游戏资源过多 | 观察运行时资源请求 |
| 文件名混淆 | 寻找客户端自己的资源映射表 |
| HAR 太大 | 分离资源元数据与响应体 |
| 二进制文件格式未知 | 检查 Magic Number、版本、长度 |
| 文件内容不可读 | 确认压缩方式、对齐和偏移 |
| 自定义数据结构未知 | 字符串定位、检查相邻字段、交叉验证 |
| 无法找到实际图片 | 解析序列化对象表 |
| 图像不是 PNG | 确认 GPU 纹理格式并解码 |
| 多张图片混在图集 | 使用 Sprite 原始元数据裁剪 |

这与嵌入式开发中解析缺少完整文档的二进制通信协议非常相似：先确定帧头、长度、版本、字节序和偏移，再分析 Payload；未知字段通过多样本进行交叉验证。

本次最重要的发现是 `bundle_info_so.majset`。只要能够读取资源路径到实际 Bundle 的映射，之后便可以尝试按需定位其他 UI、立绘、牌面、桌布、音频及 Spine 动画等资源。不过，这些资源是否被捕获、具体封装格式以及能否完整还原，都需要分别确认。

**不必理解整个客户端，只需要理解从目标资源到最终数据的那条路径。**

---

## 附录 A：提取脚本

以下保留 HAR 分析阶段的完整脚本，供长期参考。建议分别保存为独立 `.py` 文件执行。

### A.1 `har_filter.py`

```python
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

src = Path(sys.argv[1])
dst = src.with_name("resource_index.json")

with src.open("r", encoding="utf-8-sig") as f:
    har = json.load(f)

resources = []

for i, entry in enumerate(har["log"]["entries"]):
    req = entry.get("request", {})
    res = entry.get("response", {})
    content = res.get("content", {})
    url = urlsplit(req.get("url", ""))

    if req.get("method") != "GET":
        continue

    resources.append({
        "index": i,
        "url": f"{url.scheme}://{url.netloc}{url.path}",
        "status": res.get("status"),
        "size": content.get("size"),
        "mime": content.get("mimeType"),
        "has_content": bool(content.get("text")),
        "encoding": content.get("encoding"),
        "type": entry.get("_resourceType")
    })

with dst.open("w", encoding="utf-8") as f:
    json.dump(resources, f, ensure_ascii=False, indent=2)

print(f"Total resources: {len(resources)}")
print(f"Original: {src.stat().st_size / 1024**2:.2f} MB")
print(f"Output:   {dst.stat().st_size / 1024:.2f} KB")
print(f"Saved to: {dst}")
```

执行：

```powershell
py har_filter.py "game.maj-soul.com.har"
```

### A.2 `har_extract.py`

本次原始 HAR 的四个固定索引，其他 HAR 应重新定位：

```python
import json
import base64
import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = src.parent / "extracted"
dst.mkdir(exist_ok=True)

targets = {
    34: "clientBundleSettings.json",
    36: "warehouseSettings.json",
    38: "bundle_hash.txt",
    40: "bundle_info_so.majset"
}

with src.open("r", encoding="utf-8-sig") as f:
    har = json.load(f)

entries = har["log"]["entries"]

for index, filename in targets.items():
    content = entries[index]["response"]["content"]
    data = content.get("text")

    if not data:
        print(f"[SKIP] {filename}: no content")
        continue

    if content.get("encoding") == "base64":
        data = base64.b64decode(data)
    else:
        data = data.encode("utf-8")

    path = dst / filename
    path.write_bytes(data)
    print(f"[OK] {filename}: {len(data)} bytes")
    print(f"     Header: {data[:32].hex(' ')}")

print(f"\nSaved to: {dst}")
```

执行：

```powershell
py har_extract.py "game.maj-soul.com.har"
```

### A.3 `extract_mj_ui.py`

以下为本次实际交付、按目标文件名匹配 HAR 请求的脚本：

```python
import base64
import json
import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = src.parent / 'mj_ui_bundles'
dst.mkdir(exist_ok=True)
targets = {
    520: ('prefabs', '$0qqs86vvx-2$d224jmac_a_pwwtzzeeg@_95f866d3a3993641254e.majset'),
    537: ('chs', '$0qqs86vvx-2$d224jd_88@ciuaac6_ebc5ef8f4d8004ac36c6.majset'),
    539: ('chs_t', '$0qqs86vvx-2$d224jd_88@ciubxcce8_2d7c33125a38485648ea.majset'),
    540: ('common', '$0qqs86vvx-2$d224jd_88@cpopssddf9_9046db75de5644170a12.majset'),
}
entries = json.loads(src.read_text(encoding='utf-8-sig'))['log']['entries']
from urllib.parse import urlsplit, unquote
for index, (label, name) in targets.items():
    candidates = [e for e in entries if unquote(urlsplit(e.get('request', {}).get('url', '')).path).rsplit('/', 1)[-1] == name]
    c = next((e['response']['content'] for e in candidates if e.get('response', {}).get('content', {}).get('text') and e['response']['content'].get('encoding') == 'base64'), None)
    if c is None:
        print(f'[SKIP] {label}: no base64 response')
        continue
    data = base64.b64decode(c['text'])
    path = dst / f'{label}.majset'
    path.write_bytes(data)
    print(f'[OK] {path.name}: {len(data):,} bytes; header={data[:8]!r}')
print(f'Output: {dst}')
```

执行：

```powershell
py extract_mj_ui.py "game.maj-soul.com.har"
```

输出目录：

```text
mj_ui_bundles/
├── chs.majset
├── chs_t.majset
├── common.majset
└── prefabs.majset
```

上述脚本只负责 HAR 响应内容的恢复。UnityFS、SerializedFile、Texture2D、Sprite 的解析原理及核心代码见正文，不应将这些演示片段误认为已经组合完成的全自动解包程序。

## 附录 B：最终成果与限制

### B.1 完整图集

| 文件名 | 分辨率 |
|---|---|
| `atlas_mj_main_chs_0.png` | 2036 × 1520 |
| `atlas_mj_main_chs_t_0.png` | 2036 × 1520 |
| `atlas_mj_main_common_0.png` | 2048 × 2048 |
| `atlas_mj_main_common_1.png` | 2048 × 2044 |
| `atlas_mj_main_common_2.png` | 1908 × 2036 |

### B.2 独立按钮

简体中文、繁体中文各 13 张，共 26 张透明 PNG：

| 文件名 | 含义 | 尺寸 |
|---|---|---|
| `op_hu.png` | 和（荣和） | 220 × 107 |
| `op_chi.png` | 吃 | 220 × 107 |
| `op_peng.png` | 碰 | 220 × 107 |
| `op_gang.png` | 杠 | 220 × 107 |
| `op_lizhi.png` | 立直 | 220 × 107 |
| `op_zimo.png` | 自摸 | 220 × 107 |
| `op_x.png` | 跳过 | 220 × 107 |
| `op_babei.png` | 拔北 | 220 × 107 |
| `op_liuju.png` | 流局 | 220 × 107 |
| `op_changetile.png` | 确定 | 220 × 107 |
| `op_unveil.png` | 开牌 | 220 × 107 |
| `confirm.png` | 确定 | 109 × 59 |
| `confirm_countdown.png` | 带倒计时的确定按钮底图 | 150 × 59 |

### B.3 相关归档文件

```text
resource_index.json
clientBundleSettings.json
warehouseSettings.json
bundle_hash.txt
bundle_info_so.majset
bundle_index_raw.bin
extract_mj_ui.py
chs.majset
chs_t.majset
common.majset
prefabs.majset
mj_ui_preview.png
MahjongSoul_Chinese_Buttons.zip
MahjongSoul_Chinese_UI.zip
```

### B.4 局限及注意事项

- 本文针对本次 WebGL 4.0.51 资源样本，固定偏移、Bundle ID、文件名和 HAR index 不应跨版本直接复用。
- HAR 未必保存全部响应体，不能认为游戏使用过的每个资源都可以从 HAR 恢复。
- 本次成功解析不代表所有 `.majset` 文件都没有特殊封装或保护。
- 自定义索引中的 `extra` 字段、`bundle_hash.txt` 的确切业务语义未验证。
- 未完整解析所有 Sprite 属性和 Prefab 交互逻辑，也未实现通用 Unity 反序列化框架。
- DXT5 是有损压缩。导出的 PNG 保存的是客户端纹理解码后的质量，而非美术工程中的原始无损素材。
- 资源属于游戏原始美术素材，并非当然具有开放授权；公开分发或商用应确认相应权利。

**记录结束。**
