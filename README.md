# 超级地狱传

**逃离塔科夫 SPT / FIKA 联机存档摆渡工具 · 一个 exe，开服端 / 客户端两种角色**

开局前，客户端把自己的存档传给主机；散场后，再从主机把联机进度拉回本机。程序只搬运 `user\profiles` 下的 JSON 存档，不注入游戏、不碰游戏内存；点击「启动服务器」时，只会**只读检查** FIKA 的 `backendIp` / `backendPort`；不一致时弹窗询问，默认不改，确认后才备份并只改这两个字段。

> 非 SPT / FIKA 官方项目，与 Battlestate Games、SPT 团队无隶属关系。第一次使用前，请先手动备份自己的存档。

![启动选择页](docs/images/welcome.png)

## 它解决什么问题

逃离塔科夫 SPT / FIKA 联机时，权威进度在主机。客户端如果一直用自己的旧档，容易出现「一局结束，进度没带回来」；如果直接拿主机的档覆盖，又可能把主机进度错盖到别人身上。

程序把流程固定成两步：

```text
开局前：客户端存档  ──上传──▶  开服端 profiles
散场后：开服端 profiles  ──回传──▶  客户端存档
```

- 上传和回传都校验 SHA256，内容不对不会落盘。
- 覆盖同名存档前保留一份 `.bak`，只保留最近一份。
- 传输先写 `.receiving` 临时文件，校验通过后才原子替换。
- 默认使用 6 位连接码；连接码通过 HMAC 挑战应答验证，不在网络上明文发送。

## 启动：先选这次的角色

每次打开 `超级地狱传.exe`，都会先出现选择页。选择只对本次运行生效，下次启动还可以重新选；两端的配置分开保存。

- **开服端**：这台电脑负责收档、保管存档和启动 SPT 服务器。
- **客户端（加入端）**：连朋友的开服端，开局前上传，散场后拉回。

---

## 开服端：从收档到开服

![开服端](docs/images/host.png)

开服端是整场联机的主机。所有队友的存档会先汇总到这台电脑，再由这台电脑启动 SPT 服务器。

> 截图中的 `203.0.113.10` 为示例地址；实际使用时，请以你的端口转发或内网穿透工具分配给你的地址为准。

### 1. 第一次使用（只做一次）

打开 exe，在选择页点「进入开服端」，然后展开「高级设置」：

1. 「存档目录」选到 `...\SPT_Runtime\user\profiles`。程序会尝试从服务器程序路径反推，通常不用手动填。
2. 「服务器程序路径」选到 `SPT.Server.exe`。如果存档目录已经选对，程序也会尝试自动找到它。
3. 端口默认 `64542`。「监听 IP」填写本机用于接收连接的地址：仅本机测试可填 `127.0.0.1`；同一局域网直连可填 `0.0.0.0`；使用端口转发或内网穿透工具时，填写该工具分配给本机的地址。本工具不依赖特定服务商。
4. 连接码默认开启并自动生成 6 位数字，不用自己记。

之后日常使用不需要再打开高级设置。

程序不会全盘搜索 `SPT.Server.exe`：优先用配置里的 `[host] server_path`；为空时从存档目录按 `profiles → user → SPT_Runtime` 反推。两边都填了就不会自动改写，路径指向另一套 SPT 时也只按填写的路径启动。

### 2. 开局：点击主按钮

1. 点击「开始收档」。状态灯变绿，按钮会变成「启动服务器」。
2. 上方「连接信息（发给队友）」会显示地址和连接码。点击「复制连接信息」，将整段内容发送到群里。
3. 队友在客户端粘贴这段内容，点击「上传本机存档」。
4. 每收到一份，「本次队伍」会增加一行；等所有人显示「已上传」再开服。

### 3. 启动服务器

队友到齐后，点击同一个主按钮（此时文字是「启动服务器」）：

- 程序会启动你填写的 `SPT.Server.exe`，并记住这个进程。
- 主按钮变成「散场并回传」。
- 如果服务器崩溃或被手动关闭，状态会变成「服务器已退出」，主按钮仍会提示散场，不会自动重开。

### 4. 散场与回传

对局结束后，先让所有队友退出游戏，再点击「散场并回传」：

1. 程序会询问一次是否关闭本次启动的 SPT 服务器；确认后自动切到回传监听。
2. 队友的客户端会自动发现主机已散场，主按钮变成「拉取最新存档」。
3. 回传不再逐个人工确认；连接码已经通过，主机自动放行。
4. 队友拉完后，可以点高级设置里的「停止回传」，再关闭程序。

### 开服端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 开始收档 | 队友准备上传前 | 开始监听，接收客户端存档 |
| 启动服务器 | 队友全部上传后 | 启动 `SPT.Server.exe`，准备开服 |
| 散场并回传 | 游戏结束、队友退出后 | 关闭本次服务器，切换到回传 |
| 复制连接信息 | 需要发地址和连接码时 | 复制整段连接信息 |
| 打开备份 | 想找回旧档时 | 打开 `profiles\backups` |
| 高级设置 | 第一次配置或换端口/地址 | 展开底层参数 |

---

## 客户端（加入端）：开局上传，散场拉回

![客户端](docs/images/client.png)

客户端和开服端是**同一个 exe**，不需要另外下载。

### 1. 准备本机存档

1. 完全退出游戏。
2. 打开 exe，在选择页点「进入客户端」。
3. 「本机存档」下拉框会按修改时间倒序列出本机存档，默认选最新一份。如果为空，展开「高级设置」选到本机的 `...\SPT_Runtime\user\profiles`，再点「刷新」。

下方会显示玩家昵称、玩家 ID、大小和最后修改时间，确认没有选错人。

### 2. 连接主机：粘贴整段信息

1. 把开服端发来的整段连接信息粘贴到「主机连接信息（可选）」里。
2. 点击「应用连接信息」，程序会自动识别地址、端口和 6 位连接码。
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
4. 程序会先留 `.bak` 和 `profiles\backups` 快照，再覆盖本机档。

如果本机存档比主机档新，程序**不会覆盖**本机进度，而是把主机档另存为 `<玩家ID>.remote-<时间>.json`，状态栏会明确告诉你。想用主机档时，再到 `profiles\backups` 或高级设置里手动处理。

### 客户端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 应用连接信息 | 收到主机的整段连接信息后 | 自动识别地址、端口、连接码 |
| 连接主机 | 第一次连接时 | 自动探测主机状态 |
| 上传本机存档 | 主机正在收档、游戏已退出 | 把本机存档传到主机 |
| 拉取最新存档 | 主机已散场、游戏已退出 | 把主机存档拉回本机并自动防覆盖 |
| 取消 | 传输进行中 | 请求中断当前传输 |
| 打开备份 | 想找回旧档时 | 打开 `profiles\backups` |

---

## 连接码与地址

连接码解决的是「谁能连进来」，不是传输加密。程序默认只监听本机，适合套一层端口转发或内网穿透使用。

| 使用场景 | 开服端「监听 IP」 | 客户端「主机地址」 | 说明 |
| --- | --- | --- | --- |
| 同一台电脑测试 | `127.0.0.1` | `127.0.0.1` | 只用于本机验证 |
| 同一局域网 | `0.0.0.0` | 主机的局域网 IP | 防火墙需放行端口 |
| 虚拟局域网（Tailscale / ZeroTier / WireGuard） | `127.0.0.1` | 虚拟网络分配给主机的地址 | 不依赖特定服务商 |
| 端口转发 / 内网穿透 | 工具分配给本机的地址 | 工具提供的公网地址与端口 | 以工具实际分配为准 |
| 公网直连 | 不推荐 | 不推荐 | 至少套 TLS 隧道并限制来源 |

连接码默认开启。开服端点「换一个」会更换本局连接码；客户端关闭「使用连接码」后不会发送连接码，如果主机仍启用连接码，连通会被拒绝。

## 安全与备份

- **不要把 `64542` 直接暴露到公网。** 使用 Tailscale、ZeroTier、WireGuard 等虚拟局域网，或带 TLS 的端口转发 / 内网穿透，并只把地址发给本次一起玩的人。
- 6 位连接码用于挡住误连和随手扫端口的人，不是强密码；不要在公网裸奔。
- 传输没有 TLS 加密，安全性由所使用的端口转发或内网穿透方案负责。
- 覆盖前默认保留 `.bak` 和 `profiles\backups` 快照（每个玩家最近 10 份）；程序退出或异常中断后，下次开始接收会清理残留的 `.receiving` 临时文件。
- 拉取时如果本机档明显比主机档新，程序不会覆盖本机，而是把主机档另存为 `.remote-<时间>.json`。
- 只处理 `user\profiles` 下的 `.json`；不会执行存档里的内容，也不会写注册表或上报遥测。
- 第一次使用建议先拿一份不重要的存档演练，确认上传、回传和 `.bak` 都符合预期。

## 常见问题

**连接被拒绝或超时？**

先确认开服端点过「开始收档」、两边端口一致、客户端填的是主机侧地址；使用端口转发或内网穿透时，不要填成本机的 `127.0.0.1`。

**提示「两端程序版本不一致」？**

两边使用同一个版本的 exe，不要一新一旧混用。

**上传成功，但开服后队友进不来？**

确认所有队友都已经上传完再点「启动服务器」；再检查主机防火墙、端口转发 / 内网穿透的端口映射和 FIKA 人数配置。

**拉取后进度没变？**

确认拉取的是主机散场后的存档，且拉取前游戏已经退出；查看 `.bak` 时间，确认覆盖确实发生。

**为什么没有账号密码？**

这是熟人小圈子工具。连接码 + 端口转发 / 内网穿透已经覆盖目标场景；需要更强认证时，在端口转发或内网穿透层做访问控制。

更细的故障排查见 [docs/使用说明.md](docs/使用说明.md)。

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

[client]
profile_dir = D:\SPT\user\profiles
server_ip = 127.0.0.1
server_port = 64542
launcher_path = D:\SPT\SPT.Launcher.exe
use_connect_code = 1

[security]
connect_code = 482913
auth_enabled = 1
```

`use_connect_code` 是客户端自己的开关；`auth_enabled` 是开服端的开关。旧版配置里已经不用的字段会被忽略，并在下次保存时清理。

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

# 中英文分别构建
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Language all

# 只构建其中一种
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Language zh
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Language en
```

产物：

- 中文版：`dist\zh\超级地狱传.exe`
- 英文版：`dist\en\Super-Hell-Save-Bridge.exe`

两个版本界面、数据目录和 exe 完全分开：中文版配置在 `%APPDATA%\超级地狱传`，英文版配置在 `%APPDATA%\Super Hell Save Bridge`。构建脚本只把运行所需的 `src` 与 `assets` 复制到临时 staging，不带 `tests`、`docs`、`.git` 或本地配置，并在构建期写入 `i18n.py` 的 `BUILD_LANG`；工作区源码仍保持中文默认值。

## 测试

```powershell
python -m unittest discover -s tests -v
```

当前自动化测试覆盖：连通测试、模式回报、错误连接码、上传新建、上传覆盖 + 备份、回传 + 本机备份、主机拒绝回传、模式不匹配、非法内容、缺失玩家 ID、路径穿越。

## 目录结构

```text
src/超级地狱传/
  protocol.py      帧协议、SHA256、HMAC 挑战应答
  config.py        config.ini 读写与旧版兼容
  i18n.py          构建期中英文案
  profiles.py      存档扫描、校验、备份、原子替换
  winproc.py       Windows 进程检测
  transfer.py      上传 / 回传客户端 + 收档服务端
  ui/              tkinter 单窗口、双角色面板
tests/             核心传输测试
docs/              协议、使用说明、路线图和界面截图
build.ps1          中英文单文件 exe 构建
.github/workflows/ CI 与 Release
```

## 已知限制

- 仅支持 Windows；没有做 Linux/macOS 的进程检测和打包适配。
- 传输不加密；公网使用必须自行配置端口转发、内网穿透或虚拟局域网。
- 不做游戏内自动操作，不注入进程；除用户明确确认后同步 FIKA 的 `backendIp` / `backendPort`（带备份）外，不修改游戏文件或客户配置。
- 启动器只支持手动打开，不保证所有 SPT 版本都能直接进入游戏。
- 只处理 `user\profiles` 下的 `.json`，不处理 mod、配置、注册表或其他目录。
- 6 位连接码不是强密码；它的定位是熟人小圈子 + 端口转发 / 内网穿透。

## English

Super Hell Save Bridge is a small Windows utility for Escape from Tarkov SPT/FIKA co-op groups. One executable contains both roles: the host receives teammates' profiles before a session and serves them back afterwards; the joining player uploads before playing and pulls the authoritative save back after the host ends the session. It includes connection-code authentication, SHA256 verification, atomic replace and a `.bak` backup before overwrite. Transport is **not encrypted**; use it over a private network, port forwarder or tunnel you control. Not affiliated with SPT or Battlestate Games.

Chinese and English are built as two separate executables from the same source: `dist\zh\超级地狱传.exe` and `dist\en\Super-Hell-Save-Bridge.exe`. The English build uses its own `%APPDATA%\Super Hell Save Bridge` config directory; it is not a runtime language switch inside one exe.

## License

MIT. See [LICENSE](LICENSE).
