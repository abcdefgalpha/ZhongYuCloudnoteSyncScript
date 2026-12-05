# 中育云笔记 `/update` 自动搬运脚本

单文件 Python 脚本：定时检查中育平台云笔记的 `update` 目录，把其中的笔记保存为
PDF，成功后在云端先移入回收站、再彻底删除。

默认运行在**离线演示模式**，不会向中育平台或任何其它主机发送请求。只有显式传入
`--live` 才会真正联网。

脚本文件：[cloudnote_sync.py](cloudnote_sync.py)

---

## 功能概览

- 每轮随机间隔 **10~30 分钟** 检查一次云笔记 `update` 目录。
- **UTC+8 时间 21:20–07:50 不发送任何请求**，到 07:50 后自动恢复。
- 每篇笔记默认生成 **一个完整的截图版 PDF**（A4 竖版，200 DPI）。
- 下载时按 Toolbox 的同步顺序请求**全部资源**：
  `screenshot.png` → `snapshot.bin` → `page_mdb/data.mdb` →
  `lock.mdb` → `res/image/*` → 其它资源。
- 可选 `--full-download`：在 PDF 之外，把 `snapshot.bin`、`data.mdb`、
  `res/image/*` 等原始资源按 v1.3.3 原生目录结构一并保存。
- 发现笔记后，后续每次操作前随机等待 **1~5 秒**。
- PDF 写入并校验成功后才删除云端笔记；失败会保留云端副本。
- 尽量模拟 Toolbox 的 Dart/Dio 请求特征：持久连接、Dart User-Agent、
  gzip、小写头、20/40 秒超时、5 次重定向。
- 单文件实现，PDF 使用 Pillow，LIVE 网络使用 `requests`。

---

## 工作原理

每一轮执行：

1. `GET /CloudNotes/api/Notes/GetAll`：找到名为 `update` 的文件夹。
2. `GET /CloudNotes/api/Notes/GetByParentId`：列出该文件夹的直接子笔记。
3. `GET /CloudNotes/api/Resources/GetByFileId`：取每篇笔记的资源清单。
4. 按 Toolbox 的顺序下载全部资源；默认只保留整页截图用于生成 PDF，
   `--full-download` 时把全部资源写入本地。
5. 生成 PDF，记录页数并校验文件头与文件大小。
6. 成功后依次调用 `MoveToRecycleBin`、`Delete`，从云端彻底删除笔记。

> 官方 `Delete` 只能删除回收站中的节点，所以脚本固定执行“先移入回收站，
> 再彻底删除”两步。

只处理 `update` 的**直接子笔记**。如果 `update` 下还有子文件夹，脚本会记录并跳过，
不会递归，避免扩大删除范围。

---

## 环境要求

- Python **3.10+**
- PDF 输出与离线演示：Pillow
- LIVE 联网：requests
- 离线演示不联网，但生成 PDF 仍需要 Pillow

安装依赖：

```powershell
python -m pip install requests Pillow
```

脚本不需要 Flutter / Dart 环境，也不需要安装 Toolbox。

---

## 快速开始

### 1. 先跑离线演示

```powershell
python cloudnote_sync.py --once
```

离线演示使用脚本内置的假云端数据，不会联网。它会在 `./download` 下生成演示 PDF，
用于确认参数、目录和 PDF 输出是否正常。

### 2. 使用令牌真正执行

先取得当前账号的 `accessToken`（可从 Toolbox 已登录会话或自己的登录流程获取），然后：

```powershell
python cloudnote_sync.py --live --once -token "<accessToken>"
```

默认直接使用 Toolbox 的默认 API 地址：

```text
http://sxz.api.zykj.org
```

如需其它学校地址：

```powershell
python cloudnote_sync.py --live --once `
  -token "<accessToken>" `
  --api-base-url "http://其它学校.api.zykj.org"
```

也可以使用环境变量：

```powershell
$env:ZY_ACCESS_TOKEN = "<accessToken>"
python cloudnote_sync.py --live --once
```

```bash
ZY_ACCESS_TOKEN="<accessToken>" python cloudnote_sync.py --live --once
```

> 脚本不负责登录。令牌过期时接口会返回 401，请重新获取令牌后重启脚本。

---

## 命令行参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--live` | 关闭 | 真正请求中育平台；不加时只运行离线演示并封死网络 |
| `--once` | 关闭 | 只执行一轮后退出 |
| `--min-interval` | `600` | 两轮开始的随机间隔下限（秒） |
| `--max-interval` | `1800` | 两轮开始的随机间隔上限（秒） |
| `--folder` | `update` | 要处理的云端文件夹名（大小写不敏感，优先根目录） |
| `--download-dir` | `./download` | 本地保存目录 |
| `--full-download` | 关闭 | 生成 PDF 的同时保存全部原始资源 |
| `--api-base-url` | Toolbox 默认地址 | 学校 API 根地址；也可用 `ZY_API_BASE_URL` |
| `-token` / `--token` | 环境变量 | 访问令牌；优先于 `ZY_ACCESS_TOKEN` |
| `--min-delay` | `1` | 发现笔记后每次操作前的随机延时下限（秒） |
| `--max-delay` | `5` | 随机延时上限（秒）；调试可设为 `0` |
| `--user-agent` | `Dart/3.10.7 (dart:io)` | 模拟的 User-Agent |
| `--timeout` | `40` | HTTP 读取超时；连接超时固定 20 秒 |
| `--log-file` | 无 | 同时把日志写入文件 |
| `--verbose` | 关闭 | 输出调试日志 |

查看完整帮助：

```powershell
python cloudnote_sync.py --help
```

---

## 使用示例

### 持续运行（默认每 10~30 分钟一轮）

```powershell
python cloudnote_sync.py --live -token "<accessToken>"
```

### 只执行一轮

```powershell
python cloudnote_sync.py --live --once -token "<accessToken>"
```

### 同时保存 PDF 与原始资源

```powershell
python cloudnote_sync.py --live --once `
  -token "<accessToken>" `
  --full-download
```

### 指定下载目录与日志

```powershell
python cloudnote_sync.py --live --once `
  -token "<accessToken>" `
  --download-dir "D:\云笔记备份" `
  --log-file "D:\云笔记备份\sync.log" `
  --verbose
```

### 调整轮询间隔（单位：秒）

```powershell
# 5~15 分钟
python cloudnote_sync.py --live -token "<accessToken>" `
  --min-interval 300 --max-interval 900
```

---

## 输出结构

### 默认：每篇笔记一个 PDF

```text
download/
  20261205-180000_数学错题整理_abcd1234.pdf
  20261205-181500_物理错题_ef567890.pdf
```

### `--full-download`：PDF + 原始资源

```text
download/
  20261205-180000_数学错题整理_abcd1234/
    note.pdf
    manifest.json
    files/
      1794379736028/
        0dafcde3-1111-4a2b-9c3d-000000000001/
          screenshot.png
          snapshot.bin
          header.bin
          router.bin
          ...
        page_mdb/
          data.mdb
        res/
          image/
            ...
```

`files/` 下的结构对应云端笔记的 `<versionId>/<pageId>/...` 原生布局，便于日后还原。
`manifest.json` 记录：

- 笔记原始节点信息；
- 全部资源清单（`id`、`md5`、`pageName`、`pageIndex`、`resourceType`、`url`）；
- 已保存路径 `savedAs` 与字节数；
- PDF 文件名、页数、大小；
- `complete`：原始资源是否全部下载成功。

---

## 调度与静默时段

- 两轮**开始时间**之间随机 10~30 分钟；本轮处理耗时会被扣除，避免轮询整体越拖越慢。
- 静默时段固定按 **UTC+8** 计算：

  ```text
  21:20:00 ～ 次日 07:50:00    不发送任何请求
  ```

  - 21:20:00 起进入静默；
  - 07:50:00 起恢复；
  - 守护进程会睡到 07:50 后再随机 0~5 分钟，避免整点集中请求。
- 如果一轮处理跨入静默时段，后续每个请求都会被门禁拦住，直到 07:50。
- LIVE + `--once` 如果启动时正处于静默时段，会直接退出，不发送请求。
- 离线演示不受静默时段限制（本来就不会联网）。

---

## PDF 与原始资源

### 默认 PDF

- 只使用 `resourceType=2` 的整页截图；
- 每页截图按 A4 竖版居中，200 DPI；
- 所有页合并为一个 PDF；
- 生成的是**截图版 PDF**：文字和笔迹是位图，不是矢量。

如果需要矢量笔迹、可复制文字和原始图片嵌入，请在 Toolbox 内使用其官方矢量导出。
本脚本不解析 `snapshot.bin` 与 `page_mdb/data.mdb` 的矢量数据。

### `--full-download`

- 有完整整页截图时仍然生成 PDF；
- 额外保存 `snapshot.bin`、`page_mdb/data.mdb`、`res/image/*` 等全部资源；
- 只有全部原始资源与 PDF 都成功时才删除云端笔记；
- 原始资源失败时 PDF 可能已经保存，但会保留云端副本；已写入的
  `manifest.json` 会标记 `complete=false`。没有完整截图时只保存原始资源，不生成 PDF。

### 失败与删除策略

| 场景 | 是否生成 PDF | 是否删除云端 |
| --- | --- | --- |
| 截图下载失败 | 否 | 否 |
| PDF 生成/校验失败 | 否 | 否 |
| 没有整页截图 | 否 | 否 |
| 默认模式下非截图资源失败 | 是（PDF 完整） | 是，按 PDF 备份删除 |
| `--full-download` 下任一资源失败 | PDF 可能已保存 | 否 |
| 资源为空（无内容） | 否 | 否 |

---

## 请求特征与 Toolbox 的接近程度

脚本使用的接口与 Toolbox v1.3.3 `NoteApi` 一致：

- `GET /CloudNotes/api/Notes/GetAll`
- `GET /CloudNotes/api/Notes/GetByParentId?{AES密文}`
- `GET /CloudNotes/api/Resources/GetByFileId?{AES密文}`
- `POST /CloudNotes/api/Notes/MoveToRecycleBin`
- `POST /CloudNotes/api/Notes/Delete`

请求密文使用与 Toolbox 相同的 AES-128-ECB/PKCS7/Base64 和日期密钥。
资源请求顺序也与 Toolbox 的 `noteResourceSyncPriority` 一致。

HTTP 层尽量模拟 Toolbox 的 Dart/Dio：

- 持久 `requests.Session`，固定单连接池；
- `User-Agent: Dart/3.10.7 (dart:io)`；
- 只发送 `accept-encoding: gzip`；
- 不发送 `Accept: */*` 和显式 `Connection`；
- 自定义头使用小写；
- 每次请求前清空 Cookie；
- 连接超时 20 秒、读取超时 40 秒、最大重定向 5 次。

**但仍然无法保证服务器完全无法区分**。Python requests/urllib3 与 Dart
`HttpClient` 在以下方面仍有差异：

- `Host` / `Content-Length` 头的大小写；
- 头部顺序；
- 底层连接与 TLS 指纹（仅 HTTPS 地址涉及）；
- 轮询节奏、资源下载范围和令牌生命周期等行为特征。

因此这里只能做到“接口语义一致、HTTP 层尽量接近”，不能承诺完全等价。

---

## 安全说明

1. **默认离线**：不加 `--live` 时，脚本会把 `socket` 相关函数全部封死，任何网络访问都会抛错。
2. **删除不可恢复**：成功备份后会先移入回收站，再彻底删除。请先用离线演示和
   `--once` 确认行为。
3. **令牌是敏感信息**：
   - 推荐用环境变量 `ZY_ACCESS_TOKEN`，避免 `--token` 留在命令历史；
   - 不要把令牌写入代码、截图或公开日志。
4. 请只操作自己的账号，并遵守中育平台的使用条款。
5. 脚本不登录、不刷新令牌；令牌过期后需要手动更新并重启。

---

## 常见问题

### `ModuleNotFoundError: No module named 'PIL'`

安装 Pillow：

```powershell
python -m pip install Pillow
```

### `ModuleNotFoundError: No module named 'requests'`

只在 `--live` 模式需要：

```powershell
python -m pip install requests
```

### 一直不执行，日志显示“静默时段”

当前 UTC+8 时间在 21:20–07:50 之间。脚本会等到 07:50 后再运行，这是预期行为。
`--once` 在静默时段会直接退出。

### 401 / 登录已过期

令牌失效。重新获取 `accessToken`，用 `-token` 或 `ZY_ACCESS_TOKEN` 更新后重启。

### 没有生成 PDF，日志提示“没有整页截图”

该笔记没有 `resourceType=2` 的整页截图，无法生成截图版 PDF。脚本会保留云端笔记，不会删除。

### `--full-download` 后笔记还在云端

检查 `manifest.json` 的 `complete` 是否为 `false`，以及日志中哪项资源下载失败。
默认 PDF 模式下非截图资源失败不会阻止删除；`--full-download` 模式下则会更保守地保留云端。

### 系统日期不对，接口解密失败

云笔记 AES key 与当天日期绑定。请确保系统日期和时区正确；静默时段固定按 UTC+8 计算。

---

## 限制

- 只处理 `update` 的直接子笔记，不递归子文件夹。
- PDF 是截图版，不包含矢量笔迹/可复制文字。
- 不负责登录、token 刷新、验证码或风控处理。
- 默认 PDF 模式也会请求全部资源（为了与 Toolbox 的资源请求集合一致），
  只是不把非截图资源写入磁盘。
- 不能保证与 Toolbox 在服务器侧完全不可区分。

---

## 版本兼容

- 接口按 Toolbox **v1.1.0** 实现。
- 已对照 Toolbox **v1.3.3** 复核：接口路径、参数、AES 加密方式均未变化。
- 兼容 v1.3.3 新增的 `NoteResource.id/md5/pageName`。
- `--full-download` 会保留 v1.3.3 的 `<versionId>/<page>/...` 原生目录结构。

---

## 免责声明

- **本脚本仅出于测试 AI 能力而制作，与中育平台等无关**

- **所有程序均由 AI 生成，没有人工核验。我不保证脚本运行符合预期**

- 本脚本接口来源于 [ZhongYuToolbox](https://github.com/Loshop-Studio/ZhongYuToolBox_Next)，遵循 GPL-3.0 license 协议开源。

- 本脚本仅用于个人账号的数据备份与整理。使用前请确认自己有权操作相关笔记，并自行承担
删除云端数据带来的风险。
