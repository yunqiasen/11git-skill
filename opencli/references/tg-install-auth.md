# Telegram / tg-cli 安装、认证与代理

何时读：首次安装 Telegram 用户账号工具、登录、配置 API 参数、代理或本地 session

## 接入边界

`tg` 是基于 Telethon/MTProto 的用户账号 CLI，不是 Bot API，也不依赖 Telegram Desktop。手机号登录、验证码和两步验证由用户在本机交互终端完成

OpenCLI 2.0 移除了 external hub 和 `opencli tg` passthrough；用户账号能力全部保留，改为直接调用已安装的原生 `tg` 命令。如果之前使用 `opencli tg ...`，迁移方式是把前缀去掉，其余参数不变

安装、修改 shell 配置、登录、升级和联网读取分别需要对应的明确授权；询问安装方式不等于授权执行这些步骤

| 项目 | 值 |
|---|---|
| 可执行命令 | tg |
| 展示包名 | tg-cli |
| Python distribution | kabi-tg-cli |
| 包管理方式 | uv tool |

## 环境检查

原生 `tg` 不依赖 Node.js 或 OpenCLI，只需 Python 运行时和 `uv`。不在正常使用时安装最新版本来覆盖现有环境

```bash
uv --version
```

缺少 `uv` 时先报告缺项，用户明确授权后才按 [uv 官方安装说明](https://docs.astral.sh/uv/getting-started/installation/) 选择目标系统方案。不要自动安装系统依赖，不在 Skill 目录创建 venv

## 安装或复用 tg-cli

```bash
tg --version
```

```bash
tg --help
```

已有可用工具就复用。只有确认未安装并已获得安装授权时执行：

```bash
uv tool install kabi-tg-cli
```

安装后检查版本和入口：

```bash
tg --version
```

```bash
tg --help
```

安装失败时先检查 `uv tool list` 和 PATH：

```bash
uv tool list
```

```bash
command -v tg
```

不要默认追加 `--force`。已有工具需要替换时，先说明原因和影响，再单独确认；`uv tool update-shell` 会修改 shell 配置，同样不能作为无授权排错步骤

## Telegram API 参数

原验证基线 tg-cli 0.6.0 内置 Telegram Desktop 公共参数，使用时会提示 `api_id=2040`；目标版本以自身帮助为准。公共参数不是用户账号凭据，仍需手机号登录

长期使用可由用户在 [my.telegram.org](https://my.telegram.org) 的 API development tools 创建应用，取得自己的 `api_id` 和 `api_hash`

- 应用名称和短名称由用户自定，不使用开发机器的固定名称
- 在首次登录前，将 `TG_API_ID`、`TG_API_HASH` 通过目标设备的私有环境配置注入进程
- 不让用户把真实 API Hash、手机号验证码、两步验证密码或 session 发给 AI，不在命令行、报告或源码中写入真实值
- 不自动向 `.zshrc` 或其他共享配置追加秘密；配置方式与权限由用户确认
- API 参数标识客户端应用，不代表已登录，也不能替代用户验证

## 代理

`TG_PROXY` 直接提供给 tg-cli/Telethon，不要求系统 TUN。支持 `socks5`、`socks5h`、`socks4`、`http`，地址和端口按目标设备实际配置

以下不含凭据的本机代理示例，仅在用户授权连接检查时执行：

```bash
TG_PROXY=socks5://127.0.0.1:7890 tg status
```

需要用户名密码的代理通过私有环境配置注入，不将实际密码拼进命令。Windows 使用本机已配置的进程或用户环境，不照抄 Bash 的临时赋值语法

不因限流、账号权限或登录失败自动更换代理或账号。连接超时的诊断见 [排错指南](tg-troubleshooting.md)

## 首次登录与验证

用户明确授权登录后，在可交互的本机终端执行；无交互环境时交给用户完成，不尝试从日志获取验证码：

```bash
tg status
```

用户按提示输入国际区号手机号、Telegram 发来的登录验证码及可选两步验证密码。成功后复用本地 session，不需要打开 Telegram Desktop

已登录且获得账号读取授权后检查：

```bash
tg status --json
```

```bash
tg whoami --json
```

```bash
tg chats --json
```

tg-cli 0.6.x 的 `--json` 结构化输出使用自身信封 `{"ok": true, "schema_version": "...", "data": ...}`，先判断退出码和 `ok`，再取 `data`；不要把根对象当聊天数组，也不要将它与 OpenCLI 的信封格式混淆。数据范围与监听见 [数据指南](tg-data-workflows.md)

## 本地状态

| 系统 | 默认数据目录 |
|---|---|
| macOS | `~/Library/Application Support/tg-cli/` |
| Linux | `~/.local/share/tg-cli/`，或跟随 XDG_DATA_HOME |
| Windows | `%LOCALAPPDATA%\tg-cli\` |

`tg_cli.session` 是账号登录凭据，`messages.db` 是消息 SQLite 库。迁移备份保留权限，不发到聊天、不加入源码或 Skill 分发包

| 环境变量 | 用途 |
|---|---|
| `TG_API_ID` / `TG_API_HASH` | Telegram 应用参数 |
| `TG_PROXY` | MTProto 代理 |
| `TG_SESSION_NAME` | session 名，不含 .session 后缀 |
| `DATA_DIR` | tg-cli 数据目录 |
| `DB_PATH` | SQLite 数据库路径 |
| `XDG_DATA_HOME` | Linux/XDG 数据根目录 |

运行数据保存在目标设备，不放回 Skill 目录；不同联网进程是否共享 session，按排错指南检查，不通过复制账号状态规避访问限制
