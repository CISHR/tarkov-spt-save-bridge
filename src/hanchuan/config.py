# -*- coding: utf-8 -*-
"""配置读写：一个 config.ini，按角色分段落，切换角色不丢配置。"""

from __future__ import annotations

import configparser
import os
import sys
from dataclasses import dataclass, field

CONFIG_FILE = "config.ini"
APP_DIR_NAME = "超级地狱传"
DEFAULT_PORT = "64542"
DEFAULT_BIND = "127.0.0.1"

ROLE_HOST = "host"
ROLE_CLIENT = "client"


def app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def appdata_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_DIR_NAME)


def config_path() -> str:
    override = os.environ.get("HANCHUAN_CONFIG")
    if override:
        return os.path.abspath(override)
    local = os.path.join(app_dir(), CONFIG_FILE)
    if os.path.isfile(local):
        return local
    return os.path.join(appdata_dir(), CONFIG_FILE)


@dataclass
class Config:
    role: str = ""
    last_profile: str = ""

    host_profile_dir: str = ""
    listen_port: str = DEFAULT_PORT
    bind_host: str = DEFAULT_BIND
    server_path: str = ""
    expected_players: int = 1
    confirm_download: bool = True
    auto_start_server: bool = False
    auto_listen_after_server_exit: bool = False

    client_profile_dir: str = ""
    server_ip: str = DEFAULT_BIND
    server_port: str = DEFAULT_PORT
    launcher_path: str = ""
    auto_open_launcher: bool = False
    auto_pull_after_game_exit: bool = False
    client_auth_enabled: bool = True

    connect_code: str = ""
    auth_enabled: bool = True

    extras: dict = field(default_factory=dict)


def _get(parser: configparser.ConfigParser, section: str, key: str, default: str = "") -> str:
    if not parser.has_section(section):
        return default
    return parser.get(section, key, fallback=default) or default


def _bool(value: str, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def load_config(path: str | None = None) -> Config:
    path = path or config_path()
    cfg = Config()
    if not os.path.isfile(path):
        return cfg

    parser = configparser.ConfigParser(interpolation=None)
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            parser.read_string(f.read())
    except Exception:
        return cfg

    cfg.role = _get(parser, "app", "role", "")
    cfg.last_profile = _get(parser, "app", "last_profile", "")

    # 新段落优先；旧版的 [server] 只在没有 [host] 时兜底
    host_section = "host" if parser.has_section("host") else ("server" if parser.has_section("server") else "host")
    cfg.host_profile_dir = _get(parser, host_section, "profile_dir", "")
    cfg.listen_port = _get(parser, host_section, "listen_port", DEFAULT_PORT)
    cfg.bind_host = _get(parser, host_section, "bind_host", DEFAULT_BIND)
    cfg.server_path = _get(parser, host_section, "server_path", "")
    try:
        cfg.expected_players = max(1, min(64, int(_get(parser, host_section, "expected_players", "1"))))
    except ValueError:
        cfg.expected_players = 1
    cfg.confirm_download = _bool(_get(parser, host_section, "confirm_download", "1"), True)
    cfg.auto_start_server = _bool(_get(parser, host_section, "auto_start_server", "0"))
    cfg.auto_listen_after_server_exit = _bool(_get(parser, host_section, "auto_listen_after_server_exit", "0"))

    cfg.client_profile_dir = _get(parser, "client", "profile_dir", "")
    cfg.server_ip = _get(parser, "client", "server_ip", DEFAULT_BIND)
    cfg.server_port = _get(parser, "client", "server_port", DEFAULT_PORT)
    cfg.launcher_path = _get(parser, "client", "launcher_path", "")
    cfg.auto_open_launcher = _bool(_get(parser, "client", "auto_open_launcher", "0"))
    cfg.auto_pull_after_game_exit = _bool(_get(parser, "client", "auto_pull_after_game_exit", "0"))
    cfg.client_auth_enabled = _bool(_get(parser, "client", "use_connect_code", "1"), True)

    cfg.connect_code = _get(parser, "security", "connect_code", "")
    cfg.auth_enabled = _bool(_get(parser, "security", "auth_enabled", "1"), True)

    # 旧版没有 [app] role：按存在的旧段落推断一次
    if not cfg.role:
        has_client = parser.has_section("client")
        has_host = parser.has_section("host") or parser.has_section("server")
        if has_client and not has_host:
            cfg.role = ROLE_CLIENT
        elif has_host and not has_client:
            cfg.role = ROLE_HOST
    return cfg


def ensure_host_code(cfg: Config) -> str:
    from .protocol import gen_connect_code

    if cfg.auth_enabled and not cfg.connect_code:
        cfg.connect_code = gen_connect_code()
    return cfg.connect_code


def _set(parser: configparser.ConfigParser, section: str, values: dict) -> None:
    if parser.has_section(section):
        parser.remove_section(section)
    parser[section] = {k: str(v) for k, v in values.items()}


def save_config(cfg: Config, path: str | None = None) -> str:
    path = path or config_path()
    parser = configparser.ConfigParser(interpolation=None)
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                parser.read_string(f.read())
        except Exception:
            parser = configparser.ConfigParser(interpolation=None)

    _set(parser, "app", {
        "role": cfg.role,
        "last_profile": cfg.last_profile,
    })
    _set(parser, "host", {
        "profile_dir": cfg.host_profile_dir,
        "listen_port": cfg.listen_port,
        "bind_host": cfg.bind_host,
        "server_path": cfg.server_path,
        "expected_players": cfg.expected_players,
        "confirm_download": int(cfg.confirm_download),
        "auto_start_server": int(cfg.auto_start_server),
        "auto_listen_after_server_exit": int(cfg.auto_listen_after_server_exit),
    })
    _set(parser, "client", {
        "profile_dir": cfg.client_profile_dir,
        "server_ip": cfg.server_ip,
        "server_port": cfg.server_port,
        "launcher_path": cfg.launcher_path,
        "auto_open_launcher": int(cfg.auto_open_launcher),
        "auto_pull_after_game_exit": int(cfg.auto_pull_after_game_exit),
        "use_connect_code": int(cfg.client_auth_enabled),
    })
    _set(parser, "security", {
        "connect_code": cfg.connect_code,
        "auth_enabled": int(cfg.auth_enabled),
    })

    # 清掉旧版的密码键，避免误以为还在用
    for section in ("client", "server", "host"):
        if parser.has_section(section):
            parser.remove_option(section, "password")

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        parser.write(f)
    os.replace(tmp, path)
    return path
