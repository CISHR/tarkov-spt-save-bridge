# -*- coding: utf-8 -*-
"""配置读写：一个 config.ini，按角色分段落，切换角色不丢配置。"""

from __future__ import annotations

import configparser
import os
import sys
import tempfile
from dataclasses import dataclass

from .i18n import BUILD_LANG

CONFIG_FILE = "config.ini"
APP_DIR_NAME = "超级地狱传" if BUILD_LANG == "zh" else "Super Hell Save Bridge"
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
    override = os.environ.get("SUPER_HELL_CONFIG")
    if override:
        return os.path.abspath(override)
    local = os.path.join(app_dir(), CONFIG_FILE)
    if os.path.isfile(local):
        return local
    return os.path.join(appdata_dir(), CONFIG_FILE)


def is_ephemeral_path(path: str) -> bool:
    """判断路径是否位于系统临时目录。

    存档目录是长期配置，不应保存到 Temp。UI 自动化或测试夹具
    如果误用了真实配置，下一次启动仍会读到临时目录；这里统一忽略。
    """
    value = (path or "").strip().strip('"')
    if not value:
        return False
    try:
        target = os.path.normcase(os.path.realpath(value))
        temporary = os.path.normcase(os.path.realpath(tempfile.gettempdir()))
        return os.path.commonpath((target, temporary)) == temporary
    except (OSError, ValueError):
        return False


@dataclass
class Config:
    role: str = ""

    host_profile_dir: str = ""
    listen_port: str = DEFAULT_PORT
    bind_host: str = DEFAULT_BIND
    advertise_host: str = ""
    advertise_port: str = ""
    server_path: str = ""
    fika_defaults_applied: bool = False

    client_profile_dir: str = ""
    client_profile_dir_ignored: bool = False
    server_ip: str = DEFAULT_BIND
    server_port: str = DEFAULT_PORT
    launcher_path: str = ""
    client_auth_enabled: bool = False

    connect_code: str = ""
    auth_enabled: bool = False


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

    # 新段落优先；旧版的 [server] 只在没有 [host] 时兜底
    host_section = "host" if parser.has_section("host") else ("server" if parser.has_section("server") else "host")
    cfg.host_profile_dir = _get(parser, host_section, "profile_dir", "")
    cfg.listen_port = _get(parser, host_section, "listen_port", DEFAULT_PORT)
    cfg.bind_host = _get(parser, host_section, "bind_host", DEFAULT_BIND)
    cfg.advertise_host = _get(parser, host_section, "advertise_host", "")
    cfg.advertise_port = _get(parser, host_section, "advertise_port", "")
    cfg.server_path = _get(parser, host_section, "server_path", "")
    cfg.fika_defaults_applied = _bool(
        _get(parser, host_section, "fika_defaults_applied", "0"), False
    )

    client_profile_dir = _get(parser, "client", "profile_dir", "")
    if is_ephemeral_path(client_profile_dir):
        cfg.client_profile_dir = ""
        cfg.client_profile_dir_ignored = True
    else:
        cfg.client_profile_dir = client_profile_dir
    cfg.server_ip = _get(parser, "client", "server_ip", DEFAULT_BIND)
    cfg.server_port = _get(parser, "client", "server_port", DEFAULT_PORT)
    cfg.launcher_path = _get(parser, "client", "launcher_path", "")
    cfg.client_auth_enabled = _bool(_get(parser, "client", "use_connect_code", "0"), False)

    cfg.connect_code = _get(parser, "security", "connect_code", "")
    cfg.auth_enabled = _bool(_get(parser, "security", "auth_enabled", "0"), False)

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
    })
    _set(parser, "host", {
        "profile_dir": cfg.host_profile_dir,
        "listen_port": cfg.listen_port,
        "bind_host": cfg.bind_host,
        "advertise_host": cfg.advertise_host,
        "advertise_port": cfg.advertise_port,
        "server_path": cfg.server_path,
        "fika_defaults_applied": int(cfg.fika_defaults_applied),
    })
    _set(parser, "client", {
        "profile_dir": "" if is_ephemeral_path(cfg.client_profile_dir) else cfg.client_profile_dir,
        "server_ip": cfg.server_ip,
        "server_port": cfg.server_port,
        "launcher_path": cfg.launcher_path,
        "use_connect_code": int(cfg.client_auth_enabled),
    })
    _set(parser, "security", {
        "connect_code": cfg.connect_code,
        "auth_enabled": int(cfg.auth_enabled),
    })

    # 迁移：清掉旧版密码键和已废弃字段，避免留下不再读取的配置。
    # load_config 仍会兼容读取这些字段，但保存时不再写出。
    deprecated = {
        "host": ("advertise_host", "advertise_port", "password"),
        "client": ("use_connect_code", "password"),
        "security": ("connect_code", "auth_enabled"),
    }
    for section, keys in deprecated.items():
        if parser.has_section(section):
            for key in keys:
                parser.remove_option(section, key)
    if parser.has_section("server"):
        parser.remove_section("server")

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        parser.write(f)
    os.replace(tmp, path)
    return path
