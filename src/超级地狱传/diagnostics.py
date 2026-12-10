# -*- coding: utf-8 -*-
"""诊断报告：把配置和最近日志整理成一份可发给朋友的文本。

不包含连接码（已取消）和任何凭据；路径会保留，便于排查选错目录。
"""

from __future__ import annotations

import os

from . import profiles
from .config import config_path


def build_report(cfg, logs: list[str] | None = None, max_log_lines: int = 80) -> str:
    lines: list[str] = []
    lines.append("超级地狱传 · 诊断报告")
    lines.append("=" * 40)
    lines.append(f"配置文件：{config_path()}")
    lines.append("")
    lines.append("[配置]")
    lines.append(f"开服端存档目录：{cfg.host_profile_dir or '(空)'}")
    lines.append(f"开服端本地端口：{cfg.listen_port}  监听地址：{cfg.bind_host}")
    lines.append(f"服务器程序：{cfg.server_path or '(空)'}")
    lines.append(f"客户端存档目录：{cfg.client_profile_dir or '(空)'}")
    lines.append(f"客户端主机：{cfg.server_ip}:{cfg.server_port}")
    lines.append(f"启动器：{cfg.launcher_path or '(空)'}")
    lines.append("")
    lines.append("[目录状态]")
    for label, directory in (
        ("开服端存档目录", cfg.host_profile_dir),
        ("客户端存档目录", cfg.client_profile_dir),
    ):
        if not directory:
            lines.append(f"{label}：未设置")
            continue
        exists = os.path.isdir(directory)
        lines.append(f"{label}：{'存在' if exists else '不存在'}  {directory}")
        if exists:
            items, skipped = profiles.scan_profiles(directory)
            conflicts = profiles.scan_conflicts(directory)
            lines.append(f"  识别存档 {len(items)} 份，跳过 {skipped} 个，冲突副本 {len(conflicts)} 份")
    lines.append("")
    lines.append("[最近日志]")
    logs = [str(line) for line in (logs or [])]
    if logs:
        keep = max(1, min(500, max_log_lines))
        lines.extend(logs[-keep:])
    else:
        lines.append("(无)")
    lines.append("")
    return "\n".join(lines)


def save_report(path: str, content: str) -> str:
    """把报告写到指定路径，返回实际写入路径。"""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path
