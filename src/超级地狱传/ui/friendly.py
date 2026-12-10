# -*- coding: utf-8 -*-
"""把底层异常翻译成“发生了什么 + 下一步点哪里”。"""

from __future__ import annotations

from ..i18n import tr


def friendly_error(message: object) -> str:
    text = str(message or "").strip()
    low = text.lower()

    if not text:
        return tr("操作未成功，且未获取到具体原因。请重试；若仍失败，请主机查看日志。")
    if text.rstrip(".。") == "127.0.0.1" or text.rstrip(".。").endswith(":127.0.0.1"):
        return tr("这是你自己电脑的地址。请改填主机发给你的隧道地址，而不是 127.0.0.1。")
    if "不是本程序" in text or "协议头" in text or "protocol" in low:
        return tr("连到的不是本程序——多半是地址或端口填错，或连到了 127.0.0.1 / 别的软件。请填写主机告知的隧道地址与端口。")
    if "10049" in text or "cannot assign requested address" in low:
        return tr("该地址不属于本机。请检查主机地址是否正确；若仍失败，请让主机确认监听地址。")
    if "10048" in text or "address already in use" in low or "端口被占用" in text:
        return tr("端口已被其他程序占用。请先关闭游戏与 SPT 服务器后重试；若仍失败，请主机在高级设置中更换端口。")
    if "10061" in text or "refused" in low or "拒绝" in text:
        return tr("主机当前未开启收档。请等待主机点击“开始收档”后重试。")
    if "10060" in text or "timed out" in low or "超时" in text:
        return tr("网络未连通。请确认主机在线，并让主机检查端口转发或内网穿透配置。")
    if "10054" in text or "reset" in low or "断开" in text:
        return tr("连接被中断。请重试；若反复出现，请主机检查端口转发或内网穿透配置。")
    if "host_running" in low or "服务器正在运行" in text:
        return tr("主机仍在运行服务器。请等待主机完成散场后再拉取。")
    if "version" in low or "版本" in text:
        # 服务端已带上双方版本号时原样显示，方便判断该升级哪一端。
        if "本机" in text and "对方" in text:
            return text
        return tr("两端程序版本不一致。请使用主机提供的同一版本程序。")
    if "no_dir" in low or "目录不存在" in text or "目录无效" in text:
        return tr("未找到存档目录。请打开“高级设置”重新选择 profiles 文件夹。")
    if "no_profile" in low or "没有存档" in text or "未识别到存档" in text:
        return tr("未找到存档。请先进入一次游戏再退出，然后点击“刷新”。")
    if "hash" in low or "sha256" in low:
        return tr("文件校验失败，本机原有存档未被修改。请重试。")
    if "auth" in low or "连接码" in text or "密码" in text:
        return tr("对方启用了本程序已取消的连接码认证，说明两端版本不同。请使用同一个 exe 版本。")
    if "mode" in low:
        return tr("主机当前状态与该操作不匹配。请稍候重试。")
    return tr("操作未成功：") + text + tr("。请重试；若仍失败，请将本句发送给主机。")
