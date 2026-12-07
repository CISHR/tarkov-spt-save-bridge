# -*- coding: utf-8 -*-
"""把底层异常翻译成“发生了什么 + 下一步点哪里”。"""

from __future__ import annotations

from ..i18n import tr


def friendly_error(message: object) -> str:
    text = str(message or "").strip()
    low = text.lower()

    if "10049" in text or "cannot assign requested address" in low:
        return tr("这个地址不属于这台电脑。把主机刚发的连接信息重新粘一次；还不行让主机点「复制连接」。")
    if "10048" in text or "address already in use" in low or "端口被占用" in text:
        return tr("端口被别的程序占了。先关掉游戏和 SPT 服务器再试；还不行让主机在高级设置里换端口。")
    if "10061" in text or "refused" in low or "拒绝" in text:
        return tr("主机现在没开接收。等主机点「开始收档」后，再点一次。")
    if "10060" in text or "timed out" in low or "超时" in text:
        return tr("网络没通。先确认主机在线；还不行换一个樱花节点，让主机重新复制连接信息。")
    if "10054" in text or "reset" in low or "断开" in text:
        return tr("连接被中途断开。点一次重试；反复出现就让主机检查隧道。")
    if "host_running" in low or "服务器正在运行" in text:
        return tr("主机还在跑服务器。等主机点「散场」后再拉取。")
    if "version" in low or "版本" in text:
        return tr("两边版本不一样。用主机发的同一个 exe，别一边新一边旧。")
    if "no_dir" in low or "目录不存在" in text or "目录无效" in text:
        return tr("存档目录找不到。打开「高级设置」重新选一次 profiles 文件夹。")
    if "no_profile" in low or "没有存档" in text or "未识别到存档" in text:
        return tr("没找到存档。先进一次游戏再出来，点「刷新」。")
    if "hash" in low or "sha256" in low:
        return tr("文件传坏了，本机旧档没有动。点一次重试。")
    if "auth" in low or "连接码" in text or "密码" in text:
        return tr("连接码不对。让主机重新复制连接信息，再粘一次。")
    if "mode" in low:
        return tr("主机现在的状态和这个操作对不上。等几秒再点一次。")
    if not text:
        return tr("没成功，但没拿到具体原因。点一次重试；还不行让主机看日志。")
    return tr("没成功：") + text + tr("。点重试；还不行把这句话发给主机。")
