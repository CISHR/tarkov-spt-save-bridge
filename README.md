# 超级地狱传

**逃离塔科夫 SPT / FIKA 联机存档摆渡工具 · 一个 exe，开服端 / 加入端两种角色**

开局前，加入端把自己的存档传给主机；散场后，再从主机把联机进度拉回本机。程序只搬运 `user\profiles` 下的 JSON 存档，不注入游戏、不改 FIKA 文件，也不碰游戏内存。

> 非 SPT / FIKA 官方项目，与 Battlestate Games、SPT 团队无隶属关系。第一次使用前，请先手动备份自己的存档。

![启动选择页](docs/images/welcome.png)

## 它解决什么问题

逃离塔科夫 SPT / FIKA 联机时，权威进度在主机。加入端如果一直用自己的旧档，容易出现「打完一局，进度没带回来」；如果直接拿主机的档覆盖，又可能把主机进度错盖到别人身上。

程序把流程固定成两步：

```text
开局前：加入端存档  ──上传──▶  开服端 profiles
散场后：开服端 profiles  ──回传──▶  加入端存档
```

- 上传和回传都校验 SHA256，内容不对不会落盘。
- 覆盖同名存档前保留一份 `.bak`，只保留最近一份。
- 传输先写 `.receiving` 临时文件，校验通过后才原子替换。
- 默认使用 6 位连接码；连接码通过 HMAC 挑战应答验证，不在网络上明文发送。

## 启动：先选这次的角色

每次打开 `超级地狱传.exe`，都会先出现选择页。选择只对本次运行生效，下次启动还可以重新选；两端的配置分开保存。

- **开服端**：这台电脑负责收档、保管存档和启动 SPT 服务器。
- **加入端**：连朋友的开服端，开局前上传，散场后拉回。

---

## 开服端：从收档到开服

![开服端](docs/images/host.png)

开服端是整场联机的主机。所有队友的存档会先汇总到这台电脑，再由这台电脑启动 SPT 服务器。

### 1. 开始前

1. 完全关闭 `SPT.Server.exe`、FIKA 和游戏。
2. 打开 exe，在选择页点「进入开服端」。
3. 「存档目录」选到：

   ```text
   ...\SPT_Runtime\user\profiles
   ```

   选对后点「打开」，应该能看到一批 `<玩家ID>.json`。

4. 确认监听设置：

   - **端口**：默认 `64542`，加入端要填同一个端口。
   - **IP**：私人隧道用默认 `127.0.0.1`；同一局域网直连填 `0.0.0.0`。如果填的是樱花等隧道的节点公网地址，程序会用它生成复制连接，但实际只监听本机 `127.0.0.1`。
   - **蓝盾 / Radmin LAN**：主机 IP 填主机在蓝盾里的虚拟 IP（通常是 `26.x.x.x`），加入端填同一个虚拟 IP 和端口 `64542`。所有玩家要先加入同一个蓝盾网络；连不上时允许 `超级地狱传.exe` 通过 Windows 防火墙。
   - **连接码**：默认开启，程序会自动生成 6 位数字。点「复制连接」会把主机地址和 `连接码：xxxxxx` 一起复制，直接发给队友即可。地址按监听 IP 生成；如果使用端口转发或隧道，请把地址换成队友实际连接的主机地址。

### 2. 收队友的存档

1. 点「开始接收」，状态灯变绿，按钮变成「停止接收」。
   开始前会检查存档目录是否可写和磁盘剩余空间；端口不再提前拦截，交给实际监听时兜底。
2. 队友在加入端点「上传存档（开局前）」。
3. 每收到一份，「本次队伍」会增加一行：玩家 ID、昵称、状态、时间。
4. 等所有队友都显示「已上传」，再进入下一步。

不要在只收到一两个人的时候就开服。后面的人再上传时，主机已经在游戏里，容易连不进来。

### 3. 启动服务器

队友到齐后，点「启动服务器」：

- 程序会启动你填写的 `SPT.Server.exe`，并记住这个进程。
- 「开始接收」会暂时禁用，避免开服后还有人在写存档。
- 状态区会提示「服务器已启动 · 打完后点「散场」」。
- 如果服务器崩溃或被手动关闭，状态会变成「服务器已退出」，只提示，不会自动重启；可以重新启动，或直接点「散场」让队友拉取。

如果服务器不是本程序启动的，程序不会强行接管；请先手动关闭它，再按界面提示操作。

### 4. 散场与回传

打完后，先让所有队友退出游戏，再点「散场」：

1. 程序会询问是否关闭本次启动的 SPT 服务器。
2. 确认后关闭服务器，自动切换到回传监听。
3. 状态区会显示「回传中」；队友这时才能拉取存档。
4. 有人请求回传时，开服端会弹出确认框，显示对方 IP、玩家 ID 和文件大小。确认后才会发送。

队友全部拉取完成后，可以点「停止回传」，再关闭程序。

### 开服端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 开始接收 | 队友准备上传前 | 开始监听，接收加入端存档 |
| 停止接收 | 不想继续接收时 | 停止监听，回到未开始状态 |
| 启动服务器 | 队友全部上传后 | 启动 `SPT.Server.exe`，准备开服 |
| 散场 | 游戏结束、队友退出后 | 关闭本次服务器，切换到回传 |
| 复制连接 | 需要发地址和连接码时 | 复制主机地址与 `连接码：xxxxxx` |
| 换一个 | 想更换本次连接码时 | 生成新的 6 位连接码 |

---

## 加入端：开局上传，散场拉回

![加入端](docs/images/client.png)

加入端和开服端是**同一个 exe**，不需要另外下载客户端。

### 1. 准备本机存档

1. 完全退出游戏。
2. 打开 exe，在选择页点「进入客户端」。
3. 「存档目录」选本机的：

   ```text
   ...\SPT_Runtime\user\profiles
   ```

4. 点「刷新」，在「存档文件」下拉框里选择自己的那一份。
5. 下方会显示玩家昵称、玩家 ID、大小和最后修改时间，确认没有选错人。

「启动器（可选）」只用于手动打开 `SPT.Launcher.exe`。填好路径后点「打开」即可，程序不会自动点 Start Game。

### 2. 连主机

1. 「服务器 IP」填主机地址：

   - 同一台电脑测试：`127.0.0.1`
   - 同一局域网：主机的局域网 IP，例如 `192.168.1.20`
   - 私人隧道：隧道分配给主机的地址，例如 `100.x.x.x`

2. 「端口」填主机使用的端口，默认 `64542`。
3. 如果主机启用了连接码，打开「使用连接码」并填入主机发来的 6 位数字；主机没启用时，把滑块关掉。
4. 点「测试连通」：

   - 绿色「连通正常」：按钮会按主机当前状态亮起，主机收档时只能上传，散场后只能拉取。
   - 红色「连通失败」：看日志里的原因，常见是主机没点「开始接收」、端口不一致、隧道没通或连接码错误。

改变 IP、端口或连接码后，程序会自动把上传 / 拉取按钮置灰，需要重新测试连通。

### 3. 开局前上传

1. 确认游戏已经退出。
2. 点「上传存档（开局前）」。
3. 核对弹窗里的玩家 ID、文件大小和目标主机。
4. 确认后等待进度完成。
5. 看到「上传成功」后，通知开服端：可以启动服务器了。

### 4. 散场后拉取

1. 等开服端点「散场」，状态区进入回传模式。
2. 完全退出游戏。
3. 点「拉取存档（散场后）」。
4. 程序会先显示主机存档的大小和修改时间，并和本机旧档对比。
5. 确认后开始拉取；完成后提示「拉取成功」。
6. 这时再启动游戏，使用刚拉回来的进度。

本机旧档会保留为：

```text
<玩家ID>.json.bak
```

只保留最近一份。重要进度建议自己再复制一份到其他目录。

### 加入端按钮速查

| 按钮 | 什么时候点 | 结果 |
| --- | --- | --- |
| 测试连通 | 填完 IP / 端口 / 连接码后 | 探测主机是否在线，不传输存档 |
| 上传存档（开局前） | 主机已开始接收、游戏已退出 | 把本机存档传到主机 |
| 拉取存档（散场后） | 主机已散场、游戏已退出 | 把主机存档拉回本机 |
| 取消 | 传输进行中 | 请求中断当前传输 |
| 打开 | 填好启动器路径后 | 手动打开 `SPT.Launcher.exe` |

---

## 连接码与地址

连接码解决的是「谁能连进来」，不是传输加密。程序默认只监听本机，适合套一层私人隧道使用。

| 使用场景 | 开服端 IP | 加入端服务器 IP | 说明 |
| --- | --- | --- | --- |
| 同一台电脑测试 | `127.0.0.1` | `127.0.0.1` | 只用于本机验证 |
| 同一局域网 | `0.0.0.0` | 主机的局域网 IP | 防火墙需放行端口 |
| Tailscale / ZeroTier / WireGuard | `127.0.0.1` | 隧道分配给主机的地址 | 推荐方式 |
| 公网直连 | 不推荐 | 不推荐 | 至少套 TLS 隧道并限制来源 |

连接码默认开启。开服端点「换一个」会更换本局连接码；加入端关闭「使用连接码」后不会发送连接码，如果主机仍启用连接码，连通会被拒绝。

## 安全与备份

- **不要把 `64542` 直接暴露到公网。** 使用 Tailscale、ZeroTier、WireGuard 或带 TLS 的隧道，并只把地址发给本次一起玩的人。
- 6 位连接码用于挡住误连和随手扫端口的人，不是强密码；不要在公网裸奔。
- 传输没有 TLS 加密，安全性由私人隧道负责。
- 覆盖前默认保留 `.bak`；程序退出或异常中断后，下次开始接收会清理残留的 `.receiving` 临时文件。
- 只处理 `user\profiles` 下的 `.json`；不会执行存档里的内容，也不会写注册表或上报遥测。
- 第一次使用建议先拿一份不重要的存档演练，确认上传、回传和 `.bak` 都符合预期。

## 常见问题

**连接被拒绝或超时？**

先确认开服端点过「开始接收」、两边端口一致、加入端填的是主机侧地址；隧道场景不要填成自己的 `127.0.0.1`。

**提示「两端程序版本不一致」？**

两边使用同一个 Release 的 exe，不要一新一旧混用。

**上传成功，但开服后队友进不来？**

确认所有队友都已经上传完再点「启动服务器」；再检查主机防火墙、隧道端口映射和 FIKA 人数配置。

**拉取后进度没变？**

确认拉取的是主机散场后的存档，且拉取前游戏已经退出；查看 `.bak` 时间，确认覆盖确实发生。

**为什么没有账号密码？**

这是熟人小圈子工具。连接码 + 私人隧道已经覆盖目标场景；需要更强认证时，在隧道层做访问控制。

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

`use_connect_code` 是加入端自己的开关；`auth_enabled` 是开服端的开关。旧版配置里已经不用的字段会被忽略，并在下次保存时清理。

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
  transfer.py      上传 / 回传客户端 + 接收服务端
  ui/              tkinter 单窗口、双角色面板
tests/             核心传输测试
docs/              协议、使用说明、路线图和界面截图
build.ps1          中英文单文件 exe 构建
.github/workflows/ CI 与 Release
```

## 已知限制

- 仅支持 Windows；没有做 Linux/macOS 的进程检测和打包适配。
- 传输不加密；公网使用必须自行套隧道。
- 不做游戏内自动操作，不注入进程，不修改 FIKA / SPT 文件。
- 启动器只支持手动打开，不保证所有 SPT 版本都能直接进入游戏。
- 只处理 `user\profiles` 下的 `.json`，不处理 mod、配置、注册表或其他目录。
- 6 位连接码不是强密码；它的定位是熟人小圈子 + 私人隧道。

## English

Super Hell Save Bridge is a small Windows utility for Escape from Tarkov SPT/FIKA co-op groups. One executable contains both roles: the host receives teammates' profiles before a session and serves them back afterwards; the joining player uploads before playing and pulls the authoritative save back after the host ends the session. It includes connection-code authentication, SHA256 verification, atomic replace and a `.bak` backup before overwrite. Transport is **not encrypted**; use it over a private tunnel such as Tailscale, ZeroTier or WireGuard. Not affiliated with SPT or Battlestate Games.

Chinese and English are built as two separate executables from the same source: `dist\zh\超级地狱传.exe` and `dist\en\Super-Hell-Save-Bridge.exe`. The English build uses its own `%APPDATA%\Super Hell Save Bridge` config directory; it is not a runtime language switch inside one exe.

## License

MIT. See [LICENSE](LICENSE).
