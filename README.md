# 超级地狱传

**逃离塔科夫 SPT / FIKA 联机存档摆渡工具 · 一个 exe，开服端 / 客户端两种角色**

开局前，客户端把自己的存档传给主机；散场后，再从主机把联机进度拉回本机。程序只搬运 `user\profiles` 下的 JSON 存档，不注入游戏、不碰游戏内存；**只读读取 FIKA 的 `fika.jsonc`，用 `http.port` 预填本机监听端口，绝不修改、备份或重写任何 FIKA / 客户配置**。服务端不需要监听公网 IP：本机监听默认走 `127.0.0.1`，由樱花 frp 一类的隧道把外部地址/端口转发进来。

> 非 SPT / FIKA 官方项目，与 Battlestate Games、SPT 团队无隶属关系。第一次使用前，请先手动备份自己的存档。

## 它解决什么问题

逃离塔科夫 SPT / FIKA 联机时，权威进度在主机。客户端如果一直用自己的旧档，容易出现「一局结束，进度没带回来」；如果直接拿主机的档覆盖，又可能把主机进度错盖到别人身上。

## 界面速览

启动后先选角色，两端是同一个 exe：

![角色选择](docs/images/welcome.png)

开服端：收档、启动服务器、散场回传：

![开服端](docs/images/host.png)

客户端：手填隧道地址和端口，上传 / 拉取：

![客户端](docs/images/client.png)

程序把流程固定成两步：

```text
开局前：客户端存档  ──上传──▶  开服端 profiles
散场后：开服端 profiles  ──回传──▶  客户端存档
```

- 上传和回传都校验 SHA256，内容不对不会落盘。
- 覆盖同名存档前保留一份 `.bak`，只保留最近一份。
- 传输先写 `.receiving` 临时文件，校验通过后才原子替换。
- 界面为熟人小圈子设计：开服端只需开隧道并把隧道地址告诉队友，队友在客户端手填地址与端口，不涉及账号、密码或连接码。

## 启动：先选这次的角色

每次打开 `超级地狱传.exe`，都会先出现选择页。选择只对本次运行生效，下次启动还可以重新选；两端的配置分开保存。

- **开服端**：这台电脑负责收档、保管存档和启动 SPT 服务器。
- **客户端（加入端）**：连朋友的开服端，开局前上传，散场后拉回。

---

## 开服端：从收档到开服

开服端是整场联机的主机。所有队友的存档会先汇总到这台电脑，再由这台电脑启动 SPT 服务器。所有配置项都直接显示在主界面，不需要展开或收起。

### 1. 第一次使用（只做一次）

打开 exe，在选择页点「进入开服端」，在主界面上配置：

1. 「存档目录」：如果本机装过 SPT，程序会自动扫描常见盘符下的 `SPT_Runtime\user\profiles` 并填入（含存档的目录优先）；没找到再手动选到该路径。
2. 「服务器程序路径」选到 `SPT.Server.exe`。如果存档目录已经选对，程序也会尝试自动找到它。
3. 「本地端口」是本机监听端口：选好 `SPT.Server.exe` 后，程序会**只读**读取同目录下的 `user\mods\fika-server\assets\configs\fika.jsonc`，用 `http.port` 预填。已经手动改过的端口不会被静默覆盖；FIKA 端口被占用时会自动尝试默认端口 `64542`。

自动发现只在存档目录和服务器路径都为空时进行，不会覆盖你已填的值；只扫描盘符根目录及一级子目录，不做全盘递归。不会修改 FIKA 文件。不需要填写公网监听 IP：本机监听地址固定从程序配置读取，默认 `127.0.0.1`，樱花 frp 客户端把外部端口转发到本机的「本地端口」即可。只有在隧道客户端不在本机等高级场景，才需要手动改 `config.ini` 的 `bind_host`；普通用户不要填公网 IP。

程序不会全盘搜索 `SPT.Server.exe`：优先用配置里的 `[host] server_path`；为空时从存档目录按 `profiles → user → SPT_Runtime` 反推。两边都填了就不会自动改写，路径指向另一套 SPT 时也只按填写的路径启动。

### 2. 开局：点击主按钮

1. 先开好你的隧道（如樱花 frp），把**隧道分配给你的地址和端口**告诉队友——程序界面上的「本机监听」只显示本地端口，那个地址不能发给队友。
2. 点击「开始收档」。状态灯变绿，按钮会变成「启动服务器」，「本次队伍」显示「已收 N 份」。
3. 队友在客户端填写你告知的地址和端口，上传存档。
4. 每收到一份，「本次队伍」会增加一行；等所有人显示「已上传」再开服。

### 3. 启动服务器

队友到齐后，点击同一个主按钮（此时文字是「启动服务器」）：

- 程序会先提示「已收到 N 份队友存档」，确认队友都上传完才继续。
- 确认后会启动你填写的 `SPT.Server.exe`，并记住这个进程。
- 主按钮变成「散场并回传」。
- 如果服务器崩溃或被手动关闭，状态会变成「服务器已退出」，主按钮仍会提示散场，不会自动重开。

### 4. 散场与回传

对局结束后，先让所有队友退出游戏，再点击「散场并回传」：

1. 程序会提示本次队伍人数，并询问是否关闭本次启动的 SPT 服务器；确认后自动切到回传监听。
2. 队友的客户端会自动发现主机已散场，主按钮变成「拉取最新存档」。
3. 回传不再逐个人工确认。所有已登记队友都拉取后，还会留 30 秒余量给迟到队友，再自动停止回传；期间状态栏会提示剩余时间。
4. 需要提前结束时，可点「停止回传」，再关闭程序。

### 开服端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 开始收档 | 队友准备上传前 | 开始监听，接收客户端存档 |
| 启动服务器 | 队友全部上传后 | 确认份数后启动 `SPT.Server.exe`，准备开服 |
| 散场并回传 | 游戏结束、队友退出后 | 确认人数后关闭本次服务器，切换到回传 |
| 停止收档 / 停止回传 | 需要提前结束监听时 | 停止当前接收或回传 |
| 打开备份 | 想找回旧档时 | 打开 `profiles\SaveBridgeBackups` |
| 导出诊断 | 需要请同伴帮忙排障时 | 把配置和最近日志存成一份 txt |

---

## 客户端（加入端）：开局上传，散场拉回

客户端和开服端是**同一个 exe**，不需要另外下载。主机地址与端口直接显示在主界面，不需要进入任何折叠设置。

### 1. 准备本机存档

1. 完全退出游戏。
2. 打开 exe，在选择页点「进入客户端」。
3. 「本机存档」下拉框会按修改时间倒序列出本机存档，默认选最新一份。如果为空，在主界面选到本机的 `...\SPT_Runtime\user\profiles`，再点「刷新」。

下方会显示玩家昵称、玩家 ID、大小和最后修改时间，确认没有选错人。

### 2. 连接主机：手填地址和端口

1. 向主机索要他**隧道分配的地址和端口**（不是主机本机的 `127.0.0.1`）。
2. 在主界面「主机地址」「端口」填入这两项。
3. 点击主按钮「连接主机」。

程序会自动判断主机当前状态：

- 主机正在收档：按钮变成「上传本机存档」。
- 主机已散场：按钮变成「拉取最新存档」。
- 连不上：状态栏会直接说明原因和下一步，不再让你查看日志猜测。

连接成功后，程序每 5 秒自动确认一次主机状态；主机散场时，按钮会自动从「已上传 · 等待主机开服」变成「拉取最新存档」，无需手动刷新。

### 3. 开局前上传

1. 确认游戏已经退出。
2. 点击「上传本机存档」。
3. 上传成功后，按钮显示「已上传 · 等待主机开服」。
4. 等待主机启动服务器即可。

### 4. 散场后拉取

1. 主机点「散场并回传」后，客户端会自动发现，按钮变成「拉取最新存档」。
2. 完全退出游戏。
3. 点击「拉取最新存档」。
4. 程序会先留 `.bak` 和 `profiles\SaveBridgeBackups` 快照，再覆盖本机档。

如果本机存档比主机档新，程序**不会覆盖**本机进度，而是把主机档另存到 `profiles\SaveBridgeBackups\conflicts\<玩家ID>.remote-<时间>.json`，主按钮显示「未覆盖 · 需处理」而不是「可以进入游戏」，状态栏会明确说明原因。想用主机档时，再到 `profiles\SaveBridgeBackups` 手动处理。

### 客户端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 连接主机 | 第一次连接时 | 按填写的地址和端口探测主机状态 |
| 重新连接主机 | 地址变更或连接中断后 | 用当前填写的地址重新探测 |
| 上传本机存档 | 主机正在收档、游戏已退出 | 把本机存档传到主机 |
| 拉取最新存档 | 主机已散场、游戏已退出 | 把主机存档拉回本机并自动防覆盖 |
| 取消 | 传输进行中 | 请求中断当前传输 |
| 打开备份 | 想找回旧档时 | 打开 `profiles\SaveBridgeBackups` |
| 处理冲突 | 主按钮显示「未覆盖 · 需处理」时 | 列出冲突副本，选择应用或删除 |
| 导出诊断 | 需要请同伴帮忙排障时 | 把配置和最近日志存成一份 txt |

---

## 多人、冲突与排障

- **多人同时上传**：开服端按玩家 ID 分别加锁，不同队友可并行收档，再不用排队；同一玩家仍串行，避免两份写同一份存档。
- **冲突档可视化**：散场回传时，若本机存档明显比主机档新，程序不会覆盖，而是把主机档另存到 `SaveBridgeBackups\conflicts`。客户端点「处理冲突」会列出所有待处理副本（玩家 ID、昵称、时间、大小），可选「应用到本机并备份」（覆盖前留 `.bak` 和快照）或「删除该副本」，按钮上的数字就是待处理数量。
- **轻量版本提醒**：启动后后台检查 GitHub 最新 Release；发现新版本时，标题栏右侧出现蓝色「发现新版本 …，点击查看」链接，点开直接跳转发布页。检查有 6 小时缓存，断网时静默跳过，不阻塞启动、不自动下载或替换任何文件。
- **一键诊断**：两端都有「导出诊断」按钮，把当前配置、目录状态和最近日志汇总成一份 txt，发给同伴排障用。报告不含密码或连接码。

## 地址与隧道

程序默认只监听本机 `127.0.0.1`，不会把本机地址暴露到公网。队友要连你，需要你在开服端开好端口转发或内网穿透，并把**隧道分配的地址和端口**告诉他；开服端界面上的「本机监听」只用于本机排查，不是发给队友的连接信息。

| 使用场景 | 开服端「本地端口」 | 客户端「主机地址」 | 说明 |
| --- | --- | --- | --- |
| 同一台电脑测试 | `64542` | `127.0.0.1:64542` | 只用于本机验证 |
| 同一局域网 | 默认 | 主机的局域网 IP 与端口 | 防火墙需放行端口 |
| 虚拟局域网（Tailscale / ZeroTier / WireGuard） | 默认 | 虚拟网络分配给主机的地址与端口 | 不依赖特定服务商 |
| 端口转发 / 内网穿透（樱花 frp 等） | 默认 | 工具提供的公网/隧道地址与外部端口 | 隧道客户端把外部端口转发到本机「本地端口」 |
| 公网直连 | 不推荐 | 不推荐 | 至少套 TLS 隧道并限制来源 |

熟人小圈子把地址口头或在群里发给队友即可；需要更强访问控制时，在端口转发或内网穿透层做限制。

## 安全与备份

- **不要把 `64542` 直接暴露到公网。** 使用 Tailscale、ZeroTier、WireGuard 等虚拟局域网，或带 TLS 的端口转发 / 内网穿透，并只把地址发给本次一起玩的人。
- 传输没有 TLS 加密，安全性由所使用的端口转发或内网穿透方案负责。
- 覆盖前默认保留 `.bak` 和 `profiles\SaveBridgeBackups` 快照（每个玩家最近 10 份）；SPT 自己的全量备份仍在 `profiles\backups`，本程序不会往里写，避免 SPT 启动时报 `Invalid backup folder name format`。程序退出或异常中断后，下次开始接收会清理残留的 `.receiving` 临时文件。
- 拉取时如果本机档明显比主机档新，程序不会覆盖本机，而是把主机档另存到 `profiles\SaveBridgeBackups\conflicts` 下，界面明确提示「未覆盖 · 需处理」。
- 只处理 `user\profiles` 下的 `.json`；不会执行存档里的内容，也不会写注册表或上报遥测。
- 第一次使用建议先拿一份不重要的存档演练，确认上传、回传和 `.bak` 都符合预期。

## 常见问题

**连接被拒绝或超时？**

先确认开服端点过「开始收档」、两边端口一致、客户端填的是隧道分配的地址，而不是主机本机的 `127.0.0.1`。

**提示「两端程序版本不一致」？**

两边使用同一个版本的 exe，不要一新一旧混用。

**上传成功，但开服后队友进不来？**

确认所有队友都已经上传完再点「启动服务器」；再检查主机防火墙、端口转发 / 内网穿透的端口映射和 FIKA 人数配置。

**拉取后进度没变？**

主按钮若显示「未覆盖 · 需处理」，说明本机档比主机档新，程序没有覆盖，主机档已另存到 `profiles\SaveBridgeBackups\conflicts`。确认拉取的是主机散场后的存档、且拉取前游戏已经退出；查看 `.bak` 时间，确认覆盖确实发生。

**为什么没有账号密码或连接码？**

这是熟人小圈子工具，靠"地址只发给本次一起玩的人"和隧道层的访问控制来限定范围。需要更强认证时，在端口转发或内网穿透层做限制。

## 配置文件

默认路径：

```text
%APPDATA%\超级地狱传\config.ini
```

优先级：`SUPER_HELL_CONFIG` 环境变量 > exe 同目录 `config.ini`（便携模式）> `%APPDATA%`。

主要配置项：

```ini
[app]
role = host

[host]
profile_dir = D:\SPT\user\profiles
listen_port = 64542
bind_host = 127.0.0.1
server_path = D:\SPT\SPT.Server.exe
fika_defaults_applied = 0

[client]
profile_dir = D:\SPT\user\profiles
server_ip = 127.0.0.1
server_port = 64542
launcher_path = D:\SPT\SPT.Launcher.exe
```

`listen_port` 是本机监听端口，由樱花等隧道把外部端口转发到这里；`bind_host` 默认 `127.0.0.1`，表示只监听本机，普通用户不需要把公网 IP 填到这里。`fika_defaults_applied` 是程序内部标记：第一次从 FIKA 预填后置 `1`，之后不会自动覆盖手动修改；把它改回 `0` 可让下次启动重新预填默认值。

旧版配置里已经不用的字段（`advertise_host`、`advertise_port`、`connect_code`、`auth_enabled`、`use_connect_code`）会被忽略，并在下次保存时清理；界面上也不再提供连接码入口。

## 从源码运行

要求：Windows 10/11、Python 3.10+（含 tkinter）。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m 超级地狱传.main
```

也可以直接运行：

```powershell
python src\main.py
```

## 构建单文件 exe

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller

# 中英文分别构建（需要 PowerShell 7 / pwsh）
pwsh -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -Python "C:\Python314\python.exe" -Language all
```

> 注意：Windows PowerShell 5.1 下 `build.ps1` 会因 `-LiteralPath` 配 `-Include` 的兼容问题误删 staging 里的 `.py` 文件，导致构建失败。请用 PowerShell 7（`pwsh`），并显式传入带 PyInstaller 与 tkinter 的 Python 路径。

本地产物：

- 中文版：`dist\zh\超级地狱传.exe`
- 英文版：`dist\en\Super-Hell-Save-Bridge.exe`

GitHub Release 中统一用英文名发布，并附一份合并的 `SHA256SUMS.txt`：

- `Super-Hell-Save-Bridge-ZH.exe`（中文界面）
- `Super-Hell-Save-Bridge-EN.exe`（英文界面）

两个版本界面、数据目录和 exe 完全分开：中文版配置在 `%APPDATA%\超级地狱传`，英文版配置在 `%APPDATA%\Super Hell Save Bridge`。构建脚本只把运行所需的 `src` 与 `assets` 复制到临时 staging，不带 `tests`、`.git` 或本地配置，并在构建期写入 `i18n.py` 的 `BUILD_LANG`；工作区源码仍保持中文默认值。

## 测试

```powershell
python -m pytest -q
```

当前自动化测试覆盖：连通测试、模式回报、上传新建、上传覆盖 + 备份、回传 + 本机备份、主机拒绝回传、模式不匹配、非法内容、缺失玩家 ID、路径穿越、界面文案本地化、存档目录自动发现、配置字段迁移、两端界面构建冒烟（无 tkinter 环境自动跳过）、版本提醒（离线静默 / 缓存 / 版本比较）、并发上传（不同玩家并行 / 同玩家串行）、冲突副本扫描与应用、诊断报告内容与脱敏。

## 目录结构

```text
src/超级地狱传/
  protocol.py      帧协议、SHA256
  config.py        config.ini 读写与旧版兼容
  i18n.py          构建期中英文案
  profiles.py      存档扫描、校验、备份、原子替换
  winproc.py       Windows 进程检测
  transfer.py      上传 / 回传客户端 + 收档服务端
  ui/              tkinter 单窗口、双角色面板
tests/             核心传输与文案测试
build.ps1          中英文单文件 exe 构建
.github/workflows/ CI 与 Release
```

## 已知限制

- 仅支持 Windows；没有做 Linux/macOS 的进程检测和打包适配。
- 传输不加密；公网使用必须自行配置端口转发、内网穿透或虚拟局域网。
- 不做游戏内自动操作，不注入进程；只读读取 FIKA 配置用于预填本机监听端口，绝不修改 FIKA、游戏文件或客户配置。
- 启动器只支持手动打开，不保证所有 SPT 版本都能直接进入游戏。
- 只处理 `user\profiles` 下的 `.json`，不处理 mod、配置、注册表或其他目录。
- 熟悉的队友之间靠地址和隧道限定访问范围；没有账号体系，也不做端到端加密。

## English

Super Hell Save Bridge is a small Windows utility for Escape from Tarkov SPT/FIKA co-op groups. One executable contains both roles: the host receives teammates' profiles before a session and serves them back afterwards; the joining player uploads before playing and pulls the authoritative save back after the host ends the session. It includes SHA256 verification, atomic replace and a `.bak` backup before overwrite. Transport is **not encrypted**; use it over a private network, port forwarder or tunnel you control. Not affiliated with SPT or Battlestate Games.

Chinese and English are built as two separate executables from the same source: `dist\zh\超级地狱传.exe` and `dist\en\Super-Hell-Save-Bridge.exe`. The English build uses its own `%APPDATA%\Super Hell Save Bridge` config directory; it is not a runtime language switch inside one exe.

## License

MIT. See [LICENSE](LICENSE).
