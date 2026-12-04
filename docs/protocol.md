# 传输协议 v2

本文写给想审计或二次开发的人。实现见 `src/超级地狱传/protocol.py` 与 `src/超级地狱传/transfer.py`。

## 1. 帧格式

每个 TCP 帧：

```text
+----------------+----------------+----------------+----------------+
| header_len     | body_len       | header (JSON)  | body           |
| 4 bytes BE     | 4 bytes BE     | header_len     | body_len       |
+----------------+----------------+----------------+----------------+
```

- `header_len`：1..65536 字节。
- `body_len`：0..67108864 字节（64 MB）。
- `header`：UTF-8 JSON，紧凑分隔符。
- 普通控制帧 body 为空；文件帧 body 是原始字节。

文件传输使用 `send_stream_frame` / `recv_body_to_file`，按 256 KB 分块读写，避免把整个存档读进内存。接收端边收边算 SHA256，落盘后 `flush + fsync`。

## 2. 握手

### 2.1 客户端 → 服务端：hello

```json
{
  "type": "hello",
  "v": 2,
  "action": "ping | upload | download",
  "profile_id": "68af12c34d5e6f7a8b9c0d1e",
  "client_version": "0.2.3"
}
```

### 2.2 服务端 → 客户端：challenge

```json
{
  "ok": true,
  "stage": "challenge",
  "nonce": "32 hex chars",
  "auth_required": true,
  "server_version": "0.2.3",
  "v": 2
}
```

`nonce` 每次连接重新生成，至少 16 字节。

### 2.3 客户端 → 服务端：request

```json
{
  "type": "request",
  "v": 2,
  "action": "upload",
  "profile_id": "68af12c34d5e6f7a8b9c0d1e",
  "mac": "hmac-sha256 hex",
  "filename": "68af12c34d5e6f7a8b9c0d1e.json",
  "size": 123456,
  "sha256": "文件 SHA256 hex"
}
```

`mac` 计算：

```text
HMAC-SHA256(key = connect_code, msg = f"{nonce}|{action}|{profile_id}")
```

服务端用 `hmac.compare_digest` 比较。连接码本身不进入网络。

`ping` 的 `profile_id` 为空字符串。

## 3. 动作

### 3.1 ping

服务端返回：

```json
{"ok": true, "code": "OK", "message": "连通正常", "note": "", "mode": "receive", "v": 2, "server_version": "0.2.3"}
```

`mode` 是 `receive`（正在收档）或 `serve`（已散场，可回传）。加入端据此只启用对应按钮。

如果本机检测到 SPT 服务器在跑，`note` 会提示先关闭。

### 3.2 upload（客机 → 主机）

客户端 hello 时把 `filename/size/sha256` 放进 request。服务端校验：

- 模式必须是 `receive`；
- `profile_id` 必须匹配 `^[A-Za-z0-9_\-\.]{1,120}$`；
- `filename` 必须等于 `profile_id + ".json"`；
- `size` 必须是 `1..64MB`；
- `sha256` 必须是 64 位小写 hex；
- 本机不能正在跑 SPT 服务器；
- 接收锁可用。

通过后服务端发：

```json
{"ok": true, "stage": "ready", "v": 2}
```

客户端随后发一个文件帧：

```json
{"type": "file", "sha256": "...", "profile_id": "..."}
```

服务端流式写入 `<profile_id>.json.receiving`，算 SHA256，校验 JSON 结构，然后：

1. 如果目标已存在，先复制为 `.bak`；
2. `os.replace(temp, target)` 原子替换；
3. 返回：

```json
{"ok": true, "code": "OK", "message": "上传成功", "action": "新建|覆盖", "backup": "...bak", "sha256": "...", "v": 2}
```

### 3.3 download（主机 → 客机）

客户端 hello 后，服务端先检查：

- 模式必须是 `serve`；
- 玩家 ID 合法；
- 本机有对应 `.json`；
- 本机没有 SPT 服务器在跑；
- 回传默认需要主机确认；等待主机点「允许」。

然后发 meta：

```json
{"ok": true, "stage": "meta", "size": 123456, "sha256": "...", "mtime": 1760000000.0, "filename": "...json", "v": 2}
```

客户端可以：

- 发 `{"type": "cancel"}` 取消；
- 或发 `{"type": "ready"}` 表示准备好。

服务端收到 `ready` 后发文件帧；客户端写 `.receiving`、算哈希、校验 JSON、备份旧档、原子替换，最后读一个服务端的完成帧（读不到也不影响已落盘结果）。

## 4. 错误码

| code | 含义 |
| --- | --- |
| `OK` | 成功 |
| `AUTH` | 连接码错误 / 未填写 |
| `MODE` | 对面当前模式不接这个动作 |
| `NO_DIR` | 存档目录无效 |
| `NO_FILE` | 主机没有这个玩家的存档 |
| `BAD_NAME` | 玩家 ID / 文件名非法 |
| `BAD_SIZE` | 文件大小非法 |
| `BAD_HASH` | 哈希格式非法 |
| `ID_MISMATCH` | 文件名与玩家 ID 不一致 |
| `CONTENT_ID` | JSON 内 `info.id` 与文件名不一致 |
| `BAD_CONTENT` | 不是合法 SPT 存档 |
| `HASH_MISMATCH` | SHA256 不一致 |
| `BUSY` | 接收端正在处理另一份存档 |
| `HOST_RUNNING` | 本机 SPT 服务器 / 游戏在运行 |
| `DENIED` | 主机拒绝回传 |
| `CANCELLED` | 客户端取消 |
| `TIMEOUT` | 连接或传输超时 |
| `REFUSED` | 连接被拒绝 |
| `DNS` | 地址解析失败 |
| `VERSION` | 协议版本不一致 |
| `PROTOCOL` | 帧顺序 / 长度 / 字段不合法 |
| `ERROR` | 服务端未分类异常 |

## 5. 版本策略

- `PROTO_VERSION` 是线协议版本；不同版本直接拒绝，不做兼容协商。
- `APP_VERSION` 是程序版本，用于提示和日志。
- 新增字段可以向后兼容；改变帧布局或握手顺序必须升 `PROTO_VERSION`。

## 6. 安全边界

- 没有 TLS；机密性由外层隧道提供。
- 连接码是 6 位数字，HMAC 只保证「不在网络上明文传输」，不保证抗离线暴力破解。
- 服务端最多 4 个并发连接；单次握手 20 秒超时；文件传输 90/180 秒超时。
- 所有落盘路径都由服务端根据合法 `profile_id` 重新拼接，不接受客户端传完整路径。
