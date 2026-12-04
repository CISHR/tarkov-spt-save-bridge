# 超级地狱传 · Super Hell Save Bridge

SPT / FIKA 联机存档摆渡工具：**一个 exe、两种角色、双向同步**。

开局前，客机把自己的存档传给主机；散场后，客机再从主机把联机进度拉回本机。主机只负责收档、保管和回传，不碰游戏内存，也不修改游戏文件。

> 非 SPT / FIKA 官方项目，与 Battlestate Games、SPT 团队无隶属关系。使用前请先备份自己的存档。

![欢迎页](docs/images/welcome.png)

![开服端](docs/images/host.png)

![客户端](docs/images/client.png)

## 它解决什么问题

FIKA 联机时，**权威进度在主机**。如果客机直接开自己的存档进服，容易出现「打完一局，客机进度没带回来」；如果主机直接把自己的存档发给客机，又可能把主机进度覆盖到客机身上。

这个工具把流程固定成两步：

1. **开局前**：客机上传本机存档 → 主机收齐后开服。
2. **散场后**：客机从主机拉取最新存档 → 覆盖本机旧档（自动留 `.bak`）。

主机端不需要手动找文件、改文件名或来回压缩。

## 一个 exe，两种角色

发布包只有一个 `超级地狱传.exe`。每次启动都会先打开欢迎页，选择「开服端」或「客户端」，选择后进入对应面板：

- **开服端**：选 profiles 目录、监听端口、连接码；点「开始接收」收档，再点「启动服务器」开服；打完后点「散场」一键切回传。
- **客户端（加入端）**：选本机 profiles、填主机地址和端口；需要连接码时打开「使用连接码」并填写，测试连通、上传、拉取。

欢迎页每次启动都会出现，选择只对本次运行生效；两端配置分段落保存，互不影响。

## 核心特性

- **双向同步**：上传（客机 → 主机）与回传（主机 → 客机）共用一套传输引擎。
- **连接码认证**：默认开启 6 位连接码，使用 HMAC 挑战应答，不在网络上明文发送连接码。
- **SHA256 完整性校验**：发送端算、接收端再算，不一致就拒绝落盘。
- **覆盖前备份**：同名存档被覆盖前保留一份 `.bak`；旧 `.bak` 会被最新一份替换。
- **原子替换**：先写 `.receiving` 临时文件，校验通过后再原子替换，避免写一半留下坏档。
- **默认只监听本机**：默认 `127.0.0.1:64542`，推荐配合 Tailscale / ZeroTier / WireGuard 等私人隧道使用。
- **进程互斥检测**：检测到 `EscapeFromTarkov.exe` 或 `SPT.Server.exe` 在跑时，拒绝开始传输，避免读到写一半的存档。
- **启动器联动（可选）**：加入端上传成功后可以自动打开 `SPT.Launcher.exe`；只打开启动器，不模拟点击「Start Game」。
- **配置不落在程序目录**：默认写到 `%APPDATA%\超级地狱传\config.ini`，exe 旁边保持干净；需要便携模式时，可在 exe 同目录放一个 `config.ini` 覆盖。
- **小窗口不裁切**：窗口按屏幕尺寸自适应；窗口被压小时右侧出现滚动条，日志和底部按钮仍然够得着。

## 安全模型（必读）

这不是「加密传输工具」，而是「给熟人小圈子用的存档摆渡工具」。

- 连接码解决的是「谁能连进来」，**不解决窃听**。传输内容没有 TLS 加密。
- **不要直接把端口暴露到公网**。公网使用时，请套一层私人隧道（Tailscale、ZeroTier、WireGuard、frp + TLS 等），并只把隧道地址给队友。
- 连接码是 6 位数字，设计目标是挡住误连和随手扫端口的人，不是对抗有算力的暴力破解。公网裸奔不在支持范围内。
- 只接收 `.json` 存档；收到后会做 JSON 结构校验，但**不会执行存档里的任何内容**。
- 接收端会校验文件名 / 玩家 ID / SHA256，路径穿越类文件名会被拒绝。
- 覆盖前默认留 `.bak`。即便如此，也建议主机和客机各自定期备份 `user\profiles`。
- 程序不采集遥测、不联网上报、不写注册表；日志只在本机界面显示。

更完整的威胁模型和部署检查表见 [SECURITY.md](SECURITY.md)。

## 快速开始

### 开服端

1. 关闭 SPT 服务器和游戏。
2. 打开 `超级地狱传.exe`，在欢迎页选择「开服端」。
3. 存档目录选到 `...\SPT_Runtime\user\profiles`。
4. 端口保持 `64542`；IP 默认 `127.0.0.1`（隧道用），局域网直连填 `0.0.0.0`。
5. 连接码会自动生成，点「复制」会把「连接码：xxxxxx」整段发给队友。
6. 点「开始接收」，进入收档状态。
7. 队友上传完、队伍表收齐后，点「启动服务器」。
8. 打完、队友退出后，点服务器旁边的「散场」；程序会关闭本次服务器并自动切到回传监听，让队友拉取。

### 客户端（加入端）

1. 关闭游戏。
2. 打开同一个 exe，在欢迎页选择「客户端」。
3. 存档目录选本机 `...\SPT_Runtime\user\profiles`。
4. 填主机地址、端口；需要连接码时打开「使用连接码」并填写，点「测试连通」。
5. 选自己的存档，点「上传存档（开局前）」。
6. 打完、主机点「散场」后，点「拉取存档（散场后）」。
7. 拉取成功后再开游戏。

### 主机地址怎么填

| 场景 | 填什么 |
| --- | --- |
| 同一台电脑测试 | `127.0.0.1` |
| 同一局域网 | 主机的局域网 IP，例如 `192.168.1.20` |
| 私人隧道 | 隧道给主机分配的地址，例如 `100.x.x.x` |
| 公网直连 | 不推荐；至少套 TLS 隧道，并限制来源 |

## 配置

默认路径：

```text
%APPDATA%\超级地狱传\config.ini
```

优先级：`HANCHUAN_CONFIG` 环境变量 > exe 同目录 `config.ini`（便携模式）> `%APPDATA%`。

主要段落：

```ini
[app]
role = host

[host]
profile_dir = D:\SPT\user\profiles
listen_port = 64542
bind_host = 127.0.0.1
server_path = D:\SPT\SPT.Server.exe
expected_players = 3
confirm_download = 1
auto_start_server = 0

[client]
profile_dir = D:\SPT\user\profiles
server_ip = 127.0.0.1
server_port = 64542
launcher_path = D:\SPT\SPT.Launcher.exe
auto_open_launcher = 0
use_connect_code = 1

[security]
connect_code = 482913
auth_enabled = 1
```

连接码会保存在本机配置里，方便下次直接使用；主机点「换一个」会更换当前连接码。客户端关闭「使用连接码」后不会发送连接码，下次打开仍按这个开关状态恢复。

## 从源码运行

要求：Windows 10/11、Python 3.10+（含 tkinter）。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m hanchuan.main
```

或者直接：

```powershell
python src\main.py
```

## 构建单文件 exe

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

产物：`dist\超级地狱传.exe`。构建脚本会把图标资源打进 onefile，程序运行时不依赖外部图片。

## 测试

```powershell
python -m unittest discover -s tests -v
```

当前测试覆盖：ping、错误连接码、上传新建、上传覆盖 + 备份、回传 + 本机备份、主机拒绝回传、模式不匹配、非法内容、缺失玩家 ID、路径穿越。

## 目录结构

```text
src/hanchuan/
  protocol.py      帧协议、SHA256、HMAC 挑战应答
  config.py        config.ini 读写与迁移
  profiles.py      存档扫描、校验、备份、原子替换
  winproc.py       Windows 进程检测
  transfer.py      上传 / 回传客户端 + 接收服务端
  ui/              tkinter 单窗口、双角色面板
tests/             核心传输测试
docs/              协议、说明书、路线图、截图
build.ps1          单文件 exe 构建
.github/workflows/ CI 与 Release
```

## 协议

帧格式、握手、动作、错误码见 [docs/protocol.md](docs/protocol.md)。

## 已知限制

- 仅支持 Windows；Linux/macOS 没有做进程检测和打包适配。
- 传输不加密；公网必须自行套隧道。
- 不做游戏内自动操作，不注入进程，不修改 FIKA / SPT 文件。
- 启动器联动只做到「打开启动器」，不保证所有 SPT 版本都支持命令行直接进游戏。
- 只处理 `user\profiles` 下的 `.json`；不处理mod、配置、注册表或其他目录。
- 6 位连接码不是强密码；它的定位是熟人小圈子 + 私人隧道。

## 常见问题

**连接被拒绝 / 超时？**
先确认主机点了「开始接收」、端口一致、隧道地址是主机侧分配的地址；本机防火墙需要放行对应端口。

**提示「两端程序版本不一致」？**
两端用同一个 release 的 exe，不要一新一旧混用。

**提示「存档内容与文件名不是同一个玩家」？**
选错文件了。客机要选自己 ID 对应的 `.json`，不要选别人的档。

**回传后本机旧档去哪了？**
同目录的 `玩家ID.json.bak`。只保留最近一份。

**为什么不做密码？**
这是熟人工具，密码会增加分发和记忆成本；连接码 + 私人隧道已经覆盖目标场景。需要更强认证时，请自己在隧道层做访问控制。

## English

Super Hell Save Bridge is a small Windows utility for SPT/FIKA co-op groups. It moves the authoritative `user/profiles` save from a joining player to the host before a raid, and pulls the updated save back after the session. One executable, two roles, connection-code authentication, SHA256 verification, atomic replace and a `.bak` backup before overwrite. It is **not** encrypted transport; use it over a private tunnel such as Tailscale, ZeroTier or WireGuard. Not affiliated with SPT or Battlestate Games.

## License

MIT. See [LICENSE](LICENSE).
