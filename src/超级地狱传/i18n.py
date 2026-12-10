# -*- coding: utf-8 -*-
"""编译期界面语言。

中文源码保持原样；构建英文版时由 build.ps1 把 BUILD_LANG 改成 "en"。
运行时不提供语言切换，避免一个 exe 里塞两套界面。
"""

from __future__ import annotations

import re

BUILD_LANG = "zh"

# 中文原文 -> 英文。静态界面、弹窗标题/正文、服务端返回的固定提示都走这张表。
EN: dict[str, str] = {
    # 品牌与角色
    "超级地狱传": "Super Hell Save Bridge",
    "SPT 存档摆渡": "SPT Save Bridge",
    "选择角色 · 超级地狱传": "Choose Role · Super Hell Save Bridge",
    "选择本次使用的角色：开服端负责整场服务器，客户端用于加入他人服务器。":
        "Choose this session's role: Host runs the server; Client joins another host's server.",
    "请选择本次使用的角色：开服端负责整场服务器，客户端用于加入他人服务器。":
        "Choose this session's role: Host runs the server; Client joins another host's server.",
    "开服端": "Host",
    "客户端": "Client",
    "在本机开启服务器": "Run the server on this PC",
    "接收队友存档、启动服务器，并在散场后回传存档":
        "Receive teammates' saves, start the server, and return them after the match",
    "收齐队友存档": "Collect saves",
    "启动 SPT 服务器": "Start SPT server",
    "散场后回传存档": "Return after match",
    "进入开服端": "Enter Host",
    "加入他人的服务器": "Join another host's server",
    "开局前上传本机存档，散场后拉取最新存档":
        "Upload your local save first, download the latest after the match",
    "开局前上传": "Upload first",
    "散场后拉取": "Download after",
    "覆盖前自动备份": "Auto .bak backup",
    "进入客户端": "Enter Client",
    "存": "S",
    "·  收齐队友存档\n·  启动 SPT 服务器\n·  散场后回传存档":
        "•  Collect saves\n•  Start SPT server\n•  Return after match",
    "·  开局前上传\n·  散场后拉取\n·  覆盖前自动备份":
        "•  Upload first\n•  Download after\n•  Auto .bak backup",

    # 通用
    "存档文件": "Save file",
    "存档目录": "Save folder",
    "服务器": "server",
    "服务器路径": "Server path",
    "服务器 IP": "Server IP",
    "服务器程序路径": "Server program path",
    "监听 IP": "Listen IP",
    "对外地址": "Advertised address",
    "留空则使用监听地址": "Leave blank to use listen address",
    "主机地址": "Host address",
    "启动器": "Launcher",
    "启动器路径": "Launcher path",
    "启动器路径（可选）": "Launcher path (optional)",
    "启动器（可选）": "Launcher (optional)",
    "监听端口": "Listen port",
    "连接码": "Connection code",
    "连接码：": "Connection code: ",
    "使用连接码": "Use connection code",
    "端口": "Port",
    "日志": "Log",
    "玩家": "player",
    "玩家 ID": "Player ID",
    "昵称": "Nickname",
    "状态": "Status",
    "时间": "Time",
    "刷新": "Refresh",
    "浏览…": "Browse…",
    "打开": "Open",
    "取消": "Cancel",
    "未知": "unknown",
    "未命名": "Unnamed",
    "覆盖": "overwrite",
    "新建": "new",
    "收档": "Collecting",
    "回传": "Returning",
    "接收": "Receiving",
    "上传": "Upload",
    "拉取": "Download",
    "连接": "Connection",
    "主机": "Host",
    "已连接": "Connected",
    "主机正在收档，可以上传": "the host is collecting; you can upload",
    "主机已散场，可以拉取": "the host has wrapped up; you can download",
    "队友": "teammates",
    "本次队伍": "This session",
    "运行状态": "Status",
    "监听与存档": "Listen & saves",
    "存档与连接": "Save & connection",

    # 开服端
    " 监听与存档 ": " Listen & saves ",
    " 运行状态 ": " Status ",
    " 本次队伍 ": " This session ",
    " 启动器（可选） ": " Launcher (optional) ",
    " 存档与连接 ": " Save & connection ",
    "未开始接收": "Not receiving",
    "开始接收": "Receiving",
    "停止接收": "Stop",
    "停止收档": "Stop collecting",
    "已停止收档": "Collecting stopped",
    "收档中": "Collecting",
    "启动服务器": "Start server",
    "散场": "Wrap up",
    "停止回传": "Stop",
    "已收 0 份": "0 saves received",
    "换一个": "New",
    "复制连接": "Copy",
    "连接地址：": "Address: ",
    " 本机监听 ": " Local listening ",
    "本地端口：": "Local port: ",
    "队友要连你：先开隧道，把隧道地址告诉他":
        "For teammates to join: start a tunnel and give them the tunnel address",
    "连接码：未启用": "Connection code: disabled",
    "没有可用的连接地址。请填写“对外地址”，或检查监听 IP。":
        "No usable connection address. Fill in the advertised address or check the listen IP.",
    "没有可用地址": "No usable address",
    "请填写“对外地址”，或检查监听 IP 是否是有效的 IPv4/IPv6 地址。":
        "Fill in the advertised address, or check that the listen IP is a valid IPv4/IPv6 address.",
    "连接信息已复制到剪贴板（地址 + 连接码）":
        "Connection details copied (address + code)",
    "无法写入剪贴板：": "Could not write to clipboard: ",
    "复制失败": "Copy failed",
    "端口有误": "Invalid port",
    "监听端口必须是 1-65535 之间的数字。":
        "Listen port must be a number from 1 to 65535.",
    "端口必须是 1-65535 之间的数字。":
        "Port must be a number from 1 to 65535.",
    "连接码为空": "Connection code is empty",
    "请先生成或填写连接码。": "Generate or enter a connection code first.",
    "存档目录无效": "Invalid save folder",
    "请先选择存在的 SPT profiles 目录。":
        "Choose an existing SPT profiles folder first.",
    "请先关闭 SPT 服务器": "Close the SPT server first",
    "存档目录不可写": "Save folder is not writable",
    "无法在存档目录写入测试文件：\n": "Could not create a test file in the save folder:\n",
    "磁盘空间不足": "Low disk space",
    "仍要开始收档吗？": "Start collecting anyway?",
    "服务器路径无效": "Invalid server path",
    "服务器程序路径无效": "Invalid server program path",
    "服务器程序不可读": "Server program is not readable",
    "请先选择 SPT.Server.exe。": "Choose SPT.Server.exe first.",
    "服务器不可读": "Server file is not readable",
    "无法读取服务器程序：\n": "Could not read the server program:\n",
    "服务器已在运行": "Server already running",
    "启动失败": "Start failed",
    "无法启动服务器：": "Could not start the server: ",
    "监听失败": "Listen failed",
    "监听失败：": "Listen failed: ",
    "已停止接收": "Receiving stopped",
    "已停止回传": "Return mode stopped",
    "回传中": "Serving",
    "接收中": "Receiving",
    "服务器已启动 · 打完后点「散场」":
        "Server started · click \"Wrap up\" after the match",
    "服务器已启动；打完后点「散场」，队友即可拉取存档":
        "Server started. Click \"Wrap up\" after the match so teammates can download.",
    "服务器已退出；可重新启动，或点「散场」让队友拉取":
        "Server exited. Restart it, or click \"Wrap up\" to let teammates download.",
    "已进入散场回传，队友可以拉取存档":
        "Return mode is active; teammates can download.",
    "已回传": "Returned",
    "已上传": "Uploaded",
    "回传请求": "Download request",
    "确认散场": "Confirm wrap-up",
    "将关闭本程序启动的 SPT 服务器，并切换到回传模式。\n请确认队友已经退出游戏。\n\n确定散场？":
        "This closes the SPT server started by this app and switches to return mode.\n"
        "Make sure teammates have exited the game.\n\nWrap up now?",
    "服务器还在运行": "Server still running",
    " 仍在运行。\n请先手动完全关闭服务器，再点「散场」。":
        " is still running.\nClose the server manually before clicking \"Wrap up\".",
    "SPT 服务器已退出（退出码 ": "SPT server exited (code ",
    "），未自动重启": "); not restarted automatically",
    "服务器已退出（代码 ": "Server exited (code ",
    "）· 可重新启动或散场": ") · restart or wrap up",
    "，等待其他队友或启动服务器":
        ", waiting for other teammates or start the server",
    "已回传 ": "Returned ",
    "，可以关闭程序": ", you can close the app",
    "已收 ": "Received ",
    " 份": " saves",
    " 请求拉取玩家 ": " requests save for player ",
    " 的存档\n大小：": "\nSize: ",
    "\n\n是否允许？": "\n\nAllow?",

    # 客户端
    "未识别到存档文件": "No save files found",
    "尚未检测连通": "Not tested",
    "测试连通": "Test",
    "拉取存档（散场后）": "Download save",
    "上传存档（开局前）": "Upload save",
    "连接参数已改变，请重新测试":
        "Connection settings changed; test again",
    "地址为空": "Address is empty",
    "请填写服务器 IP 或域名。": "Enter the server IP or hostname.",
    "请填写主机地址（IP 或域名）。": "Enter the host address (IP or hostname).",
    "正在测试连通…": "Testing connection…",
    "开始测试连通 ": "Testing connection to ",
    "（仅探测，不传输存档）": " (probe only; no save transfer)",
    "连通正常 · 主机正在收档，可以上传":
        "Connected · host is collecting saves; upload available",
    "连通正常 · 主机已散场，可以拉取":
        "Connected · host is serving saves; download available",
    "连通正常": "Connected",
    "连通正常，可以上传或拉取": "Connected; upload or download available",
    "连通失败：": "Connection failed: ",
    "主机已切换到回传模式，可以拉取存档":
        "Host switched to return mode; download is available",
    "主机已切回收档模式，可以上传存档":
        "Host switched to receive mode; upload is available",
    "主机模式已变化": "Host mode changed",
    "没有存档": "No save selected",
    "请先选择要上传的存档文件。": "Choose a save file to upload first.",
    "请先选择本机对应的玩家存档。": "Choose the matching local save first.",
    "游戏还在运行": "Game is still running",
    "检测到 ": "Detected ",
    "。请完全退出游戏后再上传，避免存档写一半。":
        ". Exit the game completely before uploading.",
    "。请完全退出游戏后再拉取，避免覆盖正在使用的存档。":
        ". Exit the game completely before downloading.",
    "上传成功": "Upload complete",
    "上传成功：": "Upload complete: ",
    "存档已上传并校验通过。\n\n通知主机：等队友到齐后再启动 FIKA。":
        "The save was uploaded and verified.\n\nTell the host to start FIKA after everyone is ready.",
    "上传成功，通知主机启动服务器":
        "Upload complete. Tell the host to start the server.",
    "上传失败": "Upload failed",
    "上传失败：": "Upload failed: ",
    "已取消上传": "Upload cancelled",
    "拉取成功": "Download complete",
    "拉取成功：": "Download complete: ",
    "主机存档已拉回并通过校验。\n":
        "The host save was downloaded and verified.\n",
    "本机旧档已备份：": "Local backup: ",
    "\n现在可以离线单机游玩。": "\nYou can now play offline.",
    "拉取成功，可以单机游玩": "Download complete; ready for offline play.",
    "拉取失败": "Download failed",
    "拉取失败：": "Download failed: ",
    "已取消拉取": "Download cancelled",
    "启动器路径无效": "Invalid launcher path",
    "请先选择有效的 SPT.Launcher.exe。":
        "Choose a valid SPT.Launcher.exe first.",
    "打开失败": "Open failed",
    "无法打开启动器：": "Could not open the launcher: ",
    "已打开启动器：": "Launcher opened: ",
    "正在取消当前传输…": "Cancelling the current transfer…",
    "玩家：": "Player: ",
    "ID：": "ID: ",
    "最后修改": "Last modified",
    "（跳过 ": " (skipped ",
    " 个）": ")",
    "有 ": "Skipped ",
    " 个文件不是合法存档，已跳过": " invalid save files",

    # 选择文件对话框
    "选择 SPT 存档目录（...\\user\\profiles）":
        "Choose SPT save folder (...\\user\\profiles)",
    "选择 SPT.Server.exe": "Choose SPT.Server.exe",
    "选择 SPT.Launcher.exe": "Choose SPT.Launcher.exe",
    "可执行文件": "Executables",
    "所有文件": "All files",

    # 弹窗
    "确认上传存档": "Confirm upload",
    "请核对要上传的存档": "Check the save to upload",
    "确认后覆盖主机同名存档，主机旧档会被替换；主机会保留一份 .bak。":
        "This overwrites the host's save with the same name; the host keeps a .bak backup.",
    "游戏昵称": "Game nickname",
    "文件大小": "File size",
    "目标主机": "Target host",
    "确认上传": "Upload",
    "确认拉取存档": "Confirm download",
    "确认从主机拉取这份存档": "Download this save from the host",
    "本机存档比主机新。继续拉取会用主机档覆盖本机档，先确认没有单机进度。":
        "Your local save is newer than the host's. This will overwrite it; "
        "make sure you have no solo progress to keep.",
    "拉取会覆盖本机同名存档；程序会先保留一份 .bak。":
        "This overwrites your local save with the same name; a .bak backup is kept first.",
    "拉取会覆盖本机同名存档；程序会先留快照和 .bak。":
        "This overwrites your local save with the same name; a snapshot and .bak are kept first.",
    "本机档较新，未覆盖；主机档另存为 ":
        "Local save is newer; it was not overwritten; host save stored as ",
    "本机存档": "Local save",
    "主机存档": "Host save",
    "（未读取到）": "(not readable)",
    "（本机没有同名档）": "(no local save with this ID)",
    "确认拉取": "Download",

    # 应用级
    "先收齐队友存档，再启动服务器":
        "Collect teammates' saves first, then start the server",
    "开局前上传，散场后拉回":
        "Upload before the match; download after",
    "正在传输": "Transfer in progress",
    "当前传输还没结束，确定退出？":
        "A transfer is still running. Quit anyway?",
    "配置保存失败": "Failed to save settings",
    "设置没能写入磁盘：": "Could not write settings to disk: ",
    "程序启动失败：": "The program failed to start: ",

    # 传输错误 / 结果
    "连接超时：对面没开监听、隧道没通，或 IP/端口不对":
        "Connection timed out: host is not listening, the tunnel is down, or the IP/port is wrong",
    "连接被拒绝：对面程序未启动，或端口不对":
        "Connection refused: the host app is not running, or the port is wrong",
    "地址解析失败，请检查 IP / 域名":
        "Address lookup failed; check the IP/domain",
    "网络错误：": "Network error: ",
    "对方响应格式不对": "Unexpected response from host",
    "对方没有返回挑战随机数": "Host did not return a challenge nonce",
    "对方启用了连接码，请先填写连接码":
        "Host requires a connection code; enter it first",
    "对方拒绝了连接": "Host rejected the connection",
    "本地存档文件不存在": "Local save file not found",
    "存档大小超出限制": "Save file is too large",
    "读取本地存档失败：": "Failed to read local save: ",
    "玩家 ID 格式不合法": "Invalid player ID",
    "本机存档目录不存在": "Local save folder does not exist",
    "对面返回的元信息不合法": "Host returned invalid save metadata",
    "对面发来的文件长度不对": "Host sent a file with an unexpected size",
    "SHA256 不一致，文件可能损坏；本机旧档未动":
        "SHA256 mismatch; the file may be corrupt. The local save was not changed.",
    "两端程序版本不一致，请使用同一版本的超级地狱传":
        "The two apps have different versions; use the same version of Super Hell Save Bridge",
    "对面不是本程序（地址或端口可能填错）":
        "That is not this app (wrong address or port?)",
    "接收端处理失败，请查看主机日志":
        "The host failed to process the request; check the host log",
    "未知的请求类型": "Unknown request type",
    "握手顺序不对": "Unexpected handshake order",
    "玩家 ID 在握手中被改动": "Player ID changed during the handshake",
    "连接码错误": "Incorrect connection code",
    "连接码错误，已拒绝": "Incorrect connection code; rejected",
    "对面连接数过多，请稍后再试":
        "Host has too many connections; try again later",
    "对面当前是回传模式，不接收上传":
        "Host is in return mode and is not accepting uploads",
    "对面当前是收档模式，不提供回传":
        "Host is in collect mode and is not serving downloads",
    "文件名或玩家 ID 非法": "Invalid file name or player ID",
    "文件大小非法": "Invalid file size",
    "哈希格式非法": "Invalid hash format",
    "文件名与玩家 ID 不一致": "File name and player ID do not match",
    "接收端未配置有效的存档目录":
        "The receiving side has no valid save folder",
    "正在接收其他存档，请稍后再试":
        "Another save is being received; try again later",
    "这名玩家的存档正在接收中，请稍后再试":
        "This player's save is being received; try again later",
    "本机没有这个玩家的存档": "No save for this player on the host",
    "存档大小异常": "Invalid save size",
    "主机拒绝了这次回传": "Host declined this download",
    "客户端没有准备好接收": "Client was not ready to receive",
    "回传完成": "Return complete",
    "文件帧长度不对": "File frame has an unexpected size",
    "SHA256 不一致，存档可能已损坏，本机未写入":
        "SHA256 mismatch; the save may be corrupt and was not written",
    "接收成功 · ": "Received · ",
    " · 玩家 ": " · player ",
    "回传成功 · ": "Return complete · ",
    " · ": " · ",
    "接收端异常：": "Receiver error: ",
    "处理冲突": "Resolve conflicts",
    "导出诊断": "Export diagnostics",
    "保存诊断报告": "Save diagnostics report",
    "诊断报告已保存": "Diagnostics report saved",
    "导出失败": "Export failed",
    "发现新版本 ": "New version available: ",
    "，点击查看": " — click to view",
    "已是最新版本": "Up to date",
}

# 动态文本（f-string）不会命中上面的完整键；用这些短语做二次替换。
# 顺序很重要，长短语在前，避免被短词拆坏。

# 这些是校验、协议和日志里出现的短句；放在完整界面表之后补足。
EN.update({
    "存档文件过大": "Save file is too large",
    "存档根节点不是对象": "Save root is not an object",
    "不是 SPT 玩家存档（缺 info / characters）":
        "Not an SPT player save (missing info / characters)",
    "存档缺少玩家 ID": "Save has no player ID",
    "存档内容与文件名不是同一个玩家":
        "Save content and file name refer to different players",
    "存档不是合法 JSON：": "Save is not valid JSON: ",
    "协议头过长": "Protocol header is too long",
    "数据包过大": "Packet is too large",
    "协议头长度异常": "Invalid protocol header length",
    "控制帧不应携带数据": "Control frame must not carry data",
    "协议头不是对象": "Protocol header is not an object",
    "文件大小超出协议限制": "File size exceeds protocol limit",
    "连接被对方关闭": "Connection closed by peer",
    "传输已取消": "Transfer cancelled",
    "文件长度不足": "File is shorter than expected",
    " 连通测试通过": " connection test passed",
    "玩家 ID 非法": "Invalid player ID",
    " 开始回传 ": " serving ",
    " 开始接收 ": " receiving on ",
    "清理残留临时文件 ": "Cleaned up ",
    " 个（*.receiving）": " leftover temp files (*.receiving)",
    "本机 ": "This PC's ",
    " 正在运行，上传/回传前请先关闭 SPT 服务器 / FIKA":
        " is running; close the SPT server / FIKA before uploading or returning",
    " 正在运行，请关闭 SPT 服务器 / FIKA 后重试":
        " is running; close the SPT server / FIKA and retry",
    " 正在运行，请关闭 SPT 服务器 / FIKA 后再回传":
        " is running; close the SPT server / FIKA before returning",
    " 请求回传 ": " requested return for ",
    "，已拒绝": ", declined",
    " 取消了回传 ": " cancelled return for ",
    " 处理失败：": " handling failed: ",
    " 哈希不一致，未写入": " hash mismatch; not written",
    " 内容校验失败：": " content validation failed: ",
    "开始上传 ": "Uploading ",
    "请求回传 ": "Requesting return for ",
    "，正在获取主机元信息…": ", fetching host metadata…",
    "连通正常：主机正在收档，可以上传":
        "Connected: host is collecting saves; upload available",
    "连通正常；主机正在收档，可以上传":
        "Connected; host is collecting saves; upload available",
    "连通正常：主机已散场，可以拉取":
        "Connected: host is serving saves; download available",
    "连通正常；主机已散场，可以拉取":
        "Connected; host is serving saves; download available",
    "打开启动器失败：": "Failed to open launcher: ",
    "未知错误": "unknown error",
    "，旧档备份到 ": ", old save backed up to ",
    "界面处理异常：": "UI error: ",
    "模式）": " mode)",
    "停止": "Stop",
    "已启动服务器：": "Server started: ",
    "存档目录所在磁盘只剩 ": "Only ",
    "，可能不足以接收存档。\n\n仍要开始接收吗？":
        " remains on the save folder's disk; this may not be enough.\n\nStart receiving anyway?",
    "，可能不足以接收存档。\n\n仍要开始收档吗？":
        " remains on the save folder's disk; this may not be enough.\n\nStart collecting anyway?",
    "，可能不足以完成收档。\n\n仍要开始收档吗？":
        " remains on the save folder's disk; this may not be enough.\n\nStart collecting anyway?",
    " 正在运行。\n接收/回传与 FIKA 互斥，请先关闭服务器。":
        " is running.\nReceiving/return is mutually exclusive with FIKA; close the server first.",
    "IP 有误": "Invalid IP",
    "请输入有效的 IPv4 或 IPv6 地址，例如 127.0.0.1、0.0.0.0 或 ::。":
        "Enter a valid IPv4 or IPv6 address, such as 127.0.0.1, 0.0.0.0, or ::.",
    "，不需要重复启动。": ", so no restart is needed.",
    " 无法监听：": " could not listen: ",
    " 不是本机地址，实际绑定 127.0.0.1；连接信息仍使用 ": " is not a local address; binding 127.0.0.1; connection info still uses ",
    "开始回传": "Serving",
    "端口 ": "Port ",
    "拒绝访问": "access denied",
    "系统找不到指定的文件": "the system cannot find the file specified",
    "系统找不到指定的路径": "the system cannot find the path specified",
    "另一个程序正在使用此文件": "the file is in use by another process",

    # 零注意力界面
    " 一键联机 ": " One-click join ",
    " 一键开服 ": " One-click host ",
    " 主机发来的连接信息（可选） ": " Connection details from host (optional) ",
    " 存档与连接（高级） ": " Save & connection (advanced) ",
    " 监听与存档（高级） ": " Listen & saves (advanced) ",
    " 把这段发给队友 ": " Send this to teammates ",
    "我的存档": "My save",
    "连接主机": "Connect to host",
    "先选择一个存档": "Choose a save first",
    "上传我的存档": "Upload my save",
    "已上传，等主机开服": "Uploaded · waiting for host",
    "拉取最新存档": "Download latest save",
    "已拉取，可以进游戏": "Downloaded · ready to play",
    "等待主机准备好": "Waiting for host",
    "正在传输…": "Transferring…",
    "使用这段信息": "Use this info",
    "仅测试连接": "Test only",
    "手动上传": "Manual upload",
    "手动拉取": "Manual download",
    "开始收档": "Start collecting",
    "散场并回传": "Wrap up & serve",
    "等待队友拉取": "Waiting for teammates",
    "复制给队友": "Copy for teammates",
    "显示高级设置 ▸": "Show advanced ▸",
    "收起高级设置 ▴": "Hide advanced ▴",
    "显示日志 ▸": "Show log ▸",
    "收起日志 ▾": "Hide log ▾",
    "程序会自动判断该上传还是拉取；你只需要选存档，然后点下面的大按钮。":
        "The app decides whether to upload or download. Pick a save, then press the big button.",
    "点下面的大按钮开始收档；队友上传完，再点同一个按钮启动服务器。":
        "Press the big button to start collecting. After teammates upload, press it again to start the server.",
    "还没有连接主机": "Not connected to host",
    "没有存档": "No save",
    "请先选择要上传的存档文件。": "Choose the save you want to upload first.",
    "请先选择本机对应的玩家存档。": "Choose the matching local save first.",
    "没找到存档，先点「刷新」": "No save found. Click Refresh first.",
    "如果一直找不到，打开「高级设置」重新选 profiles 文件夹。":
        "If it still cannot find one, open Advanced and choose the profiles folder.",
    "主机还没准备好，等它点「开始收档」":
        "Host is not ready yet. Wait for it to click Start collecting.",
    "没认出地址。把主机发来的整段文字原样粘进来，不要只粘一半。":
        "Could not find an address. Paste the host's whole message, not just half of it.",
    "已识别主机 ": "Host found: ",
    "。请点击下方主按钮继续。": ". Click the main button below to continue.",
    "未能识别地址。请将主机发送的完整连接信息粘贴到此处。":
        "Could not find an address. Paste the host's full connection details here.",
    "。点下面的大按钮即可。": ". Press the big button below.",
    "从粘贴内容识别连接：": "Connection parsed from pasted text: ",
    "连接信息变了，点大按钮重新连接":
        "Connection details changed. Press the big button to reconnect.",
    "端口不对。点「使用这段信息」重新粘一次主机发的内容。":
        "Wrong port. Click Use this info and paste the host's message again.",
    "还没有主机地址。把主机发来的连接信息粘到下面。":
        "No host address yet. Paste the host's connection details below.",
    "正在连接主机…": "Connecting to host…",
    "连上了 · 主机正在收档，可以上传": "Connected · host is collecting; you can upload",
    "连上了 · 主机已散场，可以拉取": "Connected · host is serving; you can download",
    "连上了 · 等主机选好模式": "Connected · waiting for host mode",
    "主机已切换到回传模式，现在可以拉取":
        "Host switched to return mode; download is available now.",
    "主机已切回收档模式，现在可以上传":
        "Host switched back to collecting; upload is available now.",
    "上传成功 · 等主机开服": "Upload complete · wait for host to start",
    "已取消上传": "Upload cancelled",
    "上传没成功。先点大按钮重试；还不行让主机看日志。":
        "Upload failed. Press the big button to retry; if it keeps failing, ask the host to check the log.",
    "本机存档比主机新，已把主机档另存一份":
        "Your local save is newer; the host's save was stored separately",
    "你的本机进度没有被动。主机档已另存，想用主机档再打开高级设置手动处理。":
        "Your local progress was not touched. The host's save is stored separately; use Advanced if you want it.",
    "拉取成功 · 可以进游戏": "Download complete · ready to play",
    "存档已拉回并通过校验，可以离线单机游玩。":
        "The save was downloaded and verified. You can play offline now.",
    "已取消拉取": "Download cancelled",
    "拉取没成功。本机旧档没动，点大按钮重试。":
        "Download failed. Your old save was not touched. Press the big button to retry.",
    "服务器运行中 · 打完后点「散场并回传」":
        "Server running · press Wrap up & serve after the match",
    "服务器已经开了。让队友进游戏；打完后你点上面的大按钮散场。":
        "The server is running. Let teammates join; press the big button to wrap up after the match.",
    "已经散场，等队友点「拉取最新存档」。":
        "Return mode is active. Wait for teammates to click Download latest save.",
    "已复制。把这段原样发给队友，他们粘进客户端就行。":
        "Copied. Send it to teammates and let them paste it into the client.",
    "先在高级设置里填好监听端口。": "Set a valid listen port in Advanced first.",
    "先在高级设置里生成连接码。": "Generate a connection code in Advanced first.",
    "自动找到服务器：": "Server found automatically: ",
    "自动找到存档目录：": "Save folder found automatically: ",

    # 正式化引导文案与通用网络表述
    " 主机连接信息（可选） ": " Host connection details (optional) ",
    " 连接信息（发给队友） ": " Connection details (for teammates) ",
    "本机存档": "Local save",
    "尚未识别到存档文件": "No save files found yet",
    "尚未连接主机": "Not connected to host",
    "应用连接信息": "Apply details",
    "复制连接信息": "Copy details",
    "请选择本机存档，然后点击下方主按钮。程序将根据主机状态自动执行上传或拉取。":
        "Select a local save, then click the main button below. The app will automatically upload or download based on the host's state.",
    "请点击下方主按钮开始接收存档；待队友上传完成后，再次点击该按钮启动服务器。":
        "Click the main button below to start receiving saves. After teammates finish uploading, click it again to start the server.",
    "请点击下方主按钮开始收档；待队友上传完成后，再次点击该按钮启动服务器。":
        "Click the main button below to start collecting saves. After teammates finish uploading, click it again to start the server.",
    "请填写主机地址和端口，选择本机存档，然后点击下方主按钮。":
        "Enter the host address and port, select a local save, then click the main button below.",
    "尚未开始": "Not started",
    "请先选择存档": "Select a save first",
    "等待主机就绪": "Waiting for host",
    "已上传 · 等待主机开服": "Uploaded · waiting for host",
    "上传本机存档": "Upload local save",
    "已拉取 · 可以进入游戏": "Downloaded · ready to play",
    "未覆盖 · 需处理": "Not overwritten · action needed",
    "等待主机恢复…": "Waiting for host…",
    "重新连接主机": "Reconnect to host",
    "未找到存档，请先点击“刷新”": "No save found. Click Refresh first.",
    "若仍未找到，请打开“高级设置”重新选择 profiles 文件夹。":
        "If it still cannot find one, open Advanced and choose the profiles folder again.",
    "主机尚未就绪，请等待主机点击“开始收档”":
        "Host is not ready yet. Wait for it to click Start collecting.",
    "连接信息已变更，请点击主按钮重新连接":
        "Connection details changed. Click the main button to reconnect.",
    "端口无效。请点击“应用连接信息”，重新粘贴主机发送的内容。":
        "Invalid port. Click Apply details and paste the host's message again.",
    "尚未填写主机地址。请将主机发送的连接信息粘贴到下方。":
        "No host address yet. Paste the host's connection details below.",
    "尚未填写主机地址。请在上方填写主机 IP 或域名。":
        "No host address yet. Enter the host IP or domain name above.",
    "已连接 · 主机正在收档，可以上传": "Connected · host is collecting; you can upload",
    "已连接 · 主机已散场，可以拉取": "Connected · host is serving; you can download",
    "已连接 · 等待主机就绪": "Connected · waiting for host",
    "已连接；主机正在收档，可以上传": "Connected; host is collecting saves; you can upload",
    "已连接；主机已散场，可以拉取": "Connected; host has finished the match; you can download",
    "主机已切换至回传模式，现在可以拉取":
        "Host switched to return mode; download is available now.",
    "主机已切换至收档模式，现在可以上传":
        "Host switched back to collecting; upload is available now.",
    "主机正在启动服务器或暂时离线，散场后将自动恢复":
        "Host is starting the server or temporarily offline; it will recover after the match.",
    "上传成功 · 等待主机启动服务器":
        "Upload complete · waiting for host to start the server",
    "上传成功，等待主机启动服务器":
        "Upload complete; waiting for the host to start the server",
    "主机已进入回传模式，可以拉取":
        "The host is in return mode; you can download",
    "拉取成功，可以进入游戏":
        "Download complete; ready to play",
    "上传未成功。请点击主按钮重试；若仍失败，请联系主机查看日志。":
        "Upload failed. Click the main button to retry; if it still fails, ask the host to check the log.",
    "本机存档较新，主机存档已另存":
        "Your local save is newer; the host's save was stored separately",
    "本机存档较新，主机存档已另存，未覆盖本机进度":
        "Your local save is newer; the host's save was stored separately. Your progress was not overwritten.",
    "本机进度未被覆盖。主机存档已另存；如需使用，请在高级设置中手动处理。":
        "Your local progress was not overwritten. The host's save is stored separately; use Advanced if you need it.",
    "拉取成功 · 可以进入游戏": "Download complete · ready to play",
    "存档已拉取并通过校验，可以进入游戏。":
        "The save was downloaded and verified. You can enter the game.",
    "拉取未成功。本机原有存档未被修改，请点击主按钮重试。":
        "Download failed. Your existing local save was not modified. Click the main button to retry.",
    "游戏仍在运行：": "The game is still running: ",
    "请先完全退出游戏，再点击主按钮，以免存档写入不完整。":
        "Exit the game completely before clicking the main button, so the save is not written incompletely.",
    "请先完全退出游戏，再执行拉取，以免覆盖正在使用的存档。":
        "Exit the game completely before downloading, so the save in use is not overwritten.",
    "已进入回传模式，请等待队友点击“拉取最新存档”。":
        "Return mode is active. Wait for teammates to click Download latest save.",
    "连接信息已复制。请将内容完整发送给队友，由队友粘贴到客户端。":
        "Connection details copied. Send the complete text to teammates and ask them to paste it into the client.",
    "监听端口未能启动。请先关闭游戏与 SPT 服务器；若仍失败，请在高级设置中更换端口。":
        "The listen port could not start. Close the game and SPT server first; if it still fails, change the port in Advanced.",
    "请先完全关闭游戏与 SPT 服务器，再点击主按钮。":
        "Close the game and SPT server completely, then click the main button.",
    "服务器运行中 · 对局结束后点击“散场并回传”":
        "Server running · click Wrap up & serve after the match",
    "服务器已启动。请让队友进入游戏；对局结束后点击上方主按钮完成散场。":
        "The server is running. Let teammates join; click the main button above to wrap up after the match.",
    "服务器已启动；对局结束后点击“散场并回传”，队友即可拉取存档":
        "Server started. Click Wrap up & serve after the match so teammates can download.",
    "仍有队友存档正在上传，请等待上传完成后再散场。":
        "A teammate's save is still uploading; wait for it to finish before wrapping up.",
    "正在关闭服务器并准备回传…":
        "Closing the server and preparing return mode…",
    "回传没有启动成功。请确认 SPT 服务器已完全退出；若端口仍被占用，请稍后再点一次。":
        "Return mode did not start. Make sure the SPT server has fully exited; if the port is still busy, click again in a moment.",
    "端口还在释放，正在重试回传…":
        "The port is still being released; retrying return mode…",
    "SPT 服务器可能还没完全退出，程序正在重试绑定回传端口。":
        "The SPT server may still be shutting down; retrying the return port.",
    "所有已登记队友都已拉取，回传将在 5 秒后自动停止。":
        "All registered teammates have downloaded; return mode will stop automatically in 5 seconds.",
    "所有已登记队友都已拉取，回传将在 30 秒后自动停止；还有队友要拉请抓紧。":
        "All registered teammates have downloaded; return mode stops in 30 seconds. Late teammates should download now.",
    "所有队友已拉取，已自动停止回传":
        "All teammates downloaded; return mode stopped automatically.",
    "服务器异常退出（代码 ": "Server exited abnormally (code ",
    "）· 请先检查日志": ") · check the log first",
    "服务器异常退出；请先确认存档，再点击“散场并回传”":
        "The server exited abnormally. Check the saves before clicking Wrap up & serve.",
    "服务器异常退出":
        "Server exited abnormally",
    "服务器上次不是正常退出，最新存档可能没有完整写入。\n建议先查看服务器日志并确认存档，再继续回传。\n\n仍要进入回传吗？":
        "The server did not exit normally; the latest save may not be complete.\n"
        "Check the server log and saves before serving them.\n\nContinue anyway?",
    "回传未启动；请检查服务器进程和端口":
        "Return mode did not start; check the server process and port.",
    " 仍在运行": " is still running",
    "已进入散场回传模式，请通知所有队友拉取；全部拉取后 30 秒自动停止":
        "Return mode is open. Ask every teammate to download; it closes 30 seconds after all are done.",
    "已进入散场回传模式，队友可以拉取存档":
        "Return mode is active; teammates can download.",
    "服务器已退出；可重新启动，或点击“散场”让队友拉取存档":
        "Server exited. Restart it, or click Wrap up to let teammates download.",
    "已接收 ": "Received ",
    "已接收 0 份": "0 saves received",
    "请先手动完全关闭服务器，再点击“散场”。":
        "Close the server manually before clicking Wrap up.",
    "请先手动完全关闭服务器，再点击“散场并回传”。":
        "Close the server manually before clicking Wrap up & serve.",
    "仍有队友存档正在接收，请等待接收完成后再启动服务器。":
        "A teammate's save is still being received; wait for it to finish before starting the server.",
    "仍有队友存档正在上传，请等待上传完成后再启动服务器。":
        "A teammate's save is still uploading; wait for it to finish before starting the server.",
    "服务器程序与存档目录可能不属于同一套 SPT：":
        "The server program and save folder may belong to different SPT installs: ",
    "；仍按填写的路径启动。": "; starting with the path you entered.",
    "停止收档 ": "Stopped collecting ",
    "当前任务尚未结束，确定退出？":
        "The current task is not finished. Exit anyway?",
    "请先收齐队友存档，再启动服务器":
        "Collect all teammates' saves before starting the server.",
    "开局前上传存档，散场后拉取存档":
        "Upload before the match; download after the match.",
    "将关闭由本程序启动的 SPT 服务器，并切换至回传模式。\n请确认所有队友均已退出游戏。\n\n是否继续？":
        "This closes the SPT server started by this app and switches to return mode.\n"
        "Make sure all teammates have exited the game.\n\nContinue?",
    "该地址不属于本机。请重新粘贴主机发送的连接信息；若仍失败，请主机点击“复制连接信息”。":
        "This address does not belong to this PC. Paste the host's latest connection details again; if it still fails, ask the host to click Copy details.",
    "该地址不属于本机。请检查主机地址是否正确；若仍失败，请让主机确认监听地址。":
        "This address does not belong to this PC. Check the host address; if it still fails, ask the host to confirm the listen address.",
    "端口已被其他程序占用。请先关闭游戏与 SPT 服务器后重试；若仍失败，请主机在高级设置中更换端口。":
        "The port is used by another program. Close the game and SPT server, then retry; if it still fails, ask the host to change the port in Advanced.",
    "主机当前未开启收档。请等待主机点击“开始收档”后重试。":
        "The host is not collecting right now. Wait for it to click Start collecting, then retry.",
    "网络未连通。请确认主机在线；若仍失败，请主机检查端口转发或内网穿透配置，并重新发送连接信息。":
        "Network unreachable. Confirm the host is online; if it still fails, ask the host to check the port-forwarding or tunnel configuration and resend the details.",
    "网络未连通。请确认主机在线，并让主机检查端口转发或内网穿透配置。":
        "Network unreachable. Confirm the host is online and ask it to check the port-forwarding or tunnel configuration.",
    "连接被中断。请重试；若反复出现，请主机检查端口转发或内网穿透配置。":
        "The connection was interrupted. Retry; if it keeps happening, ask the host to check the port-forwarding or tunnel configuration.",
    "主机仍在运行服务器。请等待主机完成散场后再拉取。":
        "The host is still running the server. Wait for it to wrap up, then download.",
    "两端程序版本不一致。请使用主机提供的同一版本程序。":
        "The two sides use different versions. Use the same version the host provided.",
    "这是你自己电脑的地址。请改填主机发给你的隧道地址，而不是 127.0.0.1。":
        "That is your own PC. Enter the tunnel address the host gave you, not 127.0.0.1.",
    "连到的不是本程序——多半是地址或端口填错，或连到了 127.0.0.1 / 别的软件。请填写主机告知的隧道地址与端口。":
        "That is not this app — likely a wrong address/port, 127.0.0.1, or another program. Enter the tunnel address and port the host gave you.",
    "未找到存档目录。请打开“高级设置”重新选择 profiles 文件夹。":
        "Save folder not found. Open Advanced and choose the profiles folder again.",
    "检测到临时测试目录，已忽略；请选择实际的 SPT 存档目录。":
        "A temporary test folder was ignored. Choose your actual SPT save folder.",
    "未找到存档。请先进入一次游戏再退出，然后点击“刷新”。":
        "No save found. Start the game once, exit, then click Refresh.",
    "文件校验失败，本机原有存档未被修改。请重试。":
        "File verification failed; your existing local save was not modified. Retry.",
    "连接码不正确。请让主机重新发送连接信息并再次粘贴。":
        "The connection code is incorrect. Ask the host to resend the details and paste them again.",
    "连接码不正确。请让主机重新告知连接码。":
        "The connection code is incorrect. Ask the host to tell you the code again.",
    "主机当前状态与该操作不匹配。请稍候重试。":
        "The host state does not match this action. Wait a moment and retry.",
    "操作未成功，且未获取到具体原因。请重试；若仍失败，请主机查看日志。":
        "The operation did not succeed, and no specific reason was returned. Retry; if it still fails, ask the host to check the log.",
    "操作未成功：": "Operation failed: ",
    "。请重试；若仍失败，请将本句发送给主机。":
        ". Retry; if it still fails, send this message to the host.",
    "连接超时：主机未监听、端口转发或内网穿透未连通，或 IP/端口不正确":
        "Connection timed out: the host is not listening, the port-forwarding or tunnel is not connected, or the IP/port is incorrect.",

    # 人话错误
    "这个地址不属于这台电脑。把主机刚发的连接信息重新粘一次；还不行让主机点「复制连接」。":
        "This address does not belong to this PC. Paste the host's latest connection details again; if it still fails, ask the host to press Copy.",
    "端口被别的程序占了。先关掉游戏和 SPT 服务器再试；还不行让主机在高级设置里换端口。":
        "The port is used by another program. Close the game and SPT server, then retry; if it still fails, change the port in Advanced.",
    "主机现在没开接收。等主机点「开始收档」后，再点一次。":
        "The host is not collecting right now. Wait for it to click Start collecting, then try again.",
    "连接被中途断开。点一次重试；反复出现就让主机检查隧道。":
        "The connection dropped. Retry once; if it keeps happening, ask the host to check the tunnel.",
    "主机还在跑服务器。等主机点「散场」后再拉取。":
        "The host is still running the server. Wait for it to wrap up, then download.",
    "两边版本不一样。用主机发的同一个 exe，别一边新一边旧。":
        "The two sides use different versions. Use the same exe the host sent.",
    "存档目录找不到。打开「高级设置」重新选一次 profiles 文件夹。":
        "Save folder not found. Open Advanced and choose the profiles folder again.",
    "没找到存档。先进一次游戏再出来，点「刷新」。":
        "No save found. Start the game once, exit, then click Refresh.",
    "文件传坏了，本机旧档没有动。点一次重试。":
        "The file was corrupted; your old save was not touched. Retry once.",
    "连接码不对。让主机重新复制连接信息，再粘一次。":
        "Wrong connection code. Ask the host to copy the details again and paste them.",
    "主机现在的状态和这个操作对不上。等几秒再点一次。":
        "The host state does not match this action. Wait a few seconds and try again.",
    "没成功，但没拿到具体原因。点一次重试；还不行让主机看日志。":
        "Failed without a clear reason. Retry once; if it still fails, ask the host to check the log.",
    "没成功：": "Failed: ",
    "。点重试；还不行把这句话发给主机。":
        ". Retry; if it still fails, send this message to the host.",
    "打开备份": "Open backups",
    "没有存档目录": "No save folder",
    "先选择存档目录。": "Choose a save folder first.",
    "打不开备份": "Cannot open backups",
    "无法创建备份目录：": "Could not create the backup folder: ",
    "检测到 ": "Detected ",
    " 还在运行": " is still running",
    "先把游戏和 SPT 服务器完全关掉，再点大按钮。":
        "Close the game and SPT server completely, then press the big button.",
    "游戏还在运行：": "The game is still running: ",
    "先完全退出游戏，再点大按钮；不然存档可能写一半。":
        "Exit the game completely first, then press the big button; otherwise the save may be half-written.",
    "先完全退出游戏，再拉取；不然会覆盖正在使用的存档。":
        "Exit the game completely before downloading; otherwise the save in use may be overwritten.",
    "端口没起来。先关掉游戏/服务器；还不行在高级设置换一个端口。":
        "The port did not open. Close the game/server first; if it still fails, change the port in Advanced.",
    "主机已散场，可以拉取": "Host is serving; you can download",
    "主机正在收档，可以上传": "Host is collecting; you can upload",
    "等主机回来…": "Waiting for host…",
    "主机开服中或暂时离线，散场后会自动恢复":
        "Host is starting the server or offline; it will recover automatically after the match.",
    "主机暂时离线（可能正在开服）；程序会继续自动重试":
        "Host is temporarily offline (probably starting the server); retrying automatically.",
    "从 FIKA 读取": "Read from FIKA",
    "IP/端口默认值来自 FIKA（只读）：": "IP/port defaults from FIKA (read-only): ",
    "FIKA 只读读取：": "FIKA (read-only): ",
    "未找到 FIKA 配置": "FIKA config not found",
    "没有找到 fika.jsonc。请先在高级设置中选择 SPT.Server.exe，或确认 FIKA 服务端已安装。":
        "fika.jsonc was not found. Select SPT.Server.exe in Advanced, or confirm the FIKA server is installed.",
    "将用 FIKA 配置预填以下字段：": "The following fields will be prefilled from FIKA:",
    "当前手动填写的值会被覆盖，继续吗？":
        "Your current manual values will be overwritten. Continue?",
    "已从 FIKA 只读预填 IP/端口：": "Prefilled IP/port from FIKA (read-only): ",
    "已从 FIKA 配置预填 IP/端口，可手动修改":
        "Prefilled IP/port from FIKA; you can still edit them.",
    "FIKA 配置没有可用的 IP 或端口字段。":
        "The FIKA config has no usable IP or port fields.",
    "FIKA 值与当前配置一致。": "FIKA values already match the current config.",
    "（FIKA 端口被占用，已改用默认端口）":
        " (FIKA port was busy; using the default port)",
    "FIKA 端口被占用，已改用默认端口 ": "FIKA port was busy; using the default port ",
    "本地端口": "Local port",
    "对外端口": "Public port",
    "本机监听，由樱花等隧道转发；不需要公网可访问":
        "Listens locally; forward it with a tunnel such as Sakura FRP. It does not need to be publicly reachable.",
    "留空则用本地端口": "Blank uses the local port",
    "本地端口必须是 1-65535 之间的数字。":
        "The local port must be a number from 1 to 65535.",
    "本地端口未能启动。请先关闭游戏与 SPT 服务器；若仍失败，请在高级设置中更换本地端口。":
        "The local port could not start. Close the game and SPT server first; if it still fails, change the local port in Advanced.",
    "对外端口必须是 1-65535 之间的数字；留空则使用本地端口。":
        "The public port must be a number from 1 to 65535; leave it blank to use the local port.",
    "没有可用的连接地址。请填写“对外地址”，或检查本地监听地址。":
        "No usable connection address. Fill in the public address, or check the local listen address.",
    "请填写“对外地址”，或检查本地监听地址是否是有效的 IPv4/IPv6 地址。":
        "Fill in the public address, or check whether the local listen address is a valid IPv4/IPv6 address.",
    "已从 FIKA 只读预填本地端口/对外地址：":
        "Prefilled local port/public address from FIKA (read-only): ",
    "已从 FIKA 配置预填本地端口/对外地址，可手动修改":
        "Prefilled local port/public address from FIKA; you can still edit them.",
    "已从 FIKA 只读预填本地端口：": "Prefilled local port from FIKA (read-only): ",
    "已从 FIKA 配置预填本地端口，可手动修改":
        "Prefilled local port from FIKA; you can still edit it.",
    "（FIKA 本地端口被占用，已改用默认端口）":
        " (FIKA local port was busy; using the default port)",
    "FIKA 本地端口被占用，已改用默认端口 ":
        "FIKA local port was busy; using the default port ",
})

_SHORT_PHRASES = {
    "已收 ", " 份", "本机 ", "玩家：", "ID：", "停止", "覆盖", "新建",
    "收档", "回传", "未知", "有 ", " 个）", "端口 ", "端口",
}

_PHRASES: tuple[tuple[str, str], ...] = tuple(
    sorted(
        (
            (zh, en)
            for zh, en in EN.items()
            if len(zh) >= 4 or zh in _SHORT_PHRASES
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)


def tr_exact(text: str) -> str:
    """只翻译完整匹配的界面词条，适合处理用户数据旁的标签。"""
    if BUILD_LANG != "en" or not text:
        return text
    direct = EN.get(text)
    if direct is not None:
        return direct
    stripped = text.strip()
    if stripped in EN:
        leading = text[: len(text) - len(text.lstrip())]
        trailing = text[len(text.rstrip()) :]
        return leading + EN[stripped] + trailing
    return text


_PATH_RE = re.compile(r"(?:(?:[A-Za-z]:\\|\\\\)[^\r\n]*)")


def _protect_paths(text: str) -> tuple[str, list[str]]:
    saved: list[str] = []

    def keep(match: re.Match) -> str:
        saved.append(match.group(0))
        return f"\x00SHB_PATH_{len(saved) - 1}\x00"

    return _PATH_RE.sub(keep, text), saved


def _restore_paths(text: str, saved: list[str]) -> str:
    for index, value in enumerate(saved):
        text = text.replace(f"\x00SHB_PATH_{index}\x00", value)
    return text


def tr(text: str) -> str:
    """把一段中文界面文本翻成当前构建语言；中文构建原样返回。"""
    if BUILD_LANG != "en" or not text:
        return text
    direct = EN.get(text)
    if direct is not None:
        return direct
    stripped = text.strip()
    if stripped in EN:
        leading = text[: len(text) - len(text.lstrip())]
        trailing = text[len(text.rstrip()) :]
        return leading + EN[stripped] + trailing
    protected, paths = _protect_paths(text)
    translated = protected
    for zh, en in _PHRASES:
        if zh in translated:
            translated = translated.replace(zh, en)
    # 中文标点统一成英文标点；路径和昵称里的中文不动。
    translated = (
        translated.replace("：", ": ")
        .replace("，", ", ")
        .replace("。", ".")
        .replace("；", "; ")
        .replace("！", "!")
        .replace("？", "?")
        .replace("…", "...")
        .replace("（", " (")
        .replace("）", ")")
        .replace("「", "\"")
        .replace("」", "\"")
    )
    return _restore_paths(translated, paths)


def install_messagebox_translation() -> None:
    """英文构建里让所有 messagebox 调用自动翻译标题和正文。"""
    if BUILD_LANG != "en":
        return
    try:
        from tkinter import messagebox
    except Exception:
        return
    if getattr(messagebox, "_super_hell_i18n", False):
        return
    for name in (
        "showinfo", "showwarning", "showerror",
        "askquestion", "askokcancel", "askyesno",
        "askretrycancel", "askyesnocancel",
    ):
        original = getattr(messagebox, name, None)
        if original is None:
            continue

        def wrapper(title, message, *args, _original=original, **kwargs):
            return _original(tr(str(title)), tr(str(message)), *args, **kwargs)

        setattr(messagebox, name, wrapper)
    setattr(messagebox, "_super_hell_i18n", True)
