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
    "选择这次的角色：开服端负责整场服务器，客户端加入朋友的服务器。":
        "Choose this session's role: Host runs the server; Client joins a friend's server.",
    "开服端": "Host",
    "客户端": "Client",
    "在这台电脑开服": "Run the server on this PC",
    "收队友存档、启动服务器，散场后回传":
        "Collect saves, start the server, return them after the match",
    "收齐队友存档": "Collect saves",
    "启动 SPT 服务器": "Start SPT server",
    "散场后回传存档": "Return after match",
    "进入开服端": "Enter Host",
    "加入朋友的服务器": "Join a friend's server",
    "开局上传存档，散场后把新档拉回来":
        "Upload first, download the new save after",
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
    "启动器": "Launcher",
    "启动器路径": "Launcher path",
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
    "启动服务器": "Start server",
    "散场": "Wrap up",
    "停止回传": "Stop",
    "已收 0 份": "0 saves received",
    "换一个": "New",
    "复制连接": "Copy",
    "连接地址：": "Address: ",
    "连接码：未启用": "Connection code: disabled",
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
    "服务器路径无效": "Invalid server path",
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
    "已接收 ": "Received ",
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
    "端口已被占用": "Port in use",
    " 正在运行。\n接收/回传与 FIKA 互斥，请先关闭服务器。":
        " is running.\nReceiving/return is mutually exclusive with FIKA; close the server first.",
    "IP 有误": "Invalid IP",
    "请输入有效的 IPv4 地址，例如 127.0.0.1 或 0.0.0.0。":
        "Enter a valid IPv4 address, such as 127.0.0.1 or 0.0.0.0.",
    "，不需要重复启动。": ", so no restart is needed.",
    " 已有服务在监听。\n\n请换一个端口，或先关闭占用该端口的程序。":
        " already has a listener.\n\nUse another port, or close the app using it.",
    " 无法监听：": " could not listen: ",
    "\n\n常见原因：端口被占用，或隧道映射冲突。":
        "\n\nCommon causes: the port is in use, or a tunnel mapping conflict.",
    "开始回传": "Serving",
    "端口 ": "Port ",
    "被占用": "in use",
    "拒绝访问": "access denied",
    "系统找不到指定的文件": "the system cannot find the file specified",
    "系统找不到指定的路径": "the system cannot find the path specified",
    "另一个程序正在使用此文件": "the file is in use by another process",
})

_SHORT_PHRASES = {
    "已收 ", " 份", "本机 ", "玩家：", "ID：", "停止", "覆盖", "新建",
    "收档", "回传", "未知", "有 ", " 个）", "端口 ", "被占用",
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
