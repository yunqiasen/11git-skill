# Telegram / tg-cli 排错、升级与卸载

何时读：命令不存在、连接超时、API 提醒、FloodWait、session 锁、升级或卸载

先查帮助和本机状态，不把重装当作默认排错。安装、修改 shell、重新登录、升级、卸载都需要对应的明确授权；权限与限流问题不能靠切账号或代理绕过

## 找不到 tg

```bash
tg --help
```

```bash
uv tool list
```

```bash
command -v tg
```

先确认包是否存在、PATH 是否包含工具入口。Unix 可用 `command -v tg`，PowerShell 使用 `Get-Command tg`；修复 PATH 后重新检查当前终端，不因为 shell 没刷新就覆盖安装

只有确认未安装并取得授权，才按 [安装指南](tg-install-auth.md) 部署。`uv tool update-shell` 会修改 shell 配置，需另行确认；需要重装已有工具时说明原因、保留 session 与消息库，再按当前帮助选择替换选项

## MTProto 连接超时

先核对用户提供的本机代理地址和端口，不扫描其他网络。已授权连接检查时可使用：

```bash
nc -vz 127.0.0.1 7890
```

```bash
TG_PROXY=socks5://127.0.0.1:7890 tg status
```

依次检查端口监听、TG_PROXY 协议与地址、Telegram 可达性、session 是否有效。支持 socks5、socks5h、socks4、http；含密码的代理通过私有环境注入，不放命令行

`status` 在没有 session 时会进入登录流程；无交互环境交给用户在本机终端完成，不能自动读取验证码

## 默认 API 参数提醒

原验证基线 tg-cli 0.6.0 可能提示：

```text
Using default Telegram Desktop API credentials (api_id=2040)
```

这是客户端参数提醒，不代表账号未登录。用户需要自有参数时，按安装指南在私有环境配置 TG_API_ID / TG_API_HASH，不在排错报告或命令里展示真实值

## FloodWait / 请求过密

遇到 FloodWait 遵守服务端等待要求，保留已有数据；等待结束并获准继续后，再缩小会话范围、保留会话间延迟

```bash
tg sync-all -n 500 --max-chats 20 --delay 2 --json
```

不并行启动多个全量同步进程，也不通过换账号、session 或代理规避服务端等待

## session 数据库锁

先找重复运行的进程，不直接删除 session：

```bash
pgrep -af 'tg .*listen'
```

此命令适用于有 pgrep 的系统；其他系统使用对应进程列表，不为了排错安装新工具。停止进程前确认它属于当前任务并取得授权

联网命令不要并发复用同一个 TG_SESSION_NAME。用户需要长期监听时可以使用独立 session：

```bash
TG_SESSION_NAME=tg_listener tg listen --persist
```

需要隔离消息库时，另行设置 DB_PATH 为用户选定的 SQLite 路径；默认目录按 [安装指南](tg-install-auth.md) 区分系统，不固定开发机器路径。新 session 仍需用户登录，不复制秘密到工作目录

## 聊天名称不唯一

```bash
tg chats --json
```

```bash
tg info CHAT_ID --json
```

从返回数据中确认目标，后续使用数字 ID；不把模糊匹配结果批量当作用户授权的会话

## 搜不到旧消息

`search` 默认只查本地 messages.db，先检查已有数据：

```bash
tg stats --json
```

确认用户需要补该聊天历史并允许联网后执行：

```bash
tg history CHAT -n 5000 --json
```

```bash
tg search "关键词" --chat CHAT -n 100 --json
```

`sync-all` 后续只补新消息，不向更旧方向回填；具体历史边界见 [数据指南](tg-data-workflows.md)

## 升级与卸载

先确认目标版本、兼容性和操作授权，保留现有 session 与消息库。升级 tg-cli 不要求重装 OpenCLI 或本 Skill

```bash
uv tool upgrade kabi-tg-cli
```

```bash
tg --version
```

用户明确要求卸载时：

```bash
uv tool uninstall kabi-tg-cli
```

卸载 CLI 不会自动删除 tg_cli.session 或 messages.db。删除账号状态、清理本地消息库和卸载程序是不同操作，不顺手清理用户数据
