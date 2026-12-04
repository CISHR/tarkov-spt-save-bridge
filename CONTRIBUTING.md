# 参与开发

## 范围

这个项目只做一件事：在 SPT / FIKA 熟人联机时，把 `user\profiles` 里的 `.json` 存档安全地搬来搬去。

欢迎的改动：

- 修 Windows 兼容性、超时、备份、提示文案。
- 补充核心传输测试、异常路径测试。
- 改进中文/英文文档和截图。
- 在不改变「单 exe、双角色」定位的前提下改 UI。

不接受的改动：

- 加入游戏注入、内存修改、自动点击 Start Game。
- 把默认监听改成 `0.0.0.0` 或公网地址。
- 把连接码换成固定密码、后门或遥测上报。
- 引入需要联网的运行时依赖（这个工具应当离线可用）。

## 开发

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python src\main.py
```

## 测试

```powershell
python -m unittest discover -s tests -v
```

新增传输逻辑时，请至少覆盖：

- 正常路径；
- 连接码错误；
- 模式不匹配；
- 哈希/内容非法；
- 路径穿越；
- 覆盖前备份。

## 提交

- 一个 PR 只做一件事。
- 不要提交 `config.ini`、`.bak`、`dist/`、`build/`、真实存档、真实 IP、连接码。
- 截图请用演示数据，日志里不要留本机用户名路径。
- 改协议字段时同步更新 `docs/protocol.md` 和 `PROTO_VERSION`。

## 发布

维护者打 `v*` tag 后，`.github/workflows/release.yml` 会构建 `dist\超级地狱传.exe` 并附 `SHA256SUMS.txt`。
